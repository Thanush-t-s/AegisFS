"""Fixed data-only Phase 2A development and held-out evaluation sessions.

No files named by these events are created or accessed. The labels describe
fixture design, not real-world ransomware or measured malware behavior.
"""
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from backend.app.models import FileEvent

EPOCH = datetime(2025, 1, 1, tzinfo=timezone.utc)
# Each tuple is (label, number of observations, spacing in milliseconds,
# operations, path cycle length, canary event indexes).
# Fixed before evaluating. Held-out sessions are never used to set thresholds.
SESSIONS = {
    'development': (
        ('benign', 8, 2500, ('modify', 'create'), 4, ()),
        ('synthetic_suspicious', 35, 80, ('modify', 'move', 'delete'), 35, (7,)),
    ),
    'held_out': (
        ('benign', 6, 5000, ('create', 'modify', 'move'), 3, ()),
        ('benign', 20, 150, ('create', 'modify'), 20, ()),
        ('synthetic_suspicious', 30, 110, ('modify', 'move', 'delete'), 30, (5,)),
        ('synthetic_suspicious', 24, 200, ('modify', 'move'), 24, (3, 15)),
    ),
}


def session(split, index):
    label, count, spacing, operations, path_count, canaries = SESSIONS[split][index]
    name = f'{split}-{index}'
    root_id = uuid5(NAMESPACE_URL, 'root-' + name)
    session_id = uuid5(NAMESPACE_URL, 'session-' + name)
    values = []
    for i in range(count):
        operation = operations[i % len(operations)]
        values.append(FileEvent(
            event_id=uuid5(NAMESPACE_URL, f'{name}-{i}'), session_id=session_id,
            root_id=root_id, source='synthetic_evaluation',
            observed_at=EPOCH + timedelta(milliseconds=i * spacing),
            elapsed_ns=i * spacing * 1_000_000, operation=operation,
            relative_path=f'fixture-{i % path_count}.txt',
            destination_path=f'renamed-{i}.txt' if operation == 'move' else None,
            is_directory=False,
        ))
    return label, values, frozenset(canaries)
