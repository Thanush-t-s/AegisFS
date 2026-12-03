"""Security and contract checks for the local API using disposable fixtures."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.app.api import create_app
from backend.app.core.filesystem import TrustedFixtureRoot


@pytest.fixture
def api(tmp_path):
    root = tmp_path / 'watched'
    root.mkdir()
    root_id = uuid4()
    capability = 'test-capability-' + 'x' * 48
    app = create_app(database_path=tmp_path / 'api.sqlite',
                     roots={root_id: TrustedFixtureRoot(root, root_id=root_id)},
                     capability=capability, allowed_origins=('http://localhost:3000',),
                     telemetry_interval=0.1, max_clients=1, queue_capacity=2)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        yield client, capability, root_id, root


def headers(capability):
    return {'X-AegisFS-Capability': capability}


def close_websocket(client, ws):
    # Let the ASGI handler process disconnect before TestClient closes its portal.
    import time
    ws.close()
    deadline = time.monotonic() + 3
    while client.app.state.runtime.clients and time.monotonic() < deadline:
        time.sleep(.01)
    assert not client.app.state.runtime.clients


def test_auth_host_cors_and_sensitive_routes(api):
    client, token, _, _ = api
    assert client.get('/api/v1/status').status_code == 401
    assert client.get('/api/v1/status', headers=headers('incorrect')).status_code == 401
    assert client.get('/api/v1/status', headers=headers(token)).status_code == 200
    assert client.get('/api/v1/status', headers={**headers(token), 'Host': 'evil.example'}).status_code in (400, 403)
    response = client.options('/api/v1/status', headers={'Origin': 'https://evil.example',
                              'Access-Control-Request-Method': 'GET'})
    assert response.headers.get('access-control-allow-origin') != '*'
    assert response.headers.get('access-control-allow-origin') != 'https://evil.example'
    for path in ('/api/v1/processes', '/api/v1/shell', '/api/v1/recoveries', '/api/v1/snapshots'):
        assert client.post(path, headers=headers(token), json={}).status_code in (404, 405)


def test_historical_benchmarks_are_authenticated_and_bounded(api):
    client, token, _, _ = api
    assert client.get('/api/v1/benchmarks').status_code == 401
    data = client.get('/api/v1/benchmarks', headers=headers(token)).json()['data']
    assert data['schema_version'] == 1
    assert data['availability'] in ('historical', 'unavailable', 'current', 'current_and_historical')
    assert len(data['results']) <= 512
    assert all(record['provenance'] and record['value'] >= 0 for record in data['results'])
    assert all('Phase 5' in record['provenance'] for record in data['results']
               if record['unit'] == 'episodes/hour')


def test_monitoring_rejects_unconfigured_root_and_paths(api):
    client, token, root_id, _ = api
    h = headers(token)
    assert client.post('/api/v1/monitoring/start', headers=h, json={'root_id': str(uuid4())}).status_code in (400, 403, 404, 422)
    assert client.post('/api/v1/monitoring/start', headers=h, json={'root_id': str(root_id), 'path': 'C:\\'}).status_code == 422
    assert client.post('/api/v1/monitoring/start', headers=h, content=b'x' * 100_000).status_code in (400, 413, 422)


def test_read_contract_and_invalid_records(api):
    client, token, _, _ = api
    h = headers(token)
    for path in ('health', 'status', 'capabilities', 'monitoring/status', 'events',
                 'detection/status', 'detection/latest', 'detection/history', 'detection/features',
                 'incidents', 'ml/status', 'ml/model-card', 'benchmarks'):
        response = client.get('/api/v1/' + path, headers=h)
        assert response.status_code == 200, (path, response.text)
    capabilities = client.get('/api/v1/capabilities', headers=h).json()['data']
    assert all(capabilities[name] == 'unsupported' for name in ('backup_capture', 'recovery', 'automatic_containment'))
    assert capabilities['deterministic_rules'] == 'operational_default'
    assert client.get('/api/v1/incidents/not-a-uuid', headers=h).status_code == 422
    assert client.get('/api/v1/incidents/' + str(uuid4()), headers=h).status_code == 404
    assert client.get('/api/v1/events?limit=1000000', headers=h).status_code == 422
    assert client.get('/api/v1/events?offset=-1', headers=h).status_code == 422
    assert client.get('/api/v1/events?order=descending', headers=h).status_code == 422


def test_event_order_pages_and_filters(api, event):
    from datetime import timedelta
    from uuid import UUID
    from backend.app.models import Operation
    client, token, root_id, _ = api
    db = client.app.state.runtime.db
    other_root = uuid4()
    records = []
    for index in range(105):
        # Two records per timestamp exercise the deterministic ID tie-breaker.
        value = event.model_copy(update={'event_id': UUID(int=index + 1), 'root_id': root_id if index % 2 else other_root,
            'observed_at': event.observed_at + timedelta(seconds=index // 2),
            'operation': Operation.CREATE if index % 2 else Operation.MODIFY})
        db.insert_event(value)
        records.append(value)
    h = headers(token)
    def page(query):
        response = client.get('/api/v1/events?' + query, headers=h)
        assert response.status_code == 200
        return [item['event_id'] for item in response.json()['data']['items']]
    ascending = [str(value.event_id) for value in records]
    assert page('limit=100') == ascending[:100]
    assert page('limit=100&order=desc') == ascending[::-1][:100]
    assert page('limit=100&offset=100&order=desc') == ascending[::-1][100:]
    expected = [str(value.event_id) for value in records if value.root_id == root_id]
    assert page(f'root_id={root_id}&operation=create&order=desc') == expected[::-1]


def test_websocket_auth_origin_and_client_limit(api):
    client, token, _, _ = api
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={'Origin': 'http://localhost:3000'}):
            pass
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'https://evil.example'}):
            pass
    with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}) as ws:
        first = ws.receive_json()
        assert first['schema_version']
        assert first['type']
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}):
                pass
        close_websocket(client, ws)




def test_lifecycle_monitor_restart_and_database_degradation(api, monkeypatch):
    client, token, root_id, _ = api
    h = headers(token)
    for _ in range(2):
        assert client.post('/api/v1/monitoring/start', headers=h, json={'root_id': str(root_id)}).status_code == 200
        assert client.get('/api/v1/monitoring/status', headers=h).json()['data']['monitoring']['state'] == 'running'
        assert client.post('/api/v1/monitoring/stop', headers=h).status_code == 200
    runtime = client.app.state.runtime
    assert runtime.monitor.status().state == 'stopped'
    assert runtime.detection.status()['state'] == 'stopped'
    monkeypatch.setattr(runtime.db, 'path', runtime.db.path.with_name('missing.sqlite'))
    health = client.get('/api/v1/health', headers=h).json()['data']
    assert health['state'] == 'degraded'
    assert health['database'] == 'unavailable'


def test_initialization_failure_closes_runtime(tmp_path, monkeypatch):
    from backend.app.api import Runtime
    closed = []
    original_close = Runtime.close
    def fail(self):
        raise RuntimeError('fixture initialization failure')
    def close(self):
        closed.append(True)
        original_close(self)
    monkeypatch.setattr(Runtime, 'initialize', fail)
    monkeypatch.setattr(Runtime, 'close', close)
    app = create_app(database_path=tmp_path / 'broken.sqlite', capability='x' * 48)
    with pytest.raises(RuntimeError, match='backend initialization failed'):
        with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)):
            pass
    assert closed == [True]


def test_backpressure_is_bounded_and_marks_loss(tmp_path):
    import asyncio
    from backend.app.api import Runtime
    async def exercise():
        runtime = Runtime(tmp_path / 'unused.sqlite', {}, None)
        slow = asyncio.Queue(maxsize=2)
        fast = asyncio.Queue(maxsize=2)
        runtime.clients.update((slow, fast))
        for i in range(10):
            await asyncio.wait_for(runtime.publish('health_update', {'index': i}), timeout=.2)
            assert (await fast.get())['data']['index'] == i
        assert slow.qsize() == 2
        assert runtime.dropped_messages == 8
        assert (await slow.get())['data']['index'] == 8
        assert (await slow.get())['data']['index'] == 9
    asyncio.run(exercise())


def test_incident_report_and_notification_include_persisted_evidence(api, event):
    from backend.tests.test_investigation import insert_incident
    client, token, _, _ = api
    runtime = client.app.state.runtime
    h = headers(token)
    with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**h, 'Origin': 'http://localhost:3000'}) as ws:
        ws.receive_json()
        ws.receive_json()  # Establish the broadcaster's initial incident set.
        runtime.db.insert_event(event)  # Explicitly labelled data-only fixture.
        incident = insert_incident(runtime.db, event)
        response = client.get(f'/api/v1/incidents/{incident.incident_id}/report', headers=h)
        assert response.status_code == 200
        report = response.json()['data']
        assert str(event.event_id) in str(report['timeline'])
        assert report['confirmed_damaged_files'] == 'unknown'
        for _ in range(20):
            message = ws.receive_json()
            if message['type'] == 'incident_notification':
                assert message['data']['incident_id'] == str(incident.incident_id)
                break
        else:
            pytest.fail('No notification for persisted fixture incident')
        close_websocket(client, ws)


def test_health_rejects_database_without_required_schema(api, tmp_path, monkeypatch):
    import sqlite3
    client, token, _, _ = api
    empty_db = tmp_path / 'empty.sqlite'
    with sqlite3.connect(empty_db):
        pass
    monkeypatch.setattr(client.app.state.runtime.db, 'path', empty_db)
    health = client.get('/api/v1/health', headers=headers(token)).json()['data']
    assert health['database'] == 'unavailable'
    assert health['state'] == 'degraded'


def test_prior_incidents_do_not_replay_as_new(tmp_path, event):
    from backend.app.database import Database
    from backend.tests.test_investigation import insert_incident
    database = Database(tmp_path / 'historical.sqlite')
    database.initialize()
    database.insert_event(event)
    insert_incident(database, event)
    token = 'h' * 48
    app = create_app(database_path=database.path, capability=token,
                     allowed_origins=('http://localhost:3000',), telemetry_interval=.1)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}) as ws:
            assert ws.receive_json()['type'] == 'initial_state'
            for _ in range(3):
                assert ws.receive_json()['type'] == 'health_update'
            close_websocket(client, ws)


def test_slow_initial_snapshot_releases_client_slot(api, monkeypatch):
    import asyncio
    import time
    from starlette.websockets import WebSocket
    client, token, _, _ = api
    original = WebSocket.send_json
    async def slow(self, data, *args, **kwargs):
        if data.get('type') == 'initial_state':
            await asyncio.sleep(6)
        return await original(self, data, *args, **kwargs)
    monkeypatch.setattr(WebSocket, 'send_json', slow)
    with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}) as ws:
        deadline = time.monotonic() + 7
        while client.app.state.runtime.clients and time.monotonic() < deadline:
            time.sleep(.02)
        assert not client.app.state.runtime.clients
        ws.close()


def test_incident_notification_capacity_gap_is_visible(tmp_path, event):
    from backend.app.database import Database
    from backend.app.core.detection_integration import BehavioralIncident
    database = Database(tmp_path / 'incidents.sqlite')
    database.initialize()
    def insert_many(count):
        with database.transaction() as connection:
            for _ in range(count):
                item = BehavioralIncident(incident_id=uuid4(), root_id=event.root_id, session_id=event.session_id,
                    first_observed=event.observed_at, latest_observed=event.observed_at, severity='medium',
                    quality='degraded')
                connection.execute('INSERT INTO behavioral_incidents VALUES (?, ?, ?, ?, ?, ?)',
                    (str(item.incident_id), str(item.root_id), str(item.session_id), item.status,
                     item.first_observed.isoformat(), item.model_dump_json()))
    insert_many(1000)  # Explicitly data-only historical fixtures.
    token = 'g' * 48
    app = create_app(database_path=database.path, capability=token,
                     allowed_origins=('http://localhost:3000',), telemetry_interval=.1)
    with TestClient(app, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}) as ws:
            ws.receive_json()
            insert_many(1)
            for _ in range(20):
                message = ws.receive_json()
                if message['type'] == 'degraded' and message['data'].get('reason') == 'incident_notification_capacity_exceeded':
                    break
            else:
                pytest.fail('Incident notification coverage gap was not reported')
            health = client.get('/api/v1/health', headers=headers(token)).json()['data']
            assert health['incident_notification_coverage'] == 'gap_detected'
            close_websocket(client, ws)
    # Restart against the same 1001 persisted historical fixtures: the gap must
    # be visible immediately, without treating historical incidents as new.
    restarted = create_app(database_path=database.path, capability=token,
                           allowed_origins=('http://localhost:3000',), telemetry_interval=.1)
    with TestClient(restarted, base_url='http://127.0.0.1', client=('127.0.0.1', 12345)) as client:
        health = client.get('/api/v1/health', headers=headers(token)).json()['data']
        assert health['incident_notification_coverage'] == 'gap_detected'
        assert health['state'] == 'degraded'
        with client.websocket_connect('ws://127.0.0.1/ws/telemetry', headers={**headers(token), 'Origin': 'http://localhost:3000'}) as ws:
            assert ws.receive_json()['type'] == 'initial_state'
            for _ in range(3):
                assert ws.receive_json()['type'] == 'health_update'
            close_websocket(client, ws)


def test_unavailable_assessment_features_are_historical(api, event, monkeypatch):
    from types import SimpleNamespace
    from backend.app.core.detection import DetectionEngine
    client, token, _, _ = api
    result = DetectionEngine().consume(event, health=None)
    assert result.assessment.quality == 'unavailable'
    stub = SimpleNamespace(latest=lambda: result, latest_ml=lambda: None,
                           latest_hybrid=lambda *args: None,
                           status=lambda: {'state': 'stopped', 'ml_state': 'model_unavailable'})
    monkeypatch.setattr(client.app.state.runtime, 'detection', stub)
    features = client.get('/api/v1/detection/features', headers=headers(token)).json()['data']
    latest = client.get('/api/v1/detection/latest', headers=headers(token)).json()['data']
    assert features['availability'] == 'historical'
    assert latest['availability'] == 'historical'
    assert features['features']['event_ids'] == [str(event.event_id)]
    assert latest['assessment']['assessment']['quality'] == 'unavailable'
    assert latest['isolation_forest'] is None


def test_authorized_root_display_is_observational_and_id_bound(api):
    client, token, root_id, root = api
    result = client.get('/api/v1/monitoring/status', headers=headers(token)).json()['data']
    assert result['authorized_roots'] == [{'id': str(root_id), 'path': str(root)}]
    assert client.post('/api/v1/monitoring/start', headers=headers(token),
                       json={'root_id': str(root_id), 'path': str(root.parent)}).status_code == 422
