"""Deterministic monitoring tests; no operating-system notifications are used."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone
import os
from pathlib import Path
import sqlite3
from threading import Event
from time import monotonic_ns
from uuid import uuid4

import pytest
from watchdog.events import (DirCreatedEvent, FileCreatedEvent, FileDeletedEvent,
                             FileModifiedEvent, FileMovedEvent, FileOpenedEvent)

from backend.app.core.filesystem import AccessRejected, TrustedFixtureRoot
from backend.app.core.monitoring import MonitorService, normalize_event
from backend.app.models import CanaryRecord, DetectionEvidence, FileEvent


class FakeObserver:
    def __init__(self):
        self.alive = False
        self.handlers = []

    def schedule(self, handler, path, recursive):
        self.handlers.append((handler, path, recursive))

    def start(self):
        self.alive = True

    def stop(self):
        self.alive = False

    def is_alive(self):
        return self.alive

    def join(self, timeout=None):
        assert not self.alive


@pytest.fixture
def setup_monitor(db, tmp_path):
    path = tmp_path / 'watched'
    path.mkdir()
    root_id = uuid4()
    root = TrustedFixtureRoot(path, root_id=root_id)
    def make(**kwargs):
        service = MonitorService(db, observer_factory=FakeObserver, **kwargs)
        service.register_root(root)
        return service
    return path, root_id, make


def rows(db, table, model):
    with sqlite3.connect(db.path) as connection:
        return [model.model_validate_json(row[0]) for row in connection.execute(f'SELECT payload FROM {table}')]


@pytest.mark.parametrize(('event_class', 'operation', 'directory'), [
    (FileCreatedEvent, 'create', False), (FileModifiedEvent, 'modify', False),
    (FileDeletedEvent, 'delete', None if os.name == 'nt' else False), (DirCreatedEvent, 'create', True),
])
def test_normalization_without_fabricated_metadata(tmp_path, event_class, operation, directory):
    root_id, session = uuid4(), uuid4()
    result = normalize_event(event_class(str(tmp_path / 'fixture')), tmp_path, root_id, session, monotonic_ns())
    assert (result.operation.value, result.relative_path, result.is_directory) == (operation, 'fixture', directory)
    assert result.root_id == root_id and result.session_id == session
    assert result.observed_at.tzinfo == timezone.utc and result.elapsed_ns >= 0
    assert result.source == 'watchdog' and result.attribution is None and result.source_sequence is None
    assert result.destination_path is None


def test_normalization_moves_and_invalid_paths(tmp_path):
    root_id, session = uuid4(), uuid4()
    def normalize(event):
        return normalize_event(event, tmp_path, root_id, session, monotonic_ns())
    result = normalize(FileMovedEvent(str(tmp_path / 'before'), str(tmp_path / 'after')))
    assert (result.operation.value, result.relative_path, result.destination_path) == ('move', 'before', 'after')
    for event in (FileOpenedEvent(str(tmp_path / 'x')),
                  FileCreatedEvent(str(tmp_path.parent / 'outside')),
                  FileCreatedEvent(str(tmp_path / '..' / 'escape')),
                  FileMovedEvent(str(tmp_path / 'x'), str(tmp_path.parent / 'outside'))):
        with pytest.raises(ValueError):
            normalize(event)


def test_lifecycle_repeated_start_stop_and_drain(setup_monitor, db):
    path, root_id, make = setup_monitor
    service = make()
    initial = service.status()
    assert initial.state == 'stopped' and initial.registered_roots == 1
    assert initial.last_event_at is None and initial.last_persisted_at is None
    for _ in range(2):
        service.start()
        assert service.status().state == 'running'
        with pytest.raises(RuntimeError):
            service.start()
        assert service.submit(root_id, FileCreatedEvent(str(path / 'fixture')))
        service.stop()
        service.stop()
        assert service.status().state == 'stopped'
        assert service._worker is None and service._observer is None
    status = service.status()
    assert (status.events_received, status.events_accepted, status.events_persisted, status.queue_depth) == (2, 2, 2, 0)
    assert status.last_event_at is not None and status.last_persisted_at is not None
    assert len(rows(db, 'events', FileEvent)) == 2


def test_concurrent_producers_and_drain(setup_monitor, db):
    path, root_id, make = setup_monitor
    service = make(queue_capacity=256)
    service.start()
    try:
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda i: service.submit(root_id, FileCreatedEvent(str(path / f'{i}.txt'))), range(100)))
    finally:
        service.stop(timeout=30)
    assert all(outcomes)
    status = service.status()
    assert (status.events_received, status.events_accepted, status.events_persisted, status.dropped_events) == (100, 100, 100, 0)
    events = rows(db, 'events', FileEvent)
    assert len({event.event_id for event in events}) == 100
    assert len({event.relative_path for event in events}) == 100


def test_overflow_is_counted_and_degraded(setup_monitor, db, monkeypatch):
    path, root_id, make = setup_monitor
    service = make(queue_capacity=1)
    entered, release = Event(), Event()
    original = db.insert_event
    def blocked(value):
        entered.set()
        assert release.wait(5)
        original(value)
    monkeypatch.setattr(db, 'insert_event', blocked)
    service.start()
    try:
        assert service.submit(root_id, FileCreatedEvent(str(path / 'one')))
        assert entered.wait(5)
        assert service.submit(root_id, FileCreatedEvent(str(path / 'two')))
        assert not service.submit(root_id, FileCreatedEvent(str(path / 'three')))
        status = service.status()
        assert status.state == 'degraded' and status.queue_depth == status.queue_capacity == 1
        assert (status.events_received, status.events_accepted, status.dropped_events) == (3, 2, 1)
        assert 'queue_overflow' in status.degraded_reasons
    finally:
        release.set()
        service.stop()
    assert service.status().events_persisted == 2


def test_database_failure_reported_and_shutdown(setup_monitor, db, monkeypatch):
    path, root_id, make = setup_monitor
    service = make()
    failed = Event()
    def fail(value):
        failed.set()
        raise sqlite3.OperationalError('simulated failure')
    monkeypatch.setattr(db, 'insert_event', fail)
    service.start()
    assert service.submit(root_id, FileCreatedEvent(str(path / 'x')))
    assert failed.wait(5)
    service.stop()
    status = service.status()
    assert status.processing_failures == 1 and status.events_persisted == 0
    assert status.last_persisted_at is None and 'processing_failure' in status.degraded_reasons
    assert status.state == 'stopped' and status.queue_depth == 0


def test_persisted_replay_and_bounded_listing(setup_monitor, db):
    path, root_id, make = setup_monitor
    service = make()
    service.start()
    assert service.submit(root_id, FileCreatedEvent(str(path / 'x')))
    service.stop()
    values = db.list_events(limit=1)
    assert len(values) == 1 and values[0].relative_path == 'x'
    db.insert_event(values[0])
    assert len(db.list_events()) == 1
    with pytest.raises(ValueError):
        db.insert_event(values[0].model_copy(update={'source': 'conflict'}))
    for invalid in (0, 1001):
        with pytest.raises(ValueError): db.list_events(limit=invalid)


def test_shutdown_rejects_late_callbacks_and_drains(setup_monitor, db, monkeypatch):
    path, root_id, make = setup_monitor
    service = make()
    entered, release = Event(), Event()
    original = db.insert_event
    def blocked(value):
        entered.set()
        assert release.wait(5)
        original(value)
    monkeypatch.setattr(db, 'insert_event', blocked)
    service.start()
    assert service.submit(root_id, FileCreatedEvent(str(path / 'first')))
    assert entered.wait(5)
    with ThreadPoolExecutor(max_workers=1) as pool:
        stopping = pool.submit(service.stop)
        try:
            # Observer shutdown occurs before draining the blocked persistence.
            import time
            deadline = time.monotonic() + 5
            while service._accepting and time.monotonic() < deadline:
                Event().wait(0.01)
            assert service.status().state == 'stopping'
            assert not service._accepting
            assert not service.submit(root_id, FileCreatedEvent(str(path / 'late')))
        finally:
            release.set()
        stopping.result(timeout=5)
    assert service.status().events_persisted == 1
    assert service.status().queue_depth == 0


def test_failed_shutdown_cannot_be_downgraded_by_late_callback(setup_monitor, db, monkeypatch):
    path, root_id, make = setup_monitor
    service = make(queue_capacity=1)
    entered, release = Event(), Event()
    original = db.insert_event
    def blocked(value):
        entered.set()
        assert release.wait(5)
        original(value)
    monkeypatch.setattr(db, 'insert_event', blocked)
    service.start()
    try:
        assert service.submit(root_id, FileCreatedEvent(str(path / 'one')))
        assert entered.wait(5)
        with pytest.raises(TimeoutError): service.stop(timeout=0)
        assert service.status().state == 'failed'
        assert not service.submit(root_id, FileCreatedEvent(str(path.parent / 'outside')))
        assert service.status().state == 'failed'
    finally:
        release.set()
        service.stop()


def test_invalid_root_and_observer_start_failure(db, tmp_path):
    service = MonitorService(db, observer_factory=FakeObserver)
    with pytest.raises(ValueError): service.start()
    with pytest.raises(AccessRejected): service.register_root(TrustedFixtureRoot(tmp_path / 'missing', root_id=uuid4()))
    with pytest.raises(AccessRejected): service.register_root(TrustedFixtureRoot(tmp_path, root_id=uuid4()))  # DB inside root
    root_path = tmp_path / 'root'
    root_path.mkdir()
    class BrokenObserver(FakeObserver):
        def start(self): raise OSError('simulated observer failure')
    service = MonitorService(db, observer_factory=BrokenObserver)
    service.register_root(TrustedFixtureRoot(root_path, root_id=uuid4()))
    with pytest.raises(OSError): service.start()
    assert service.status().state == 'failed'
    assert 'observer_start_failure' in service.status().degraded_reasons
    service.stop()
    assert service.status().state == 'stopped' and service._worker is None


def test_registered_root_cannot_be_redirected_after_validation(db, tmp_path):
    approved = tmp_path / 'approved'
    redirected = tmp_path / 'redirected'
    approved.mkdir()
    redirected.mkdir()
    root = TrustedFixtureRoot(approved, root_id=uuid4())
    observer = FakeObserver()
    service = MonitorService(db, observer_factory=lambda: observer)
    service.register_root(root)
    try:
        root.root = redirected
    except (AttributeError, TypeError):
        pass  # Immutable root is also safe.
    try:
        service.start()
    except (ValueError, AccessRejected, RuntimeError):
        pass  # Rejecting a changed registration is safe.
    else:
        try:
            assert [Path(item[1]) for item in observer.handlers] == [approved]
        finally:
            service.stop()


def test_canary_metadata_only_and_untrusted_paths(setup_monitor, db, now, monkeypatch):
    path, root_id, make = setup_monitor
    record = CanaryRecord(canary_id=uuid4(), root_id=root_id, relative_path='canary',
                          baseline_sha256='a' * 64, created_at=now)
    db.insert_canary(record)  # The named file intentionally does not exist.
    def forbid(*args, **kwargs): raise AssertionError('event path caused file access')
    monkeypatch.setattr(TrustedFixtureRoot, 'sample', forbid)
    monkeypatch.setattr(TrustedFixtureRoot, 'metadata', forbid)
    service = make()
    service.start()
    try:
        assert service.submit(root_id, FileDeletedEvent(str(path / 'canary')))
        assert service.submit(root_id, FileCreatedEvent(str(path / 'unrelated')))
        assert not service.submit(root_id, FileCreatedEvent(str(path.parent / 'outside')))
    finally:
        service.stop()
    evidence = rows(db, 'evidence', DetectionEvidence)
    assert len(evidence) == 1 and evidence[0].kind == 'canary_event_observed'
    assert evidence[0].event_id in {event.event_id for event in rows(db, 'events', FileEvent)}
    assert service.status().processing_failures == 1
    assert not (path / 'canary').exists()


def test_blocking_observer_stop_is_bounded_and_retryable(db, tmp_path):
    import time
    entered, release = Event(), Event()
    class BlockingObserver(FakeObserver):
        def stop(self):
            entered.set()
            if not release.wait(10):
                raise RuntimeError('test stop was not released')
            self.alive = False
    path = tmp_path / 'watched_blocking'
    path.mkdir()
    root_id = uuid4()
    service = MonitorService(db, observer_factory=BlockingObserver)
    service.register_root(TrustedFixtureRoot(path, root_id=root_id))
    service.start()
    try:
        before = time.monotonic()
        with pytest.raises(TimeoutError):
            service.stop(timeout=0.1)
        assert entered.is_set() and time.monotonic() - before < 3
        assert service.status().state == 'failed'
        assert not service.submit(root_id, FileCreatedEvent(str(tmp_path / 'outside')))
        status = service.status()
        assert status.state == 'failed' and status.processing_failures == 1
        assert 'normalization_failure' in status.degraded_reasons
        assert service._observer_stopper is not None and service._observer_stopper.is_alive()
    finally:
        release.set()
        service.stop(timeout=10)
    assert service.status().state == 'stopped'
    assert service._observer_stopper is None and service._worker is None
