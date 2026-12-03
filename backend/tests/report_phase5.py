"""Render a Phase 5 sanitized evaluator result as Markdown; never scores records.

Usage: python -m backend.tests.report_phase5 RESULT FREEZE REVIEW OUTPUT
"""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import statistics

NAMES = ('baseline', 'rules', 'isolation_forest', 'hybrid')
LABELS = ('Event-rate baseline', 'Multi-signal rules', 'Isolation Forest', 'Experimental hybrid')
GROUPS = ('constructed_suspicious_all', 'constructed_suspicious_no_canary_metadata',
          'constructed_suspicious_positive_canary', 'benign_confounder_all',
          'benign_confounder_no_canary_metadata', 'benign_confounder_positive_canary')
MAX_BYTES = 4_000_000


def read_json(path):
    data = Path(path).read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError('JSON input exceeds size limit')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('duplicate JSON key')
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError('non-finite JSON number')))


def number(value, name, *, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0 or (integer and not isinstance(value, int)):
        raise ValueError(f'invalid {name}')
    return value


def wilson(k, n):
    if not n:
        return None
    z = 1.959963984540054
    p = k / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n)) / d
    m = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return [max(0., c-m), min(1., c+m)]


def validate_metric(m, total):
    keys = ('sessions_total', 'sessions_assessed', 'sessions_partial', 'sessions_without_assessment',
            'sessions_alerted', 'alert_windows', 'available_windows', 'alert_episodes_complete_sessions',
            'hybrid_rule_fallback_windows', 'missed_assessed_sessions')
    for key in keys:
        number(m[key], key, integer=True)
    n, k = m['sessions_assessed'], m['sessions_alerted']
    if (m['sessions_total'] != total or n + m['sessions_partial'] + m['sessions_without_assessment'] != total
            or k > n or m['missed_assessed_sessions'] != n-k or m['alert_windows'] > m['available_windows']
            or m['alert_episodes_complete_sessions'] > m['alert_windows']):
        raise ValueError('inconsistent detector totals')
    expected = wilson(k, n)
    ci = m['session_alert_proportion_wilson95']
    if (ci is None) != (expected is None) or (ci is not None and
            (not isinstance(ci, list) or len(ci) != 2 or any(not isinstance(x, (int, float)) or isinstance(x, bool) or not math.isfinite(x) for x in ci)
             or any(abs(a-b) > 1e-9 for a, b in zip(ci, expected)))):
        raise ValueError('invalid Wilson interval')
    latencies = m['detected_latency_seconds']
    if not isinstance(latencies, list) or len(latencies) != k:
        raise ValueError('invalid detected latencies')
    for value in latencies:
        number(value, 'latency')
    if m['episodes_per_observed_hour'] is not None:
        number(m['episodes_per_observed_hour'], 'episode rate')


def fmt(value):
    return 'unavailable' if value is None else f'{value:.3f}'


def interval(m):
    ci = m['session_alert_proportion_wilson95']
    return 'unavailable' if ci is None else f'{ci[0]*100:.1f}%–{ci[1]*100:.1f}%'


def table(metrics, synthetic=False):
    lines = ['| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for name, label in zip(NAMES, LABELS):
        m = metrics[name]
        lat = m['detected_latency_seconds']
        latency = (f'{statistics.median(lat):.3f} [{min(lat):.3f}, {max(lat):.3f}] (n={len(lat)})' if lat else 'unavailable (n=0)') if synthetic else 'not applicable'
        rate = fmt(m['episodes_per_observed_hour']) if not synthetic else 'not applicable'
        lines.append(f"| {label} | {m['sessions_alerted']} / {m['sessions_assessed']} ({interval(m)}) | {m['sessions_partial']} / {m['sessions_without_assessment']} / {m['sessions_total']} | {m['alert_windows']} / {m['available_windows']} | {m['alert_episodes_complete_sessions']} / {rate} | {latency} | {m['missed_assessed_sessions']} |")
    return lines


def render(result, freeze_bytes, review):
    if result['schema_version'] != 1:
        raise ValueError('unsupported result schema')
    digest = sha256(freeze_bytes).hexdigest()
    if result['freeze_sha256'] != digest or review.get('approved') is not True or review.get('freeze_sha256') != digest or review.get('dataset_sha256') != result['synthetic_sha256'] or result['review'] != review:
        raise ValueError('freeze or pre-score review mismatch')
    for key in ('benign_sha256', 'synthetic_sha256'):
        if not isinstance(result[key], str) or not re.fullmatch(r'[0-9a-f]{64}', result[key]):
            raise ValueError('invalid digest')
    b, s = result['benign'], result['synthetic']
    for key in ('sessions_collected', 'eligible', 'excluded', 'event_count', 'excluded_outside_observation_interval', 'active_zero_event_sessions'):
        number(b[key], key, integer=True)
    for key in ('monitoring_seconds', 'active_zero_event_seconds'):
        number(b[key], key)
    number(s['sessions'], 'synthetic sessions', integer=True)
    if b['eligible'] + b['excluded'] != b['sessions_collected'] or b['active_zero_event_sessions'] > b['eligible'] or b['active_zero_event_seconds'] > b['monitoring_seconds']:
        raise ValueError('inconsistent benign totals')
    if set(b['metrics']) != set(NAMES) or set(s['groups']) != set(GROUPS):
        raise ValueError('unexpected detector or group set')
    for metric in b['metrics'].values():
        validate_metric(metric, b['eligible'])
        rate = metric['episodes_per_observed_hour']
        if rate is not None and (not b['monitoring_seconds'] or b['active_zero_event_sessions'] or metric['sessions_partial'] or not math.isclose(rate, metric['alert_episodes_complete_sessions']*3600/b['monitoring_seconds'], rel_tol=1e-9, abs_tol=1e-9)):
            raise ValueError('inconsistent episode rate')
    for group in GROUPS:
        metrics = s['groups'][group]
        if set(metrics) != set(NAMES):
            raise ValueError('unexpected group detectors')
        total = metrics[NAMES[0]]['sessions_total']
        for metric in metrics.values():
            validate_metric(metric, total)
    if sum(s['groups'][g][NAMES[0]]['sessions_total'] for g in ('constructed_suspicious_all', 'benign_confounder_all')) != s['sessions']:
        raise ValueError('inconsistent synthetic totals')
    for label in ('constructed_suspicious', 'benign_confounder'):
        if sum(s['groups'][label+'_'+suffix][NAMES[0]]['sessions_total'] for suffix in ('no_canary_metadata', 'positive_canary')) != s['groups'][label+'_all'][NAMES[0]]['sessions_total']:
            raise ValueError('inconsistent cohort totals')
    categories = b['by_category']
    if not isinstance(categories, dict):
        raise ValueError('invalid categories')
    for category, metrics in categories.items():
        if not re.fullmatch(r'[a-z0-9_ -]{1,80}', category) or set(metrics) != set(NAMES):
            raise ValueError('invalid category')
        for m in metrics.values():
            validate_metric(m, metrics[NAMES[0]]['sessions_total'])
    if sum(m[NAMES[0]]['sessions_total'] for m in categories.values()) != b['eligible']:
        raise ValueError('inconsistent category totals')
    signals = b['rule_signal_alert_windows']
    if not isinstance(signals, dict) or any(not re.fullmatch(r'[a-z0-9_ -]{1,80}', k) for k in signals):
        raise ValueError('invalid signals')
    for v in signals.values():
        number(v, 'signal windows', integer=True)
    details = b['rule_signal_details_by_category']
    if not isinstance(details, dict) or set(details) != set(categories):
        raise ValueError('signal categories do not match')
    detail_totals = {}
    for category, entries in details.items():
        if not isinstance(entries, dict):
            raise ValueError('invalid category signal details')
        for name, detail in entries.items():
            if name not in signals or not isinstance(detail, dict) or set(detail) != {'count', 'min', 'max', 'threshold', 'contribution'}:
                raise ValueError('invalid signal detail')
            number(detail['count'], 'signal count', integer=True)
            if not detail['count'] or detail['count'] > categories[category]['rules']['alert_windows']:
                raise ValueError('invalid category signal count')
            for key in ('min', 'max', 'threshold', 'contribution'):
                number(detail[key], key)
            if detail['min'] > detail['max']:
                raise ValueError('invalid observed range')
            detail_totals[name] = detail_totals.get(name, 0) + detail['count']
    if detail_totals != signals:
        raise ValueError('signal details do not match totals')
    anomalies = b['anomaly_feature_ranges_by_category']
    if not isinstance(anomalies, dict) or set(anomalies) != set(categories):
        raise ValueError('anomaly categories do not match')
    for category, entries in anomalies.items():
        if not isinstance(entries, dict):
            raise ValueError('invalid anomaly feature details')
        for name, detail in entries.items():
            if not re.fullmatch(r'[a-z0-9_ -]{1,80}', name) or not isinstance(detail, dict) or set(detail) != {'count', 'min', 'max'}:
                raise ValueError('invalid anomaly feature')
            count = number(detail['count'], 'anomaly feature count', integer=True)
            if not count or count > categories[category]['isolation_forest']['alert_windows']:
                raise ValueError('invalid anomaly feature count')
            for key in ('min', 'max'):
                value = detail[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError('invalid anomaly feature value')
            if detail['min'] > detail['max']:
                raise ValueError('invalid anomaly feature range')
    lines = ['# Phase 5 benchmark results', '', 'Generated from sanitized evaluator output; values are observations of this evaluation, not product or population accuracy claims.', '',
             f'Frozen configuration SHA-256: `{digest}`. Benign input SHA-256: `{result["benign_sha256"]}`. Synthetic input SHA-256: `{result["synthetic_sha256"]}`. Digests identify bytes, not authenticity.', '',
             '## Real benign observations', '',
             f"Collected {b['sessions_collected']} sessions; eligible {b['eligible']}, excluded {b['excluded']}. Eligible observed time {b['monitoring_seconds']:.3f} seconds; {b['event_count']} bounded events, {b['excluded_outside_observation_interval']} outside observation intervals. Active zero-event sessions: {b['active_zero_event_sessions']} ({b['active_zero_event_seconds']:.3f} seconds).", '', *table(b['metrics']), '',
             '## Synthetic metadata scenarios', '', f"Total sessions: {s['sessions']}. These are constructed metadata, not real attacks.", '']
    for group in GROUPS:
        lines += [f'### {group.replace("_", " ").capitalize()}', '', *table(s['groups'][group], synthetic=True), '']
    lines += ['## Benign category breakdown', '']
    for category, metrics in sorted(categories.items()):
        lines += [f'### {category}', '', *table(metrics), '']
    lines += ['## Benign deterministic rule contributions', '', 'Counts are contribution occurrences across rule-alert windows; signals can co-occur and are not independent.', '', '| Signal | Alert windows with contribution |', '|---|---:|']
    lines += [f'| {name} | {count} |' for name, count in sorted(signals.items())] or ['| No recorded contributions | 0 |']
    lines += ['', '### Rule contribution observations by benign category', '',
              'Ranges are observed signal values in rule-alert windows only; thresholds and contributions are the recorded rule values.', '',
              '| Category | Signal | Alert windows | Observed minimum | Observed maximum | Threshold | Contribution |',
              '|---|---|---:|---:|---:|---:|---:|']
    detail_rows = 0
    for category, entries in sorted(details.items()):
        for name, detail in sorted(entries.items()):
            lines.append(f"| {category} | {name} | {detail['count']} | {fmt(detail['min'])} | {fmt(detail['max'])} | {fmt(detail['threshold'])} | {fmt(detail['contribution'])} |")
            detail_rows += 1
    if not detail_rows:
        lines.append('| No recorded contributions | — | 0 | — | — | — | — |')
    lines += ['', '### Features observed in benign Isolation Forest anomaly windows', '',
              'These descriptive model-input ranges in anomaly windows do not identify causes or feature importance. No canaries were registered in the real benign runs; the live monitor passes a negative match (available=true), which is not a canary health test. Missing entropy and signature inputs are imputed zero with availability flags; zero is not proof that content was observed.', '',
              '| Category | Feature | Anomaly windows with value | Observed minimum | Observed maximum |',
              '|---|---|---:|---:|---:|']
    anomaly_rows = 0
    for category, entries in sorted(anomalies.items()):
        for name, detail in sorted(entries.items()):
            lines.append(f"| {category} | {name} | {detail['count']} | {fmt(detail['min'])} | {fmt(detail['max'])} |")
            anomaly_rows += 1
    if not anomaly_rows:
        lines.append('| No recorded anomaly features | — | 0 | — | — |')
    profile = result['shared_replay_profile']
    for key in ('wall_seconds', 'process_cpu_seconds', 'tracemalloc_peak_bytes', 'assessments'):
        number(profile[key], key, integer=key in ('tracemalloc_peak_bytes', 'assessments'))
    for key in ('shared_pass_mean_us', 'shared_pass_max_us'):
        if profile[key] is not None:
            number(profile[key], key)
    lines += ['', '## Shared replay profile', '',
              f"Four-way replay: {profile['assessments']} assessments; wall {profile['wall_seconds']:.3f} seconds; process CPU {profile['process_cpu_seconds']:.3f} seconds; peak traced Python allocation {profile['tracemalloc_peak_bytes']} bytes; mean/max assessment pass {fmt(profile['shared_pass_mean_us'])} / {fmt(profile['shared_pass_max_us'])} microseconds. Tracing affects timing; these are shared-pass measurements, not per-detector costs or process RSS.",
              '', '## Interpretation and limitations', '',
              '- Complete-case session proportions exclude partial and unavailable sessions; missingness can bias results. Event-free idle time has no event-derived assessments. Wilson intervals are illustrative only: one-host repeated workloads and stratified constructed scenarios do not establish population-sampling assumptions.',
              '- Episode grouping resets after a non-alert or an alert gap over 60 seconds; rate denominators use eligible non-overlapping observation time. These short controlled sessions and bursty activity do not establish stable hourly population rates. An unavailable rate is not zero.',
              '- Latency is event-relative, only among detected complete synthetic sessions; missed assessed sessions are shown separately. Windows overlap and are not independent samples.',
              '- Synthetic labels reflect author-constructed scenarios informed by detector inputs, not real-world ransomware detection accuracy. The canary cohort changes both evidence availability and positive match, so their effects cannot be separated.',
              '- Sessions are controlled workloads on one host, not a representative population; unknown upstream loss remains. Rules remain the operational default; ML and hybrid are experimental.',
              '- Signal counts show recorded contributions, not causal proof. This report does not measure isolated detector cost or physical memory. See [methodology](BENCHMARK_METHODOLOGY.md) for design and limitations.', '']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('result', type=Path)
    parser.add_argument('freeze', type=Path)
    parser.add_argument('review', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    report = render(read_json(args.result), args.freeze.read_bytes(), read_json(args.review))
    with args.output.open('x', encoding='utf-8', newline='\n') as handle:
        handle.write(report)


if __name__ == '__main__':
    main()
