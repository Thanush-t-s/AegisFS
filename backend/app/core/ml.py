"""Phase 2B observational Isolation Forest contracts and JSON-only artifacts.

No event paths are opened. Artifact trust requires a caller-controlled directory;
SHA-256 detects corruption, not an attacker who can replace both bytes and hash.
"""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import stat
import uuid

from backend.app.core.detection import Features

SCHEMA_VERSION = 1
FEATURE_NAMES = ("event_rate", "create_count", "modify_count", "delete_count", "move_count",
                 "unique_paths", "directory_proportion", "unknown_proportion", "duration_seconds",
                 "canary_events", "canary_available", "mean_entropy", "entropy_available",
                 "signature_mismatches", "signature_available")
MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
MAX_TREES = 128
MAX_NODES = 1023
MAX_DEPTH = 32
MAX_OBSERVATIONS = 100000


@dataclass(frozen=True)
class MLVector:
    values: tuple[float, ...]

    def __post_init__(self):
        if len(self.values) != len(FEATURE_NAMES) or any(
            isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x < 0
            for x in self.values):
            raise ValueError("invalid ML vector")
        if any(self.values[i] > 1 for i in (6, 7, 10, 12, 14)) or any(
            self.values[i] not in (0, 1) for i in (10, 12, 14)) or self.values[11] > 8:
            raise ValueError("invalid proportion or evidence")
        if self.values[8] <= 0:
            raise ValueError("invalid duration")
        if (not self.values[10] and self.values[9]) or (not self.values[12] and self.values[11]) or (not self.values[14] and self.values[13]):
            raise ValueError("unavailable evidence cannot have a value")


def vectorize(features: Features) -> MLVector:
    if not isinstance(features, Features) or features.schema_version != SCHEMA_VERSION:
        raise ValueError("unsupported feature schema")
    f = features
    counts = (f.file_events, f.create_count, f.modify_count, f.delete_count, f.move_count,
              f.unique_paths, f.directory_events, f.unknown_events, f.canary_events,
              f.canary_missing, f.entropy_count, f.entropy_missing, f.signature_count,
              f.signature_mismatches, f.signature_missing)
    if any(isinstance(x, bool) or not isinstance(x, int) or x < 0 for x in counts):
        raise ValueError("invalid counts")
    total = f.file_events + f.directory_events + f.unknown_events
    if (sum(counts[1:5]) != f.file_events or f.canary_events > total or f.canary_missing > total or
        f.entropy_count + f.entropy_missing != f.file_events or
        f.signature_count + f.signature_missing != f.file_events or
        f.signature_mismatches > f.signature_count or (f.mean_entropy is None) != (f.entropy_count == 0)):
        raise ValueError("inconsistent counts or evidence")
    # Evidence is only considered available if the entire relevant window was observed.
    canary_ok = total > 0 and f.canary_missing == 0
    entropy_ok = f.file_events > 0 and f.entropy_missing == 0
    signature_ok = f.file_events > 0 and f.signature_missing == 0
    return MLVector((f.event_rate, f.create_count, f.modify_count, f.delete_count, f.move_count,
        f.unique_paths, f.directory_events / total if total else 0., f.unknown_events / total if total else 0.,
        f.duration_seconds, f.canary_events if canary_ok else 0., float(canary_ok),
        f.mean_entropy if entropy_ok else 0., float(entropy_ok),
        f.signature_mismatches if signature_ok else 0., float(signature_ok)))


@dataclass(frozen=True)
class Session:
    session_id: str
    category: str
    collected_at: str
    platform: str
    schema_version: int
    monitoring_config: dict
    observation_count: int
    known_event_loss: int
    evidence_availability: dict
    generation_method: str
    label: str
    observations: tuple[MLVector, ...]

    def __post_init__(self):
        try:
            uuid.UUID(self.session_id)
            dt = datetime.fromisoformat(self.collected_at.replace('Z', '+00:00'))
            if dt.tzinfo is None or dt.utcoffset() is None: raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise ValueError("invalid session provenance") from None
        if (self.schema_version != SCHEMA_VERSION or self.label != 'benign' or
            not all(isinstance(x, str) and x.strip() for x in (self.category, self.platform, self.generation_method)) or
            not isinstance(self.monitoring_config, dict) or
            type(self.monitoring_config.get('processing_failures')) is not int or
            self.monitoring_config['processing_failures'] != 0 or
            type(self.monitoring_config.get('queue_overflow_count')) is not int or
            self.monitoring_config['queue_overflow_count'] != 0 or
            not isinstance(self.evidence_availability, dict) or not self.evidence_availability or
            type(self.known_event_loss) is not int or self.known_event_loss != 0 or
            not isinstance(self.observation_count, int) or self.observation_count < len(self.observations) or
            not self.observations or len(self.observations) > MAX_OBSERVATIONS or
            not all(isinstance(x, MLVector) for x in self.observations)):
            raise ValueError("ineligible session")


def validate_splits(*splits):
    seen = {}
    provenance = {}
    for split in splits:
        for session in split:
            if not isinstance(session, Session):
                raise ValueError('invalid session')
            if session.session_id in seen:
                kind = 'duplicate' if session == seen[session.session_id] else 'conflicting'
                raise ValueError(f'{kind} session identity or split overlap')
            seen[session.session_id] = session
            key = (session.collected_at, session.category, session.generation_method,
                   tuple(v.values for v in session.observations))
            if key in provenance:
                raise ValueError('duplicate session content and provenance under different IDs')
            provenance[key] = session.session_id


def _average_path(n):
    if n <= 1: return 0.0
    if n == 2: return 1.0
    return 2.0 * (math.log(n - 1.0) + 0.5772156649015329) - 2.0 * (n - 1.0) / n


def _score(model, vector):
    depths = 0.0
    for tree in model['trees']:
        node = 0
        steps = 0
        while tree['left'][node] != -1:
            steps += 1
            if steps > MAX_DEPTH: raise ValueError('tree traversal bound exceeded')
            value = struct.unpack("f", struct.pack("f", vector.values[tree["feature"][node]]))[0]
            node = tree['left'][node] if value <= tree['threshold'][node] else tree['right'][node]
            depths += 1
        depths += _average_path(tree['samples'][node])
    denominator = len(model['trees']) * _average_path(model['max_samples'])
    return -(2.0 ** (-depths / denominator)) if denominator else -0.5


def train_model(train_sessions, validation_sessions, *, dataset_id, seed=42, n_estimators=None):
    """Train on benign sessions and choose a fifth-percentile session-minimum threshold."""
    import numpy as np
    import sklearn
    from sklearn.ensemble import IsolationForest
    train_sessions, validation_sessions = tuple(train_sessions), tuple(validation_sessions)
    validate_splits(train_sessions, validation_sessions)
    if len(train_sessions) < 3 or len(validation_sessions) < 2 or not dataset_id:
        raise ValueError("insufficient independent sessions or dataset ID")
    if not isinstance(seed, int) or (n_estimators is not None and (not isinstance(n_estimators, int) or not 1 <= n_estimators <= MAX_TREES)):
        raise ValueError("invalid model configuration")
    rows = [v.values for session in train_sessions for v in session.observations]
    if len(rows) < 4 or len(rows) > MAX_OBSERVATIONS:
        raise ValueError("invalid training observation count")
    candidates = (32, 64) if n_estimators is None else (n_estimators,)
    trained = []
    for candidate in candidates:
        estimator = IsolationForest(n_estimators=candidate, max_samples=min(256, len(rows)),
                                    contamination='auto', random_state=seed, n_jobs=1)
        estimator.fit(np.asarray(rows, dtype=float))
        trees = []
        for est in estimator.estimators_:
            t = est.tree_
            trees.append(dict(left=t.children_left.tolist(), right=t.children_right.tolist(),
                              feature=t.feature.tolist(), threshold=t.threshold.tolist(), samples=t.n_node_samples.tolist()))
        model = dict(format_version=1, feature_schema_version=SCHEMA_VERSION, feature_names=list(FEATURE_NAMES),
                     model_id=str(uuid.uuid4()), model_version='iforest-json-1', trained_at=datetime.now(timezone.utc).isoformat(),
                     dataset_id=str(dataset_id), dependencies={'scikit-learn': sklearn.__version__, 'numpy': np.__version__},
                     hyperparameters={'n_estimators': candidate, 'max_samples': int(estimator.max_samples_), 'seed': seed},
                     training_observations=len(rows), training_sessions=len(train_sessions),
                     validation_sessions=len(validation_sessions), preprocessing='identity; missing evidence zero plus availability indicator',
                     limitations=['benign-only anomaly model; score is not a probability', 'unknown upstream event loss'],
                     max_samples=int(estimator.max_samples_), trees=trees)
        minima = sorted(min(_score(model, v) for v in session.observations) for session in validation_sessions)
        model['threshold'] = minima[math.floor(0.05 * (len(minima) - 1))]
        alerts = sum(score < model['threshold'] for score in minima)
        trained.append((alerts, candidate, model, estimator))
    # Minimize validation-session alerts, breaking ties toward fewer trees.
    _, _, model, estimator = min(trained, key=lambda item: (item[0], item[1]))
    model['candidate_validation'] = [{'n_estimators': n, 'alert_sessions': alerts,
                                     'sessions': len(validation_sessions)}
                                    for alerts, n, _, _ in trained]
    _validate_model(model)
    return TrainedModel(model), estimator


@dataclass(frozen=True)
class TrainedModel:
    data: dict


@dataclass(frozen=True)
class MLAssessment:
    state: str
    score: float | None
    threshold: float | None
    model_version: str | None
    features: tuple[tuple[str, float], ...]
    missing: tuple[str, ...]
    limitations: tuple[str, ...]


class ModelRuntime:
    def __init__(self, model: TrainedModel | None = None):
        if model is not None:
            if not isinstance(model, TrainedModel): raise ValueError('invalid model')
            _validate_model(model.data)
        self.model = model

    @property
    def model_state(self):
        return 'model_ready' if self.model is not None else 'model_unavailable'

    def assess(self, features):
        if self.model is None:
            return MLAssessment('model_unavailable', None, None, None, (), (), ('rule-only fallback',))
        try:
            vector = vectorize(features)
        except (ValueError, TypeError, AttributeError):
            return MLAssessment('inference_unavailable', None, None, None, (), (), ('invalid or incompatible features',))
        try:
            return self.assess_vector(vector)
        except Exception:
            return MLAssessment('inference_failed', None, None, None, (), (), ('inference failed; rule-only fallback',))

    def assess_vector(self, vector):
        if self.model is None:
            return MLAssessment('model_unavailable', None, None, None, (), (), ('rule-only fallback',))
        if not isinstance(vector, MLVector): raise ValueError('invalid vector')
        model = self.model.data
        score = _score(model, vector)
        threshold = model['threshold']
        missing = tuple(name for name, index in (('canary', 10), ('entropy', 12), ('signature', 14)) if not vector.values[index])
        return MLAssessment('anomaly_observed' if score < threshold else 'inlier_observed', score, threshold,
                            model['model_version'], tuple(zip(FEATURE_NAMES, vector.values)), missing,
                            ('anomaly is not a malware probability or proof', 'upstream event loss unknown'))


def _validate_model(model):
    """Validate topology and computational bounds before accepting numerical trees."""
    import numpy as np
    import sklearn
    if (not isinstance(model, dict) or model.get('format_version') != 1 or
        model.get('feature_schema_version') != SCHEMA_VERSION or model.get('feature_names') != list(FEATURE_NAMES) or
        model.get('dependencies') != {'numpy': np.__version__, 'scikit-learn': sklearn.__version__} or
        not isinstance(model.get('dataset_id'), str) or not model['dataset_id'] or
        not isinstance(model.get('model_version'), str) or not model['model_version'] or
        not isinstance(model.get('threshold'), (int, float)) or not math.isfinite(model['threshold']) or
        not -1 <= model['threshold'] <= 0 or
        not isinstance(model.get('max_samples'), int) or not 2 <= model['max_samples'] <= 256):
        raise ValueError('invalid or incompatible model metadata')
    try: uuid.UUID(model['model_id'])
    except (KeyError, ValueError, TypeError, AttributeError): raise ValueError('invalid model identity') from None
    trees = model.get('trees')
    if not isinstance(trees, list) or not 1 <= len(trees) <= MAX_TREES:
        raise ValueError('invalid tree count')
    for tree in trees:
        if not isinstance(tree, dict) or set(tree) != {'left', 'right', 'feature', 'threshold', 'samples'}:
            raise ValueError('invalid tree')
        arrays = list(tree.values())
        if any(not isinstance(a, list) for a in arrays): raise ValueError('invalid arrays')
        n = len(arrays[0])
        if not 1 <= n <= MAX_NODES or any(len(a) != n for a in arrays): raise ValueError('invalid tree size')
        seen, stack = set(), [(0, 0)]
        while stack:
            i, depth = stack.pop()
            if i in seen or not 0 <= i < n or depth > MAX_DEPTH: raise ValueError('invalid tree topology')
            seen.add(i)
            l, r, f, t, s = (tree[k][i] for k in ('left', 'right', 'feature', 'threshold', 'samples'))
            if (any(isinstance(x, bool) or not isinstance(x, int) for x in (l, r, f, s)) or
                not isinstance(t, (int, float)) or isinstance(t, bool) or not math.isfinite(t) or
                not 1 <= s <= model['max_samples']): raise ValueError('invalid node')
            if l == -1 and r == -1:
                if f != -2: raise ValueError('invalid leaf')
            elif not (0 <= l < n and 0 <= r < n and 0 <= f < len(FEATURE_NAMES)):
                raise ValueError('invalid branch')
            else:
                stack.extend(((l, depth + 1), (r, depth + 1)))
        if len(seen) != n: raise ValueError('unreachable nodes')
    return model


def _reject_reparse(path):
    info = path.lstat()
    if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
        raise ValueError('linked or reparse path rejected')
    return info


def _trusted_directory(directory, trusted_local):
    if trusted_local is not True:
        raise ValueError('explicit trusted local directory assertion required')
    path = Path(directory)
    if not path.is_absolute() or not path.is_dir():
        raise ValueError('trusted directory must be an existing absolute directory')
    _reject_reparse(path)
    # This assertion is a trust boundary, not a race-safe sandbox. Same-user
    # replacement and untrusted ancestor directories are outside its scope.
    return path


def save_model(model: TrainedModel, directory, *, trusted_local=False):
    directory = _trusted_directory(directory, trusted_local)
    if not isinstance(model, TrainedModel): raise ValueError('expected locally trained model')
    _validate_model(model.data)
    payload = json.dumps(model.data, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    envelope = json.dumps({'sha256': hashlib.sha256(payload).hexdigest(), 'model': model.data},
                          sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
    if len(envelope) > MAX_ARTIFACT_BYTES: raise ValueError('artifact too large')
    destination = directory / (model.data['model_id'] + '.json')
    # Exclusive creation avoids replacing an existing accepted model.
    with destination.open('xb') as out:
        out.write(envelope)
    return destination


def load_model(directory, model_id, *, trusted_local=False):
    directory = _trusted_directory(directory, trusted_local)
    try:
        parsed = uuid.UUID(str(model_id))
        if str(parsed) != str(model_id): raise ValueError()
    except (ValueError, TypeError, AttributeError): raise ValueError('invalid model ID') from None
    path = directory / (str(parsed) + '.json')
    info = _reject_reparse(path)
    if not stat.S_ISREG(info.st_mode): raise ValueError('artifact must be a regular file')
    with path.open('rb') as f:
        raw = f.read(MAX_ARTIFACT_BYTES + 1)
    if len(raw) > MAX_ARTIFACT_BYTES: raise ValueError('artifact too large')
    try:
        envelope = json.loads(raw)
        if not isinstance(envelope, dict) or set(envelope) != {'sha256', 'model'}: raise ValueError()
        payload = json.dumps(envelope['model'], sort_keys=True, separators=(',', ':'), allow_nan=False).encode('utf-8')
        if not isinstance(envelope['sha256'], str) or not __import__('hmac').compare_digest(
                hashlib.sha256(payload).hexdigest(), envelope['sha256']): raise ValueError()
        model = _validate_model(envelope['model'])
        if model['model_id'] != str(parsed): raise ValueError()
        return TrainedModel(model)
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError, OverflowError):
        raise ValueError('corrupt or incompatible model artifact') from None
