"""Phase 5 sequential benign Windows collection; see collection contract.

Example: python -m backend.tests.collect_phase5_benign MANIFEST OUTPUT.jsonl
Output must be directly under %LOCALAPPDATA%/AegisFS and must not exist.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import platform
import tempfile
from time import monotonic, sleep
from uuid import uuid4

from backend.app.core.filesystem import TrustedFixtureRoot
from backend.app.core.monitoring import MonitorService
from backend.app.database import Database
from backend.tests.collect_ml_benign import workload

CATEGORIES = ('documents', 'copies', 'archives', 'renames', 'temporary',
              'directories', 'development', 'idle')
DURATIONS = (51, 61, 71)


def sanitize(events):
    """Replace names consistently per session, retaining only replay metadata."""
    names = {}
    def name(path):
        if path is None:
            return None
        if path not in names:
            names[path] = f'path-{len(names) + 1:05d}'
        return names[path]
    result = []
    for event in sorted(events, key=lambda e: (e.elapsed_ns, str(e.event_id))):
        record = event.model_dump(mode='json')
        record['relative_path'] = name(event.relative_path)
        record['destination_path'] = name(event.destination_path)
        record['attribution'] = None
        result.append(record)
    return result


def collect(category, seconds, manifest_digest):
    with tempfile.TemporaryDirectory(prefix='aegisfs-phase5-') as temp:
        base = Path(temp)
        root = base / 'owned-fixtures'
        root.mkdir()
        db = Database(base / 'events.sqlite')
        db.initialize()
        monitor = MonitorService(db)
        monitor.register_root(TrustedFixtureRoot(root, root_id=uuid4()))
        monitor.start()
        started_at = datetime.now(timezone.utc)
        start = monotonic()
        try:
            if category != 'idle':
                for index, when in enumerate((2, seconds / 2)):
                    sleep(max(0, start + when - monotonic()))
                    pulse = root / f'pulse{index}'
                    pulse.mkdir()
                    workload(pulse, category)
            sleep(max(0, start + seconds - monotonic()))
            end = monotonic()
            ended_at = datetime.now(timezone.utc)
            live_health = monitor.status()
        finally:
            monitor.stop()
        health = monitor.status()
        events = []
        offset = 0
        while True:
            page = db.list_events(limit=1000, offset=offset)
            events.extend(page)
            if len(page) < 1000:
                break
            offset += len(page)
        # A post-stop list is complete only if it agrees with the monitor counter.
        eligible = (live_health.state == 'running' and not health.dropped_events
                    and not health.processing_failures and not health.degraded_reasons
                    and len(events) == health.events_persisted)
        return {
            'schema_version': 1, 'collection_id': str(uuid4()),
            'category': category, 'label': 'benign', 'split': 'phase5_final',
            'platform': platform.platform(), 'started_at': started_at.isoformat(),
            'ended_at': ended_at.isoformat(), 'monitoring_seconds': end - start,
            'planned_seconds': seconds, 'freeze_sha256': manifest_digest,
            'generation_method': 'Windows Watchdog; controlled disposable root',
            'event_count': len(events), 'events_persisted': health.events_persisted,
            'known_event_loss': {'dropped': health.dropped_events,
                                 'processing_failures': health.processing_failures,
                                 'upstream_loss': 'unknown'},
            'live_state': live_health.state, 'degraded_reasons': list(health.degraded_reasons),
            'evidence_availability': {'canary': 'no_registered_canaries',
                                      'entropy': 'unavailable', 'signature': 'unavailable'},
            'eligible': eligible, 'events': sanitize(events),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if os.name != 'nt':
        raise RuntimeError('Windows is required')
    manifest = args.manifest.read_bytes()
    if not manifest:
        raise ValueError('frozen manifest must not be empty')
    digest = sha256(manifest).hexdigest()
    allowed = (Path(os.environ['LOCALAPPDATA']) / 'AegisFS').resolve(strict=True)
    output = args.output.resolve(strict=False)
    if output.parent != allowed:
        raise ValueError('output must be directly under the local AegisFS runtime directory')
    with output.open('x', encoding='utf-8', buffering=1) as out:
        for index in range(30):
            item = collect(CATEGORIES[index % len(CATEGORIES)], DURATIONS[index % 3], digest)
            out.write(json.dumps(item, allow_nan=False, separators=(',', ':')) + '\n')
            out.flush()
            os.fsync(out.fileno())
            print(json.dumps({'session': index + 1, 'category': item['category'],
                              'monitoring_seconds': item['monitoring_seconds'],
                              'event_count': item['event_count'], 'eligible': item['eligible']}), flush=True)


if __name__ == '__main__':
    main()
