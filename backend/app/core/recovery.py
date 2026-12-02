"""Fail-closed Phase 3A recovery request contracts.

Identifiers and caller assertions are metadata, not authenticated grants. No
operation here resolves paths, accesses storage, or persists a result. A
future implementation requires a separately verified containment boundary.
"""
from datetime import datetime
from pathlib import PureWindowsPath
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from backend.app.models import Contract, NonEmpty, SHA256


class VersionMetadata(Contract):
    """Description only; constructing this model does not create a snapshot.

    Hashes describe content equality, not authenticity or safety. A producer
    must supply measured data; this model does not independently verify it.
    """

    snapshot_id: UUID
    fixture_id: UUID
    logical_name: NonEmpty
    version_number: int = Field(gt=0, strict=True)
    captured_at: datetime | None = None
    capture_outcome: Literal["captured", "failed", "incomplete"]
    integrity_state: Literal["unverified", "verified", "mismatch", "unavailable"]
    size_bytes: int | None = Field(default=None, ge=0, strict=True)
    sha256: SHA256 | None = None
    observed_sha256: SHA256 | None = None
    storage_location_id: UUID | None = None
    incident_id: UUID | None = None

    @field_validator("logical_name")
    @classmethod
    def relative_logical_name(cls, value):
        path = PureWindowsPath(value)
        if (path.anchor or not path.parts or ".." in path.parts
                or any(":" in part for part in path.parts)
                or "\x00" in value):
            raise ValueError("logical name must be relative without traversal or streams")
        return value

    @model_validator(mode="after")
    def consistent_measurements(self):
        if self.capture_outcome == "captured":
            if any(value is None for value in (self.captured_at, self.size_bytes,
                                                self.sha256, self.storage_location_id)):
                raise ValueError("captured version requires measured metadata and location")
        elif self.integrity_state in ("verified", "mismatch"):
            raise ValueError("incomplete capture cannot be verified")
        if self.integrity_state == "verified":
            if self.observed_sha256 is None or self.observed_sha256 != self.sha256:
                raise ValueError("verified requires matching measured hashes")
        elif self.integrity_state == "mismatch":
            if self.observed_sha256 is None or self.observed_sha256 == self.sha256:
                raise ValueError("mismatch requires differing measured hashes")
        elif self.observed_sha256 is not None:
            raise ValueError("unverified or unavailable cannot carry an observed hash")
        return self


class ExplicitIntent(Contract):
    """A caller assertion is not an authenticated authorization grant."""

    authorization_asserted: Literal[True]

    @field_validator("authorization_asserted", mode="before")
    @classmethod
    def require_boolean_true(cls, value):
        if value is not True:
            raise ValueError("explicit boolean authorization assertion required")
        return value


class CaptureRequest(ExplicitIntent):
    """A caller's explicit intent for a fixture, not proof of authorization."""

    fixture_id: UUID
    incident_id: UUID | None = None


class VerifyRequest(ExplicitIntent):
    fixture_id: UUID
    version_id: UUID


class RecoveryRequest(ExplicitIntent):
    fixture_id: UUID
    version_id: UUID
    destination_id: UUID
    recovery_requested: Literal[True]

    @field_validator("recovery_requested", mode="before")
    @classmethod
    def require_explicit_request(cls, value):
        if value is not True:
            raise ValueError("explicit boolean recovery request required")
        return value


class UnsupportedOperation(Contract):
    """No bytes were captured, checked, or recovered; no result is persisted."""

    operation: Literal["capture", "verify", "recover"]
    status: Literal["unsupported"] = "unsupported"
    reason: str = Field(default="Verified filesystem containment is unavailable", frozen=True)


def capture(request: CaptureRequest) -> UnsupportedOperation:
    if not isinstance(request, CaptureRequest):
        raise TypeError("capture requires a CaptureRequest")
    return UnsupportedOperation(operation="capture")


def verify(request: VerifyRequest) -> UnsupportedOperation:
    if not isinstance(request, VerifyRequest):
        raise TypeError("verify requires a VerifyRequest")
    return UnsupportedOperation(operation="verify")


def recover(request: RecoveryRequest) -> UnsupportedOperation:
    if not isinstance(request, RecoveryRequest):
        raise TypeError("recover requires a RecoveryRequest")
    return UnsupportedOperation(operation="recover")
