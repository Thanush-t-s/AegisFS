from uuid import uuid4
from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from backend.app.core.recovery import (
    CaptureRequest, VerifyRequest, RecoveryRequest, VersionMetadata, capture, verify, recover,
)


def test_operations_are_unsupported_and_do_not_touch_paths_or_database(tmp_path, monkeypatch):
    fixture = tmp_path / "fixture.txt"
    fixture.write_bytes(b"unchanged")
    original = fixture.read_bytes()
    from pathlib import Path
    from backend.app.database import Database

    def forbidden(*args, **kwargs):
        raise AssertionError("operation tried to access filesystem or persistence")

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", forbidden)
        patch.setattr(Path, "stat", forbidden)
        patch.setattr(Path, "lstat", forbidden)
        patch.setattr(Database, "insert_backup", forbidden)
        patch.setattr(Database, "insert_recovery", forbidden)
        fixture_id, version_id, destination_id = uuid4(), uuid4(), uuid4()
        results = (
            capture(CaptureRequest(fixture_id=fixture_id, authorization_asserted=True)),
            verify(VerifyRequest(fixture_id=fixture_id, version_id=version_id, authorization_asserted=True)),
            recover(RecoveryRequest(fixture_id=fixture_id, version_id=version_id,
                                    destination_id=destination_id, authorization_asserted=True,
                                    recovery_requested=True)),
        )
    assert [result.operation for result in results] == ["capture", "verify", "recover"]
    assert all(result.status == "unsupported" for result in results)
    assert fixture.read_bytes() == original
    assert list(tmp_path.iterdir()) == [fixture]


def test_requests_reject_event_paths_and_missing_explicit_intent():
    fixture_id, version_id, destination_id = uuid4(), uuid4(), uuid4()
    with pytest.raises(ValidationError):
        CaptureRequest(fixture_id=fixture_id, authorization_asserted=True, relative_path="../../private")
    for invalid in (False, 1, "true"):
        with pytest.raises(ValidationError):
            CaptureRequest(fixture_id=fixture_id, authorization_asserted=invalid)
    with pytest.raises(ValidationError):
        RecoveryRequest(fixture_id=fixture_id, version_id=version_id,
                        destination_id=destination_id, authorization_asserted=True)
    with pytest.raises(ValidationError):
        VerifyRequest(fixture_id="not-an-id", version_id=version_id, authorization_asserted=True)
    for operation in (capture, verify, recover):
        with pytest.raises(TypeError):
            operation({})


def test_version_metadata_requires_measured_consistent_evidence():
    values = dict(snapshot_id=uuid4(), fixture_id=uuid4(), logical_name="docs/a.txt",
                  version_number=1, captured_at=datetime.now(timezone.utc),
                  capture_outcome="captured", integrity_state="verified", size_bytes=3,
                  sha256="a" * 64, observed_sha256="a" * 64, storage_location_id=uuid4())
    metadata = VersionMetadata(**values)
    assert metadata.model_dump()["integrity_state"] == "verified"
    for changes in (
        {"size_bytes": None}, {"sha256": None}, {"storage_location_id": None},
        {"observed_sha256": None}, {"observed_sha256": "b" * 64},
        {"capture_outcome": "failed"}, {"version_number": 0},
        {"logical_name": "../outside"}, {"logical_name": "C:/outside"},
        {"logical_name": "file:stream"}, {"captured_at": datetime.now()},
    ):
        with pytest.raises(ValidationError):
            VersionMetadata(**(values | changes))
    mismatch = VersionMetadata(**(values | {"integrity_state": "mismatch", "observed_sha256": "b" * 64}))
    assert mismatch.integrity_state == "mismatch"
    with pytest.raises(ValidationError):
        VersionMetadata(**(values | {"integrity_state": "unverified"}))
