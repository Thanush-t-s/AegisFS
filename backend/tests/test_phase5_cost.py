from types import SimpleNamespace
from hashlib import sha256
import json

import pytest

from backend.tests.benchmark_phase5_cost import POLICIES, final_inputs, measure, replay
from backend.tests.detection_evaluation_fixtures import session


def test_same_observations_and_model_work_by_policy():
    _, events, canaries = session('development', 0)
    observations = [[(event, i in canaries) for i, event in enumerate(events)]]

    class Runtime:
        calls = 0

        def assess(self, features):
            self.calls += 1
            return SimpleNamespace(state='inlier_observed', score=0, threshold=-1)

    runtime = Runtime()
    for policy in POLICIES:
        assert replay(policy, observations, runtime) == len(events)
    assert runtime.calls == 2 * len(events)
    report = measure(observations, runtime, repetitions=1)
    assert all(row['observations_per_pass'] == len(events) for row in report.values())
    assert all(len(row['wall_ns_per_pass']) == 1 for row in report.values())


def test_rejects_invalid_or_unavailable_input():
    _, events, _ = session('development', 0)
    runtime = SimpleNamespace(assess=lambda _: SimpleNamespace(state='model_unavailable'))
    with pytest.raises(ValueError, match='unknown policy'):
        replay('other', [], runtime)
    with pytest.raises(ValueError, match='unordered'):
        replay('rules', [[(events[1], False), (events[0], False)]], runtime)
    with pytest.raises(ValueError, match='unavailable'):
        replay('isolation_forest', [[(events[0], False)]], runtime)
    with pytest.raises(ValueError, match='nonempty'):
        measure([], runtime)


def test_final_inputs_review_and_eligibility(tmp_path, monkeypatch):
    _, events, _ = session('development', 0)
    freeze, benign, synthetic, review = [tmp_path / name for name in ('freeze', 'benign', 'synthetic', 'review')]
    freeze.write_text('{}', encoding='utf-8')
    item = {'eligible': True, 'started_at': events[0].observed_at.isoformat(),
            'ended_at': events[0].observed_at.isoformat(),
            'events': [e.model_dump(mode='json') for e in events[:2]]}
    excluded = dict(item, eligible=False)
    benign.write_text('\n'.join(json.dumps(row) for row in (item, excluded)), encoding='utf-8')
    payload = {'schema_version': 1, 'sessions': [{'session_id': str(events[0].session_id),
        'onset_elapsed_ns': 0, 'observations': [{'event': events[0].model_dump(mode='json'), 'canary': None}]}]}
    synthetic.write_text(json.dumps(payload), encoding='utf-8')
    review.write_text(json.dumps({'approved': True, 'dataset_sha256': sha256(synthetic.read_bytes()).hexdigest(),
                                  'freeze_sha256': sha256(freeze.read_bytes()).hexdigest()}), encoding='utf-8')
    monkeypatch.setattr('backend.tests.benchmark_phase5_cost.summarize', lambda *_: {'eligible_sessions': 1})
    groups, provenance = final_inputs(benign, synthetic, freeze, review)
    assert len(groups['real_benign']) == len(groups['inert_synthetic']) == 1
    assert len(groups['real_benign'][0]) == 1
    assert provenance['excluded_outside_observation_interval'] == 1
    assert groups['inert_synthetic'][0][0][1] is None
    review.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='review'):
        final_inputs(benign, synthetic, freeze, review)
