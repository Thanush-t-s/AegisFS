from datetime import datetime, timezone, timedelta
from uuid import uuid4
import pytest
from pydantic import ValidationError
from backend.app.config import Settings
from backend.app.models import EntropyObservation, ThreatAssessment, RecoveryVerification, FileEvent, TelemetryStatus

def test_config_valid_and_no_side_effects(tmp_path):
    app = tmp_path / "app"
    s = Settings(app_data_dir=app, monitored_test_dir=tmp_path / "test", database_path=app / "data.sqlite")
    assert s.max_sample_bytes == 65536 and not app.exists()

@pytest.mark.parametrize("changes", [{"app_data_dir":"relative"}, {"max_sample_bytes":0}, {"window_seconds":0}, {"log_level":"BAD"}, {"signature_sample_bytes":1}])
def test_bad_settings(tmp_path, changes):
    values=dict(app_data_dir=tmp_path/"app",monitored_test_dir=tmp_path/"test",database_path=tmp_path/"app"/"x.db")
    values.update(changes)
    with pytest.raises(ValidationError): Settings(**values)

def test_unsafe_paths(tmp_path):
    with pytest.raises(ValidationError): Settings(app_data_dir=tmp_path,monitored_test_dir=tmp_path/"test",database_path=tmp_path/"x")
    with pytest.raises(ValidationError): Settings(app_data_dir=tmp_path/"a",monitored_test_dir=tmp_path/"b",database_path=tmp_path/"x")

def test_round_trip_and_utc(event):
    assert FileEvent.model_validate_json(event.model_dump_json()) == event
    later=event.model_copy(update={"observed_at":datetime(2025,1,1,5,30,tzinfo=timezone(timedelta(hours=5,minutes=30)))})
    assert FileEvent.model_validate(later.model_dump()).observed_at.hour == 0
    with pytest.raises(ValidationError): FileEvent.model_validate(event.model_dump() | {"observed_at":datetime(2025,1,1)})

@pytest.mark.parametrize("path", ["../outside", "C:\\outside", "/outside", "a/../b"])
def test_event_rejects_traversal(event,path):
    with pytest.raises(ValidationError): FileEvent.model_validate(event.model_dump() | {"relative_path":path})

def test_event_move_and_numeric_validation(event):
    with pytest.raises(ValidationError): FileEvent.model_validate(event.model_dump() | {"operation":"move"})
    with pytest.raises(ValidationError): FileEvent.model_validate(event.model_dump() | {"elapsed_ns":-1})

def test_missing_vs_zero():
    assert EntropyObservation(status="available",bits_per_byte=0,sample_size=0).bits_per_byte == 0
    assert EntropyObservation(status="unavailable").bits_per_byte is None
    for d in [dict(status="available"),dict(status="unavailable",bits_per_byte=0,sample_size=0),dict(status="available",bits_per_byte=8.1,sample_size=1)]:
        with pytest.raises(ValidationError): EntropyObservation(**d)

def test_score_and_recovery_validation(now):
    with pytest.raises(ValidationError): ThreatAssessment(assessment_id=uuid4(),assessed_at=now,severity="high",score=0.5)
    with pytest.raises(ValidationError): ThreatAssessment(assessment_id=uuid4(),assessed_at=now,severity="high",score=1.1,score_context="x")
    with pytest.raises(ValidationError): RecoveryVerification(recovery_id=uuid4(),version_id=uuid4(),destination="x",completed_at=now,status="verified",expected_sha256="0"*64,actual_sha256="1"*64)
    assert TelemetryStatus(state="unavailable", observed_at=now).queue_loss is None

def test_feature_window_roundtrip_and_interval(now):
    from datetime import timedelta
    from backend.app.models import FeatureWindow
    w=FeatureWindow(root_id=uuid4(),session_id=uuid4(),started_at=now,ended_at=now+timedelta(seconds=1),operation_counts={"modify": 1},distinct_paths=1,distinct_extensions=1,sampled_files=1,missing_samples=0)
    assert FeatureWindow.model_validate_json(w.model_dump_json()) == w
    with pytest.raises(ValidationError): FeatureWindow.model_validate(w.model_dump() | {"ended_at":now-timedelta(seconds=1)})
