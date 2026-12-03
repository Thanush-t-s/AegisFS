"""Validate frozen inert records without producing detector assessments."""
import hashlib
import json
from collections import Counter
from datetime import timedelta
from pathlib import Path

from backend.app.models import FileEvent

PATH = Path(__file__).parent / 'fixtures' / 'phase5_synthetic_records.json'
SHA256 = '1317db7d9526ac05f32c881283b756644288d6e4b3dd533618204bde0553a7a8'


def test_frozen_phase5_synthetic_records():
    raw = PATH.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SHA256
    data = json.loads(raw)
    assert data['schema_version'] == 1
    sessions = data['sessions']
    assert Counter(s['label'] for s in sessions) == {'constructed_suspicious': 36, 'benign_confounder': 12}
    assert len({s['session_id'] for s in sessions}) == len(sessions)
    ids, roots = set(), set()
    for session in sessions:
        events = [FileEvent.model_validate(row['event']) for row in session['observations']]
        assert len(events) >= 18
        assert len({event.root_id for event in events}) == 1
        root = events[0].root_id
        assert root not in roots
        roots.add(root)
        assert all(str(event.session_id) == session['session_id'] for event in events)
        assert all(event.event_id not in ids for event in events)
        ids.update(event.event_id for event in events)
        assert len(ids) == sum(len(s['observations']) for s in sessions[:sessions.index(session) + 1])
        assert [e.elapsed_ns for e in events] == sorted({e.elapsed_ns for e in events})
        assert all(e.observed_at - events[0].observed_at == timedelta(microseconds=e.elapsed_ns // 1000) for e in events)
        canaries = [row['canary'] for row in session['observations']]
        if session['canary_metadata_present']:
            assert all(type(value) is bool for value in canaries)
            assert sum(canaries) == 1
        else:
            assert all(value is None for value in canaries)
    assert Counter((s['label'], s['canary_metadata_present']) for s in sessions) == {
        ('constructed_suspicious', True): 18, ('constructed_suspicious', False): 18,
        ('benign_confounder', True): 6, ('benign_confounder', False): 6}
    assert {s['design_family'] for s in sessions if s['label'] == 'constructed_suspicious'} == set(range(6))
    assert {s['design_family'] for s in sessions if s['label'] == 'benign_confounder'} == set(range(6))
    for label in ('constructed_suspicious', 'benign_confounder'):
        for family in range(6):
            members = [s for s in sessions if s['label'] == label and s['design_family'] == family]
            assert sum(s['canary_metadata_present'] for s in members) * 2 == len(members)
