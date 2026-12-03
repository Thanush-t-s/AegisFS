"""Authenticated local API. Importing this module has no runtime side effects."""
import asyncio
import hmac
import ipaddress
import secrets
import sqlite3
from contextlib import asynccontextmanager, closing, suppress
from dataclasses import asdict, is_dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generic, Literal, TypeVar
from uuid import UUID, uuid4

import psutil
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect, HTTPException, Query
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from backend.app.historical_benchmarks import historical_benchmarks
from backend.app.core.detection import DetectionEngine
from backend.app.core.detection_integration import DetectionConsumer
from backend.app.core.incident_investigation import investigate_incident
from backend.app.core.monitoring import MonitorService
from backend.app.database import Database
from backend.app.models import FileEvent, Operation

VERSION = '0.4.0'
MAX_BODY = 4096


def now():
    return datetime.now(timezone.utc).isoformat()


def encode(value):
    return jsonable_encoder(asdict(value) if is_dataclass(value) else value)


def envelope(data):
    return {'schema_version': 1, 'data': encode(data), 'request_id': str(uuid4())}


def error(code, message, status):
    return JSONResponse({'schema_version': 1, 'error': {'code': code, 'message': message, 'retryable': status >= 500}, 'request_id': str(uuid4())}, status_code=status)


T = TypeVar('T')


class ResponseEnvelope(BaseModel, Generic[T]):
    schema_version: int
    data: T
    request_id: UUID


class HealthData(BaseModel):
    state: str
    backend: str
    database: str
    monitoring: dict[str, Any]
    detection: dict[str, Any]
    application_version: str
    evidence_completeness: str
    upstream_event_loss: str
    incident_notification_coverage: str
    telemetry_state: str


class CapabilitiesData(BaseModel):
    monitoring: str
    deterministic_rules: str
    ml_hybrid: str
    model: str
    backup_capture: str
    recovery: str
    automatic_containment: str
    process_attribution: str
    evidence_completeness: str


class EventPage(BaseModel):
    items: list[FileEvent]
    limit: int
    offset: int


class StartRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    root_id: UUID


class Runtime:
    def __init__(self, path, roots, ml_runtime):
        self.db = Database(Path(path))
        self.roots = dict(roots)
        self.ml_runtime = ml_runtime
        self.monitor = None
        self.detection = None
        self.state = 'starting'
        self.lock = asyncio.Lock()
        self.last_telemetry = None
        self.clients = set()
        self.sockets = set()
        self.sequence = 0
        self.stream_id = str(uuid4())
        self.dropped_messages = 0
        self.incident_notification_gap = False
        self.telemetry_failed = False

    def initialize(self):
        self.db.initialize()
        self.incident_baseline = {str(item.incident_id) for item in self.db.list_behavioral_incidents(limit=1000)}
        self.incident_notification_gap = self.incident_count() > 1000
        self.state = 'ready'

    def incident_count(self):
        with closing(sqlite3.connect(self.db.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as c:
            return c.execute('SELECT COUNT(*) FROM behavioral_incidents').fetchone()[0]

    def close(self):
        if self.monitor is not None:
            self.monitor.stop()
        self.state = 'stopped'

    def monitor_status(self):
        if self.monitor is None:
            return {'state': 'stopped', 'registered_roots': 0, 'dropped_events': 0, 'processing_failures': 0,
                    'queue_depth': 0, 'degraded_reasons': []}
        return encode(self.monitor.status())

    def detection_status(self):
        if self.detection:
            return self.detection.status()
        try:
            model_state = getattr(self.ml_runtime, 'model_state', 'model_unavailable')
        except Exception:
            model_state = 'model_unavailable'
        if model_state not in ('model_ready', 'model_unavailable', 'model_loading'):
            model_state = 'model_loading'
        return {'state': 'stopped', 'dropped': 0, 'failures': 0, 'ml_state': model_state}

    def health(self):
        try:
            with closing(sqlite3.connect(self.db.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=1)) as c:
                if c.execute('PRAGMA user_version').fetchone()[0] != 2:
                    raise RuntimeError('database schema unavailable')
                c.execute('SELECT id FROM events LIMIT 1').fetchone()
                c.execute('SELECT id FROM behavioral_incidents LIMIT 1').fetchone()
            db = 'available'
        except Exception:
            db = 'unavailable'
        monitor = self.monitor_status()
        detection = self.detection_status()
        healthy = (self.state == 'ready' and db == 'available' and monitor['state'] == 'running'
                   and detection['state'] == 'running' and not self.telemetry_failed and not self.incident_notification_gap)
        return {'state': 'healthy' if healthy else 'degraded', 'backend': self.state, 'database': db,
                'monitoring': monitor, 'detection': detection, 'application_version': VERSION,
                'evidence_completeness': 'partial', 'upstream_event_loss': 'unknown',
                'incident_notification_coverage': 'gap_detected' if self.incident_notification_gap else 'best_effort',
                'telemetry_state': 'degraded' if self.telemetry_failed else 'running'}

    def capabilities(self):
        return {'monitoring': 'restricted_disposable_roots', 'deterministic_rules': 'operational_default',
                'ml_hybrid': 'experimental', 'model': self.detection_status()['ml_state'],
                'backup_capture': 'unsupported', 'recovery': 'unsupported', 'automatic_containment': 'unsupported',
                'process_attribution': 'unavailable', 'evidence_completeness': 'partial'}

    def snapshot(self):
        try:
            memory = psutil.Process().memory_info().rss
        except (psutil.Error, OSError):
            memory = None
        return {'health': self.health(), 'capabilities': self.capabilities(), 'latest_detection': self.latest(),
                'resources': {'backend_rss_bytes': memory, 'connected_websocket_clients': len(self.clients),
                              'last_successful_telemetry_update': self.last_telemetry,
                              'websocket_messages_dropped': self.dropped_messages}}

    def latest(self):
        result = self.detection.latest() if self.detection else None
        availability = ('historical' if result.assessment.quality == 'unavailable' else 'current') if result else 'unavailable'
        return {'availability': availability, 'assessment': encode(result) if result else None,
                'isolation_forest': encode(self.detection.latest_ml()) if result else None,
                'hybrid': encode(self.detection.latest_hybrid('rule_or_anomaly')) if result else None,
                'score_semantics': 'heuristic and anomaly scores are not malware probabilities'}

    async def publish(self, kind, payload):
        self.sequence += 1
        message = {'schema_version': 1, 'stream_id': self.stream_id, 'sequence': self.sequence, 'type': kind, 'occurred_at': now(), 'data': encode(payload)}
        for queue in tuple(self.clients):
            if queue.full():
                with suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
                    self.dropped_messages += 1
            queue.put_nowait(message)
        self.last_telemetry = message['occurred_at']


def create_app(*, database_path: Path, roots=None, capability=None, allowed_origins=(), telemetry_interval=2.0,
               max_clients=8, queue_capacity=8, ml_runtime=None, packaged=True):
    if capability is None:
        capability = secrets.token_urlsafe(32)
    if not isinstance(capability, str) or len(capability) < 32 or not capability.isascii():
        raise ValueError('capability must be an ASCII string of at least 32 characters')
    if not 0.1 <= telemetry_interval <= 3600 or not 1 <= max_clients <= 128 or not 1 <= queue_capacity <= 256:
        raise ValueError('invalid telemetry limits')
    roots = dict(roots or {})
    if any(root.root_id != key for key, root in roots.items()):
        raise ValueError('root identifiers must match')
    origins = frozenset(allowed_origins)
    if any(not isinstance(origin, str) or origin in ('*', 'null', '') for origin in origins):
        raise ValueError('explicit origins are required')
    runtime = Runtime(database_path, roots, ml_runtime)

    async def broadcast():
        previous = set(runtime.incident_baseline)
        while True:
            await asyncio.sleep(telemetry_interval)
            try:
                snapshot = await asyncio.to_thread(runtime.snapshot)
                await runtime.publish('health_update', snapshot)
                incidents = await asyncio.to_thread(runtime.db.list_behavioral_incidents, limit=1000, offset=0)
                count = await asyncio.to_thread(runtime.incident_count)
                if count > 1000 and not runtime.incident_notification_gap:
                    runtime.incident_notification_gap = True
                    await runtime.publish('degraded', {'reason': 'incident_notification_capacity_exceeded'})
                ids = {str(item.incident_id) for item in incidents}
                for incident in incidents:
                    if str(incident.incident_id) not in previous:
                        await runtime.publish('incident_notification', incident)
                previous = ids
            except asyncio.CancelledError:
                raise
            except Exception:
                runtime.telemetry_failed = True
                await runtime.publish('degraded', {'reason': 'telemetry_observation_failed'})

    @asynccontextmanager
    async def lifespan(app):
        task = None
        try:
            try:
                await asyncio.to_thread(runtime.initialize)
            except Exception:
                runtime.state = 'failed'
                raise RuntimeError('backend initialization failed') from None
            task = asyncio.create_task(broadcast())
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            for q in tuple(runtime.clients):
                if q.full():
                    with suppress(asyncio.QueueEmpty): q.get_nowait()
                q.put_nowait(None)
            async def close_socket(socket):
                with suppress(Exception):
                    await asyncio.wait_for(socket.close(code=1001), timeout=2)
            await asyncio.gather(*(close_socket(socket) for socket in tuple(runtime.sockets)))
            failed = runtime.state == 'failed'
            try:
                await asyncio.to_thread(runtime.close)
            except Exception:
                runtime.state = 'failed'
                raise RuntimeError('backend shutdown failed') from None
            if failed:
                runtime.state = 'failed'

    app = FastAPI(title='AegisFS local API', version=VERSION, lifespan=lifespan, docs_url=None, redoc_url=None,
                  openapi_url=None if packaged else '/openapi.json')
    app.state.runtime = runtime
    app.state.capability = capability

    def permitted(headers, client):
        try:
            if client is None or not ipaddress.ip_address(client.host).is_loopback:
                return False, 403
        except ValueError:
            return False, 403
        hosts = headers.getlist('host')
        if len(hosts) != 1:
            return False, 403
        host = hosts[0].lower()
        if host.startswith('[::1]'):
            suffix = host[5:]
        elif host.split(':', 1)[0] in ('localhost', '127.0.0.1'):
            suffix = host[len(host.split(':', 1)[0]):]
        else:
            return False, 403
        if suffix and (not suffix.startswith(':') or not suffix[1:].isdigit() or not 0 < int(suffix[1:]) <= 65535):
            return False, 403
        tokens = headers.getlist('x-aegisfs-capability')
        if len(tokens) != 1 or not hmac.compare_digest(tokens[0].encode('utf-8'), capability.encode('ascii')):
            return False, 401
        origin_values = headers.getlist('origin')
        if len(origin_values) > 1 or (origin_values and origin_values[0] not in origins):
            return False, 403
        return True, 200

    @app.middleware('http')
    async def guard(request: Request, call_next):
        ok, status = permitted(request.headers, request.client)
        if not ok:
            return error('unauthorized' if status == 401 else 'forbidden', 'Request rejected', status)
        length = request.headers.get('content-length')
        if length is not None:
            try:
                if int(length) < 0 or int(length) > MAX_BODY: return error('body_too_large', 'Request body rejected', 413)
            except ValueError:
                return error('invalid_request', 'Invalid request', 400)
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > MAX_BODY: return error('body_too_large', 'Request body rejected', 413)
        request._body = bytes(body)
        try:
            response = await call_next(request)
        except Exception:
            return error('unavailable', 'Service unavailable', 503)
        origin = request.headers.get('origin')
        if origin in origins:
            response.headers['Access-Control-Allow-Origin'] = origin
            response.headers['Vary'] = 'Origin'
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        return error('invalid_request', 'Invalid request parameters', 422)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return error('not_found' if exc.status_code == 404 else 'request_failed', str(exc.detail), exc.status_code)

    @app.exception_handler(Exception)
    async def internal_error(request, exc):
        return error('unavailable', 'Service unavailable', 503)

    @app.get('/api/v1/health', response_model=ResponseEnvelope[HealthData])
    async def health(): return envelope(await asyncio.to_thread(runtime.health))

    @app.get('/api/v1/status')
    async def status(): return envelope(await asyncio.to_thread(runtime.snapshot))

    @app.get('/api/v1/capabilities', response_model=ResponseEnvelope[CapabilitiesData])
    async def capabilities(): return envelope(runtime.capabilities())

    @app.get('/api/v1/monitoring/status')
    async def monitoring_status():
        return envelope({'monitoring': runtime.monitor_status(), 'authorized_root_ids': list(map(str, runtime.roots)),
                         'authorized_roots': [{'id': str(key), 'path': str(root.root)} for key, root in runtime.roots.items()]})

    @app.post('/api/v1/monitoring/start')
    async def start(body: StartRequest):
        async with runtime.lock:
            if body.root_id not in runtime.roots: raise HTTPException(403, 'Unknown authorized root')
            if runtime.monitor is not None and runtime.monitor.status().state != 'stopped': raise HTTPException(409, 'Monitor is not stopped')
            runtime.detection = DetectionConsumer(runtime.db, DetectionEngine(), ml_runtime=runtime.ml_runtime)
            runtime.monitor = MonitorService(runtime.db, detection=runtime.detection)
            try:
                await asyncio.to_thread(runtime.monitor.register_root, runtime.roots[body.root_id])
                await asyncio.to_thread(runtime.monitor.start)
            except Exception:
                raise HTTPException(503, 'Monitoring unavailable') from None
            return envelope(runtime.monitor_status())

    @app.post('/api/v1/monitoring/stop')
    async def stop():
        async with runtime.lock:
            if runtime.monitor:
                try: await asyncio.to_thread(runtime.monitor.stop)
                except Exception: raise HTTPException(503, 'Monitoring shutdown failed') from None
            return envelope(runtime.monitor_status())

    def filtered_events(limit, offset, root_id, operation, order):
        where, params = [], []
        if root_id is not None:
            where.append("json_extract(payload, '$.root_id') = ?")
            params.append(str(root_id))
        if operation is not None:
            where.append("json_extract(payload, '$.operation') = ?")
            params.append(operation.value)
        sql = 'SELECT payload FROM events' + (' WHERE ' + ' AND '.join(where) if where else '')
        # Direction is selected from a validated, fixed set, never interpolated input.
        sql += (' ORDER BY observed_at DESC, id DESC' if order == 'desc'
                else ' ORDER BY observed_at ASC, id ASC') + ' LIMIT ? OFFSET ?'
        params.extend((limit, offset))
        with closing(sqlite3.connect(runtime.db.path.resolve().as_uri() + '?mode=ro', uri=True, timeout=5)) as connection:
            rows = connection.execute(sql, params).fetchall()
        return [FileEvent.model_validate_json(row[0]) for row in rows]

    @app.get('/api/v1/events', response_model=ResponseEnvelope[EventPage])
    async def events(limit: int = Query(100, ge=1, le=100), offset: int = Query(0, ge=0, le=100000),
                     root_id: UUID | None = None, operation: Operation | None = None,
                     order: Literal['asc', 'desc'] = 'asc'):
        items = await asyncio.to_thread(filtered_events, limit, offset, root_id, operation, order)
        return envelope({'items': items, 'limit': limit, 'offset': offset})

    @app.get('/api/v1/detection/status')
    async def detection_status(): return envelope(runtime.detection_status())

    @app.get('/api/v1/detection/latest')
    async def detection_latest(): return envelope(runtime.latest())

    @app.get('/api/v1/detection/history')
    async def detection_history(): return envelope({'availability': 'not_persisted', 'items': []})

    @app.get('/api/v1/detection/features')
    async def features():
        result = runtime.detection.latest() if runtime.detection else None
        availability = ('historical' if result.assessment.quality == 'unavailable' else 'current') if result else 'unavailable'
        return envelope({'availability': availability, 'features': encode(result.features_short) if result else None})

    @app.get('/api/v1/incidents')
    async def incidents(limit: int = Query(100, ge=1, le=100), offset: int = Query(0, ge=0, le=100000)):
        return envelope({'items': await asyncio.to_thread(runtime.db.list_behavioral_incidents, limit=limit, offset=offset), 'limit': limit, 'offset': offset})

    async def report_for(incident_id):
        try: return await asyncio.to_thread(investigate_incident, runtime.db, incident_id)
        except KeyError: raise HTTPException(404, 'Incident not found') from None

    @app.get('/api/v1/incidents/{incident_id}')
    async def incident(incident_id: UUID):
        item = await asyncio.to_thread(runtime.db.get_behavioral_incident, incident_id)
        if item is None: raise HTTPException(404, 'Incident not found')
        return envelope(item)

    @app.get('/api/v1/incidents/{incident_id}/evidence')
    async def evidence(incident_id: UUID):
        report = await report_for(incident_id)
        return envelope({'timeline': report['timeline'], 'missing_event_references': report['missing_event_references'],
                         'evidence_completeness': report['evidence_completeness'], 'references_truncated': report['references_truncated']})

    @app.get('/api/v1/incidents/{incident_id}/report')
    async def report(incident_id: UUID): return envelope(await report_for(incident_id))

    @app.get('/api/v1/ml/status')
    async def ml_status():
        model = getattr(runtime.ml_runtime, 'model', None)
        data = model.data if model else None
        return envelope({'state': runtime.detection_status()['ml_state'] if runtime.detection else getattr(runtime.ml_runtime, 'model_state', 'model_unavailable'),
                         'model_version': data.get('model_version') if data else None,
                         'trees': len(data['trees']) if data else None, 'feature_schema_version': data.get('feature_schema_version') if data else None,
                         'training_sessions': data.get('training_sessions') if data else None,
                         'validation_sessions': data.get('validation_sessions') if data else None,
                         'threshold': data.get('threshold') if data else None, 'operational_detector': 'deterministic_rules'})

    @app.get('/api/v1/ml/model-card')
    async def model_card():
        return envelope({'methodology': 'benign training sessions and separated validation session minima',
                         'limitations': ['experimental anomaly scores are not malware probabilities', 'upstream event loss is unknown'],
                         'availability': 'methodology_only'})

    @app.get('/api/v1/benchmarks')
    async def benchmarks(): return envelope(historical_benchmarks())

    @app.websocket('/ws/telemetry')
    async def telemetry(ws: WebSocket):
        ok, _ = permitted(ws.headers, ws.client)
        if not ok or len(ws.headers.getlist('origin')) != 1 or ws.headers.get('origin') not in origins:
            await ws.close(code=1008)
            return
        if len(runtime.clients) >= max_clients:
            await ws.close(code=1013)
            return
        queue = asyncio.Queue(maxsize=queue_capacity)
        runtime.clients.add(queue)
        runtime.sockets.add(ws)
        tasks = []
        try:
            await asyncio.wait_for(ws.accept(), timeout=5)
            initial_sequence = runtime.sequence
            snapshot = await asyncio.wait_for(asyncio.to_thread(runtime.snapshot), timeout=5)
            await asyncio.wait_for(ws.send_json({'schema_version': 1, 'stream_id': runtime.stream_id, 'sequence': initial_sequence, 'type': 'initial_state', 'occurred_at': now(),
                                'data': encode(snapshot)}), timeout=5)
            async def sender():
                while True:
                    message = await queue.get()
                    if message is None:
                        await ws.close(code=1001)
                        return
                    await asyncio.wait_for(ws.send_json(message), timeout=5)
            async def receiver():
                while True:
                    message = await ws.receive()
                    if message['type'] == 'websocket.disconnect': return
                    if len(message.get('text') or '') > MAX_BODY or len(message.get('bytes') or b'') > MAX_BODY:
                        await ws.close(code=1009)
                        return
            tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
            await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        except Exception:
            # Do not disclose service exception details in server logs or frames.
            with suppress(Exception):
                await asyncio.wait_for(ws.close(code=1011), timeout=2)
        finally:
            for task in tasks:
                task.cancel()
            try:
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
            finally:
                runtime.clients.discard(queue)
                runtime.sockets.discard(ws)

    return app
