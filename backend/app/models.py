"""Versioned shared data contracts; values describe observations, not conclusions."""
from datetime import datetime, timezone
from enum import Enum
from pathlib import PureWindowsPath
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SHA256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
NonEmpty = Annotated[str, Field(min_length=1, max_length=1024)]

class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    schema_version: Literal[1] = 1

    @field_validator("*", mode="after")
    @classmethod
    def utc_timestamps(cls, value):
        if isinstance(value, datetime):
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError("timestamps must include a timezone")
            return value.astimezone(timezone.utc)
        return value

class ObservationStatus(str, Enum):
    AVAILABLE = "available"
    UNAVAILABLE = "unavailable"
    FAILED = "failed"
    CHANGED = "changed"

class Operation(str, Enum):
    CREATE = "create"
    MODIFY = "modify"
    DELETE = "delete"
    MOVE = "move"

class ProcessAttribution(Contract):
    pid: int | None = Field(default=None, gt=0)
    process_start_time: datetime | None = None
    confidence: float | None = Field(default=None, ge=0, le=1)
    reason: NonEmpty | None = None

class FileEvent(Contract):
    event_id: UUID
    session_id: UUID
    root_id: UUID
    source: NonEmpty
    source_sequence: int | None = Field(default=None, ge=0)
    observed_at: datetime
    elapsed_ns: int = Field(ge=0)
    operation: Operation
    relative_path: NonEmpty
    destination_path: NonEmpty | None = None
    attribution: ProcessAttribution | None = None
    is_directory: bool | None = None

    @field_validator("relative_path", "destination_path")
    @classmethod
    def relative_only(cls, value):
        if value is not None:
            p = PureWindowsPath(value)
            if p.is_absolute() or p.drive or ".." in p.parts or value.startswith(("/", "\\")):
                raise ValueError("path must be root-relative without traversal")
        return value

    @model_validator(mode="after")
    def move_destination(self):
        if (self.operation == Operation.MOVE) != (self.destination_path is not None):
            raise ValueError("destination is required only for move")
        return self

class EntropyObservation(Contract):
    status: ObservationStatus
    bits_per_byte: float | None = Field(default=None, ge=0, le=8)
    sample_size: int | None = Field(default=None, ge=0)
    reason: str | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.status == ObservationStatus.AVAILABLE:
            if self.bits_per_byte is None or self.sample_size is None:
                raise ValueError("available observation requires value and sample size")
        elif self.bits_per_byte is not None or self.sample_size is not None:
            raise ValueError("unavailable observation cannot carry a value")
        return self

class SignatureStatus(str, Enum):
    MATCH = "match"
    MISMATCH = "mismatch"
    UNSUPPORTED = "unsupported"
    INSUFFICIENT = "insufficient"
    UNAVAILABLE = "unavailable"
    CHANGED = "changed"

class SignatureObservation(Contract):
    status: SignatureStatus
    expected_format: str | None = None
    detected_format: str | None = None
    reason: str | None = None

class FileAnalysis(Contract):
    entropy: EntropyObservation
    signature: SignatureObservation
    observed_at: datetime

class CanaryRecord(Contract):
    canary_id: UUID
    root_id: UUID
    relative_path: NonEmpty
    baseline_sha256: SHA256
    created_at: datetime

    @field_validator("relative_path")
    @classmethod
    def validate_path(cls, value):
        return FileEvent.relative_only(value)

class FeatureWindow(Contract):
    root_id: UUID
    session_id: UUID
    started_at: datetime
    ended_at: datetime
    operation_counts: dict[Operation, Annotated[int, Field(ge=0)]] = Field(default_factory=dict)
    operation_rates: dict[Operation, Annotated[float, Field(ge=0)]] | None = None
    distinct_paths: int = Field(ge=0)
    distinct_extensions: int = Field(ge=0)
    rename_ratio: float | None = Field(default=None, ge=0, le=1)
    sampled_files: int = Field(ge=0)
    missing_samples: int = Field(ge=0)
    sampled_bytes: int | None = Field(default=None, ge=0)
    mean_entropy: float | None = Field(default=None, ge=0, le=8)
    canary_changes: int | None = Field(default=None, ge=0)
    quality_flags: tuple[str, ...] = ()

    @model_validator(mode="after")
    def valid_interval(self):
        if self.ended_at < self.started_at:
            raise ValueError("window end precedes start")
        return self

class DetectionEvidence(Contract):
    evidence_id: UUID
    kind: NonEmpty
    description: NonEmpty
    observed_at: datetime
    event_id: UUID | None = None

class ThreatAssessment(Contract):
    assessment_id: UUID
    assessed_at: datetime
    severity: Literal["unknown", "low", "medium", "high", "critical"]
    score: float | None = Field(default=None, ge=0, le=1)
    score_context: str | None = None
    evidence_ids: tuple[UUID, ...] = ()
    unknowns: tuple[str, ...] = ()
    rule_version: str | None = None
    model_version: str | None = None

    @model_validator(mode="after")
    def score_has_context(self):
        if self.score is not None and not self.score_context:
            raise ValueError("a score requires calibration context")
        return self

class Incident(Contract):
    incident_id: UUID
    created_at: datetime
    status: Literal["open", "investigating", "closed"]
    evidence_ids: tuple[UUID, ...] = ()
    affected_paths: tuple[str, ...] = ()

class BackupVersion(Contract):
    version_id: UUID
    root_id: UUID
    relative_path: NonEmpty
    captured_at: datetime
    size_bytes: int = Field(ge=0)
    sha256: SHA256
    storage_reference: NonEmpty
    verification: Literal["unverified", "verified", "failed"]

    @field_validator("relative_path")
    @classmethod
    def validate_path(cls, value):
        return FileEvent.relative_only(value)

class RecoveryVerification(Contract):
    recovery_id: UUID
    version_id: UUID
    destination: NonEmpty
    completed_at: datetime
    status: Literal["verified", "failed", "unavailable"]
    expected_sha256: SHA256
    actual_sha256: SHA256 | None = None
    reason: str | None = None

    @model_validator(mode="after")
    def valid_verification(self):
        if self.status == "verified" and self.actual_sha256 != self.expected_sha256:
            raise ValueError("verified recovery requires matching hashes")
        return self

class TelemetryStatus(Contract):
    state: Literal["starting", "healthy", "degraded", "unavailable"]
    observed_at: datetime
    queue_loss: int | None = Field(default=None, ge=0)
    model_status: Literal["available", "unavailable", "unknown"] = "unknown"
    last_event_at: datetime | None = None


class MonitoringStatus(Contract):
    """Snapshot of application observations; OS-level loss is unknown."""
    state: Literal["stopped", "starting", "running", "degraded", "stopping", "failed"]
    registered_roots: int = Field(ge=0)
    events_received: int = Field(ge=0)
    events_accepted: int = Field(ge=0)
    events_persisted: int = Field(ge=0)
    dropped_events: int = Field(ge=0)
    processing_failures: int = Field(ge=0)
    queue_depth: int = Field(ge=0)
    queue_capacity: int = Field(gt=0)
    last_event_at: datetime | None = None
    last_persisted_at: datetime | None = None
    degraded_reasons: tuple[str, ...] = ()
