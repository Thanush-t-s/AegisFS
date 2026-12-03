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
