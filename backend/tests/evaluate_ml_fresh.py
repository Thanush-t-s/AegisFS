"""Evaluate a frozen model on independently collected fresh benign sessions."""
import hashlib
import json
from pathlib import Path
import sys

from backend.app.core.ml import ModelRuntime, load_model, validate_splits
from backend.tests.evaluate_ml import as_session, DETECTORS, run_rows, synthetic
from backend.tests.ml_evaluation_metrics import summarize


def main(freeze_dir, training_dataset, fresh_dataset):
    directory = Path(freeze_dir)
    frozen = json.loads((directory / 'frozen.json').read_text(encoding='utf-8'))
    training_raw = Path(training_dataset).read_bytes()
    if hashlib.sha256(training_raw).hexdigest() != frozen['dataset_sha256']:
        raise ValueError('training manifest does not match freeze')
    training = json.loads(training_raw)
    fresh_raw = Path(fresh_dataset).read_bytes()
    fresh = json.loads(fresh_raw)
    if not fresh['sessions'] or any(s['split'] != 'test' for s in fresh['sessions']):
        raise ValueError('fresh dataset must contain test sessions only')
    validate_splits([as_session(s) for s in training['sessions']], [as_session(s) for s in fresh['sessions']])
    model = load_model(directory, frozen['model_id'], trusted_local=True)
    if model.data['threshold'] != frozen['threshold']:
        raise ValueError('model threshold differs from freeze')
    runtime = ModelRuntime(model)
    strategy = frozen['selected_strategy']
    sessions = [run_rows(s['observations'], s['monitoring_seconds'], runtime, strategy)
                for s in fresh['sessions']]
    constructed = synthetic('held_out', runtime, strategy)
    result = {'fresh_dataset_sha256': hashlib.sha256(fresh_raw).hexdigest(),
        'fresh_dataset_id': fresh['dataset_id'], 'model_id': frozen['model_id'], 'strategy': strategy,
        'fresh_benign': {d: summarize(sessions, d) for d in DETECTORS},
        'previously_seen_synthetic_suspicious': {d: summarize(constructed, d) for d in DETECTORS}}
    with (directory / 'fresh_results.json').open('x', encoding='utf-8') as f:
        json.dump(result, f, indent=2, allow_nan=False)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main(*sys.argv[1:])
