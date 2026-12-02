"""Investigation-only timing on synthetic metadata; no recovery is performed."""
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

from backend.app.database import Database
from backend.app.models import FileEvent
from backend.app.core.detection_integration import BehavioralIncident
from backend.app.core.incident_investigation import investigate_incident, export_incident_json


def main():
    with TemporaryDirectory(prefix="aegisfs-report-") as tmp:
        db = Database(Path(tmp) / "report.db")
        db.initialize()
        now = datetime.now(timezone.utc)
        root, session, ids = uuid4(), uuid4(), []
        for i in range(5):
            event = FileEvent(event_id=uuid4(), session_id=session, root_id=root,
                              source="synthetic_report_fixture", observed_at=now, elapsed_ns=i,
                              operation="modify", relative_path=f"fixture-{i}.txt", is_directory=False)
            db.insert_event(event)
            ids.append(event.event_id)
        incident = BehavioralIncident(incident_id=uuid4(), root_id=root, session_id=session,
            first_observed=now, latest_observed=now, severity="medium", event_ids=tuple(ids), quality="degraded")
        with db.transaction() as con:
            con.execute("INSERT INTO behavioral_incidents VALUES (?,?,?,?,?,?)",
                (str(incident.incident_id), str(root), str(session), incident.status, now.isoformat(), incident.model_dump_json()))
        durations = []
        for _ in range(10):
            start = perf_counter_ns()
            export_incident_json(investigate_incident(db, incident.incident_id, generated_at=now))
            durations.append((perf_counter_ns() - start) / 1e6)
        print(f"Investigation-only report, 5 synthetic event references, 10 repetitions: "
              f"mean={mean(durations):.3f} ms, min={min(durations):.3f} ms, max={max(durations):.3f} ms; no recovery operations")


if __name__ == "__main__":
    main()
