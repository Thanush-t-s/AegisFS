"""Bounded reader of the original Phase 2B historical evaluation summaries.

The digests detect changes to the local records, not their authenticity. The
fixed directory is local operator-controlled storage, not renderer input.
"""
import hashlib
import json
import math
import os
import re
from pathlib import Path

FREEZE = 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'
DIGESTS = {'fresh_results.json': 'ec8475c562cb5473c272dbed358990af6df2ce96cb87a63aee2ff035457f5a7d',
           'frozen.json': '8d503d22cd2f12557fc5e6712199eb23e7a97b8e71fd67356787bda0a17c06a4'}


def _read(directory, name, digest):
    with (directory / name).open('rb') as source:
        raw = source.read(16385)
    if len(raw) > 16384 or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('historical record integrity mismatch')
    return json.loads(raw)


def _timing_records(progress_path):
    """Read only the specific documented Phase 2B summary, when available."""
    try:
        with progress_path.open('rb') as source:
            raw = source.read(262145)
        if len(raw) > 262144:
            return []
        text = raw.decode('utf-8')
        pattern = (r'On 300 repeated synthetic calls per mode with `tracemalloc` enabled, '
                   r'this execution measured mean/p95/p99 microseconds: '
                   r'rule processing ([0-9.]+)/[0-9.]+/[0-9.]+; '
                   r'IF-only with precomputed vector ([0-9.]+)/[0-9.]+/[0-9.]+; '
                   r'hybrid including rules, vectorization, IF and fusion ([0-9.]+)/[0-9.]+/[0-9.]+\.')
        matches = list(re.finditer(pattern, text))
        if len(matches) != 1:
            return []
        values = [float(value) for value in matches[0].groups()]
        if not all(math.isfinite(value) and value >= 0 for value in values):
            return []
        provenance = ('Phase 2B PROGRESS.md summary; 300 calls per mode with tracemalloc; '
                      'raw timing output unavailable; modes perform different work')
        return [dict(name='Mean processing time', value=value, unit='microseconds',
                     scope=scope, provenance=provenance)
                for scope, value in zip(('Multi-signal rules', 'Isolation Forest (precomputed vector)',
                                         'Experimental AND hybrid'), values)]
    except (OSError, UnicodeError, ValueError):
        return []


def _summary(directory, digests, progress_path=None):
    fresh = _read(directory, 'fresh_results.json', digests['fresh_results.json'])
    frozen = _read(directory, 'frozen.json', digests['frozen.json'])
    if fresh['model_id'] != frozen['model_id'] or fresh['strategy'] != frozen['selected_strategy']:
        raise ValueError('inconsistent evaluation')
    source = 'Phase 2B fresh_results.json; six fresh benign and two previously viewed synthetic sessions'
    records = []
    def add(name, value, unit, scope, provenance):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError('invalid metric')
        records.append(dict(name=name, value=value, unit=unit, scope=scope, provenance=provenance))
    for key, detector in [('baseline', 'Baseline'), ('rules', 'Multi-signal rules'),
                          ('isolation_forest', 'Isolation Forest'), ('hybrid', 'Experimental AND hybrid')]:
        benign = fresh['fresh_benign'][key]
        suspicious = fresh['previously_seen_synthetic_suspicious'][key]
        if benign['sessions'] != 6 or suspicious['sessions'] != 2 or len(suspicious['first_alert_seconds']) != 2:
            raise ValueError('unexpected session counts')
        if benign['sessions_with_alert'] > benign['sessions'] or suspicious['sessions_with_alert'] > suspicious['sessions']:
            raise ValueError('invalid alert counts')
        add('Benign sessions', benign['sessions'], 'sessions', detector, source)
        add('Benign sessions containing alerts', benign['sessions_with_alert'], 'sessions', detector, source)
        add('Synthetic suspicious sessions detected', suspicious['sessions_with_alert'], 'of 2 sessions', detector, source)
        for index, seconds in enumerate(suspicious['first_alert_seconds'], 1):
            if seconds is not None:
                add('Synthetic first-alert latency', seconds, 'seconds', f'{detector}, trace {index}', source)
    add('Model size', frozen['artifact_bytes'], 'bytes', 'Isolation Forest JSON artifact', 'Phase 2B frozen.json')
    if progress_path is not None:
        records.extend(_timing_records(progress_path))
    return {'schema_version': 1, 'availability': 'historical', 'results': records, 'reason': None}


def historical_benchmarks():
    try:
        base = os.environ.get('LOCALAPPDATA')
        if not base:
            raise ValueError('local data directory unavailable')
        return _summary(Path(base) / 'AegisFS' / FREEZE, DIGESTS,
                        Path(__file__).resolve().parents[2] / 'docs' / 'PROGRESS.md')
    except (OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError):
        return {'schema_version': 1, 'availability': 'unavailable', 'results': [],
                'reason': 'Original historical records missing or invalid'}
