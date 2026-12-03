"""Detector cost protocol; final inputs require explicit collection completion.

By default each policy replays the same Phase 2A development observations,
with a fresh engine per session. Baseline and rules both execute the complete
shared engine. IF includes that engine, feature conversion and inference; hybrid
adds fusion. Paths are opaque metadata and are never opened. Timed passes and
tracemalloc passes are separate. RSS is a start/end sample, not a peak or an
isolated allocation. Results are exploratory and are not detection metrics.

Run: python -m backend.tests.benchmark_phase5_cost
"""
import argparse
from dataclasses import asdict
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import statistics
import time
import tracemalloc

import psutil

from backend.app.core.detection import DetectionConfig, DetectionEngine
from backend.app.core.hybrid import assess_hybrid
from backend.app.core.ml import FEATURE_NAMES
from backend.app.models import FileEvent, MonitoringStatus
from backend.app.server import load_original_model, MODEL_ID, MODEL_SHA256
from backend.tests.detection_evaluation_fixtures import session
from backend.tests.summarize_phase5_benign import summarize

POLICIES = ('baseline', 'rules', 'isolation_forest', 'hybrid')
FREEZE = Path('benchmarks/phase5/freeze.json')


def final_inputs(benign_path, synthetic_path, freeze_path, review_path):
    """Validate provenance and prepare identical eligible, interval-bounded inputs."""
    freeze_hash = sha256(freeze_path.read_bytes()).hexdigest()
    benign_bytes = benign_path.read_bytes()
    summary = summarize(benign_path, freeze_path)
    if benign_path.read_bytes() != benign_bytes:
        raise ValueError('benign collection changed during validation')
    records = [json.loads(line) for line in benign_bytes.splitlines() if line.strip()]
    if not records:
        raise ValueError('empty benign collection')
    benign = []
    excluded_edges = 0
    for record in records:
        if record['eligible'] is not True:
            continue
        started, ended = (datetime.fromisoformat(record[key]) for key in ('started_at', 'ended_at'))
        events = [FileEvent.model_validate(raw) for raw in record['events']]
        bounded = [(event, False) for event in events if started <= event.observed_at <= ended]
        excluded_edges += len(events) - len(bounded)
        benign.append(bounded)
    raw_synthetic = synthetic_path.read_bytes()
    review_bytes = review_path.read_bytes()
    review = json.loads(review_bytes)
    if (review.get('approved') is not True or review.get('dataset_sha256') != sha256(raw_synthetic).hexdigest()
            or review.get('freeze_sha256') != freeze_hash):
        raise ValueError('review does not match frozen data')
    data = json.loads(raw_synthetic)
    if data.get('schema_version') != 1 or not data.get('sessions'):
        raise ValueError('invalid synthetic data')
    synthetic = []
    for item in data['sessions']:
        if item.get('onset_elapsed_ns') != 0 or not item.get('observations'):
            raise ValueError('invalid synthetic session')
        observations = []
        for row in item['observations']:
            if row['canary'] is not None and type(row['canary']) is not bool:
                raise ValueError('invalid canary metadata')
            event = FileEvent.model_validate(row['event'])
            if str(event.session_id) != item['session_id']:
                raise ValueError('synthetic session mismatch')
            observations.append((event, row['canary']))
        synthetic.append(observations)
    return {'real_benign': benign, 'inert_synthetic': synthetic}, {
        'benign_sha256': sha256(benign_bytes).hexdigest(),
        'synthetic_sha256': sha256(raw_synthetic).hexdigest(),
        'review_sha256': sha256(review_bytes).hexdigest(),
        'benign_summary': summary, 'excluded_outside_observation_interval': excluded_edges}


def validate_freeze(frozen, runtime):
    if frozen['detection'] != json.loads(json.dumps(asdict(DetectionConfig()))):
        raise ValueError('configuration differs from freeze')
    if runtime.model_state != 'model_ready':
        raise ValueError('pinned original model unavailable')
    expected, data = frozen['model'], runtime.model.data
    if (expected['model_id'] != MODEL_ID or expected['payload_sha256'] != MODEL_SHA256
        or expected['version'] != data['model_version']
        or expected['threshold'] != data['threshold']
        or expected['trees'] != len(data['trees'])
        or expected['feature_names'] != list(FEATURE_NAMES)
        or frozen['experimental_hybrid'] != 'rule_and_anomaly'):
        raise ValueError('model or hybrid differs from freeze')


def replay(policy, sessions, runtime):
    if policy not in POLICIES:
        raise ValueError('unknown policy')
    count = 0
    for observations in sessions:
        engine = DetectionEngine(DetectionConfig())
        health = MonitoringStatus(state='running', registered_roots=1, events_received=0,
            events_accepted=0, events_persisted=0, dropped_events=0, processing_failures=0,
            queue_depth=0, queue_capacity=1024)
        previous = -1
        for event, canary in observations:
            if event.elapsed_ns < previous:
                raise ValueError('unordered event times')
            previous = event.elapsed_ns
            result = engine.consume(event, canary=canary, health=health, assessed_at=event.observed_at)
            if policy in ('isolation_forest', 'hybrid'):
                ml = runtime.assess(result.features_short)
                if ml.state not in ('inlier_observed', 'anomaly_observed'):
                    raise ValueError('inference unavailable')
                if policy == 'hybrid':
                    assess_hybrid(result, ml, 'rule_and_anomaly')
            count += 1
    return count


def measure(sessions, runtime, repetitions=10):
    if repetitions < 1 or not sessions or not any(sessions):
        raise ValueError('nonempty observations and repetitions required')
    process = psutil.Process()
    results = {}
    # Rotate order to reduce systematic order bias. No alert or model scores are recorded.
    timings = {name: [] for name in POLICIES}
    for iteration in range(repetitions):
        order = POLICIES[iteration % len(POLICIES):] + POLICIES[:iteration % len(POLICIES)]
        for name in order:
            wall, cpu = time.perf_counter_ns(), time.process_time_ns()
            count = replay(name, sessions, runtime)
            timings[name].append((time.perf_counter_ns() - wall, time.process_time_ns() - cpu, count))
    for name in POLICIES:
        before = process.memory_info().rss
        tracemalloc.start()
        try:
            count = replay(name, sessions, runtime)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        after = process.memory_info().rss
        rows = timings[name]
        results[name] = {'observations_per_pass': count, 'passes': repetitions,
            'wall_ns_per_pass': [r[0] for r in rows], 'cpu_ns_per_pass': [r[1] for r in rows],
            'wall_mean_ns_per_observation': statistics.mean(r[0] for r in rows) / count,
            'cpu_mean_ns_per_observation': statistics.mean(r[1] for r in rows) / count,
            'python_traced_peak_bytes_separate_pass': peak,
            'process_rss_before_bytes': before, 'process_rss_after_bytes': after}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--benign', type=Path)
    parser.add_argument('--synthetic', type=Path)
    parser.add_argument('--review', type=Path)
    parser.add_argument('--freeze', type=Path, default=FREEZE)
    parser.add_argument('--collection-complete', action='store_true',
                        help='confirm the benign collection is complete before processing final inputs')
    parser.add_argument('--repetitions', type=int, default=10, choices=range(1, 101), metavar='1..100')
    args = parser.parse_args()
    supplied = (args.benign, args.synthetic, args.review)
    if any(supplied) and (not all(supplied) or not args.collection_complete):
        parser.error('final mode requires --benign, --synthetic, --review and --collection-complete')
    if args.collection_complete and not all(supplied):
        parser.error('--collection-complete requires all final inputs')
    frozen_bytes = args.freeze.read_bytes()
    frozen = json.loads(frozen_bytes)
    if all(supplied):
        groups, provenance = final_inputs(args.benign, args.synthetic, args.freeze, args.review)
        if args.freeze.read_bytes() != frozen_bytes:
            raise ValueError('freeze changed during validation')
        input_description = 'completed real benign collection and reviewed inert synthetic metadata'
    else:
        sessions = []
        for index in range(2):
            _, events, canaries = session('development', index)
            sessions.append([(event, i in canaries) for i, event in enumerate(events)])
        groups, provenance = {'development': sessions}, {}
        input_description = 'Phase 2A development fixture only'
    directory = Path(os.environ['LOCALAPPDATA']) / 'AegisFS' / 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'
    runtime = load_original_model(directory)
    validate_freeze(frozen, runtime)
    results = {name: {'sessions': len(sessions), 'results': measure(sessions, runtime, args.repetitions)}
               for name, sessions in groups.items()}
    print(json.dumps({'schema_version': 1, 'input': input_description, 'provenance': provenance,
        'freeze_sha256': sha256(frozen_bytes).hexdigest(), 'model_sha256': MODEL_SHA256,
        'python': platform.python_version(), 'platform': platform.platform(),
        'results': results, 'limitations': [
            'Cost measurement only; detector outcomes and scores are not reported. Synthetic metadata is not an attack.',
            'Baseline and rules both execute the shared engine; neither is an isolated baseline cost.',
            'IF includes shared engine; hybrid includes engine, inference and fusion.',
            'Timings include replay and instrumentation overhead, exclude model loading, and are not live monitoring latency.',
            'Short passes can be below the process CPU clock accounting granularity; individual CPU samples may be zero or quantized.',
            'Tracemalloc measures Python allocations in a separate pass, not process RSS; RSS is sampled only before and after, not peak or policy-isolated.',
            'Sequential same-process measurements can be affected by cache, allocator and scheduling effects.']}, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
