"""Collect independent benign Windows sessions in disposable temporary roots.

Run only on Windows: python -m backend.tests.collect_ml_benign OUTPUT.json
The output must not already exist. No event paths or file contents are retained.
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
import shutil
import tempfile
from threading import Event
from time import monotonic
from uuid import uuid4
from zipfile import ZipFile

from backend.app.core.detection import DetectionEngine
from backend.app.core.filesystem import TrustedFixtureRoot
from backend.app.core.ml import vectorize
from backend.app.core.monitoring import MonitorService
from backend.app.database import Database


def workload(root, category):
    """Perform only controlled harmless operations under the freshly created root."""
    if category == 'documents':
        for i in range(5):
            p = root / f'doc{i}.txt'
            p.write_text('Example document\n', encoding='utf-8')
            with p.open('a', encoding='utf-8') as f:
                f.write('An ordinary edit.\n')
    elif category == 'copies':
        source = root / 'source.txt'
        source.write_text('Disposable copy fixture\n' * 20, encoding='utf-8')
        for i in range(8):
            shutil.copyfile(source, root / f'copy{i}.txt')
    elif category == 'archives':
        source = root / 'source'
        source.mkdir()
        for i in range(4):
            (source / f'item{i}.txt').write_text('Archive fixture\n' * 10, encoding='utf-8')
        archive = root / 'fixture.zip'
        with ZipFile(archive, 'w') as z:
            for p in source.iterdir():
                z.write(p, p.name)
        destination = root / 'extracted'
        destination.mkdir()
        with ZipFile(archive) as z:
            # Archive was created immediately above from fixed local filenames.
            z.extractall(destination)
    elif category == 'renames':
        for i in range(6):
            p = root / f'before{i}.txt'
            p.write_text('rename fixture', encoding='utf-8')
            p.rename(root / f'after{i}.txt')
    elif category == 'temporary':
        for i in range(6):
            p = root / f'temp{i}.tmp'
            p.write_text('temporary fixture', encoding='utf-8')
            p.unlink()
    elif category == 'directories':
        for i in range(6):
            p = root / f'dir{i}'
            p.mkdir()
            (p / 'item.txt').write_text('directory fixture', encoding='utf-8')
            (p / 'item.txt').unlink()
            p.rmdir()
    elif category == 'development':
        # Source tree and harmless compilation stand in for a small development task.
        import py_compile
        package = root / 'package'
        package.mkdir()
        for i in range(4):
            source = package / f'module{i}.py'
            source.write_text(f'VALUE = {i}\n', encoding='utf-8')
            py_compile.compile(str(source), doraise=True)
    else:
        raise ValueError('unknown workload')


def collect(category, split):
    with tempfile.TemporaryDirectory(prefix='aegisfs-ml-') as temp:
        base = Path(temp)
        root = base / 'owned-fixtures'
        root.mkdir()
        db = Database(base / 'events.sqlite')
        db.initialize()
        monitor = MonitorService(db)
        monitor.register_root(TrustedFixtureRoot(root, root_id=uuid4()))
        started_at = datetime.now(timezone.utc)
        start = monotonic()
        monitor.start()
        try:
            workload(root, category)
            # A final known marker bounds our wait for callback and database drain.
            # It is excluded from the dataset; OS-level loss remains unknowable.
            marker = root / '_collection_complete.marker'
            marker.write_text('collection complete', encoding='utf-8')
            deadline = monotonic() + 10
            while monotonic() < deadline:
                if any(e.relative_path == marker.name for e in db.list_events(limit=1000)):
                    break
                Event().wait(.02)
            else:
                raise RuntimeError('completion marker was not observed')
            health = monitor.status()
            if health.state != 'running' or health.dropped_events or health.processing_failures:
                raise RuntimeError('monitor reported loss or failure')
        finally:
            monitor.stop()
        duration = monotonic() - start
        health = monitor.status()
        if health.dropped_events or health.processing_failures or health.degraded_reasons:
            raise RuntimeError('monitor reported loss or failure during shutdown')
        events = []
        offset = 0
        while True:
            page = db.list_events(limit=1000, offset=offset)
            events.extend(page)
            if len(page) < 1000:
                break
            offset += len(page)
        if not events or len(events) != health.events_persisted:
            raise RuntimeError('empty or incomplete persisted event collection')
        events = [event for event in events if event.relative_path != marker.name]
        if not events:
            raise RuntimeError('no workload events observed')
        events.sort(key=lambda e: (e.elapsed_ns, str(e.event_id)))
        engine = DetectionEngine()
        observations = []
        for event in events:
            result = engine.consume(event, canary=False, assessed_at=event.observed_at)
            observations.append({'values': list(vectorize(result.features_short).values),
                'baseline_alert': result.baseline.alerted,
                'rule_alert': result.assessment.severity in ('medium', 'high', 'critical'),
                'elapsed_seconds': event.elapsed_ns / 1e9})
        return {'session_id': str(events[0].session_id), 'category': category, 'split': split,
            'collected_at': started_at.isoformat(), 'platform': platform.platform(),
            'schema_version': 1, 'monitoring_config': {'queue_capacity': 1024,
                'short_window_seconds': 10, 'long_window_seconds': 60,
                'processing_failures': health.processing_failures,
                'queue_overflow_count': health.dropped_events,
                'queue_high_water': 'unknown'},
            'observation_count': len(observations),
            'known_event_loss': {'dropped': health.dropped_events,
                'processing_failures': health.processing_failures, 'upstream_loss': 'unknown'},
            'evidence_availability': {'canary': 'no_registered_canaries',
                'entropy': 'unavailable', 'signature': 'unavailable'},
            'generation_method': 'real Windows Watchdog events from controlled disposable fixtures',
            'label': 'benign', 'monitoring_seconds': duration, 'observations': observations}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--fresh-test', action='store_true', help='collect six fresh held-out sessions after freeze')
    args = parser.parse_args()
    if os.name != 'nt':
        raise RuntimeError('Windows is required for this collection')
    allowed = (Path(os.environ['LOCALAPPDATA']) / 'AegisFS').resolve(strict=True)
    output = args.output.resolve(strict=False)
    if output.parent != allowed:
        raise ValueError('output must be directly under the local AegisFS runtime directory')
    # Refuse overwrite before doing work, and again atomically at the final write.
    if args.output.exists():
        raise FileExistsError(args.output)
    sessions = []
    for category in ('documents', 'copies', 'archives', 'renames', 'temporary', 'directories'):
        for split in (('test',) if args.fresh_test else ('train', 'train', 'train', 'validation', 'test')):
            sessions.append(collect(category, split))
    if not args.fresh_test:
        for _ in range(5):
            sessions.append(collect('development', 'generalization'))
    with args.output.open('x', encoding='utf-8') as f:
        json.dump({'manifest_version': 1, 'dataset_id': str(uuid4()),
                   'split_method': 'preassigned session by category; development held out',
                   'sessions': sessions}, f, indent=2, allow_nan=False)
    print(json.dumps({'output': str(args.output), 'sessions': len(sessions),
        'observations': sum(s['observation_count'] for s in sessions)}))


if __name__ == '__main__':
    main()
