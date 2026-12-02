"""Detection consumer tests using in-memory observations and disposable SQLite."""
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest

from backend.app.core.detection_integration import DetectionConsumer


class StubEngine:
    def consume(self, event, *, canary, health):
        assessment = SimpleNamespace(
            severity='medium', root_id=event.root_id, session_id=event.session_id,
            assessed_at=event.observed_at, ended_at=event.observed_at, event_ids=(event.event_id,),
            affected_paths=(event.relative_path,), quality='unavailable' if health is None else 'degraded',
            limitations=('content unavailable',),
        )
        return SimpleNamespace(assessment=assessment)


def wait_for(predicate):
    import time
    until = time.monotonic() + 5
    while time.monotonic() < until:
        if predicate():
            return
        Event().wait(.01)
    pytest.fail('timed out waiting for detection consumer')


def test_incidents_group_persist_and_lifecycle(db, event):
    consumer = DetectionConsumer(db, StubEngine())
    consumer.start(lambda: None)
    second = event.model_copy(update={'event_id': uuid4(), 'relative_path': 'other.txt'})
    try:
        assert consumer.offer(event)
        assert consumer.offer(event)  # Replayed observations cannot duplicate references.
        assert consumer.offer(second)
        wait_for(lambda: consumer.status()['processed'] == 3)
    finally:
        consumer.stop()
    incidents = db.list_behavioral_incidents()
    assert len(incidents) == 1
    incident = incidents[0]
    assert set(incident.event_ids) == {event.event_id, second.event_id}
    assert set(incident.affected_paths) == {'file.txt', 'other.txt'}
    assert incident.quality == 'unavailable'
    assert db.get_behavioral_incident(incident.incident_id) == incident
    consumer.set_incident_status(incident.incident_id, 'investigating')
    consumer.set_incident_status(incident.incident_id, 'closed')
    with pytest.raises(ValueError):
        consumer.set_incident_status(incident.incident_id, 'open')
    assert db.get_behavioral_incident(incident.incident_id).status == 'closed'
    with pytest.raises(KeyError):
        consumer.set_incident_status(uuid4(), 'closed')


def test_queue_overflow_and_engine_failure_are_visible(db, event):
    entered, release = Event(), Event()
    class Blocked:
        def consume(self, *args, **kwargs):
            entered.set()
            assert release.wait(5)
            raise RuntimeError('fixture failure')
    consumer = DetectionConsumer(db, Blocked(), capacity=1)
    consumer.start(lambda: None)
    try:
        assert consumer.offer(event)
        assert entered.wait(5)
        assert consumer.offer(event)
        assert not consumer.offer(event)
        assert consumer.status()['dropped'] == 1
    finally:
        release.set()
        consumer.stop()
    status = consumer.status()
    assert status['failures'] == 2
    assert {'detection_queue_overflow', 'detection_processing_failure'} <= set(status['reasons'])
    assert status['queue_depth'] == 0

@pytest.mark.skipif(__import__('os').name != 'nt', reason='real Windows observer integration')
def test_real_windows_events_reach_detector_and_remain_persisted(db, tmp_path, monkeypatch):
    from backend.app.core.detection import DetectionEngine
    from backend.app.core.filesystem import TrustedFixtureRoot
    from backend.app.core.monitoring import MonitorService

    root_path = tmp_path / 'owned'
    root_path.mkdir()
    root_id = uuid4()
    def forbidden(*args, **kwargs):
        raise AssertionError('detector attempted to inspect an event path')
    monkeypatch.setattr(TrustedFixtureRoot, 'sample', forbidden)
    monkeypatch.setattr(TrustedFixtureRoot, 'metadata', forbidden)
    consumer = DetectionConsumer(db, DetectionEngine())
    monitor = MonitorService(db, detection=consumer)
    monitor.register_root(TrustedFixtureRoot(root_path, root_id=root_id))
    try:
        monitor.start()
        document = root_path / 'document.txt'
        document.write_text('owned benign fixture', encoding='utf-8')
        wait_for(lambda: any(e.relative_path == 'document.txt' and e.operation.value == 'create' for e in db.list_events()))
        wait_for(lambda: consumer.status()['processed'] > 0)
        assert consumer.latest().assessment.root_id == root_id
        assert consumer.latest().assessment.quality in ('degraded', 'complete')
    finally:
        monitor.stop()
    assert monitor.status().state == 'stopped'
    assert consumer.status()['state'] == 'stopped'
    assert consumer.status()['failures'] == 0
    assert consumer.latest().assessment.quality == 'unavailable'
    assert any(e.relative_path == 'document.txt' for e in db.list_events())



def test_incident_persistence_failure_reports_degradation(db, event, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError('simulated SQLite incident failure')
    monkeypatch.setattr(db, 'transaction', fail)
    consumer = DetectionConsumer(db, StubEngine())
    consumer.start(lambda: None)
    try:
        assert consumer.offer(event)
        wait_for(lambda: consumer.status()['failures'] == 1)
        assert consumer.status()['state'] == 'degraded'
        assert 'detection_processing_failure' in consumer.status()['reasons']
    finally:
        consumer.stop()
    assert db.list_behavioral_incidents() == []


def test_latest_reports_unavailable_if_worker_dies_without_status_call(db, event):
    from backend.app.core.detection import DetectionEngine
    from backend.app.models import MonitoringStatus
    health = MonitoringStatus(state='running', registered_roots=1, events_received=1,
        events_accepted=1, events_persisted=1, dropped_events=0, processing_failures=0,
        queue_depth=0, queue_capacity=10)
    consumer = DetectionConsumer(db, DetectionEngine())
    consumer._health = lambda: health
    consumer._last = consumer.engine.consume(event, health=health)
    consumer._state = 'running'
    consumer._thread = SimpleNamespace(is_alive=lambda: False)
    latest = consumer.latest()  # No preceding status() call.
    assert latest.assessment.quality == 'unavailable'
    assert 'detection_worker_stopped' in latest.assessment.limitations



def test_idle_assessment_becomes_stale(db, event, monkeypatch):
    import backend.app.core.detection_integration as integration
    from backend.app.core.detection import DetectionEngine
    from backend.app.models import MonitoringStatus
    health = MonitoringStatus(state='running', registered_roots=1, events_received=1,
        events_accepted=1, events_persisted=1, dropped_events=0, processing_failures=0,
        queue_depth=0, queue_capacity=10)
    clock = [100.0]
    monkeypatch.setattr(integration, 'monotonic', lambda: clock[0])
    consumer = DetectionConsumer(db, DetectionEngine())
    consumer.start(lambda: health)
    try:
        assert consumer.offer(event)
        wait_for(lambda: consumer.status()['processed'] == 1)
        assert consumer.latest().assessment.quality == 'degraded'
        clock[0] += 10.0
        latest = consumer.latest()
        assert latest.assessment.quality == 'unavailable'
        assert 'assessment_stale' in latest.assessment.limitations
        assert latest.baseline.quality == 'unavailable'
    finally:
        consumer.stop()


def test_out_of_order_incident_updates_first_observation(db, event):
    from datetime import timedelta
    earlier = event.model_copy(update={'event_id': uuid4(), 'observed_at': event.observed_at - timedelta(seconds=10)})
    db.insert_event(event)
    db.insert_event(earlier)
    consumer = DetectionConsumer(db, StubEngine())
    consumer.start(lambda: None)
    try:
        assert consumer.offer(event)
        wait_for(lambda: consumer.status()['processed'] == 1)
        assert consumer.offer(earlier)
        wait_for(lambda: consumer.status()['processed'] == 2)
    finally:
        consumer.stop()
    incident, = db.list_behavioral_incidents()
    assert incident.first_observed == earlier.observed_at
    assert incident.latest_observed == event.observed_at
    assert set(incident.event_ids) == {event.event_id, earlier.event_id}


def test_competing_consumers_group_single_active_incident(db, event):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    barrier = Barrier(2)
    class ConcurrentEngine(StubEngine):
        def consume(self, *args, **kwargs):
            barrier.wait(timeout=5)
            return super().consume(*args, **kwargs)
    second = event.model_copy(update={'event_id': uuid4(), 'relative_path': 'second.txt'})
    db.insert_event(event)
    db.insert_event(second)
    consumers = [DetectionConsumer(db, ConcurrentEngine()) for _ in range(2)]
    for consumer in consumers:
        consumer.start(lambda: None)
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            assert all(pool.map(lambda pair: pair[0].offer(pair[1]), zip(consumers, (event, second))))
        wait_for(lambda: all(c.status()['processed'] == 1 for c in consumers))
    finally:
        for consumer in consumers:
            consumer.stop()
    incident, = db.list_behavioral_incidents()
    assert set(incident.event_ids) == {event.event_id, second.event_id}
    assert set(incident.affected_paths) == {'file.txt', 'second.txt'}
    assert all(c.status()['failures'] == 0 for c in consumers)


def test_latest_handles_health_provider_failure(db, event):
    from backend.app.core.detection import DetectionEngine
    consumer = DetectionConsumer(db, DetectionEngine())
    consumer._last = consumer.engine.consume(event)
    consumer._state = 'running'
    consumer._thread = SimpleNamespace(is_alive=lambda: True)
    def broken():
        raise RuntimeError('health snapshot failure')
    consumer._health = broken
    latest = consumer.latest()
    assert latest.assessment.quality == 'unavailable'
    assert 'monitoring_health_unavailable' in latest.assessment.limitations


def test_failure_after_shutdown_timeout_preserves_failed_state(db, event):
    entered, release = Event(), Event()
    class Blocked:
        def consume(self, *args, **kwargs):
            entered.set()
            assert release.wait(5)
            raise RuntimeError('delayed processing failure')
    consumer = DetectionConsumer(db, Blocked())
    consumer.start(lambda: None)
    assert consumer.offer(event)
    assert entered.wait(5)
    try:
        with pytest.raises(TimeoutError):
            consumer.stop(timeout=0)
        assert consumer.status()['state'] == 'failed'
        release.set()
        wait_for(lambda: consumer.status()['failures'] == 1)
        assert consumer.status()['state'] == 'failed'
    finally:
        release.set()
        consumer.stop()


def test_delayed_monitor_ingestion_does_not_refresh_assessment(db, event, monkeypatch):
    from time import monotonic
    from backend.app.core.detection import DetectionEngine
    from backend.app.core.monitoring import MonitorService
    from backend.app.models import MonitoringStatus

    now = monotonic()
    monkeypatch.setattr('backend.app.core.detection_integration.monotonic', lambda: now)
    health = MonitoringStatus(state='running', registered_roots=1, events_received=1,
        events_accepted=1, events_persisted=1, dropped_events=0, processing_failures=0,
        queue_depth=0, queue_capacity=10)
    consumer = DetectionConsumer(db, DetectionEngine())
    monitor = MonitorService(db, detection=consumer)
    # This event waited in the ingestion queue longer than the short window.
    monitor._started_ns = int((now - 11) * 1e9)
    value = event.model_copy(update={'elapsed_ns': 0})
    consumer.start(lambda: health)
    try:
        monitor._queue.put(value)
        monitor._stop_worker.set()
        monitor._consume()
        wait_for(lambda: consumer.status()['processed'] == 1)
        latest = consumer.latest()
        assert latest.assessment.quality == 'unavailable'
        assert 'assessment_stale' in latest.assessment.limitations
    finally:
        consumer.stop()
