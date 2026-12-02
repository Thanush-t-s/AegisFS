"""Capture benign Windows fixture operations and compare on the same observations."""
import json
import os
from pathlib import Path
import tempfile
from threading import Event
from time import monotonic, perf_counter_ns
from uuid import uuid4

from backend.app.core.detection import DetectionEngine
from backend.app.core.filesystem import TrustedFixtureRoot
from backend.app.core.monitoring import MonitorService
from backend.app.database import Database


def wait_for(predicate):
    deadline = monotonic() + 8
    while monotonic() < deadline:
        if predicate():
            return
        Event().wait(.02)
    raise RuntimeError('Timed out waiting for a benign fixture event')


def main():
    if os.name != 'nt':
        raise RuntimeError('This evaluation requires Windows')
    with tempfile.TemporaryDirectory(prefix='aegisfs-benign-') as temp:
        base = Path(temp)
        root = base / 'owned-fixtures'
        root.mkdir()
        db = Database(base / 'events.sqlite')
        db.initialize()
        monitor = MonitorService(db)
        monitor.register_root(TrustedFixtureRoot(root, root_id=uuid4()))
        try:
            monitor.start()
            def observed(operation, name):
                return any(e.operation.value == operation and e.relative_path == name for e in db.list_events())
            first = root / 'document.txt'
            first.write_text('benign fixture', encoding='utf-8')
            wait_for(lambda: observed('create', 'document.txt'))
            with first.open('a', encoding='utf-8') as stream:
                stream.write(' edit')
            wait_for(lambda: observed('modify', 'document.txt'))
            renamed = root / 'renamed.txt'
            first.rename(renamed)
            wait_for(lambda: observed('move', 'document.txt'))
            renamed.unlink()
            wait_for(lambda: observed('delete', 'renamed.txt'))
        finally:
            monitor.stop()
        events = db.list_events(limit=1000)
        engine = DetectionEngine()
        counts = {'baseline': 0, 'multisignal': 0}
        latencies = []
        for event in events:
            start = perf_counter_ns()
            result = engine.consume(event, canary=False, assessed_at=event.observed_at)
            latencies.append(perf_counter_ns() - start)
            counts['baseline'] += int(result.baseline.alerted)
            counts['multisignal'] += int(result.assessment.severity in ('medium', 'high', 'critical'))
        print(json.dumps({'label': 'real benign Windows observations; one disposable session',
            'operations_requested': ['create', 'modify', 'rename', 'delete'],
            'persisted_observations': len(events), 'assessments_each': len(events),
            'false_alert_assessments': counts,
            'observed_operation_classification': sorted({(e.operation.value, str(e.is_directory)) for e in events}),
            'monitor_dropped': monitor.status().dropped_events,
            'monitor_processing_failures': monitor.status().processing_failures,
            'offline_replay_quality': result.assessment.quality,
            'offline_replay_evidence_completeness': result.assessment.evidence_completeness,
            'shared_engine_mean_us': round(sum(latencies) / len(latencies) / 1000, 2),
            'shared_engine_max_us': round(max(latencies) / 1000, 2)}, indent=2))


if __name__ == '__main__':
    main()
