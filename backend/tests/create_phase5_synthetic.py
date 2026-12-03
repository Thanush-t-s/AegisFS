"""Construct fixed inert metadata for Phase 5 review; never access event paths.

This authoring script does not import or execute detectors. The generated JSON is
frozen for review and must not be regenerated or changed after scoring begins.
"""
import json
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID

SEED = 571903
OUT = Path(__file__).parent / 'fixtures' / 'phase5_synthetic_records.json'


def ident(rng):
    return str(UUID(int=rng.getrandbits(128), version=4))


def build():
    rng = random.Random(SEED)
    # Templates overlap deliberately across labels. Labels describe author intent,
    # not observed malware or a claim that one event sequence uniquely defines it.
    plans = []
    # More broad and mixed-change sessions in the constructed suspicious group;
    # every family and canary condition occurs in both groups.
    for label, family_counts in [('constructed_suspicious', (8, 8, 6, 4, 4, 6)),
                                 ('benign_confounder', (2, 2, 2, 2, 2, 2))]:
        for family, count in enumerate(family_counts):
            for i in range(count):
                plans.append((label, family, i % 2 == 0))
    rng.shuffle(plans)
    templates = [
        (('modify', 'move', 'delete'), (90, 240), (28, 46), 'broad'),
        (('modify', 'modify', 'move'), (220, 700), (24, 42), 'broad'),
        (('delete', 'move', 'create'), (350, 1200), (20, 36), 'broad'),
        (('modify', 'create', 'modify'), (60, 180), (24, 42), 'narrow'),
        (('move', 'modify', 'move', 'create'), (900, 2600), (18, 30), 'broad'),
        (('modify', 'delete', 'create', 'move'), (130, 800), (26, 40), 'mixed'),
    ]
    sessions = []
    epoch = datetime(2026, 1, 1, tzinfo=timezone.utc)
    for ordinal, (label, template, canary_present) in enumerate(plans):
        operations, spacing_range, count_range, spread = templates[template]
        count = rng.randint(*count_range)
        # Faster or slower activity is possible in either group. The deliberately
        # overlapping ranges shift distributions without a perfect label marker.
        pace = rng.uniform(.65, 1.25) if label == 'constructed_suspicious' else rng.uniform(.85, 1.45)
        weights = [2 if operation in ('modify', 'delete', 'move') else 1 for operation in operations] if label == 'constructed_suspicious' else [1] * len(operations)
        root_id, session_id = ident(rng), ident(rng)
        base = epoch + timedelta(days=ordinal)
        # Canary metadata is optional external evidence, not embedded in IDs/paths.
        canary_index = rng.randrange(3, count - 1) if canary_present else None
        ms = 0
        events = []
        for i in range(count):
            if i:
                ms += max(1, round(rng.randint(*spacing_range) * pace))
                if i % 11 == 0:
                    ms += rng.randint(200, 1500)
            operation = rng.choices(operations, weights=weights, k=1)[0]
            path_index = i if spread == 'broad' else (i % 3 if spread == 'narrow' else i % 9)
            event = {
                'schema_version': 1, 'event_id': ident(rng), 'session_id': session_id,
                'root_id': root_id, 'source': 'phase5_inert_metadata', 'source_sequence': i,
                'observed_at': (base + timedelta(milliseconds=ms)).isoformat(),
                'elapsed_ns': ms * 1000000, 'operation': operation,
                'relative_path': f'group-{path_index % 4}/item-{path_index:03d}.dat',
                'destination_path': f'group-{path_index % 4}/moved-{i:03d}.dat' if operation == 'move' else None,
                'attribution': None, 'is_directory': False,
            }
            events.append({'event': event, 'canary': (i == canary_index) if canary_present else None})
        sessions.append({'session_id': session_id, 'label': label,
                         'design_family': template, 'canary_metadata_present': canary_present,
                         'onset_elapsed_ns': 0, 'observations': events})
    return {'schema_version': 1, 'dataset_id': 'phase5-independent-inert-v1',
            'generation_seed': SEED,
            'description': 'Constructed metadata only; paths are never accessed; labels are author-defined, not real attacks.',
            'sessions': sessions}


if __name__ == '__main__':
    OUT.write_text(json.dumps(build(), indent=2, ensure_ascii=True) + '\n', encoding='utf-8', newline='\n')
