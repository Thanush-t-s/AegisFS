from datetime import datetime, timezone
from uuid import uuid4

from backend.app.models import FileEvent
from backend.tests.collect_phase5_benign import CATEGORIES, DURATIONS, sanitize


def test_collection_plan_is_sequential_and_covers_required_duration():
    assert sum(DURATIONS[i % len(DURATIONS)] for i in range(30)) >= 1800
    assert {'idle', 'documents', 'copies', 'archives', 'temporary',
            'development', 'renames', 'directories'} == set(CATEGORIES)


def test_sanitization_preserves_equality_and_move_without_names_or_attribution():
    session, root = uuid4(), uuid4()
    common = dict(session_id=session, root_id=root, source='watchdog',
                  observed_at=datetime.now(timezone.utc), is_directory=False)
    events = [FileEvent(event_id=uuid4(), elapsed_ns=1, operation='create',
                        relative_path='private/name.txt', **common),
              FileEvent(event_id=uuid4(), elapsed_ns=2, operation='move',
                        relative_path='private/name.txt', destination_path='other.txt', **common)]
    output = sanitize(events)
    assert output[0]['relative_path'] == output[1]['relative_path']
    assert output[1]['destination_path'] != output[1]['relative_path']
    assert 'private' not in str(output) and 'other.txt' not in str(output)
    assert all(event['attribution'] is None for event in output)


def test_summary_rejects_tampered_freeze(tmp_path):
    import json
    import pytest
    from backend.tests.summarize_phase5_benign import summarize
    manifest = tmp_path / 'manifest.json'
    manifest.write_text('{}', encoding='utf-8')
    data = tmp_path / 'data.jsonl'
    data.write_text(json.dumps({'freeze_sha256': 'wrong'}) + '\n', encoding='utf-8')
    with pytest.raises(ValueError, match='freeze digest'):
        summarize(data, manifest)
