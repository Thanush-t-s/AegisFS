"""Real Watchdog integration using only test-owned temporary files."""
import os
import shutil
import sqlite3
import time
from uuid import uuid4

import pytest

from backend.app.core.filesystem import TrustedFixtureRoot
from backend.app.core.monitoring import MonitorService
from backend.app.models import FileEvent


def persisted_events(db):
    with sqlite3.connect(db.path) as connection:
        rows = connection.execute('SELECT payload FROM events').fetchall()
    return [FileEvent.model_validate_json(row[0]) for row in rows]


def wait_for(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        # Event.wait provides bounded polling without relying on fixed event timing.
        import threading
        threading.Event().wait(0.02)
    pytest.fail('Timed out waiting for a persisted Windows filesystem observation')


@pytest.mark.skipif(os.name != 'nt', reason='real Windows observer integration')
def test_windows_observer_persists_benign_operations(db, tmp_path):
    watched = tmp_path / 'watched'
    watched.mkdir()
    root_id = uuid4()
    service = MonitorService(db)
    service.register_root(TrustedFixtureRoot(watched, root_id=root_id))
    observed = set()

    def has(operation, path, *, directory=False, destination=None):
        events = persisted_events(db)
        observed.update((str(event.operation.value), event.is_directory) for event in events)
        return any(event.operation.value == operation and event.relative_path == path
                   and (directory is None or event.is_directory is directory)
                   and (destination is None or event.destination_path == destination)
                   for event in events)

    try:
        service.start()
        original = watched / 'document.txt'
        original.write_text('fixture', encoding='utf-8')
        wait_for(lambda: has('create', 'document.txt'))
        with original.open('a', encoding='utf-8') as stream:
            stream.write(' updated')
        wait_for(lambda: has('modify', 'document.txt'))
        copied = watched / 'copy.txt'
        shutil.copyfile(original, copied)
        wait_for(lambda: has('create', 'copy.txt'))
        renamed = watched / 'renamed.txt'
        original.rename(renamed)
        wait_for(lambda: has('move', 'document.txt', destination='renamed.txt'))
        renamed.unlink()
        wait_for(lambda: has('delete', 'renamed.txt', directory=None))
        directory = watched / 'folder'
        directory.mkdir()
        wait_for(lambda: has('create', 'folder', directory=True))
        directory.rmdir()
        # Watchdog on Windows may report a removed directory as a file.
        wait_for(lambda: has('delete', 'folder', directory=None))
        copied.unlink()
        wait_for(lambda: has('delete', 'copy.txt', directory=None))
    finally:
        service.stop()
    status = service.status()
    assert status.state == 'stopped'
    assert status.queue_depth == 0
    assert status.events_persisted >= 6
    assert status.processing_failures == 0
    assert all(event.root_id == root_id for event in persisted_events(db))
    print(f'Windows observed operation/classification pairs: {sorted(observed)}')
    for _ in range(2):
        service.start()
        assert service.status().state == 'running'
        service.stop()
        assert service.status().state == 'stopped'
        assert service._worker is None and service._observer is None
