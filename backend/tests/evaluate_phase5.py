"""Replay Phase 5 frozen metadata; this module never opens event paths.

Only run after independent pre-score review. Inputs and the output digest are
recorded. Alert episodes end on a non-alert or >60s gap; no samples are treated
as independent windows. CPU and wall timings are for the shared four-way pass.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import time
import tracemalloc

from backend.app.core.detection import DetectionConfig, DetectionEngine
from backend.app.core.hybrid import assess_hybrid
from backend.app.models import FileEvent, MonitoringStatus
from backend.app.server import load_original_model, MODEL_ID, MODEL_SHA256
from backend.app.core.ml import FEATURE_NAMES
from backend.tests.summarize_phase5_benign import summarize

NAMES = ('baseline', 'rules', 'isolation_forest', 'hybrid')


def wilson(k, n):
    if not n:
        return None
    z = 1.959963984540054
    p = k / n
    denominator = 1 + z*z/n
    center = (p + z*z/(2*n)) / denominator
    margin = z * math.sqrt(p*(1-p)/n + z*z/(4*n*n)) / denominator
    return [max(0.0, center-margin), min(1.0, center+margin)]


def replay(events, runtime):
    engine = DetectionEngine(DetectionConfig())
    states = {name: {'alerts': 0, 'episodes': 0, 'first': None, 'available': 0,
                     'last_alert': None, 'previous_alert': False} for name in NAMES}
    signals = Counter()
    signal_details = {}
    anomaly_features = {}
    times = []
    ml_unavailable = 0
    last_elapsed = -1
    health = MonitoringStatus(state='running', registered_roots=1, events_received=0,
        events_accepted=0, events_persisted=0, dropped_events=0, processing_failures=0,
        queue_depth=0, queue_capacity=1024)
    for raw, canary in events:
        event = FileEvent.model_validate(raw)
        if event.elapsed_ns < last_elapsed:
            raise ValueError('unordered event times')
        last_elapsed = event.elapsed_ns
        start = time.perf_counter_ns()
        result = engine.consume(event, canary=canary, health=health, assessed_at=event.observed_at)
        ml = runtime.assess(result.features_short)
        hybrid = assess_hybrid(result, ml, 'rule_and_anomaly')
        times.append(time.perf_counter_ns() - start)
        valid_ml = ml.state in ('inlier_observed', 'anomaly_observed')
        ml_unavailable += int(not valid_ml)
        if ml.state == 'anomaly_observed':
            for name, value in ml.features:
                if name not in anomaly_features:
                    anomaly_features[name] = {'count': 1, 'min': value, 'max': value}
                else:
                    detail = anomaly_features[name]
                    detail['count'] += 1
                    detail['min'] = min(detail['min'], value)
                    detail['max'] = max(detail['max'], value)
        flags = {'baseline': result.baseline.alerted,
                 'rules': result.assessment.severity in ('medium', 'high', 'critical'),
                 'isolation_forest': ml.state == 'anomaly_observed' if valid_ml else None,
                 'hybrid': hybrid.alerted}
        if flags['rules']:
            signals.update(s.name for s in result.assessment.contributions)
            for signal in result.assessment.contributions:
                detail = signal_details.setdefault(signal.name, {'count': 0, 'min': signal.value,
                    'max': signal.value, 'threshold': signal.threshold, 'contribution': signal.contribution})
                detail['count'] += 1
                detail['min'] = min(detail['min'], signal.value)
                detail['max'] = max(detail['max'], signal.value)
        for name, flag in flags.items():
            state = states[name]
            if flag is None:
                state['previous_alert'] = False
                continue
            state['available'] += 1
            if flag:
                state['alerts'] += 1
                if not state['previous_alert'] or state['last_alert'] is None or event.elapsed_ns - state['last_alert'] > 60_000_000_000:
                    state['episodes'] += 1
                if state['first'] is None:
                    state['first'] = event.elapsed_ns / 1e9
                state['last_alert'] = event.elapsed_ns
            state['previous_alert'] = flag
    return {'detectors': {name: {key: value for key, value in state.items() if key not in ('last_alert', 'previous_alert')} for name, state in states.items()},
            'assessment_count': len(events), 'ml_unavailable_windows': ml_unavailable,
            'signal_windows': dict(signals), 'signal_details': signal_details, 'anomaly_features': anomaly_features,
            'shared_pass_ns': times}


def aggregate(rows, duration, *, rate_valid=True):
    result = {}
    for name in NAMES:
        assessed = [r for r in rows if r['assessment_count'] and r['detectors'][name]['available'] == r['assessment_count']
                    and (name != 'hybrid' or r['ml_unavailable_windows'] == 0)]
        partial = [r for r in rows if r['assessment_count'] and r['detectors'][name]['available'] and
                   (r['detectors'][name]['available'] != r['assessment_count'] or
                    (name == 'hybrid' and r['ml_unavailable_windows'] > 0))]
        missing = [r for r in rows if r['assessment_count'] and not r['detectors'][name]['available']]
        alerted = sum(r['detectors'][name]['alerts'] > 0 for r in assessed)
        latencies = [r['detectors'][name]['first'] for r in assessed if r['detectors'][name]['first'] is not None]
        episodes = sum(r['detectors'][name]['episodes'] for r in assessed)
        result[name] = {'sessions_total': len(rows), 'sessions_assessed': len(assessed),
            'sessions_partial':len(partial), 'sessions_without_assessment': len(rows)-len(assessed)-len(partial), 'sessions_alerted': alerted,
            'session_alert_proportion_wilson95': wilson(alerted, len(assessed)),
            'alert_windows': sum(r['detectors'][name]['alerts'] for r in rows),
            'available_windows': sum(r['detectors'][name]['available'] for r in rows),
            'alert_episodes_complete_sessions': episodes, 'episodes_per_observed_hour': episodes/(duration/3600) if duration and rate_valid and not partial and not missing else None,
            'hybrid_rule_fallback_windows': sum(r['ml_unavailable_windows'] for r in rows) if name == 'hybrid' else 0,
            'detected_latency_seconds': latencies, 'missed_assessed_sessions': len(assessed)-alerted}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('benign', type=Path)
    parser.add_argument('synthetic', type=Path)
    parser.add_argument('freeze', type=Path)
    parser.add_argument('review', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    frozen = json.loads(args.freeze.read_text(encoding='utf-8'))
    freeze_hash = sha256(args.freeze.read_bytes()).hexdigest()
    if frozen['detection'] != json.loads(json.dumps(__import__('dataclasses').asdict(DetectionConfig()))):
        raise ValueError('configuration differs from freeze')
    review = json.loads(args.review.read_text(encoding='utf-8'))
    synthetic_bytes = args.synthetic.read_bytes()
    if not review.get('approved') or review.get('dataset_sha256') != sha256(synthetic_bytes).hexdigest() or review.get('freeze_sha256') != freeze_hash:
        raise ValueError('review does not match frozen data')
    synthetic = json.loads(synthetic_bytes)
    benign_bytes = args.benign.read_bytes()
    collection_summary = summarize(args.benign, args.freeze)
    if args.benign.read_bytes() != benign_bytes:
        raise ValueError('collection changed during validation')
    benign = [json.loads(line) for line in benign_bytes.splitlines() if line.strip()]
    if not benign or any(s.get('freeze_sha256') != freeze_hash for s in benign):
        raise ValueError('collection does not match freeze')
    if len({s['collection_id'] for s in benign}) != len(benign):
        raise ValueError('duplicate collection ID')
    path = Path(os.environ['LOCALAPPDATA']) / 'AegisFS' / 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'
    runtime = load_original_model(path)
    if runtime.model_state != 'model_ready':
        raise ValueError('pinned original model unavailable')
    expected = frozen['model']
    data = runtime.model.data
    if (expected['model_id'] != MODEL_ID or expected['payload_sha256'] != MODEL_SHA256 or
        expected['version'] != data['model_version'] or expected['threshold'] != data['threshold'] or
        expected['trees'] != len(data['trees']) or expected['feature_names'] != list(FEATURE_NAMES) or
        frozen['experimental_hybrid'] != 'rule_and_anomaly'):
        raise ValueError('model or hybrid differs from freeze')
    if any(s.get('onset_elapsed_ns') != 0 for s in synthetic['sessions']):
        raise ValueError('unsupported synthetic onset')
    tracemalloc.start()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    eligible = [s for s in benign if s.get('eligible') is True and s['known_event_loss']['dropped'] == 0 and s['known_event_loss']['processing_failures'] == 0]
    bounded_events = [[e for e in s['events'] if datetime.fromisoformat(s['started_at']) <=
                       datetime.fromisoformat(e['observed_at'].replace('Z', '+00:00')) <=
                       datetime.fromisoformat(s['ended_at'])] for s in eligible]
    edge_events = sum(len(s['events']) - len(events) for s, events in zip(eligible, bounded_events))
    ben_rows = [replay([(e, False) for e in events], runtime) for events in bounded_events]
    silent_active = [s for s, events in zip(eligible, bounded_events) if s['category'] != 'idle' and not events]
    syn_rows = [(s, replay([(o['event'], o['canary']) for o in s['observations']], runtime)) for s in synthetic['sessions']]
    elapsed, cpu_ns = time.perf_counter_ns()-wall, time.process_time_ns()-cpu
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    duration = sum(s['monitoring_seconds'] for s in eligible)
    groups = {}
    for label in ('constructed_suspicious', 'benign_confounder'):
        groups[f'{label}_all'] = aggregate([r for s, r in syn_rows if s['label'] == label], 0)
        for canary in (False, True):
            selected = [r for s, r in syn_rows if s['label'] == label and s['canary_metadata_present'] is canary]
            groups[f'{label}_{"positive_canary" if canary else "no_canary_metadata"}'] = aggregate(selected, 0)
    category = {}
    for name in sorted({s['category'] for s in eligible}):
        selected = [r for s, r in zip(eligible, ben_rows) if s['category'] == name]
        seconds = sum(s['monitoring_seconds'] for s in eligible if s['category'] == name)
        category[name] = aggregate(selected, seconds, rate_valid=not any(s['category'] == name for s in silent_active))
    all_times = [n for r in ben_rows + [r for _, r in syn_rows] for n in r['shared_pass_ns']]
    details = {}
    anomalies = {}
    for session, row in zip(eligible, ben_rows):
        category_details = details.setdefault(session['category'], {})
        for name, signal in row['signal_details'].items():
            if name not in category_details:
                category_details[name] = dict(signal)
            else:
                current = category_details[name]
                current['count'] += signal['count']
                current['min'] = min(current['min'], signal['min'])
                current['max'] = max(current['max'], signal['max'])
        category_anomalies = anomalies.setdefault(session['category'], {})
        for name, feature in row['anomaly_features'].items():
            if name not in category_anomalies:
                category_anomalies[name] = dict(feature)
            else:
                current = category_anomalies[name]
                current['count'] += feature['count']
                current['min'] = min(current['min'], feature['min'])
                current['max'] = max(current['max'], feature['max'])
    result = {'schema_version':1, 'freeze_sha256':freeze_hash, 'benign_sha256':sha256(benign_bytes).hexdigest(),
        'synthetic_sha256':sha256(synthetic_bytes).hexdigest(), 'review':review,
        'collection_summary':collection_summary,
        'benign':{'sessions_collected':len(benign), 'eligible':len(eligible), 'excluded':len(benign)-len(eligible),
                  'monitoring_seconds':duration, 'event_count':sum(len(events) for events in bounded_events),
                  'excluded_outside_observation_interval':edge_events,
                  'active_zero_event_sessions':len(silent_active),
                  'active_zero_event_seconds':sum(s['monitoring_seconds'] for s in silent_active),
                  'metrics':aggregate(ben_rows,duration,rate_valid=not silent_active), 'by_category':category,
                  'rule_signal_details_by_category':details,
                  'anomaly_feature_ranges_by_category':anomalies,
                  'rule_signal_alert_windows':dict(sum((Counter(r['signal_windows']) for r in ben_rows), Counter()))},
        'synthetic':{'sessions':len(syn_rows),'groups':groups},
        'shared_replay_profile':{'wall_seconds':elapsed/1e9, 'process_cpu_seconds':cpu_ns/1e9,
          'tracemalloc_peak_bytes':peak,'assessments':len(all_times),
          'shared_pass_mean_us':sum(all_times)/len(all_times)/1000 if all_times else None,
          'shared_pass_max_us':max(all_times)/1000 if all_times else None,
          'note':'Shared four-way pass with tracemalloc; not per-detector cost or process RSS.'},
        'limitations':['synthetic metadata is not malware or an attack','unknown upstream event loss',
          'session proportions use complete-case assessed sessions; missingness may bias results; idle sessions without events have no assessments',
          'latencies are event-relative and only reported for alerted assessed sessions',
          'overlapping windows are not independent','rule-only remains operational default']}
    allowed=(Path(os.environ['LOCALAPPDATA'])/'AegisFS').resolve(strict=True)
    if args.output.resolve(strict=False).parent != allowed:
        raise ValueError('output must be directly under local AegisFS runtime')
    with args.output.open('x',encoding='utf-8',newline='\n') as f:
        json.dump(result,f,indent=2,allow_nan=False); f.write('\n')
    print(json.dumps({'output':str(args.output),'eligible':len(eligible),'seconds':duration,'synthetic_sessions':len(syn_rows)},allow_nan=False))

if __name__ == '__main__':
    main()
