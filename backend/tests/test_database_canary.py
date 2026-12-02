import sqlite3
from uuid import uuid4
import pytest
from backend.app.database import Database
from backend.app.models import FileEvent, Incident, DetectionEvidence, CanaryRecord, BackupVersion, RecoveryVerification
from backend.app.core.canary import register_canary, verify_registry

def test_init_and_event_roundtrip(db,event):
    db.initialize()
    db.insert_event(event)
    assert db.get(FileEvent,event.event_id)==event
    assert db.get(FileEvent,uuid4()) is None
    db.insert_event(event)  # Identical replay is idempotent.
    conflicting = FileEvent.model_validate(event.model_dump() | {"source": "other"})
    with pytest.raises(ValueError): db.insert_event(conflicting)
    with db.transaction() as c: assert c.execute("PRAGMA foreign_keys").fetchone()[0] == 1

def test_foreign_keys_and_atomic_incident(db,event,now):
    evidence=DetectionEvidence(evidence_id=uuid4(),kind="test",description="fixture",observed_at=now,event_id=event.event_id)
    with pytest.raises(sqlite3.IntegrityError): db.insert_evidence(evidence)
    db.insert_event(event); db.insert_evidence(evidence)
    assert db.get(DetectionEvidence,evidence.evidence_id)==evidence
    bad=Incident(incident_id=uuid4(),created_at=now,status="open",evidence_ids=(uuid4(),))
    with pytest.raises(sqlite3.IntegrityError): db.insert_incident(bad)
    assert db.get(Incident,bad.incident_id) is None
    good=Incident(incident_id=uuid4(),created_at=now,status="open",evidence_ids=(evidence.evidence_id,))
    db.insert_incident(good); assert db.get(Incident,good.incident_id)==good

def test_backup_and_recovery(db,now):
    b=BackupVersion(version_id=uuid4(),root_id=uuid4(),relative_path="x",captured_at=now,size_bytes=0,sha256="0"*64,storage_reference="blob",verification="unverified")
    r=RecoveryVerification(recovery_id=uuid4(),version_id=b.version_id,destination="target",completed_at=now,status="unavailable",expected_sha256="0"*64)
    with pytest.raises(sqlite3.IntegrityError): db.insert_recovery(r)
    db.insert_backup(b); db.insert_recovery(r)
    assert db.get(BackupVersion,b.version_id)==b and db.get(RecoveryVerification,r.recovery_id)==r

def test_newer_schema_rejected(tmp_path):
    p=tmp_path/"new.sqlite"
    with sqlite3.connect(p) as c: c.execute("PRAGMA user_version=999")
    with pytest.raises(RuntimeError): Database(p).initialize()

def test_canary_registry(db,now):
    record = CanaryRecord(canary_id=uuid4(), root_id=uuid4(), relative_path="canary.txt", baseline_sha256="a"*64, created_at=now)
    register_canary(db,record)
    assert verify_registry(db,record)
    assert not verify_registry(db,record.model_copy(update={"baseline_sha256":"0"*64}))
    with pytest.raises(sqlite3.IntegrityError): register_canary(db,record)
    with pytest.raises(ValueError): CanaryRecord(canary_id=uuid4(),root_id=uuid4(),relative_path="../escape",baseline_sha256="a"*64,created_at=now)

def test_schema_migration_rollback_and_restart(tmp_path, monkeypatch):
    import backend.app.database as module
    path = tmp_path / "migration.db"
    original = module.SCHEMA
    monkeypatch.setattr(module, "SCHEMA", original + ("invalid sql",))
    with pytest.raises(sqlite3.OperationalError): Database(path).initialize()
    with sqlite3.connect(path) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 0
        assert c.execute("SELECT name FROM sqlite_master WHERE name='events'").fetchone() is None
    monkeypatch.setattr(module, "SCHEMA", original)
    Database(path).initialize()
    Database(path).initialize()

def test_reads_do_not_reserve_writer(db):
    with db.transaction():
        assert db.get(FileEvent,uuid4()) is None
