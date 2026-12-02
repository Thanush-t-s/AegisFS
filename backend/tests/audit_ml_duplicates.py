"""Report identical feature sequences without claiming identical sessions.

Run: python -m backend.tests.audit_ml_duplicates DATASET [DATASET ...]
Output is JSON on stdout; it is independent of timestamps and session metadata.
"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys


def main(paths):
    groups = defaultdict(list)
    vectors = Counter()
    ids = []
    for path in paths:
        for session in json.loads(Path(path).read_text(encoding='utf-8'))['sessions']:
            ids.append(session['session_id'])
            sequence = [observation['values'] for observation in session['observations']]
            for vector in sequence:
                vectors[json.dumps(vector, separators=(',', ':'), allow_nan=False)] += 1
            raw = json.dumps(sequence, separators=(',', ':'), allow_nan=False).encode('utf-8')
            groups[hashlib.sha256(raw).hexdigest()].append(session['session_id'])
    print(json.dumps({'sessions': len(ids), 'duplicate_session_ids': len(ids) - len(set(ids)),
        'identical_vector_sequence_groups': [sessions for sessions in groups.values() if len(sessions) > 1],
        'repeated_vector_occurrences_beyond_first': sum(n - 1 for n in vectors.values()),
        'limitation': 'Equal aggregated vectors or sequences are not proof of duplicate sessions; upstream telemetry loss is unknown.'}, indent=2))


if __name__ == '__main__':
    main(sys.argv[1:])
