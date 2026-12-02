"""Observational hybrid and bounded consumer integration tests."""
from dataclasses import replace
from threading import Event
from types import SimpleNamespace
import os
import time
from uuid import uuid4

import pytest

from backend.app.core.detection import DetectionEngine
from backend.app.core.detection_integration import DetectionConsumer
from backend.app.core.hybrid import assess_hybrid
from backend.app.models import MonitoringStatus


def health():
    return MonitoringStatus(state='running', registered_roots=1, events_received=1,
        events_accepted=1, events_persisted=1, dropped_events=0, processing_failures=0,
        queue_depth=0, queue_capacity=10)


def wait_for(predicate):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if predicate():
            return
        Event().wait(.01)
    pytest.fail('timed out waiting for consumer')


def test_hybrid_strategies_keep_quality_and_rule_fallback(event):
    result = DetectionEngine().consume(event, health=health())
    anomaly = SimpleNamespace(state='anomaly_observed', score=-.7, threshold=-.5)
    inlier = SimpleNamespace(state='inlier_observed', score=-.3, threshold=-.5)
    assert not assess_hybrid(result, anomaly).alerted
    assert assess_hybrid(result, anomaly, 'rule_or_anomaly').alerted
    rule = replace(result, assessment=replace(result.assessment, severity='medium'))
    assert not assess_hybrid(rule, inlier, 'rule_and_anomaly').alerted
    for ml in (None, SimpleNamespace(state='inference_failed', score=None, threshold=None),
               SimpleNamespace(state='anomaly_observed', score=None, threshold=-.5),
               SimpleNamespace(state='anomaly_observed', score=float('nan'), threshold=-.5),
               SimpleNamespace(state='inlier_observed', score=-.7, threshold=-.5)):
        hybrid = assess_hybrid(rule, ml, 'rule_and_anomaly')
        assert hybrid.alerted
        assert hybrid.quality == rule.assessment.quality
        assert hybrid.evidence_completeness == 'partial'
        assert 'ml_inference_unavailable_rule_fallback' in hybrid.limitations
    with pytest.raises(ValueError):
        assess_hybrid(result, anomaly, 'unknown')


def test_inference_failure_does_not_disable_rules_or_persistence(db, event):
    class Broken:
        def assess(self, features):
            raise RuntimeError('inference error')
    class AlertEngine:
        config = SimpleNamespace(short_seconds=10)
        def consume(self, event, *, canary, health):
            result = DetectionEngine().consume(event, health=health)
            return replace(result, assessment=replace(result.assessment, severity='medium'))
    consumer = DetectionConsumer(db, AlertEngine(), ml_runtime=Broken())
    consumer.start(health)
    try:
        assert consumer.offer(event)
        wait_for(lambda: consumer.status()['processed'] == 1)
        assert consumer.status()['ml_state'] == 'inference_failed'
        assert consumer.status()['ml_failures'] == 1
        assert consumer.status()['failures'] == 0
        assert consumer.latest().assessment.severity == 'medium'
        assert consumer.latest_hybrid('rule_and_anomaly').alerted
        assert len(db.list_behavioral_incidents()) == 1
    finally:
        consumer.stop()


def fixture_runtime(event):
    from backend.app.core.ml import ModelRuntime, Session, train_model, vectorize

    def session(index):
        engine = DetectionEngine()
        for number in range(index + 1):
            record = event.model_copy(update={'event_id': uuid4(), 'is_directory': False,
                                               'relative_path': f'fixture-{number}.txt'})
            features = engine.consume(record, health=health()).features_short
        return Session(str(uuid4()), 'fixture', f'2026-01-01T00:00:{index:02d}+00:00', 'test', 1,
                       {'window': 10, 'processing_failures': 0, 'queue_overflow_count': 0},
                       index + 1, 0, {'content': False}, 'unit fixture', 'benign', (vectorize(features),))
    model, _ = train_model([session(i) for i in range(4)], [session(i) for i in range(4, 6)],
                           dataset_id='unit-fixture', n_estimators=4)
    return ModelRuntime(model)


def test_trained_runtime_is_used_by_detection_consumer(db, event):
    consumer = DetectionConsumer(db, DetectionEngine(), ml_runtime=fixture_runtime(event))
    assert consumer.status()['ml_state'] == 'model_ready'
    consumer.start(health)
    try:
        assert consumer.status()['ml_state'] == 'model_ready'
        assert consumer.offer(event)
        wait_for(lambda: consumer.status()['processed'] == 1)
        ml = consumer.latest_ml()
        assert ml.state in ('anomaly_observed', 'inlier_observed')
        assert ml.score is not None and ml.threshold is not None
        assert consumer.latest_hybrid().alerted == (consumer.latest().assessment.severity != 'low')
    finally:
        consumer.stop()


def test_delayed_inference_exposes_queue_loss_and_rule_fallback(db, event):
    entered, release = Event(), Event()
    class Delayed:
        def assess(self, features):
            entered.set()
            assert release.wait(10)
            return SimpleNamespace(state='inference_failed', score=None, threshold=None)
    consumer = DetectionConsumer(db, DetectionEngine(), capacity=1, ml_runtime=Delayed())
    consumer.start(health)
    try:
        assert consumer.offer(event)
        assert entered.wait(10)
        assert consumer.offer(event.model_copy(update={'event_id': uuid4()}))
        assert not consumer.offer(event.model_copy(update={'event_id': uuid4()}))
        assert consumer.status()['dropped'] == 1
        assert consumer.status()['queue_depth'] == 1
        release.set()
        wait_for(lambda: consumer.status()['processed'] == 2)
        assert consumer.status()['state'] == 'degraded'
        assert consumer.status()['ml_failures'] == 2
        assert consumer.latest().assessment.quality == 'degraded'
        assert 'ml_inference_unavailable_rule_fallback' in consumer.latest_hybrid('rule_or_anomaly').limitations
    finally:
        release.set()
        consumer.stop()


@pytest.mark.skipif(os.name != 'nt', reason='real Windows observer integration')
def test_windows_event_reaches_ml_without_event_path_reads(db, event, tmp_path, monkeypatch):
    from backend.app.core.filesystem import TrustedFixtureRoot
    from backend.app.core.monitoring import MonitorService

    class Runtime:
        def __init__(self):
            self.observations = []
            self.model = fixture_runtime(event)
        def assess(self, features):
            self.observations.append(features)
            return self.model.assess(features)
    def forbidden(*args, **kwargs):
        raise AssertionError('event path accessed')
    monkeypatch.setattr(TrustedFixtureRoot, 'sample', forbidden)
    monkeypatch.setattr(TrustedFixtureRoot, 'metadata', forbidden)
    root = tmp_path / 'owned'
    root.mkdir()
    runtime = Runtime()
    consumer = DetectionConsumer(db, DetectionEngine(), ml_runtime=runtime)
    monitor = MonitorService(db, detection=consumer)
    monitor.register_root(TrustedFixtureRoot(root, root_id=uuid4()))
    try:
        monitor.start()
        (root / 'benign.txt').write_text('owned fixture', encoding='utf-8')
        wait_for(lambda: bool(runtime.observations) and consumer.status()['processed'] > 0)
        assert runtime.observations[0].schema_version == 1
        assert consumer.status()['ml_state'] in ('inlier_observed', 'anomaly_observed')
        assert consumer.status()['failures'] == 0
    finally:
        monitor.stop()
