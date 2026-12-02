"""Bounded asynchronous detection and observational incident persistence.

Only normalized event metadata is consumed. Event paths are never opened.
"""
from dataclasses import replace
from datetime import datetime
from math import isfinite
from queue import Empty, Full, Queue
from threading import Event, Lock, Thread
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field
from backend.app.models import Contract
from backend.app.core.hybrid import assess_hybrid
from backend.app.core.detection import DetectionResult
from backend.app.core.ml import MLAssessment


class SignalContext(Contract):
    name: str = Field(max_length=128)
    value: float
    threshold: float
    contribution: float
    description: str = Field(max_length=1024)


class RuleContext(Contract):
    assessed_at: datetime
    score: float
    severity: Literal['medium', 'high', 'critical']
    config_version: str = Field(max_length=128)
    contributions: tuple[SignalContext, ...] = Field(max_length=16)


class BaselineContext(Contract):
    assessed_at: datetime
    alerted: bool
    event_rate: float
    threshold: float
    config_version: str = Field(max_length=128)


class MLContext(Contract):
    state: str = Field(max_length=128)
    score: float | None
    threshold: float | None
    model_version: str | None = Field(max_length=128)


class HybridContext(Contract):
    alerted: bool
    strategy: str = Field(max_length=128)
    quality: str = Field(max_length=128)
    evidence_completeness: str = Field(max_length=128)


class AssessmentContext(Contract):
    rule: RuleContext
    baseline: BaselineContext
    isolation_forest: MLContext | None = None
    hybrid: HybridContext | None = None


class BehavioralIncident(Contract):
    incident_id: UUID
    root_id: UUID
    session_id: UUID
    first_observed: datetime
    latest_observed: datetime
    severity: Literal['medium', 'high', 'critical']
    status: Literal['open', 'investigating', 'closed'] = 'open'
    event_ids: tuple[UUID, ...] = Field(default=(), max_length=256)
    affected_paths: tuple[str, ...] = Field(default=(), max_length=256)
    quality: Literal['complete', 'degraded', 'unavailable']
    evidence_completeness: Literal['partial'] = 'partial'
    limitations: tuple[str, ...] = Field(default=(), max_length=64)
    references_truncated: bool = False
    # Optional for backwards compatibility with incidents written before Phase 3A.
    assessment_context: AssessmentContext | None = None


class DetectionConsumer:
    """Owns the engine thread. Offer never blocks; loss and failures are retained."""
    def __init__(self, db, engine, *, capacity=1024, incident_capacity=1000, ml_runtime=None):
        if capacity < 1 or incident_capacity < 1:
            raise ValueError('capacities must be positive')
        self.db, self.engine = db, engine
        self.ml_runtime = ml_runtime
        self._queue = Queue(maxsize=capacity)
        self._capacity, self._incident_capacity = capacity, incident_capacity
        self._lock, self._incident_lock = Lock(), Lock()
        self._stop = Event()
        self._thread = None
        self._health = lambda: None
        self._accepted = self._processed = self._dropped = self._failures = 0
        self._reasons = set()
        self._last = None
        self._last_ml = None
        self._ml_state = self._initial_ml_state()
        self._ml_failures = 0
        self._last_processed_at = None
        self._stale_after = getattr(getattr(engine, "config", None), "short_seconds", 10.0)
        self._state = 'stopped'

    def start(self, health_provider):
        with self._lock:
            if self._thread is not None:
                raise RuntimeError('detection consumer already started')
            self._health = health_provider
            self._stop.clear()
            self._last = None
            self._last_ml = None
            self._ml_state = self._initial_ml_state()
            self._last_processed_at = None
            self._state = 'running'
            self._thread = Thread(target=self._run, name='aegisfs-detection', daemon=True)
            self._thread.start()

    def _initial_ml_state(self):
        if self.ml_runtime is None:
            return 'model_unavailable'
        # Runtime implementations may expose a validated, already-loaded model.
        # An unspecified state remains loading until the first assessment.
        state = getattr(self.ml_runtime, 'model_state', 'model_loading')
        return state if state in ('model_ready', 'model_unavailable', 'model_loading') else 'model_loading'

    def offer(self, event, *, canary=None, observed_monotonic=None):
        """Enqueue metadata; optional timestamp must share this process monotonic clock."""
        if observed_monotonic is not None and (not isfinite(observed_monotonic) or observed_monotonic > monotonic()):
            raise ValueError("invalid monotonic observation time")
        with self._lock:
            if self._state not in ('running', 'degraded'):
                self._dropped += 1
                self._reasons.add('consumer_unavailable')
                return False
            try:
                self._queue.put_nowait((event, canary, monotonic() if observed_monotonic is None else observed_monotonic))
            except Full:
                self._dropped += 1
                self._reasons.add('detection_queue_overflow')
                self._state = 'degraded'
                return False
            self._accepted += 1
            return True

    def _quality(self):
        health = self._health()
        with self._lock:
            reasons = tuple(sorted(self._reasons))
            dropped, failures = self._dropped, self._failures
        if health is None:
            return None
        if reasons:
            health = health.model_copy(update={'state': 'degraded' if health.state in ('running', 'degraded') else health.state,
                'dropped_events': health.dropped_events + dropped,
                'processing_failures': health.processing_failures + failures,
                'degraded_reasons': tuple(sorted(set(health.degraded_reasons) | set(reasons)))})
        return health

    def _run(self):
        while not self._stop.is_set() or not self._queue.empty():
            try:
                event, canary, offered_at = self._queue.get(timeout=0.1)
            except Empty:
                continue
            try:
                result = self.engine.consume(event, canary=canary, health=self._quality())
                incident_id = context = None
                if result.assessment.severity in ('medium', 'high', 'critical'):
                    if isinstance(result, DetectionResult):
                        # Context is bounded and records only the triggering rule and baseline.
                        # Invalid optional context cannot suppress the original incident.
                        try:
                            a, b = result.assessment, result.baseline
                            context = AssessmentContext(
                                rule=RuleContext(assessed_at=a.assessed_at, score=a.score,
                                    severity=a.severity, config_version=a.config_version,
                                    contributions=tuple(SignalContext(name=s.name, value=s.value,
                                        threshold=s.threshold, contribution=s.contribution,
                                        description=s.description) for s in a.contributions)),
                                baseline=BaselineContext(assessed_at=b.assessed_at, alerted=b.alerted,
                                    event_rate=b.event_rate, threshold=b.threshold, config_version=b.config_version))
                        except (ValueError, TypeError, AttributeError):
                            context = None
                    incident_id = self._record(result.assessment, context)
                # Optional inference stays on this bounded worker, never the callback.
                # Failures are isolated from rule processing and incident persistence.
                ml = None
                ml_state = 'model_unavailable'
                if self.ml_runtime is not None:
                    try:
                        ml = self.ml_runtime.assess(result.features_short)
                        ml_state = ml.state
                        if ml_state == 'inference_failed':
                            with self._lock:
                                self._ml_failures += 1
                    except Exception:
                        ml_state = 'inference_failed'
                        with self._lock:
                            self._ml_failures += 1
                if (incident_id is not None and context is not None and isinstance(ml, MLAssessment)
                    and ml.state in ('anomaly_observed', 'inlier_observed')
                    and isinstance(ml.score, (float, int)) and not isinstance(ml.score, bool)
                    and isinstance(ml.threshold, (float, int)) and not isinstance(ml.threshold, bool)
                    and isfinite(ml.score) and isfinite(ml.threshold)
                    and (ml.score < ml.threshold) == (ml.state == 'anomaly_observed')):
                    # Enrichment is optional, happens only after rule persistence,
                    # and must not replace a newer concurrent assessment.
                    try:
                        ml_context = MLContext(state=ml.state, score=ml.score,
                            threshold=ml.threshold, model_version=ml.model_version)
                        hybrid = assess_hybrid(result, ml)
                        enriched = context.model_copy(update={
                            'isolation_forest': ml_context,
                            'hybrid': HybridContext(alerted=hybrid.alerted, strategy=hybrid.strategy,
                                quality=hybrid.quality, evidence_completeness=hybrid.evidence_completeness)})
                        with self.db.transaction() as c:
                            row = c.execute('SELECT payload FROM behavioral_incidents WHERE id=?', (str(incident_id),)).fetchone()
                            if row:
                                incident = BehavioralIncident.model_validate_json(row[0])
                                if incident.assessment_context == context:
                                    incident = incident.model_copy(update={'assessment_context': enriched})
                                    c.execute('UPDATE behavioral_incidents SET payload=? WHERE id=?',
                                              (incident.model_dump_json(), str(incident_id)))
                    except Exception:
                        # Original incident remains persisted with unenriched context.
                        pass
                with self._lock:
                    self._last = result
                    self._last_ml = ml
                    self._ml_state = ml_state
                    self._last_processed_at = offered_at
                    self._processed += 1
            except Exception:
                with self._lock:
                    self._failures += 1
                    self._reasons.add('detection_processing_failure')
                    if self._state in ('running', 'degraded'):
                        self._state = 'degraded'
            finally:
                self._queue.task_done()

    def _record(self, a, context=None):
        # Transaction spans lookup and update, including across separate consumers.
        with self.db.transaction() as c:
            row = c.execute("SELECT payload FROM behavioral_incidents WHERE root_id=? AND session_id=? AND status IN ('open','investigating') ORDER BY created_at DESC LIMIT 1", (str(a.root_id), str(a.session_id))).fetchone()
            old = BehavioralIncident.model_validate_json(row[0]) if row else None
            refs = a.event_ids[:256]
            first = a.ended_at
            if refs:
                row = c.execute("SELECT MIN(observed_at) FROM events WHERE id IN (" + ",".join("?" for _ in refs) + ")", tuple(map(str, refs))).fetchone()
                if row[0]:
                    first = datetime.fromisoformat(row[0])
            if old is None:
                if c.execute("SELECT COUNT(*) FROM behavioral_incidents").fetchone()[0] >= self._incident_capacity:
                    raise RuntimeError('behavioral incident capacity reached')
                incident = BehavioralIncident(incident_id=uuid4(), root_id=a.root_id, session_id=a.session_id,
                    first_observed=first, latest_observed=a.ended_at, severity=a.severity,
                    event_ids=tuple(refs), affected_paths=tuple(a.affected_paths[:256]),
                    quality=a.quality, limitations=tuple(a.limitations[:64]), assessment_context=context,
                    references_truncated=len(a.event_ids) > 256 or len(a.affected_paths) > 256 or len(a.limitations) > 64)
                c.execute("INSERT INTO behavioral_incidents VALUES (?, ?, ?, ?, ?, ?)",
                    (str(incident.incident_id), str(incident.root_id), str(incident.session_id), incident.status, incident.first_observed.isoformat(), incident.model_dump_json()))
            else:
                ids = tuple(dict.fromkeys((*old.event_ids, *a.event_ids)))
                paths = tuple(dict.fromkeys((*old.affected_paths, *a.affected_paths)))
                limitations = tuple(dict.fromkeys((*old.limitations, *a.limitations)))
                severity = max((old.severity, a.severity), key=('medium', 'high', 'critical').index)
                incident = old.model_copy(update={'first_observed': min(old.first_observed, first),
                    'latest_observed': max(old.latest_observed, a.ended_at),
                    'severity': severity, 'event_ids': ids[:256], 'affected_paths': paths[:256],
                    'quality': max((old.quality, a.quality), key=('complete', 'degraded', 'unavailable').index), 'limitations': limitations[:64],
                    'assessment_context': context,
                    'references_truncated': old.references_truncated or len(ids) > 256 or len(paths) > 256 or len(limitations) > 64})
                c.execute("UPDATE behavioral_incidents SET created_at=?, payload=? WHERE id=?", (incident.first_observed.isoformat(), incident.model_dump_json(), str(incident.incident_id)))
            return incident.incident_id

    def set_incident_status(self, incident_id, status):
        if status not in ('open', 'investigating', 'closed'):
            raise ValueError('invalid incident status')
        with self.db.transaction() as c:
            row = c.execute("SELECT payload FROM behavioral_incidents WHERE id=?", (str(incident_id),)).fetchone()
            if row is None:
                raise KeyError(incident_id)
            incident = BehavioralIncident.model_validate_json(row[0])
            if incident.status == 'closed' and status != 'closed':
                raise ValueError('closed incidents cannot be reopened')
            incident = incident.model_copy(update={'status': status})
            c.execute("UPDATE behavioral_incidents SET status=?, payload=? WHERE id=?", (status, incident.model_dump_json(), str(incident_id)))

    def latest(self):
        self.status()  # Refresh worker liveness even if status was never requested.
        with self._lock:
            result = self._last
            state = self._state
            reasons = tuple(sorted(self._reasons))
            processed_at = self._last_processed_at
        if result is None:
            return None
        try:
            health = self._health()
        except Exception:
            health = None
            reasons = (*reasons, 'monitoring_health_unavailable')
        if state not in ('running', 'degraded') or health is None or health.state not in ('running', 'degraded'):
            quality, extra = 'unavailable', ('monitoring_or_detection_unavailable', *reasons)
        elif processed_at is None or monotonic() - processed_at >= self._stale_after:
            quality, extra = 'unavailable', ('assessment_stale',)
        elif state == 'degraded' or health.state == 'degraded':
            quality, extra = 'degraded', reasons or ('monitoring_degraded',)
        else:
            return result
        quality = max((quality, result.assessment.quality), key=('complete', 'degraded', 'unavailable').index)
        assessment = replace(result.assessment, quality=quality, limitations=tuple(sorted(set(result.assessment.limitations) | set(extra))),
            explanation=result.assessment.explanation + f' Current monitoring quality: {quality}.')
        baseline = replace(result.baseline, quality=quality, limitations=tuple(sorted(set(result.baseline.limitations) | set(extra))))
        return replace(result, assessment=assessment, baseline=baseline)

    def status(self):
        with self._lock:
            if self._thread is not None and not self._thread.is_alive() and self._state in ('running', 'degraded'):
                self._state = 'failed'
                self._reasons.add('detection_worker_stopped')
            return {'state': self._state, 'accepted': self._accepted, 'processed': self._processed,
                'dropped': self._dropped, 'failures': self._failures, 'queue_depth': self._queue.qsize(),
                'queue_capacity': self._capacity, 'reasons': tuple(sorted(self._reasons)),
                'ml_state': self._ml_state, 'ml_failures': self._ml_failures}

    def latest_ml(self):
        """Return the latest ML result, or None when there is no current result.

        See status()['ml_state'] for unavailable and failure states. A stopped,
        stale or unhealthy observation must not be presented as current ML.
        """
        current = self.latest()
        if current is None or current.assessment.quality == 'unavailable':
            return None
        with self._lock:
            if self._last is None or self._last.features_short is not current.features_short:
                return None
            return self._last_ml

    def latest_hybrid(self, strategy='rule_only'):
        result = self.latest()
        if result is None:
            return None
        with self._lock:
            ml = (self._last_ml if self._last is not None
                  and self._last.features_short is result.features_short
                  and result.assessment.quality != 'unavailable' else None)
        return assess_hybrid(result, ml, strategy)

    def stop(self, timeout=10.0):
        if timeout < 0:
            raise ValueError('timeout must be nonnegative')
        with self._lock:
            thread = self._thread
            if thread is None:
                return
            self._state = 'stopping'
            self._stop.set()
        thread.join(timeout)
        with self._lock:
            if thread.is_alive():
                self._state = 'failed'
                self._reasons.add('detection_shutdown_timeout')
                raise TimeoutError('detection worker did not stop')
            self._thread = None
            self._state = 'stopped'
