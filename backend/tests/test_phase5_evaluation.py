from datetime import timedelta
from types import SimpleNamespace
from uuid import uuid4

from backend.tests.evaluate_phase5 import aggregate, replay, wilson


def test_rule_fallback_and_incomplete_ml_are_visible(event):
    class MissingModel:
        def assess(self, _features):
            return SimpleNamespace(state='model_unavailable', score=None, threshold=None)
    observations = []
    for index in range(25):
        item = event.model_copy(update={'event_id': uuid4(), 'relative_path': f'item-{index}', 'is_directory': False,
            'elapsed_ns': index * 50_000_000, 'observed_at': event.observed_at + timedelta(milliseconds=index * 50)})
        observations.append((item.model_dump(mode='json'), False))
    row = replay(observations, MissingModel())
    assert row['detectors']['rules']['alerts'] > 0
    assert row['signal_details']['spread']['max'] >= row['signal_details']['spread']['threshold']
    assert row['signal_details']['rate']['contribution'] > 0
    assert row['detectors']['hybrid']['alerts'] == row['detectors']['rules']['alerts']
    assert row['ml_unavailable_windows'] == len(observations)
    idle = replay([], MissingModel())
    result = aggregate([row, idle], 120)
    assert result['isolation_forest']['sessions_assessed'] == 0
    assert result['hybrid']['sessions_partial'] == 1
    assert result['hybrid']['sessions_without_assessment'] == 1
    assert result['hybrid']['episodes_per_observed_hour'] is None
    assert result['hybrid']['hybrid_rule_fallback_windows'] == len(observations)
    assert wilson(0, 0) is None


def test_rate_is_withheld_for_unobserved_active_period():
    assert aggregate([], 60, rate_valid=False)['baseline']['episodes_per_observed_hour'] is None


def test_anomaly_observed_features_are_recorded_as_ranges(event):
    class Anomalous:
        def assess(self, _features):
            return SimpleNamespace(state='anomaly_observed', score=-0.9, threshold=-0.7,
                                   features=(('event_rate', 1.25),))
    item = event.model_copy(update={'is_directory': False})
    row = replay([(item.model_dump(mode='json'), None)], Anomalous())
    assert row['anomaly_features']['event_rate'] == {'count': 1, 'min': 1.25, 'max': 1.25}
