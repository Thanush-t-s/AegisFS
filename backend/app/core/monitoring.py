"""Explicit, observational Watchdog ingestion for controlled disposable roots.

Event paths are lexical data, never authority for filesystem operations. The
caller must control registered roots and their ancestors throughout monitoring.
OS notification loss before callback delivery cannot be measured here.
"""
from datetime import datetime, timezone
import os
from pathlib import Path
from queue import Empty, Full, Queue
import stat
from threading import Event, Lock, Thread
from time import monotonic, monotonic_ns
from uuid import UUID, uuid4, uuid5

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from backend.app.core.filesystem import AccessRejected, TrustedFixtureRoot, _reparse
from backend.app.database import Database
from backend.app.models import DetectionEvidence, FileEvent, MonitoringStatus, Operation


def _relative(root: Path, value: str) -> str:
    """Convert only lexical paths; do not resolve, stat, open, or follow links."""
    if not isinstance(value, str) or not value or '\x00' in value:
        raise ValueError('invalid event path')
    path = Path(value)
    if not path.is_absolute() or '..' in path.parts:
        raise ValueError('event path is not absolute and normalized')
    try:
        relative = path.relative_to(root)
    except ValueError as exc:
        raise ValueError('event path outside registered root') from exc
    if any(':' in part for part in relative.parts):
        raise ValueError('invalid event path component')
    return str(relative) if relative.parts else '.'


def normalize_event(event, root: Path, root_id: UUID, session_id: UUID, started_ns: int) -> FileEvent:
    """Convert one delivered Watchdog notification; unsupported types raise ValueError."""
    operations = {'created': Operation.CREATE, 'modified': Operation.MODIFY,
                  'deleted': Operation.DELETE, 'moved': Operation.MOVE}
    operation = operations.get(event.event_type)
    if operation is None:
        raise ValueError('unsupported event type')
    source = _relative(root, event.src_path)
    destination = _relative(root, event.dest_path) if operation == Operation.MOVE else None
    return FileEvent(event_id=uuid4(), session_id=session_id, root_id=root_id,
                     source='watchdog', observed_at=datetime.now(timezone.utc),
                     elapsed_ns=max(0, monotonic_ns() - started_ns), operation=operation,
                     relative_path=source, destination_path=destination,
                     # Windows deletion notifications may label deleted directories
                     # as files after the path no longer exists. Do not probe the path.
                     is_directory=(None if os.name == 'nt' and operation == Operation.DELETE
                                   else getattr(event, 'is_directory', None)))


class _Handler(FileSystemEventHandler):
    def __init__(self, service, root_id):
        self.service = service
        self.root_id = root_id

    def on_any_event(self, event):
        # Open/close notifications are not operations in the shared contract.
        if event.event_type in ('created', 'modified', 'deleted', 'moved'):
            self.service.submit(self.root_id, event)


class MonitorService:
    """One bounded queue and writer; callbacks never wait for disk I/O.

    Register only stable, caller-controlled disposable roots before starting.
    Failed writes are counted and not retried; overflow is counted. A timed-out
    shutdown retains the worker and reports failure until a later stop joins it.
    """
    def __init__(self, db: Database, *, queue_capacity: int = 1024, observer_factory=Observer, detection=None):
        if queue_capacity < 1:
            raise ValueError('queue capacity must be positive')
        self.db = db
        self.detection = detection
        self._capacity = queue_capacity
        self._queue = Queue(maxsize=queue_capacity)
        self._factory = observer_factory
        self._roots: dict[UUID, Path] = {}
        self._lock = Lock()
        self._lifecycle = Lock()
        self._stop_worker = Event()
        self._worker = None
        self._observer = None
        self._observer_stopper = None
        self._observer_stop_error = None
        self._state = 'stopped'
        self._accepting = False
        self._reasons: set[str] = set()
        self._received = self._accepted = self._persisted = self._dropped = self._failures = 0
        self._last_event = self._last_persisted = None
        self._session_id = uuid4()
        self._started_ns = monotonic_ns()

    def register_root(self, root: TrustedFixtureRoot) -> None:
        with self._lifecycle:
            if self._state != 'stopped' or self._worker is not None:
                raise RuntimeError('roots can only be registered while stopped')
            if not isinstance(root, TrustedFixtureRoot) or root.root_id is None:
                raise AccessRejected('identified trusted fixture root required')
            root_id = root.root_id
            root_path = Path(root.root)
            TrustedFixtureRoot(root_path, root_id=root_id)
            try:
                st = root_path.lstat()
                if _reparse(st) or not stat.S_ISDIR(st.st_mode):
                    raise AccessRejected('invalid fixture root')
                db_path = self.db.path.resolve(strict=False)
                resolved = root_path.resolve(strict=True)
                if db_path == resolved or resolved in db_path.parents:
                    raise AccessRejected('database must be outside monitored roots')
                for registered in self._roots.values():
                    other = registered.resolve(strict=True)
                    if resolved == other or resolved in other.parents or other in resolved.parents:
                        raise AccessRejected('overlapping monitored roots')
            except OSError as exc:
                raise AccessRejected('fixture root unavailable') from exc
            if root_id in self._roots:
                raise AccessRejected('duplicate root identifier')
            self._roots[root_id] = root_path

    def _stop_observer(self, timeout: float) -> None:
        if self._observer is None:
            return
        if self._observer_stopper is None:
            observer = self._observer
            self._observer_stop_error = None
            def stop_observer():
                try:
                    observer.stop()
                except Exception as exc:
                    self._observer_stop_error = exc
            self._observer_stopper = Thread(target=stop_observer, name='aegisfs-observer-stop', daemon=True)
            self._observer_stopper.start()
        self._observer_stopper.join(timeout=max(0, timeout))
        if self._observer_stopper.is_alive():
            raise TimeoutError('observer stop did not finish')
        if self._observer_stop_error is not None:
            raise RuntimeError('observer stop failed') from self._observer_stop_error

    def start(self) -> None:
        with self._lifecycle:
            if self._state != 'stopped' or self._worker is not None:
                raise RuntimeError('monitor is not stopped')
            if not self._roots:
                raise ValueError('at least one registered root is required')
            with self._lock:
                self._state = 'starting'
                self._accepting = True
            self._session_id = uuid4()
            self._started_ns = monotonic_ns()
            self._stop_worker.clear()
            observer = None
            try:
                observer = self._factory()
                self._observer = observer
                resolved_roots = []
                for root_id, root in self._roots.items():
                    TrustedFixtureRoot(root, root_id=root_id)
                    st = root.lstat()
                    if _reparse(st) or not stat.S_ISDIR(st.st_mode):
                        raise AccessRejected('fixture root no longer valid')
                    resolved = root.resolve(strict=True)
                    if any(resolved == other or resolved in other.parents or other in resolved.parents for other in resolved_roots):
                        raise AccessRejected('overlapping monitored roots')
                    resolved_roots.append(resolved)
                    db_path = self.db.path.resolve(strict=False)
                    if db_path == resolved or resolved in db_path.parents:
                        raise AccessRejected('database must be outside monitored roots')
                    observer.schedule(_Handler(self, root_id), str(root), recursive=True)
                if self.detection is not None:
                    self.detection.start(self.status)
                self._worker = Thread(target=self._consume, name='aegisfs-ingestion', daemon=True)
                self._worker.start()
                observer.start()
                if not observer.is_alive():
                    raise RuntimeError('observer failed to remain running')
            except Exception:
                stop_incomplete = False
                if observer is not None:
                    try:
                        self._stop_observer(5)
                        if observer.is_alive():
                            observer.join(timeout=5)
                    except Exception:
                        stop_incomplete = True
                observer_alive = stop_incomplete or (observer is not None and observer.is_alive())
                if not observer_alive:
                    with self._lock:
                        self._accepting = False
                    self._stop_worker.set()
                    if self._worker is not None:
                        self._worker.join(timeout=5)
                        if not self._worker.is_alive():
                            self._worker = None
                if self.detection is not None:
                    try:
                        self.detection.stop(5)
                    except Exception:
                        pass
                with self._lock:
                    self._state = 'failed'
                    self._reasons.add('observer_start_failure')
                raise
            with self._lock:
                self._state = 'degraded' if self._reasons else 'running'

    def submit(self, root_id: UUID, event) -> bool:
        """Normalize and enqueue one notification without blocking for capacity."""
        with self._lock:
            if not self._accepting:
                return False
            self._received += 1
            self._last_event = datetime.now(timezone.utc)
            try:
                root = self._roots[root_id]
                value = normalize_event(event, root, root_id, self._session_id, self._started_ns)
            except (KeyError, ValueError, TypeError, AttributeError):
                self._failures += 1
                self._reasons.add('normalization_failure')
                if self._state in ('running', 'degraded'):
                    self._state = 'degraded'
                return False
            try:
                self._queue.put_nowait(value)
            except Full:
                self._dropped += 1
                self._reasons.add('queue_overflow')
                if self._state in ('running', 'degraded'):
                    self._state = 'degraded'
                return False
            self._accepted += 1
            self._last_event = value.observed_at
            return True

    def _consume(self):
        while not self._stop_worker.is_set() or not self._queue.empty():
            try:
                value = self._queue.get(timeout=0.1)
            except Empty:
                continue
            try:
                self.db.insert_event(value)
                with self._lock:
                    self._persisted += 1
                    self._last_persisted = datetime.now(timezone.utc)
                canaries = self.db.canaries_for_event(value)
                if self.detection is not None:
                    self.detection.offer(value, canary=bool(canaries),
                        observed_monotonic=(self._started_ns + value.elapsed_ns) / 1e9)
                for canary in canaries:
                    evidence = DetectionEvidence(evidence_id=uuid5(value.event_id, str(canary.canary_id)),
                        kind='canary_event_observed', description='Event affected registered canary metadata; content not verified',
                        observed_at=value.observed_at, event_id=value.event_id)
                    existing = self.db.get(DetectionEvidence, evidence.evidence_id)
                    if existing is None:
                        self.db.insert_evidence(evidence)
                    elif existing != evidence:
                        raise ValueError('conflicting canary evidence')
            except Exception:
                with self._lock:
                    self._failures += 1
                    self._reasons.add('processing_failure')
                    if self._state in ('running', 'degraded'):
                        self._state = 'degraded'
            finally:
                self._queue.task_done()

    def stop(self, timeout: float = 10.0) -> None:
        if timeout < 0:
            raise ValueError('timeout must be nonnegative')
        with self._lifecycle:
            if self._state == 'stopped' and self._worker is None:
                return
            deadline = monotonic() + timeout
            with self._lock:
                self._state = 'stopping'
            observer = self._observer
            try:
                if observer is not None:
                    self._stop_observer(max(0, deadline - monotonic()))
                    if observer.is_alive():
                        observer.join(timeout=max(0, deadline - monotonic()))
                    if observer.is_alive():
                        raise TimeoutError('observer did not stop')
                self._observer = None
                self._observer_stopper = None
                self._observer_stop_error = None
                with self._lock:
                    self._accepting = False
                self._stop_worker.set()
                if self._worker is not None:
                    self._worker.join(timeout=max(0, deadline - monotonic()))
                    if self._worker.is_alive():
                        raise TimeoutError('ingestion worker did not stop')
                    self._worker = None
                if self.detection is not None:
                    self.detection.stop(max(0, deadline - monotonic()))
            except Exception:
                with self._lock:
                    self._state = 'failed'
                    self._reasons.add('shutdown_failure')
                raise
            with self._lock:
                self._state = 'stopped'

    def status(self) -> MonitoringStatus:
        with self._lock:
            if self._state in ('running', 'degraded'):
                if self._observer is not None and not self._observer.is_alive():
                    self._state = 'failed'
                    self._reasons.add('observer_stopped_unexpectedly')
                if self._observer is not None and any(not emitter.is_alive() for emitter in getattr(self._observer, 'emitters', ())):
                    self._state = 'failed'
                    self._reasons.add('observer_emitter_stopped_unexpectedly')
                if self._worker is not None and not self._worker.is_alive():
                    self._state = 'failed'
                    self._reasons.add('worker_stopped_unexpectedly')
            return MonitoringStatus(state=self._state, registered_roots=len(self._roots),
                events_received=self._received, events_accepted=self._accepted,
                events_persisted=self._persisted, dropped_events=self._dropped,
                processing_failures=self._failures, queue_depth=self._queue.qsize(),
                queue_capacity=self._capacity, last_event_at=self._last_event,
                last_persisted_at=self._last_persisted, degraded_reasons=tuple(sorted(self._reasons)))
