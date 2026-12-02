from datetime import datetime, timedelta, timezone
import json
import os
from types import SimpleNamespace
from uuid import uuid4

import psutil
import pytest

from backend.app.core.detection import DetectionEngine
from backend.app.core.detection_integration import BehavioralIncident, DetectionConsumer
from backend.app.core.incident_investigation import investigate_incident, export_incident_json
from backend.app.core.process_investigation import observe_process


def insert_incident(db, event, **updates):
    incident = BehavioralIncident(incident_id=uuid4(), root_id=event.root_id, session_id=event.session_id,
        first_observed=event.observed_at, latest_observed=event.observed_at, severity='medium',
        event_ids=(event.event_id,), affected_paths=(event.relative_path,), quality='degraded', **updates)
    with db.transaction() as c:
        c.execute('INSERT INTO behavioral_incidents VALUES (?, ?, ?, ?, ?, ?)',
            (str(incident.incident_id), str(incident.root_id), str(incident.session_id), incident.status,
             incident.first_observed.isoformat(), incident.model_dump_json()))
    return incident


def test_historical_report_missing_unknown_and_serialization(db, event, now):
    db.insert_event(event)
    incident = insert_incident(db, event, status='closed')
    report = investigate_incident(db, incident.incident_id, generated_at=now)
    assert report['historical_incident_status'] == 'closed'
    assert report['current_activity'] == 'unknown'
    assert report['timeline'][0]['classification'] == 'unknown'
    assert report['first_available_event_observation'] == event.observed_at.isoformat()
    assert report['confirmed_damaged_files'] == 'unknown'
    assert 'An anomaly result is not a malware verdict or a probability.' in report['model_and_hybrid_limitations']
    assert report['assessment_context_availability'] == 'not_persisted'
    assert report['backup_availability'] == 'unavailable'
    assert json.loads(export_incident_json(report)) == report
    assert export_incident_json(report) == export_incident_json(investigate_incident(db, incident.incident_id, generated_at=now))
    with db.transaction() as c:
        c.execute('DELETE FROM events WHERE id=?', (str(event.event_id),))
    missing_report = investigate_incident(db, incident.incident_id, generated_at=now)
    assert missing_report['missing_event_references'] == [str(event.event_id)]
    assert missing_report['first_available_event_observation'] is None
    assert missing_report['incident_observation_bound_first'] == event.observed_at.isoformat()
    with pytest.raises(KeyError):
        investigate_incident(db, uuid4())
    with pytest.raises(ValueError):
        investigate_incident(db, incident.incident_id, max_events=257)


def test_record_real_assessment_context(db, event, now):
    engine = DetectionEngine()
    consumer = DetectionConsumer(db, engine)
    # Exercise the real deterministic assessment using harmless synthetic data.
    result = None
    for i in range(22):
        current = event.model_copy(update={'event_id': uuid4(), 'relative_path': f'{i}.txt',
                                          'is_directory': False, 'elapsed_ns': i})
        db.insert_event(current)
        result = engine.consume(current, canary=False, health=None)
    assert result.assessment.severity in ('medium', 'high', 'critical')
    # Use the same worker path that records actual assessment and baseline data.
    consumer.start(lambda: None)
    try:
        new = event.model_copy(update={'event_id': uuid4(), 'relative_path': 'new.txt',
                                       'is_directory': False, 'elapsed_ns': 23})
        db.insert_event(new)
        assert consumer.offer(new)
        import time
        deadline = time.monotonic() + 5
        while consumer.status()['processed'] < 1 and time.monotonic() < deadline:
            time.sleep(.01)
        assert consumer.status()['processed'] == 1
    finally:
        consumer.stop()
    incident = db.list_behavioral_incidents()[0]
    report = investigate_incident(db, incident.incident_id, generated_at=now)
    assert report['assessment_context']['rule']['contributions']
    assert report['assessment_context_scope'] == 'latest_persisted_assessment'
    assert report['assessment_context']['baseline']['threshold'] > 0
    assert report['assessment_context']['isolation_forest'] is None
    assert report['assessment_context']['hybrid'] is None


def test_process_observation_identity_and_disappearance(monkeypatch):
    current = observe_process(os.getpid())
    assert current['status'] == 'available'
    assert current['identity'] == 'unverified' and current['attribution'] == 'unavailable'
    created = datetime.fromisoformat(current['creation_time'])
    assert observe_process(os.getpid(), expected_creation_time=created)['identity'] == 'matched'
    assert observe_process(os.getpid(), expected_creation_time=created - timedelta(days=1))['status'] == 'identity_mismatch'
    assert not {'cmdline', 'environ', 'exe'} & current.keys()
    def absent(pid):
        raise psutil.NoSuchProcess(pid)
    monkeypatch.setattr(psutil, 'Process', absent)
    assert observe_process(123)['status'] == 'disappeared'
    def denied(pid):
        raise psutil.AccessDenied(pid)
    monkeypatch.setattr(psutil, 'Process', denied)
    assert observe_process(123)['status'] == 'access_denied'
    monkeypatch.setattr(psutil, 'Process', lambda pid: SimpleNamespace(create_time=lambda: 0, name=lambda: 'test', is_running=lambda: False))
    assert observe_process(123)['status'] == 'disappeared'
    with pytest.raises(ValueError):
        observe_process(True)


def test_controlled_subprocess_observation():
    import subprocess
    import sys
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(2)'])
    try:
        result = observe_process(child.pid)
        assert result['status'] == 'available'
        assert result['attribution'] == 'unavailable'
    finally:
        child.wait(timeout=10)


def test_incident_written_before_failed_or_blocked_inference(db, event):
    from threading import Event
    import time
    entered, release = Event(), Event()
    class BlockedML:
        def assess(self, features):
            entered.set()
            assert release.wait(5)
            raise RuntimeError('test inference failure')
    engine = DetectionEngine()
    for i in range(22):
        item = event.model_copy(update={'event_id': uuid4(), 'relative_path': f'{i}.txt',
                                       'is_directory': False, 'elapsed_ns': i})
        db.insert_event(item)
        engine.consume(item, canary=False, health=None)
    consumer = DetectionConsumer(db, engine, ml_runtime=BlockedML())
    consumer.start(lambda: None)
    try:
        item = event.model_copy(update={'event_id': uuid4(), 'relative_path': 'trigger.txt',
                                       'is_directory': False, 'elapsed_ns': 23})
        db.insert_event(item)
        assert consumer.offer(item)
        assert entered.wait(5)
        assert len(db.list_behavioral_incidents()) == 1
        release.set()
        deadline = time.monotonic() + 5
        while consumer.status()['processed'] < 1 and time.monotonic() < deadline:
            time.sleep(.01)
        assert consumer.status()['processed'] == 1
        assert consumer.status()['ml_state'] == 'inference_failed'
    finally:
        release.set()
        consumer.stop()


def test_valid_model_assessment_is_appended_after_rule(db, event):
    from backend.app.core.ml import MLAssessment
    import time
    class ML:
        def assess(self, features):
            return MLAssessment('anomaly_observed', -.8, -.6, 'fixture-model', (), (), ())
    engine = DetectionEngine()
    for i in range(22):
        item = event.model_copy(update={'event_id': uuid4(), 'relative_path': f'{i}.txt',
                                       'is_directory': False, 'elapsed_ns': i})
        db.insert_event(item)
        engine.consume(item, canary=False, health=None)
    consumer = DetectionConsumer(db, engine, ml_runtime=ML())
    consumer.start(lambda: None)
    try:
        item = event.model_copy(update={'event_id': uuid4(), 'relative_path': 'trigger.txt',
                                       'is_directory': False, 'elapsed_ns': 23})
        db.insert_event(item)
        assert consumer.offer(item)
        deadline = time.monotonic() + 5
        while consumer.status()['processed'] < 1 and time.monotonic() < deadline:
            time.sleep(.01)
        assert consumer.status()['processed'] == 1
    finally:
        consumer.stop()
    context = db.list_behavioral_incidents()[0].assessment_context
    assert context.isolation_forest.model_version == 'fixture-model'
    assert context.hybrid.strategy == 'rule_only'
