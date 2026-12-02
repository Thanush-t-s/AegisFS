"""Explicit SQLite units of work; no connections or writes on import."""
import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path
from typing import Iterator, TypeVar
from uuid import UUID
from pydantic import BaseModel
from backend.app.models import FileEvent, Incident, DetectionEvidence, CanaryRecord, BackupVersion, RecoveryVerification

T = TypeVar("T", bound=BaseModel)
SCHEMA_VERSION = 2
SCHEMA = (
    "CREATE TABLE events (id TEXT PRIMARY KEY, observed_at TEXT NOT NULL, payload TEXT NOT NULL)",
    "CREATE TABLE evidence (id TEXT PRIMARY KEY, event_id TEXT REFERENCES events(id), payload TEXT NOT NULL)",
    "CREATE TABLE incidents (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, payload TEXT NOT NULL)",
    "CREATE TABLE incident_evidence (incident_id TEXT NOT NULL REFERENCES incidents(id), evidence_id TEXT NOT NULL REFERENCES evidence(id), PRIMARY KEY (incident_id,evidence_id))",
    "CREATE TABLE canaries (id TEXT PRIMARY KEY, root_id TEXT NOT NULL, relative_path TEXT NOT NULL, payload TEXT NOT NULL, UNIQUE(root_id,relative_path))",
    "CREATE TABLE backup_versions (id TEXT PRIMARY KEY, payload TEXT NOT NULL)",
    "CREATE TABLE recoveries (id TEXT PRIMARY KEY, version_id TEXT NOT NULL REFERENCES backup_versions(id), payload TEXT NOT NULL)",
    "CREATE INDEX idx_events_time ON events(observed_at)",
    "CREATE INDEX idx_incidents_time ON incidents(created_at)",
    "CREATE INDEX idx_recoveries_version ON recoveries(version_id)",
    "CREATE TABLE behavioral_incidents (id TEXT PRIMARY KEY, root_id TEXT NOT NULL, session_id TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL)",
    "CREATE INDEX idx_behavioral_incidents_group ON behavioral_incidents(root_id, session_id, status)",
)

class Database:
    def __init__(self, path: Path):
        self.path = Path(path)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        # Each call owns its connection; callers serialize writes at the service layer.
        con = sqlite3.connect(self.path, timeout=5)
        try:
            con.execute("PRAGMA foreign_keys = ON")
            con.execute("BEGIN IMMEDIATE")
            yield con
            con.commit()
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def initialize(self) -> None:
        with self.transaction() as con:
            version = con.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError("database schema is newer than this application")
            if version == 0:
                for sql in SCHEMA:
                    con.execute(sql)
                con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version == 1:
                con.execute(SCHEMA[-2])
                con.execute(SCHEMA[-1])
                con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION:
                raise RuntimeError("unsupported database schema")

    def insert_event(self, value: FileEvent) -> None:
        with self.transaction() as c:
            payload = value.model_dump_json()
            existing = c.execute("SELECT payload FROM events WHERE id = ?", (str(value.event_id),)).fetchone()
            if existing is not None:
                if FileEvent.model_validate_json(existing[0]) != value:
                    raise ValueError("event ID already exists with different data")
                return
            c.execute("INSERT INTO events VALUES (?, ?, ?)", (str(value.event_id), value.observed_at.isoformat(), payload))

    def list_events(self, *, limit: int = 100, offset: int = 0) -> list[FileEvent]:
        """Return a bounded page of persisted observations, ordered by time and ID.

        Concurrent inserts can shift offset pages; this is not a live stream or
        a guarantee of original operating-system order.
        """
        if not 1 <= limit <= 1000 or offset < 0:
            raise ValueError("invalid event page")
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            rows = c.execute(
                "SELECT payload FROM events ORDER BY observed_at, id LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return [FileEvent.model_validate_json(row[0]) for row in rows]

    def canaries_for_event(self, event: FileEvent) -> list[CanaryRecord]:
        """Look up registry metadata only; event paths never authorize file access."""
        paths = [event.relative_path]
        if event.destination_path is not None:
            paths.append(event.destination_path)
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            rows = c.execute(
                "SELECT payload FROM canaries WHERE root_id = ? AND relative_path IN ("
                + ",".join("?" for _ in paths) + ")",
                (str(event.root_id), *paths),
            ).fetchall()
        return [CanaryRecord.model_validate_json(row[0]) for row in rows]

    def insert_evidence(self, value: DetectionEvidence) -> None:
        with self.transaction() as c:
            c.execute("INSERT INTO evidence VALUES (?, ?, ?)", (str(value.evidence_id), str(value.event_id) if value.event_id else None, value.model_dump_json()))

    def insert_incident(self, value: Incident) -> None:
        with self.transaction() as c:
            c.execute("INSERT INTO incidents VALUES (?, ?, ?)", (str(value.incident_id), value.created_at.isoformat(), value.model_dump_json()))
            c.executemany("INSERT INTO incident_evidence VALUES (?, ?)", [(str(value.incident_id), str(eid)) for eid in value.evidence_ids])


    def list_behavioral_incidents(self, *, limit: int = 100, offset: int = 0):
        from backend.app.core.detection_integration import BehavioralIncident
        if not 1 <= limit <= 1000 or offset < 0:
            raise ValueError("invalid incident page")
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            rows = c.execute("SELECT payload FROM behavioral_incidents ORDER BY created_at, id LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return [BehavioralIncident.model_validate_json(row[0]) for row in rows]

    def get_behavioral_incident(self, incident_id: UUID):
        from backend.app.core.detection_integration import BehavioralIncident
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            row = c.execute("SELECT payload FROM behavioral_incidents WHERE id=?", (str(incident_id),)).fetchone()
        return BehavioralIncident.model_validate_json(row[0]) if row else None

    def insert_canary(self, value: CanaryRecord) -> None:
        with self.transaction() as c:
            c.execute("INSERT INTO canaries VALUES (?, ?, ?, ?)", (str(value.canary_id), str(value.root_id), value.relative_path, value.model_dump_json()))

    def insert_backup(self, value: BackupVersion) -> None:
        with self.transaction() as c:
            c.execute("INSERT INTO backup_versions VALUES (?, ?)", (str(value.version_id), value.model_dump_json()))

    def insert_recovery(self, value: RecoveryVerification) -> None:
        with self.transaction() as c:
            c.execute("INSERT INTO recoveries VALUES (?, ?, ?)", (str(value.recovery_id), str(value.version_id), value.model_dump_json()))

    def get(self, model: type[T], identifier: UUID) -> T | None:
        tables = {FileEvent: "events", DetectionEvidence: "evidence", Incident: "incidents", CanaryRecord: "canaries", BackupVersion: "backup_versions", RecoveryVerification: "recoveries"}
        if model not in tables:
            raise ValueError("unsupported model")
        # A read does not take a write reservation. No shared connection crosses threads.
        with closing(sqlite3.connect(self.path, timeout=5)) as c:
            row = c.execute(f"SELECT payload FROM {tables[model]} WHERE id = ?", (str(identifier),)).fetchone()
        return model.model_validate_json(row[0]) if row else None
