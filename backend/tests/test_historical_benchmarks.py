"""The reader fails closed for missing and changed evaluation summaries."""
import hashlib
import json

from backend.app import historical_benchmarks as history


def test_reader_and_corrupt_fallback(tmp_path, monkeypatch):
    directory = tmp_path / 'AegisFS' / history.FREEZE
    directory.mkdir(parents=True)
    benign = {'sessions': 6, 'sessions_with_alert': 1}
    synthetic = {'sessions': 2, 'sessions_with_alert': 2, 'first_alert_seconds': [1.0, 2.0]}
    keys = ('baseline', 'rules', 'isolation_forest', 'hybrid')
    documents = {
        'fresh_results.json': {'model_id': 'fixture', 'strategy': 'and', 'fresh_benign': {k: benign for k in keys},
                               'previously_seen_synthetic_suspicious': {k: synthetic for k in keys}},
        'frozen.json': {'model_id': 'fixture', 'selected_strategy': 'and', 'artifact_bytes': 123},
    }
    digests = {}
    for name, value in documents.items():
        raw = json.dumps(value).encode()
        (directory / name).write_bytes(raw)
        digests[name] = hashlib.sha256(raw).hexdigest()
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setattr(history, 'DIGESTS', digests)
    monkeypatch.setattr(history, '_timing_records', lambda _: [])
    result = history.historical_benchmarks()
    assert result['availability'] == 'historical'
    assert len(result['results']) == 21
    (directory / 'fresh_results.json').write_text('{}')
    assert history.historical_benchmarks()['availability'] == 'unavailable'
    (directory / 'fresh_results.json').unlink()
    assert history.historical_benchmarks()['availability'] == 'unavailable'


def test_documented_timing_summary_is_bounded_and_unambiguous(tmp_path):
    progress = tmp_path / 'progress.md'
    paragraph = ('On 300 repeated synthetic calls per mode with `tracemalloc` enabled, '
                 'this execution measured mean/p95/p99 microseconds: '
                 'rule processing 10.25/11/12; IF-only with precomputed vector 20/21/22; '
                 'hybrid including rules, vectorization, IF and fusion 30/31/32.')
    progress.write_text(paragraph, encoding='utf-8')
    records = history._timing_records(progress)
    assert [r['value'] for r in records] == [10.25, 20, 30]
    assert all('raw timing output unavailable' in r['provenance'] for r in records)
    progress.write_text(paragraph + paragraph, encoding='utf-8')
    assert history._timing_records(progress) == []
    progress.write_bytes(b'x' * 262145)
    assert history._timing_records(progress) == []
    progress.unlink()
    assert history._timing_records(progress) == []


def _phase5_fixture():
    digest = 'a' * 64
    def metric(total):
        return {'sessions_total': total, 'sessions_assessed': total, 'sessions_partial': 0,
                'sessions_without_assessment': 0, 'sessions_alerted': 0, 'alert_windows': 0,
                'available_windows': total, 'alert_episodes_complete_sessions': 0,
                'missed_assessed_sessions': total, 'detected_latency_seconds': [],
                'episodes_per_observed_hour': None}
    def detectors(total):
        return {name: metric(total) for name in history._PHASE5_NAMES}
    return {'schema_version': 1, 'freeze_sha256': digest, 'benign_sha256': digest,
            'synthetic_sha256': digest, 'review': {'approved': True, 'dataset_sha256': digest, 'freeze_sha256': digest},
            'benign': {'sessions_collected': 1, 'eligible': 1, 'excluded': 0, 'monitoring_seconds': 20,
                       'event_count': 1, 'active_zero_event_sessions': 0, 'active_zero_event_seconds': 0, 'metrics': detectors(1)},
            'synthetic': {'sessions': 4, 'groups': {**{g: detectors(1) for g in history._PHASE5_GROUPS}, **{g: detectors(2) for g in history._PHASE5_TOTAL_GROUPS}}},
            'shared_replay_profile': {'wall_seconds': 1, 'process_cpu_seconds': 1, 'tracemalloc_peak_bytes': 1,
                                      'assessments': 5, 'shared_pass_mean_us': 1, 'shared_pass_max_us': 1}}


def test_phase5_fixed_reader_sanitizes_and_rejects_inconsistent_results(tmp_path, monkeypatch):
    import pytest
    path = tmp_path / 'phase5-results.json'
    data = _phase5_fixture()
    data['review']['untrusted'] = 'C:/private/secret'
    path.write_text(json.dumps(data), encoding='utf-8')
    records = history._phase5_summary(path)
    assert len(records) > 100
    assert 'C:/private/secret' not in str(records)
    assert any(r['scope'] == 'Event-rate baseline' and r['name'] == 'Sessions assessed' for r in records)
    data['benign']['metrics']['rules']['sessions_alerted'] = 2
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError):
        history._phase5_summary(path)
    path.write_bytes(b' ' * 1048577)
    with pytest.raises(ValueError):
        history._phase5_summary(path)


def test_phase5_invalid_preserves_history(tmp_path, monkeypatch):
    root = tmp_path / 'AegisFS'
    root.mkdir()
    (root / 'phase5-results.json').write_text('{invalid')
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setattr(history, '_original_historical_benchmarks', lambda: {
        'schema_version': 1, 'availability': 'historical', 'reason': None,
        'results': [{'name': 'historical'}]})
    assert history.historical_benchmarks()['availability'] == 'historical'


def test_phase5_rejects_invalid_aggregates_and_silent_active_rate(tmp_path):
    import pytest
    path = tmp_path / 'phase5-results.json'
    data = _phase5_fixture()
    data['synthetic']['groups']['constructed_suspicious_all']['rules']['available_windows'] += 1
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='aggregate'):
        history._phase5_summary(path)
    data = _phase5_fixture()
    data['benign']['active_zero_event_sessions'] = 1
    data['benign']['active_zero_event_seconds'] = 10
    data['benign']['metrics']['baseline']['episodes_per_observed_hour'] = 0
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='hourly rate'):
        history._phase5_summary(path)


def test_runtime_profile_summary_is_bounded_and_sanitized(tmp_path):
    import pytest
    from backend.tests.summarize_phase5_runtime import ROLES, summarize
    rows = [{role: {'rss': 10, 'cpu_percent_one_core': 2} for role in ROLES} for _ in range(2)]
    raw = json.dumps({'rows': rows, 'private_path': 'C:/private/secret'}).encode()
    summary = summarize(raw)
    path = tmp_path / 'runtime.json'
    path.write_text(json.dumps(summary), encoding='utf-8')
    records = history._phase5_runtime_summary(path)
    assert len(records) == 13
    assert 'C:/private/secret' not in str(records)
    assert next(r for r in records if r['name'] == 'Median summed process RSS')['value'] == 50
    assert all('possible overlapping UI build' in r['provenance'] for r in records)
    summary['role_medians']['backend_tree']['rss'] = -1
    path.write_text(json.dumps(summary), encoding='utf-8')
    with pytest.raises(ValueError):
        history._phase5_runtime_summary(path)
    with pytest.raises(ValueError):
        summarize(b' ' * 2_000_001)


def test_benign_and_synthetic_latency_have_distinct_labels(tmp_path):
    data = _phase5_fixture()
    def mark_detected(metric):
        metric['sessions_alerted'] = 1
        metric['missed_assessed_sessions'] -= 1
        metric['alert_windows'] = 1
        metric['detected_latency_seconds'] = [1.23456]
    mark_detected(data['benign']['metrics']['baseline'])
    groups = data['synthetic']['groups']
    mark_detected(groups['constructed_suspicious_no_canary_metadata']['baseline'])
    mark_detected(groups['constructed_suspicious_all']['baseline'])
    path = tmp_path / 'result.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    records = history._phase5_summary(path)
    assert any(r['name'] == 'Mean time to first benign alert' and r['value'] == 1.23456 for r in records)
    assert any(r['name'] == 'Mean first-alert latency for detected sessions' and r['value'] == 1.23456 for r in records)


def test_frozen_reader_pins_phase5_and_never_falls_back_to_local_data(tmp_path, monkeypatch):
    import shutil
    import sys
    backend = tmp_path / 'bundle' / 'backend'
    release = tmp_path / 'bundle' / 'release-data'
    backend.mkdir(parents=True)
    release.mkdir()
    source = __import__('pathlib').Path(__file__).resolve().parents[2] / 'benchmarks' / 'phase5' / 'results.json'
    target = release / 'phase5-results.json'
    shutil.copyfile(source, target)
    monkeypatch.setattr(sys, 'frozen', True, raising=False)
    monkeypatch.setattr(sys, 'executable', str(backend / 'AegisFS-backend.exe'))
    monkeypatch.setattr(history, '_original_historical_benchmarks', lambda: {'schema_version': 1, 'availability': 'unavailable', 'results': [], 'reason': 'unavailable'})
    monkeypatch.delenv('LOCALAPPDATA', raising=False)
    result = history.historical_benchmarks()
    assert result['availability'] == 'current_and_historical'
    assert any('Phase 5' in r['provenance'] for r in result['results'])
    target.write_text('{}', encoding='utf-8')
    assert history.historical_benchmarks()['availability'] == 'historical'
    assert all('Phase 2A' in r['provenance'] for r in history.historical_benchmarks()['results'])
    target.unlink()
    assert history.historical_benchmarks()['availability'] == 'historical'


def test_phase5_median_first_alert_uses_detected_subset():
    from pathlib import Path
    path = Path(__file__).resolve().parents[2] / 'benchmarks' / 'phase5' / 'results.json'
    records = history._phase5_summary(path)
    expected = {'Event-rate baseline': 5.333, 'Multi-signal rules': 3.520,
                'Isolation Forest': 4.325, 'Experimental AND hybrid': 4.391}
    for scope, seconds in expected.items():
        match = [r for r in records if r['scope'] == scope + ' — constructed suspicious all'
                 and r['name'] == 'Median first-alert latency for detected sessions']
        assert len(match) == 1
        assert round(match[0]['value'], 3) == seconds
