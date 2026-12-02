"""Bounded, observational behavioural features and deterministic assessments.

All paths are opaque metadata. This module never accesses the filesystem. Elapsed
nanoseconds are comparable only within a monitor session. Windows are inclusive
at the lower boundary, and progress by the greatest elapsed timestamp seen.
"""
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from math import isfinite
from threading import Lock
from uuid import UUID

from backend.app.models import (EntropyObservation, FileEvent, MonitoringStatus,
                                ObservationStatus, Operation, SignatureObservation,
                                SignatureStatus)


@dataclass(frozen=True)
class DetectionConfig:
    short_seconds: float = 10.0
    long_seconds: float = 60.0
    max_streams: int = 128
    max_events_per_stream: int = 2048
    baseline_rate: float = 2.0
    rate_threshold: float = 2.0
    paths_threshold: int = 10
    change_threshold: int = 5
    entropy_threshold: float = 7.5
    medium_threshold: float = 0.35
    high_threshold: float = 0.65
    critical_threshold: float = 0.85
    weights: tuple[tuple[str, float], ...] = (("rate", .20), ("spread", .20),
        ("delete_move", .20), ("canary", .30), ("entropy", .15), ("signature", .15))
    version: str = "rules-1"

    def __post_init__(self):
        values = (self.short_seconds, self.long_seconds, self.baseline_rate,
                  self.rate_threshold, self.entropy_threshold, self.medium_threshold,
                  self.high_threshold, self.critical_threshold)
        if not all(isfinite(v) for v in values):
            raise ValueError("thresholds must be finite")
        if not (0 < self.short_seconds <= self.long_seconds <= 86400):
            raise ValueError("invalid windows")
        if (not isinstance(self.max_streams, int) or isinstance(self.max_streams, bool)
            or not 1 <= self.max_streams <= 4096 or not isinstance(self.max_events_per_stream, int)
            or isinstance(self.max_events_per_stream, bool) or not 1 <= self.max_events_per_stream <= 100000):
            raise ValueError("invalid capacity")
        if (self.baseline_rate <= 0 or self.rate_threshold <= 0 or
            not isinstance(self.paths_threshold, int) or self.paths_threshold < 1 or
            not isinstance(self.change_threshold, int) or self.change_threshold < 1 or
            not 0 <= self.entropy_threshold <= 8 or
            not 0 < self.medium_threshold < self.high_threshold < self.critical_threshold <= 1):
            raise ValueError("invalid thresholds")
        required = {"rate", "spread", "delete_move", "canary", "entropy", "signature"}
        if (len(self.weights) != len(required) or {k for k, _ in self.weights} != required
            or any(not isfinite(v) or not 0 <= v <= 1 for _, v in self.weights)
            or not self.version):
            raise ValueError("invalid weights or version")


@dataclass(frozen=True)
class Features:
    schema_version: int
    root_id: UUID
    session_id: UUID
    started_at: datetime
    ended_at: datetime
    duration_seconds: float
    file_events: int
    event_rate: float
    create_count: int
    modify_count: int
    delete_count: int
    move_count: int
    unique_paths: int
    directory_events: int
    unknown_events: int
    unknown_delete_count: int
    proportions: tuple[tuple[str, float], ...]
    canary_events: int
    canary_missing: int
    entropy_count: int
    mean_entropy: float | None
    entropy_missing: int
    signature_count: int
    signature_mismatches: int
    signature_missing: int
    event_ids: tuple[UUID, ...]
    affected_paths: tuple[str, ...]


@dataclass(frozen=True)
class Signal:
    name: str
    value: float
    threshold: float
    contribution: float
    description: str


@dataclass(frozen=True)
class BaselineAssessment:
    alerted: bool
    event_rate: float
    threshold: float
    assessed_at: datetime
    elapsed_ns: int
    event_ids: tuple[UUID, ...]
    quality: str
    limitations: tuple[str, ...]
    config_version: str
    evidence_completeness: str


@dataclass(frozen=True)
class Assessment:
    root_id: UUID
    session_id: UUID
    assessed_at: datetime
    elapsed_ns: int
    started_at: datetime
    ended_at: datetime
    score: float
    severity: str
    contributions: tuple[Signal, ...]
    event_ids: tuple[UUID, ...]
    affected_paths: tuple[str, ...]
    quality: str
    limitations: tuple[str, ...]
    config_version: str
    explanation: str
    evidence_completeness: str


@dataclass(frozen=True)
class DetectionResult:
    features_short: Features
    features_long: Features
    baseline: BaselineAssessment
    assessment: Assessment


@dataclass(frozen=True)
class _Observation:
    event: FileEvent
    canary: bool | None
    entropy: EntropyObservation | None
    signature: SignatureObservation | None


@dataclass
class _Stream:
    watermark: int = 0
    observed_at: datetime | None = None
    events: dict[UUID, _Observation] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)


class DetectionEngine:
    """Thread-safe stream processor; bounded per-stream and global state.

    Identical retained IDs are deduplicated; conflicting retained IDs raise.
    IDs forgotten after expiration or capacity eviction cannot be deduplicated.
    Late observations older than the long window are discarded and flagged.
    """
    def __init__(self, config: DetectionConfig | None = None):
        self.config = config or DetectionConfig()
        self._streams: OrderedDict[tuple[UUID, UUID], _Stream] = OrderedDict()
        self._lock = Lock()
        self._stream_evictions = 0

    def _stream(self, root_id, session_id):
        key = (root_id, session_id)
        if key not in self._streams:
            if len(self._streams) >= self.config.max_streams:
                self._streams.popitem(last=False)
                self._stream_evictions += 1
            self._streams[key] = _Stream()
        self._streams.move_to_end(key)
        return self._streams[key]

    def consume(self, event: FileEvent, *, canary: bool | None = None,
                entropy: EntropyObservation | None = None,
                signature: SignatureObservation | None = None,
                health: MonitoringStatus | None = None,
                assessed_at: datetime | None = None) -> DetectionResult:
        if not isinstance(event, FileEvent) or (canary is not None and not isinstance(canary, bool)):
            raise ValueError("invalid observation")
        if entropy is not None and not isinstance(entropy, EntropyObservation):
            raise ValueError("invalid entropy observation")
        if signature is not None and not isinstance(signature, SignatureObservation):
            raise ValueError("invalid signature observation")
        assessed_at = self._assessment_time(assessed_at)
        obs = _Observation(event, canary, entropy, signature)
        with self._lock:
            stream = self._stream(event.root_id, event.session_id)
            previous = stream.events.get(event.event_id)
            if previous is not None and previous != obs:
                raise ValueError("conflicting retained event ID")
            if previous is None:
                self._advance(stream, event.elapsed_ns, event.observed_at)
                cutoff = stream.watermark - int(self.config.long_seconds * 1e9)
                if event.elapsed_ns < cutoff:
                    stream.flags.add("late_event_discarded")
                else:
                    stream.events[event.event_id] = obs
                    if len(stream.events) > self.config.max_events_per_stream:
                        oldest = min(stream.events.values(), key=lambda x: (x.event.elapsed_ns, str(x.event.event_id)))
                        del stream.events[oldest.event.event_id]
                        stream.flags.add("event_capacity_eviction")
            return self._result(event.root_id, event.session_id, stream, health, assessed_at)

    def snapshot(self, root_id: UUID, session_id: UUID, elapsed_ns: int,
                 observed_at: datetime, health: MonitoringStatus | None = None,
                 assessed_at: datetime | None = None) -> DetectionResult:
        if (not isinstance(root_id, UUID) or not isinstance(session_id, UUID) or
            not isinstance(elapsed_ns, int) or elapsed_ns < 0 or observed_at.tzinfo is None or observed_at.utcoffset() is None):
            raise ValueError("invalid snapshot time or identity")
        assessed_at = self._assessment_time(assessed_at)
        with self._lock:
            stream = self._stream(root_id, session_id)
            self._advance(stream, elapsed_ns, observed_at.astimezone(timezone.utc))
            return self._result(root_id, session_id, stream, health, assessed_at)

    @staticmethod
    def _assessment_time(value):
        if value is None:
            return datetime.now(timezone.utc)
        if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("assessment time must be timezone-aware")
        return value.astimezone(timezone.utc)

    def _advance(self, stream, elapsed_ns, observed_at):
        if stream.observed_at is None or elapsed_ns > stream.watermark:
            stream.watermark = elapsed_ns
            stream.observed_at = observed_at
        cutoff = stream.watermark - int(self.config.long_seconds * 1e9)
        for key in [key for key, value in stream.events.items() if value.event.elapsed_ns < cutoff]:
            del stream.events[key]

    def _features(self, root_id, session_id, stream, duration):
        cutoff = stream.watermark - int(duration * 1e9)
        records = sorted((v for v in stream.events.values() if v.event.elapsed_ns >= cutoff),
                         key=lambda x: (x.event.elapsed_ns, str(x.event.event_id)))
        files = [r for r in records if r.event.is_directory is False]
        counts = {op: sum(r.event.operation == op for r in files) for op in Operation}
        paths = set()
        for r in files:
            paths.add(r.event.relative_path)
            if r.event.destination_path is not None:
                paths.add(r.event.destination_path)
        entropy_values = [r.entropy.bits_per_byte for r in files if r.entropy is not None
                          and r.entropy.status == ObservationStatus.AVAILABLE]
        signatures = [r.signature for r in files if r.signature is not None and
                      r.signature.status in (SignatureStatus.MATCH, SignatureStatus.MISMATCH)]
        now = stream.observed_at
        return Features(1, root_id, session_id, now - timedelta(seconds=duration), now, duration,
            len(files), len(files) / duration, counts[Operation.CREATE], counts[Operation.MODIFY],
            counts[Operation.DELETE], counts[Operation.MOVE], len(paths),
            sum(r.event.is_directory is True for r in records),
            sum(r.event.is_directory is None for r in records),
            sum(r.event.is_directory is None and r.event.operation == Operation.DELETE for r in records),
            tuple((op.value, counts[op] / len(files) if files else 0.0) for op in Operation),
            sum(r.canary is True for r in records), sum(r.canary is None for r in records),
            len(entropy_values), sum(entropy_values) / len(entropy_values) if entropy_values else None,
            len(files) - len(entropy_values), len(signatures),
            sum(s.status == SignatureStatus.MISMATCH for s in signatures), len(files) - len(signatures),
            tuple(r.event.event_id for r in records), tuple(sorted(paths)))

    def _result(self, root_id, session_id, stream, health, assessed_at):
        short = self._features(root_id, session_id, stream, self.config.short_seconds)
        long = self._features(root_id, session_id, stream, self.config.long_seconds)
        limitations = {"upstream_event_loss_unknown", "content_observations_not_automatic"} | stream.flags
        if self._stream_evictions:
            limitations.add("stream_capacity_eviction")
        if short.unknown_events:
            limitations.add("unknown_file_directory_classification")
        if short.entropy_missing or not short.entropy_count:
            limitations.add("entropy_unavailable_or_incomplete")
        if short.signature_missing or not short.signature_count:
            limitations.add("signature_unavailable_or_incomplete")
        if short.canary_missing:
            limitations.add("canary_matching_unavailable_or_incomplete")
        if health is None or health.state not in ("running", "degraded"):
            quality = "unavailable"
            limitations.add("monitoring_unavailable")
        elif (health.state == "degraded" or health.dropped_events or health.processing_failures or
              health.queue_depth >= health.queue_capacity or stream.flags or self._stream_evictions):
            quality = "degraded"
            if health.dropped_events: limitations.add("application_events_dropped")
            if health.processing_failures: limitations.add("monitoring_processing_failure")
            if health.queue_depth >= health.queue_capacity: limitations.add("monitoring_queue_saturated")
            limitations.update(health.degraded_reasons)
        else:
            quality = "degraded"  # upstream loss cannot be measured
        evidence_completeness = "partial"  # upstream loss is unknown for every snapshot
        limitations = tuple(sorted(limitations))
        baseline = BaselineAssessment(short.event_rate >= self.config.baseline_rate, short.event_rate,
            self.config.baseline_rate, assessed_at, stream.watermark, short.event_ids,
            quality, limitations, self.config.version, evidence_completeness)
        candidates = (("rate", short.event_rate, self.config.rate_threshold, "file events per second"),
            ("spread", short.unique_paths, self.config.paths_threshold, "distinct potentially affected paths"),
            ("delete_move", short.delete_count + short.move_count, self.config.change_threshold, "file deletions or moves"),
            ("canary", short.canary_events, 1, "events matching registered canary metadata; content unverified"),
            ("entropy", short.mean_entropy, self.config.entropy_threshold, "mean observed sample entropy"),
            ("signature", short.signature_mismatches, 1, "observed signature mismatches"))
        weights = dict(self.config.weights)
        signals = tuple(Signal(name, float(value), float(threshold), weights[name], desc)
            for name, value, threshold, desc in candidates if value is not None and value >= threshold and weights[name] > 0)
        score = min(1.0, sum(s.contribution for s in signals))
        severity = "low"
        if len(signals) >= 2:
            if score >= self.config.critical_threshold: severity = "critical"
            elif score >= self.config.high_threshold: severity = "high"
            elif score >= self.config.medium_threshold: severity = "medium"
        explanation = (f"Heuristic score {score:.2f}; {len(signals)} signals; "
                       f"{short.unique_paths} potentially affected paths in {short.duration_seconds:g} seconds. "
                       f"Monitoring quality: {quality}. " +
                       ("; ".join(f"{s.description}: {s.value:g} (threshold {s.threshold:g}, contribution {s.contribution:g})" for s in signals)
                        if signals else "No configured signal threshold met."))
        assessment = Assessment(root_id, session_id, assessed_at, stream.watermark,
            short.started_at, short.ended_at, score, severity, signals, short.event_ids, short.affected_paths,
            quality, limitations, self.config.version, explanation, evidence_completeness)
        return DetectionResult(short, long, baseline, assessment)
