from copy import deepcopy
from hashlib import sha256
import json

import pytest

from backend.tests.report_phase5 import GROUPS, NAMES, read_json, render, wilson


def metric(total=2, alerted=1):
    return dict(sessions_total=total, sessions_assessed=total, sessions_partial=0,
                sessions_without_assessment=0, sessions_alerted=alerted,
                session_alert_proportion_wilson95=wilson(alerted, total), alert_windows=alerted,
                available_windows=total, alert_episodes_complete_sessions=alerted,
                episodes_per_observed_hour=None, hybrid_rule_fallback_windows=0,
                detected_latency_seconds=[1.25] * alerted, missed_assessed_sessions=total-alerted)


def fixture():
    freeze = b'fixture-freeze'
    digest = sha256(freeze).hexdigest()
    review = {'approved': True, 'freeze_sha256': digest, 'dataset_sha256': 'a'*64}
    metrics = {n: metric() for n in NAMES}
    for m in metrics.values():
        m['episodes_per_observed_hour'] = 1.0
    groups = {g: {n: metric(2 if g.endswith('_all') else 1, 1) for n in NAMES} for g in GROUPS}
    result = {'schema_version': 1, 'freeze_sha256': digest, 'benign_sha256': 'b'*64,
              'synthetic_sha256': 'a'*64, 'review': review,
              'benign': {'sessions_collected': 2, 'eligible': 2, 'excluded': 0,
                         'monitoring_seconds': 3600, 'event_count': 2,
                         'excluded_outside_observation_interval': 0, 'active_zero_event_sessions': 0,
                         'active_zero_event_seconds': 0, 'metrics': metrics,
                         'by_category': {'documents': deepcopy(metrics)}, 'rule_signal_alert_windows': {'rate': 1},
                         'rule_signal_details_by_category': {'documents': {'rate': {'count': 1, 'min': 2.5, 'max': 3.5, 'threshold': 2.0, 'contribution': 0.2}}},
                         'anomaly_feature_ranges_by_category': {'documents': {'event_rate': {'count': 1, 'min': 2.5, 'max': 3.5}}}},
              'synthetic': {'sessions': 4, 'groups': groups},
              'shared_replay_profile': {'assessments': 4, 'wall_seconds': 1, 'process_cpu_seconds': 0.5, 'tracemalloc_peak_bytes': 100, 'shared_pass_mean_us': 2, 'shared_pass_max_us': 3}}
    return result, freeze, review


def test_render_reports_denominators_and_limits():
    result, freeze, review = fixture()
    report = render(result, freeze, review)
    assert '1 / 2 (9.5%–90.5%)' in report
    assert '1.250 [1.250, 1.250] (n=1)' in report
    assert '| rate | 1 |' in report
    assert '| documents | rate | 1 | 2.500 | 3.500 | 2.000 | 0.200 |' in report
    assert '| documents | event_rate | 1 | 2.500 | 3.500 |' in report
    assert 'do not identify causes or feature importance' in report
    assert 'not real-world ransomware detection accuracy' in report
    assert '1 / 1.000' in report


def test_rejects_inconsistent_evidence():
    result, freeze, review = fixture()
    result['benign']['metrics']['baseline']['sessions_alerted'] = 3
    with pytest.raises(ValueError):
        render(result, freeze, review)
    result, freeze, review = fixture()
    with pytest.raises(ValueError):
        render(result, b'other', review)
    result, freeze, review = fixture()
    result['benign']['by_category']['bad | injected'] = result['benign']['by_category'].pop('documents')
    with pytest.raises(ValueError):
        render(result, freeze, review)


def test_strict_json_parser(tmp_path):
    path = tmp_path / 'result.json'
    path.write_text('{"a":1,"a":2}', encoding='utf-8')
    with pytest.raises(ValueError):
        read_json(path)
    path.write_text('{"a":NaN}', encoding='utf-8')
    with pytest.raises(ValueError):
        read_json(path)


def test_rejects_inconsistent_signal_details():
    result, freeze, review = fixture()
    result['benign']['rule_signal_details_by_category']['documents']['rate']['max'] = 1
    with pytest.raises(ValueError):
        render(result, freeze, review)
    result, freeze, review = fixture()
    result['benign']['rule_signal_details_by_category']['documents']['rate']['count'] = 2
    with pytest.raises(ValueError):
        render(result, freeze, review)


def test_anomaly_feature_validation_and_empty():
    result, freeze, review = fixture()
    result['benign']['anomaly_feature_ranges_by_category']['documents']['event_rate']['max'] = float('nan')
    with pytest.raises(ValueError):
        render(result, freeze, review)
    result, freeze, review = fixture()
    result['benign']['anomaly_feature_ranges_by_category']['documents']['event_rate']['count'] = 2
    with pytest.raises(ValueError):
        render(result, freeze, review)
    result, freeze, review = fixture()
    result['benign']['anomaly_feature_ranges_by_category']['documents'] = {}
    assert 'No recorded anomaly features' in render(result, freeze, review)
