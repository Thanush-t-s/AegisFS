import pytest

from backend.tests.ml_evaluation_metrics import summarize


def test_metrics_use_session_observation_and_elapsed_denominators():
    sessions = [
        {'monitoring_seconds': 60, 'assessments': [
            {'elapsed_seconds': 1, 'rule': False},
            {'elapsed_seconds': 3, 'rule': True},
            {'elapsed_seconds': 4, 'rule': True}]},
        {'monitoring_seconds': 120, 'assessments': [
            {'elapsed_seconds': 2, 'rule': False}]},
    ]
    result = summarize(sessions, 'rule')
    assert (result['sessions'], result['observations'], result['alerts']) == (2, 4, 2)
    assert result['sessions_with_alert'] == 1
    assert result['alerts_per_observation'] == .5
    assert result['alerts_per_monitoring_hour'] == 40
    assert result['first_alert_seconds'] == [3, None]
    assert result['missed_sessions'] == 1


def test_metrics_reject_empty_and_zero_duration():
    with pytest.raises(ValueError):
        summarize([], 'rule')
    with pytest.raises(ValueError):
        summarize([{'monitoring_seconds': 0, 'assessments': []}], 'rule')
