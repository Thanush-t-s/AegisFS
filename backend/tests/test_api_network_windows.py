"""Actual loopback Uvicorn + Windows Watchdog integration, not TestClient."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from uuid import uuid4

import httpx
import psutil
import pytest
from websockets.sync.client import connect


# The capability travels over the child's stdin, not command arguments or URL.
_LAUNCHER = r'''
import json, socket, sys, threading
from pathlib import Path
from uuid import UUID, uuid4
from datetime import datetime, timezone
import uvicorn
from backend.app.models import FileEvent
from backend.tests.test_ml_integration import fixture_runtime
from backend.tests.test_investigation import insert_incident
from backend.app.database import Database
from backend.app.api import create_app
from backend.app.core.filesystem import TrustedFixtureRoot
config = json.loads(sys.stdin.readline())
root_id = UUID(config['root_id'])
root = TrustedFixtureRoot(Path(config['root']), root_id=root_id)
event = FileEvent(event_id=uuid4(), session_id=uuid4(), root_id=root_id, source='test', observed_at=datetime.now(timezone.utc), elapsed_ns=1, operation='modify', relative_path='fixture.txt')
ml = fixture_runtime(event)  # Deterministically trained in-memory test model, not an operational artifact.
db = Database(Path(config['db']))
db.initialize()
db.insert_event(event)  # Data-only fixture, not a real incident claim.
incident = insert_incident(db, event)
print('incident:' + str(incident.incident_id), flush=True)
app = create_app(database_path=Path(config['db']), roots={root_id: root}, capability=config['token'], ml_runtime=ml,
                 allowed_origins=('http://localhost:3000',), telemetry_interval=0.1)
sock = socket.socket()
sock.bind(('127.0.0.1', 0))
sock.listen(128)
print(sock.getsockname()[1], flush=True)
server = uvicorn.Server(uvicorn.Config(app, log_config=None, access_log=False, lifespan='on'))
def stop():
    sys.stdin.readline()
    server.should_exit = True
threading.Thread(target=stop, daemon=True).start()
server.run(sockets=[sock])
'''


def wait_for(fn, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = fn()
        if result:
            return result
        time.sleep(.05)
    pytest.fail('Timed out waiting for actual loopback/Windows observation')


@pytest.mark.skipif(os.name != 'nt', reason='real Windows observer integration')
def test_real_loopback_server_monitor_detection_and_telemetry(tmp_path):
    root = tmp_path / 'watched'
    root.mkdir()
    root_id, token = uuid4(), 'network-fixture-' + uuid4().hex + uuid4().hex
    child = subprocess.Popen([sys.executable, '-u', '-c', _LAUNCHER], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        child.stdin.write(json.dumps({'root': str(root), 'db': str(tmp_path / 'network.sqlite'),
                                      'root_id': str(root_id), 'token': token}) + '\n')
        child.stdin.flush()
        incident_id = child.stdout.readline().strip().removeprefix('incident:')
        port = int(child.stdout.readline().strip())
        base = f'http://127.0.0.1:{port}'
        auth = {'X-AegisFS-Capability': token}
        with httpx.Client(base_url=base, headers=auth, timeout=2, trust_env=False) as client:
            def ready():
                try:
                    return client.get('/api/v1/status').status_code == 200
                except httpx.TransportError:
                    return False
            wait_for(ready)
            launch_process = psutil.Process(child.pid)
            descendants = launch_process.children(recursive=True)
            process = descendants[-1] if descendants else launch_process
            process.cpu_percent(None)
            cpu_started = time.perf_counter()
            timings = {}
            for label, path in [('health', '/api/v1/health'), ('events', '/api/v1/events'),
                                ('report', f'/api/v1/incidents/{incident_id}/report')]:
                elapsed = []
                for _ in range(10):
                    started = time.perf_counter()
                    response = client.get(path)
                    elapsed.append((time.perf_counter() - started) * 1000)
                    assert response.status_code == 200
                timings[label] = round(sum(elapsed) / len(elapsed), 3)
            assert httpx.get(base + '/api/v1/status', timeout=2, trust_env=False).status_code == 401
            with connect(f'ws://127.0.0.1:{port}/ws/telemetry', origin='http://localhost:3000',
                         additional_headers=auth, open_timeout=3, proxy=None) as ws:
                initial = json.loads(ws.recv(timeout=3))
                assert initial['schema_version']
                start = client.post('/api/v1/monitoring/start', json={'root_id': str(root_id)})
                assert start.status_code == 200, start.text
                observed_started = time.perf_counter()
                (root / 'benign.txt').write_text('disposable harmless fixture', encoding='utf-8')
                def event_seen():
                    response = client.get('/api/v1/events')
                    return response.status_code == 200 and 'benign.txt' in response.text
                wait_for(event_seen)
                def assessment_seen():
                    response = client.get('/api/v1/detection/latest')
                    return response.status_code == 200 and 'benign.txt' in response.text
                wait_for(assessment_seen)
                def observed_telemetry():
                    message = json.loads(ws.recv(timeout=5))
                    if message['type'] == 'health_update' and 'benign.txt' in json.dumps(message['data']['latest_detection']):
                        return message
                    return None
                update = wait_for(observed_telemetry)
                ws_ms = (time.perf_counter() - observed_started) * 1000
                assert update['schema_version'] == 1
                assert update['data']['latest_detection']['isolation_forest']['state'] in ('inlier_observed', 'anomaly_observed')
                assert update['data']['capabilities']['recovery'] == 'unsupported'
                cpu = process.cpu_percent(None)
                cpu_interval = time.perf_counter() - cpu_started
                rss = process.memory_info().rss
                print(f'NETWORK_MEASUREMENT mean_ms_10={timings} event_to_ws_ms_1={ws_ms:.3f} process_cpu_percent={cpu:.2f} cpu_interval_s={cpu_interval:.3f} interpreter_is_child={process.pid != child.pid} rss_bytes={rss}')
                assert client.post('/api/v1/monitoring/stop').status_code == 200
    finally:
        if child.poll() is None:
            child.stdin.write('stop\n')
            child.stdin.flush()
            try:
                child.wait(timeout=15)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
                pytest.fail('Server did not stop after shutdown request')
        stdout_tail = child.stdout.read()
        stderr_tail = child.stderr.read()
        assert token not in stdout_tail and token not in stderr_tail
        assert child.returncode == 0, stderr_tail


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher smoke')
def test_shipped_launcher_auth_and_shutdown(tmp_path):
    import socket
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    token = 'launcher-fixture-' + uuid4().hex + uuid4().hex
    child = subprocess.Popen([sys.executable, '-m', 'backend.app.server', '--database',
                              str(tmp_path / 'launcher.sqlite'), '--port', str(port),
                              '--origin', 'http://localhost:3000'], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        child.stdin.write(token + '\n')
        child.stdin.flush()
        base = f'http://127.0.0.1:{port}'
        def ready():
            if child.poll() is not None:
                pytest.fail('Launcher exited before becoming ready')
            try:
                return httpx.get(base + '/api/v1/health', headers={'X-AegisFS-Capability': token},
                                 timeout=1, trust_env=False).status_code == 200
            except httpx.TransportError:
                return False
        wait_for(ready)
        assert httpx.get(base + '/api/v1/health', timeout=2, trust_env=False).status_code == 401
        auth = {'X-AegisFS-Capability': token}
        status = httpx.get(base + '/api/v1/monitoring/status', headers=auth, timeout=2, trust_env=False).json()['data']
        root_id = status['authorized_root_ids'][0]
        started = httpx.post(base + '/api/v1/monitoring/start', headers=auth, json={'root_id': root_id}, timeout=3, trust_env=False)
        assert started.status_code == 200
        assert started.json()['data']['state'] == 'running'
        descendants = psutil.Process(child.pid).children(recursive=True)
    finally:
        if child.poll() is None:
            child.stdin.write('shutdown\n')
            child.stdin.flush()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)
                pytest.fail('Launcher did not shut down on private-pipe command')
        stdout, stderr = child.communicate(timeout=5)
        assert token not in stdout and token not in stderr
        assert child.returncode == 0, stderr
        for descendant in locals().get('descendants', []):
            assert not descendant.is_running()
        print(f'LAUNCHER_SHUTDOWN method=private_pipe returncode={child.returncode}')
