import json
import uuid

import numpy as np
import pytest

from backend.app.core.ml import (FEATURE_NAMES, MLVector, ModelRuntime, Session, load_model,
                                 save_model, train_model, validate_splits)


def session(i, count=8):
    observations = []
    for j in range(count):
        v = (float(i+j), i+j, j, 0, 0, i+j, 0., 0., 10., 0., 0., 0., 0., 0., 0.)
        observations.append(MLVector(v))
    return Session(str(uuid.UUID(int=i+1)), 'fixture', '2026-01-01T00:00:00+00:00', 'test', 1,
                   {'window': 10, 'processing_failures': 0, 'queue_overflow_count': 0}, count, 0, {'content': False}, 'deterministic fixture', 'benign', tuple(observations))


def test_score_matches_sklearn_with_nonuniform_leaves():
    train = [session(i) for i in range(4)]
    valid = [session(i) for i in range(4, 6)]
    model, sklearn_model = train_model(train, valid, dataset_id='fixture', n_estimators=16)
    vectors = [v for s in train + valid for v in s.observations]
    expected = sklearn_model.score_samples(np.asarray([v.values for v in vectors]))
    actual = [ModelRuntime(model).assess_vector(v).score for v in vectors]
    assert np.allclose(actual, expected, rtol=1e-12, atol=1e-12)
    assert any(len(set(t['samples'])) > 2 for t in model.data['trees'])
    assert [x < model.data['threshold'] for x in actual] == [x < model.data['threshold'] for x in expected]


def test_artifact_integrity_and_trust(tmp_path):
    model, _ = train_model([session(i) for i in range(3)], [session(i) for i in range(3, 5)], dataset_id='x')
    with pytest.raises(ValueError): save_model(model, tmp_path)
    path = save_model(model, tmp_path, trusted_local=True)
    assert load_model(tmp_path, model.data['model_id'], trusted_local=True).data == model.data
    with pytest.raises(ValueError): load_model(tmp_path, model.data['model_id'])
    obj = json.loads(path.read_text())
    obj['model']['threshold'] = -0.2
    path.write_text(json.dumps(obj))
    with pytest.raises(ValueError): load_model(tmp_path, model.data['model_id'], trusted_local=True)
    with pytest.raises(ValueError): load_model(tmp_path, '../evil', trusted_local=True)
    with pytest.raises(FileNotFoundError): load_model(tmp_path, str(uuid.uuid4()), trusted_local=True)


def test_validation_and_fallback():
    a = session(1)
    with pytest.raises(ValueError): validate_splits([a], [a])
    with pytest.raises(ValueError): train_model([a], [session(2)], dataset_id='x')
    with pytest.raises(ValueError): MLVector((float('nan'),) * len(FEATURE_NAMES))
    assert ModelRuntime().assess(None).state == 'model_unavailable'


def test_artifact_rejects_compatible_hash_with_bad_schema_dependency_and_topology(tmp_path):
    import hashlib
    model, _ = train_model([session(i) for i in range(3)], [session(i) for i in range(3, 5)], dataset_id='x')
    path = save_model(model, tmp_path, trusted_local=True)
    original = json.loads(path.read_text())
    for mutate in (
        lambda m: m.update(feature_schema_version=7),
        lambda m: m['dependencies'].update(numpy='0.0'),
        lambda m: m['trees'][0]['left'].__setitem__(0, 0),
    ):
        obj = json.loads(json.dumps(original))
        mutate(obj['model'])
        canonical = json.dumps(obj['model'], sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
        obj['sha256'] = hashlib.sha256(canonical).hexdigest()
        path.write_text(json.dumps(obj))
        with pytest.raises(ValueError): load_model(tmp_path, model.data['model_id'], trusted_local=True)


def test_reproducible_scores_and_threshold():
    train, valid = [session(i) for i in range(3)], [session(i) for i in range(3, 5)]
    first, _ = train_model(train, valid, dataset_id='x', seed=17)
    second, _ = train_model(train, valid, dataset_id='x', seed=17)
    assert first.data['trees'] == second.data['trees']
    assert first.data['threshold'] == second.data['threshold']


def test_duplicate_provenance_and_runtime_topology_rejected():
    from dataclasses import replace
    from backend.app.core.ml import TrainedModel
    a = session(1)
    with pytest.raises(ValueError, match='duplicate session content'):
        validate_splits([a], [replace(a, session_id=str(uuid.uuid4()))])
    with pytest.raises(ValueError, match='conflicting'):
        validate_splits([a], [replace(a, category='changed')])
    model, _ = train_model([session(i) for i in range(3)], [session(i) for i in range(3, 5)], dataset_id='x')
    data = json.loads(json.dumps(model.data))
    data['trees'][0]['left'][0] = 0
    with pytest.raises(ValueError): ModelRuntime(TrainedModel(data))


def test_linked_artifact_rejected_when_symlink_supported(tmp_path):
    model, _ = train_model([session(i) for i in range(3)], [session(i) for i in range(3, 5)], dataset_id='x')
    original_dir = tmp_path / 'original'
    original_dir.mkdir()
    target = save_model(model, original_dir, trusted_local=True)
    link = tmp_path / target.name
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip('symlink privilege unavailable')
    with pytest.raises(ValueError): load_model(tmp_path, model.data['model_id'], trusted_local=True)
