"""Validate and summarize completed Phase 5 benign records without scoring them."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sys

from backend.app.models import FileEvent
from backend.tests.collect_phase5_benign import CATEGORIES, DURATIONS


def summarize(path, manifest):
    digest = sha256(Path(manifest).read_bytes()).hexdigest()
    records = [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines()]
    if len(records) > 30:
        raise ValueError('too many sessions')
    ids, event_sessions, event_ids = set(), set(), set()
    previous_end = None
    for index, record in enumerate(records):
        if record['freeze_sha256'] != digest:
            raise ValueError('freeze digest mismatch')
        if (record['category'] != CATEGORIES[index % len(CATEGORIES)] or
                record['planned_seconds'] != DURATIONS[index % len(DURATIONS)]):
            raise ValueError('unexpected collection schedule')
        started, ended = (datetime.fromisoformat(record[key]) for key in ('started_at', 'ended_at'))
        if started.tzinfo is None or ended.tzinfo is None or ended < started or (previous_end and started < previous_end):
            raise ValueError('invalid or overlapping wall-clock intervals')
        previous_end = ended
        if record['monitoring_seconds'] <= 0:
            raise ValueError('invalid duration')
        if record['collection_id'] in ids:
            raise ValueError('duplicate collection identity')
        ids.add(record['collection_id'])
        events = [FileEvent.model_validate(item) for item in record['events']]
        if record['event_count'] != len(events):
            raise ValueError('event count mismatch')
        local_sessions = {event.session_id for event in events}
        if len(local_sessions) > 1 or event_sessions.intersection(local_sessions):
            raise ValueError('event sessions are not independent')
        event_sessions.update(local_sessions)
        for event in events:
            if event.event_id in event_ids:
                raise ValueError('duplicate event ID')
            event_ids.add(event.event_id)
            if event.attribution is not None or not event.relative_path.startswith('path-') or (event.destination_path is not None and not event.destination_path.startswith('path-')):
                raise ValueError('unsanitized metadata')
        loss = record['known_event_loss']
        should_be_eligible = (record['live_state'] == 'running' and not loss['dropped'] and
                              not loss['processing_failures'] and not record['degraded_reasons'] and
                              record['events_persisted'] == len(events))
        if record['eligible'] != should_be_eligible:
            raise ValueError('eligibility mismatch')
    eligible = [r for r in records if r['eligible']]
    return {'completed_sessions': len(records), 'eligible_sessions': len(eligible),
            'monitoring_seconds': sum(r['monitoring_seconds'] for r in records),
            'eligible_monitoring_seconds': sum(r['monitoring_seconds'] for r in eligible),
            'events': sum(r['event_count'] for r in records),
            'categories': dict(Counter(r['category'] for r in records)),
            'empty_sessions': sum(not r['events'] for r in records),
            'active_empty_sessions': sum(r['category'] != 'idle' and not r['events'] for r in records),
            'known_drops': sum(r['known_event_loss']['dropped'] for r in records),
            'processing_failures': sum(r['known_event_loss']['processing_failures'] for r in records),
            'upstream_loss': 'unknown', 'freeze_sha256': digest}


if __name__ == '__main__':
    print(json.dumps(summarize(*sys.argv[1:]), indent=2, allow_nan=False))
