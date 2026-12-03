"""Bounded reader of the original Phase 2B historical evaluation summaries.

The digests detect changes to the local records, not their authenticity. The
fixed directory is local operator-controlled storage, not renderer input.
"""
import hashlib
import json
import math
import os
import re
import sys
import statistics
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
        if getattr(sys, 'frozen', False):
            release = Path(sys.executable).resolve().parent.parent / 'release-data'
            timing = release / 'timings.md'
            with timing.open('rb') as source:
                raw = source.read(4097)
            if len(raw) > 4096 or hashlib.sha256(raw).hexdigest() != '1516003d308bd7bd6f3e8479c655e5174abe743c07ecf7117ffdc7f4a1dcc898':
                raise ValueError('Timing record integrity mismatch')
            return _summary(release / 'phase2b', DIGESTS, timing)
        base = os.environ.get('LOCALAPPDATA')
        if not base:
            raise ValueError('local data directory unavailable')
        return _summary(Path(base) / 'AegisFS' / FREEZE, DIGESTS,
                        Path(__file__).resolve().parents[2] / 'docs' / 'PROGRESS.md')
    except (OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError):
        return {'schema_version': 1, 'availability': 'unavailable', 'results': [],
                'reason': 'Original historical records missing or invalid'}

# Phase 5 records are local evidence, not authenticated provenance. Only known
# numeric fields are exposed; paths, review text and arbitrary source strings are
# deliberately excluded from the API.
_PHASE5_NAMES = {'baseline': 'Event-rate baseline', 'rules': 'Multi-signal rules',
                 'isolation_forest': 'Isolation Forest', 'hybrid': 'Experimental AND hybrid'}
_PHASE5_GROUPS = ('constructed_suspicious_no_canary_metadata', 'constructed_suspicious_positive_canary',
                  'benign_confounder_no_canary_metadata', 'benign_confounder_positive_canary')
_PHASE5_TOTAL_GROUPS = ('constructed_suspicious_all', 'benign_confounder_all')


def _phase5_summary(path):
    with path.open('rb') as source:
        raw = source.read(1048577)
    if len(raw) > 1048576:
        raise ValueError('oversized result')
    data = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
    if data['schema_version'] != 1 or any(not isinstance(data[k], str) or not re.fullmatch(r'[0-9a-f]{64}', data[k])
                                           for k in ('freeze_sha256', 'benign_sha256', 'synthetic_sha256')):
        raise ValueError('invalid version or digest')
    if data['review']['approved'] is not True or data['review']['dataset_sha256'] != data['synthetic_sha256'] or data['review']['freeze_sha256'] != data['freeze_sha256']:
        raise ValueError('review mismatch')
    records = []
    def number(value, integer=False):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or value > 1e12 or (integer and (not isinstance(value, int))):
            raise ValueError('invalid number')
        return value
    def add(name, value, unit, scope, provenance):
        records.append(dict(name=name, value=number(value), unit=unit, scope=scope, provenance=provenance))
    benign = data['benign']
    collected, eligible, excluded = (number(benign[k], True) for k in ('sessions_collected', 'eligible', 'excluded'))
    if collected != eligible + excluded:
        raise ValueError('inconsistent session counts')
    duration = number(benign['monitoring_seconds'])
    silent_active = number(benign['active_zero_event_sessions'], True)
    silent_seconds = number(benign['active_zero_event_seconds'])
    if silent_active > eligible or silent_seconds > duration or (silent_active == 0 and silent_seconds != 0):
        raise ValueError('invalid active zero-event observations')
    source = 'Phase 5 real benign Windows workloads; eligible sessions; unknown upstream loss'
    add('Benign sessions collected', collected, 'sessions', 'Real benign', source)
    add('Benign sessions eligible', eligible, 'sessions', 'Real benign', source)
    add('Benign sessions excluded', excluded, 'sessions', 'Real benign', source)
    add('Observed monitoring duration', duration, 'seconds', 'Real benign', source)
    add('Observed events', number(benign['event_count'], True), 'events', 'Real benign', source)
    add('Active sessions without observed events', silent_active, 'sessions', 'Real benign', source)
    add('Active time without observed events', silent_seconds, 'seconds', 'Real benign', source)
    def metrics(metric, scope, provenance, total, *, benign_rate=False):
        fields = ('sessions_total', 'sessions_assessed', 'sessions_partial', 'sessions_without_assessment',
                  'sessions_alerted', 'alert_windows', 'available_windows', 'alert_episodes_complete_sessions',
                  'missed_assessed_sessions')
        vals = {k: number(metric[k], True) for k in fields}
        if vals['sessions_total'] != total or vals['sessions_assessed'] + vals['sessions_partial'] + vals['sessions_without_assessment'] != total or vals['sessions_alerted'] + vals['missed_assessed_sessions'] != vals['sessions_assessed'] or vals['alert_windows'] > vals['available_windows']:
            raise ValueError('inconsistent metric')
        latency = metric['detected_latency_seconds']
        if not isinstance(latency, list) or len(latency) != vals['sessions_alerted'] or len(latency) > 10000:
            raise ValueError('invalid latencies')
        for v in latency: number(v)
        for label, key, unit in [('Sessions total', 'sessions_total', 'sessions'),
                                 ('Sessions assessed', 'sessions_assessed', 'sessions'),
                                 ('Sessions with alerts', 'sessions_alerted', 'sessions'),
                                 ('Assessed sessions without alerts', 'missed_assessed_sessions', 'sessions'),
                                 ('Partial sessions', 'sessions_partial', 'sessions'),
                                 ('Sessions without assessment', 'sessions_without_assessment', 'sessions'),
                                 ('Alert windows', 'alert_windows', 'windows'),
                                 ('Available assessment windows', 'available_windows', 'windows'),
                                 ('Alert episodes in fully assessed sessions', 'alert_episodes_complete_sessions', 'episodes')]:
            add(label, vals[key], unit, scope, provenance)
        hourly = metric['episodes_per_observed_hour']
        if hourly is not None:
            if not benign_rate or not duration or silent_active or vals['sessions_partial']:
                raise ValueError('invalid hourly rate')
            add('Alert episodes per observed hour', hourly, 'episodes/hour', scope, provenance)
        if latency:
            label = ('Mean time to first benign alert' if benign_rate else
                     'Mean first-alert latency for detected sessions')
            add(label, sum(latency)/len(latency), 'seconds', scope, provenance)
            if not benign_rate:
                add('Median first-alert latency for detected sessions', statistics.median(latency), 'seconds', scope, provenance)
    if set(benign['metrics']) != set(_PHASE5_NAMES):
        raise ValueError('invalid detectors')
    for name, label in _PHASE5_NAMES.items():
        metrics(benign['metrics'][name], label, source, eligible, benign_rate=True)
    synthetic = data['synthetic']
    sessions = number(synthetic['sessions'], True)
    if set(synthetic['groups']) != set(_PHASE5_GROUPS + _PHASE5_TOTAL_GROUPS):
        raise ValueError('invalid groups')
    counts = []
    for group in _PHASE5_GROUPS + _PHASE5_TOTAL_GROUPS:
        group_data = synthetic['groups'][group]
        if set(group_data) != set(_PHASE5_NAMES):
            raise ValueError('invalid detectors')
        count = number(group_data['baseline']['sessions_total'], True)
        if group in _PHASE5_GROUPS:
            counts.append(count)
        group_label = group.replace('_', ' ')
        provenance = f'Phase 5 synthetic metadata: {group_label}; not malware or attacks'
        for name, label in _PHASE5_NAMES.items():
            metrics(group_data[name], f'{label} — {group_label}', provenance, count)
    if sum(counts) != sessions:
        raise ValueError('inconsistent synthetic sessions')
    additive = ('sessions_total', 'sessions_assessed', 'sessions_partial', 'sessions_without_assessment',
                'sessions_alerted', 'alert_windows', 'available_windows', 'alert_episodes_complete_sessions',
                'missed_assessed_sessions')
    for label in ('constructed_suspicious', 'benign_confounder'):
        groups = synthetic['groups']
        whole = groups[label + '_all']
        parts = [groups[label + '_no_canary_metadata'], groups[label + '_positive_canary']]
        for detector in _PHASE5_NAMES:
            for field in additive:
                if whole[detector][field] != sum(part[detector][field] for part in parts):
                    raise ValueError('inconsistent synthetic aggregate')
            if sorted(whole[detector]['detected_latency_seconds']) != sorted(
                    value for part in parts for value in part[detector]['detected_latency_seconds']):
                raise ValueError('inconsistent synthetic latencies')
    profile = data['shared_replay_profile']
    profile_source = 'Phase 5 shared four-detector replay with tracemalloc; not per-detector cost or process RSS'
    for key, label, unit in [('wall_seconds', 'Shared replay wall time', 'seconds'),
                             ('process_cpu_seconds', 'Shared replay process CPU time', 'seconds'),
                             ('tracemalloc_peak_bytes', 'Shared replay traced allocation peak', 'bytes'),
                             ('assessments', 'Shared replay assessments', 'assessments'),
                             ('shared_pass_mean_us', 'Shared replay mean processing time', 'microseconds'),
                             ('shared_pass_max_us', 'Shared replay maximum processing time', 'microseconds')]:
        if profile[key] is not None:
            add(label, profile[key], unit, 'All four detectors', profile_source)
    return records


_original_historical_benchmarks = historical_benchmarks

def historical_benchmarks():
    historical = _original_historical_benchmarks()
    if getattr(sys, 'frozen', False):
        source = ('Phase 2A constructed metadata evaluation; two benign and two suspicious sessions; not malware')
        for scope in ('Event-rate baseline', 'Multi-signal rules'):
            historical['results'].extend([
                dict(name='Synthetic benign sessions with alerts', value=1, unit='of 2 sessions', scope=scope, provenance=source),
                dict(name='Synthetic suspicious sessions detected', value=2, unit='of 2 sessions', scope=scope, provenance=source),
            ])
        if historical['results'] and historical['availability'] == 'unavailable':
            historical.update(availability='historical', reason=None)
    try:
        base = os.environ.get('LOCALAPPDATA')
        if not base and not getattr(sys, 'frozen', False):
            raise ValueError('local data directory unavailable')
        result_path = (Path(sys.executable).resolve().parent.parent / 'release-data' / 'phase5-results.json'
                       if getattr(sys, 'frozen', False) else Path(base) / 'AegisFS' / 'phase5-results.json')
        if getattr(sys, 'frozen', False):
            with result_path.open('rb') as source:
                raw = source.read(1048577)
            if len(raw) > 1048576 or hashlib.sha256(raw).hexdigest() != 'a033127d0b2f7711e132c4d2542c5582729676235f0d9fa8484aeef6203c957e':
                raise ValueError('Phase 5 record integrity mismatch')
        current = _phase5_summary(result_path)
    except (OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError, OverflowError):
        current = []
    try:
        if not base:
            raise ValueError('local data directory unavailable')
        if getattr(sys, 'frozen', False):
            raise ValueError('No release-pinned runtime summary')
        runtime_path = Path(base) / 'AegisFS' / 'phase5-runtime-summary.json'
        runtime = _phase5_runtime_summary(runtime_path)
    except (OSError, ValueError, TypeError, KeyError, IndexError, json.JSONDecodeError, OverflowError):
        runtime = []
    current.extend(runtime)
    if not current:
        return historical
    return {'schema_version': 1, 'availability': 'current_and_historical' if historical['results'] else 'current',
            'results': current + historical['results'], 'reason': None}


def _phase5_runtime_summary(path):
    with path.open('rb') as source:
        raw = source.read(16385)
    if len(raw) > 16384:
        raise ValueError('oversized runtime summary')
    data = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
    if data['schema_version'] != 1 or not isinstance(data['source_sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', data['source_sha256']):
        raise ValueError('invalid runtime summary')
    count = data['sample_count']
    if isinstance(count, bool) or not isinstance(count, int) or not 1 <= count <= 200:
        raise ValueError('invalid sample count')
    roles = {'electron_main': 'Electron main', 'electron_gpu': 'Electron GPU', 'other_child': 'Other child processes',
             'electron_renderer': 'Electron renderer', 'backend_tree': 'Backend process tree'}
    if set(data['role_medians']) != set(roles):
        raise ValueError('invalid process roles')
    source = ('Phase 5 instrumented approximately 180-second idle run; one-second sampling; possible overlapping UI build; '
              'CPU percent of one logical core may omit exited processes; RSS sums include shared pages; instrumentation adds overhead')
    result = []
    def add(name, value, unit, scope):
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1e12:
            raise ValueError('invalid runtime metric')
        result.append(dict(name=name, value=value, unit=unit, scope=scope, provenance=source))
    add('Runtime idle samples', count, 'samples', 'Instrumented idle profile')
    for key, label in roles.items():
        add('Median process-role RSS sum', data['role_medians'][key]['rss'], 'bytes', label)
        add('Median process-role CPU', data['role_medians'][key]['cpu_percent_one_core'], 'percent of one logical core', label)
    add('Median summed process RSS', data['summed_rss_median'], 'bytes', 'All sampled roles')
    add('Median summed process CPU', data['summed_cpu_percent_one_core_median'], 'percent of one logical core', 'All sampled roles')
    return result
