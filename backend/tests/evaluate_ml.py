"""Train/freeze on preassigned sessions, then evaluate held-out observations.

Run: python -m backend.tests.evaluate_ml DATASET.json OUTPUT_DIRECTORY
OUTPUT_DIRECTORY must be a new local runtime directory. Suspicious sessions are
data-only synthetic fixtures and cannot estimate real-world detection accuracy.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
from time import perf_counter, perf_counter_ns, process_time
from types import SimpleNamespace

from backend.app.core.detection import DetectionEngine
from backend.app.core.hybrid import assess_hybrid
from backend.app.core.ml import MLVector, Session, ModelRuntime, save_model, train_model, validate_splits, vectorize
from backend.tests.detection_evaluation_fixtures import SESSIONS, session as synthetic_session
from backend.tests.ml_evaluation_metrics import summarize

STRATEGIES = ('rule_only', 'rule_or_anomaly', 'rule_and_anomaly')
DETECTORS = ('baseline', 'rules', 'isolation_forest', 'hybrid')


def as_session(s):
    loss = s['known_event_loss']
    if loss['dropped'] or loss['processing_failures']:
        raise ValueError('known collection loss')
    return Session(session_id=s['session_id'], category=s['category'], collected_at=s['collected_at'],
        platform=s['platform'], schema_version=s['schema_version'],
        monitoring_config={**s['monitoring_config'], 'processing_failures': loss['processing_failures'],
                           'queue_overflow_count': loss['dropped'], 'queue_high_water': 'unknown'},
        observation_count=s['observation_count'], known_event_loss=0,
        evidence_availability=s['evidence_availability'], generation_method=s['generation_method'],
        label=s['label'], observations=tuple(MLVector(tuple(o['values'])) for o in s['observations']))


def run_rows(rows, duration, runtime, strategy):
    assessed = []
    for row in rows:
        vector = MLVector(tuple(row['values']))
        ml = runtime.assess_vector(vector)
        a = SimpleNamespace(severity='medium' if row['rule_alert'] else 'low',
            quality='unavailable', evidence_completeness='partial', limitations=())
        hybrid = assess_hybrid(SimpleNamespace(assessment=a), ml, strategy)
        assessed.append({'baseline': row['baseline_alert'], 'rules': row['rule_alert'],
            'isolation_forest': ml.state == 'anomaly_observed', 'hybrid': hybrid.alerted,
            'elapsed_seconds': row['elapsed_seconds']})
    return {'monitoring_seconds': duration, 'assessments': assessed}


def synthetic(split, runtime, strategy):
    output = []
    for i in range(len(SESSIONS[split])):
        label, events, canaries = synthetic_session(split, i)
        if label != 'synthetic_suspicious':
            continue
        engine, rows = DetectionEngine(), []
        for index, event in enumerate(events):
            result = engine.consume(event, canary=index in canaries, assessed_at=event.observed_at)
            rows.append({'values': list(vectorize(result.features_short).values),
                'baseline_alert': result.baseline.alerted,
                'rule_alert': result.assessment.severity in ('medium', 'high', 'critical'),
                'elapsed_seconds': event.elapsed_ns / 1e9})
        output.append(run_rows(rows, max(e.elapsed_ns for e in events) / 1e9, runtime, strategy))
    return output


def main(dataset_path, output_dir, mode='all'):
    if mode not in ('all', 'freeze'):
        raise ValueError('mode must be all or freeze')
    path = Path(dataset_path)
    raw = path.read_bytes()
    dataset = json.loads(raw)
    output = Path(output_dir)
    allowed = (Path(__import__('os').environ['LOCALAPPDATA']) / 'AegisFS').resolve(strict=True)
    if output.resolve(strict=False).parent != allowed:
        raise ValueError('output must be a new directory under local AegisFS runtime')
    output.mkdir()
    by_split = {name: [s for s in dataset['sessions'] if s['split'] == name]
                for name in ('train', 'validation', 'test', 'generalization')}
    converted = {name: [as_session(s) for s in values] for name, values in by_split.items()}
    validate_splits(*(converted[name] for name in by_split))
    started, cpu = perf_counter(), process_time()
    model, _ = train_model(converted['train'], converted['validation'], dataset_id=dataset['dataset_id'])
    training_seconds, training_cpu = perf_counter() - started, process_time() - cpu
    artifact = save_model(model, output, trusted_local=True)
    runtime = ModelRuntime(model)
    validation = {}
    for strategy in STRATEGIES:
        benign = [run_rows(s['observations'], s['monitoring_seconds'], runtime, strategy) for s in by_split['validation']]
        suspicious = synthetic('development', runtime, strategy)
        validation[strategy] = {'benign': summarize(benign, 'hybrid'),
                                'synthetic_suspicious': summarize(suspicious, 'hybrid')}
    # Minimize missed constructed sessions first, then benign alerted sessions;
    # rule-only wins an exact tie. This predeclared criterion is not an optimum claim.
    selected = min(STRATEGIES, key=lambda name: (
        validation[name]['synthetic_suspicious']['missed_sessions'],
        validation[name]['benign']['sessions_with_alert'], STRATEGIES.index(name)))
    frozen = {'dataset_sha256': hashlib.sha256(raw).hexdigest(), 'dataset_id': dataset['dataset_id'],
        'model_id': model.data['model_id'], 'threshold': model.data['threshold'],
        'selected_strategy': selected, 'validation_candidates': validation,
        'selection': 'minimize validation synthetic misses, then benign alerted sessions, then rule-only tie break',
        'model_hyperparameters': model.data['hyperparameters'],
        'candidate_validation': model.data.get('candidate_validation'),
        'training_seconds': training_seconds, 'training_process_cpu_seconds': training_cpu,
        'artifact_bytes': artifact.stat().st_size}
    (output / 'frozen.json').write_text(json.dumps(frozen, indent=2), encoding='utf-8')
    if mode == 'freeze':
        print(json.dumps(frozen, indent=2))
        return
    # Held-out scoring begins only after the model and fusion choice are frozen.
    heldout = [run_rows(s['observations'], s['monitoring_seconds'], runtime, selected) for s in by_split['test']]
    unseen = [run_rows(s['observations'], s['monitoring_seconds'], runtime, selected) for s in by_split['generalization']]
    constructed = synthetic('held_out', runtime, selected)
    counts = Counter(tuple(o['values']) for s in dataset['sessions'] for o in s['observations'])
    result = {'freeze': frozen, 'training_seconds': training_seconds, 'training_process_cpu_seconds': training_cpu,
        'artifact_bytes': artifact.stat().st_size, 'model_hyperparameters': model.data['hyperparameters'],
        'split_session_counts': {name: len(values) for name, values in by_split.items()},
        'split_observation_counts': {name: sum(s['observation_count'] for s in values) for name, values in by_split.items()},
        'identical_vector_occurrences_beyond_first': sum(n - 1 for n in counts.values()),
        'duplicate_vector_note': 'Equal aggregate vectors can arise naturally; they are not proof of duplicated sessions.',
        'heldout_benign': {d: summarize(heldout, d) for d in DETECTORS},
        'unseen_benign_development_workload': {d: summarize(unseen, d) for d in DETECTORS},
        'heldout_synthetic_suspicious_data_only': {d: summarize(constructed, d) for d in DETECTORS}}
    (output / 'results.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='utf-8')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    import sys
    main(*sys.argv[1:])
