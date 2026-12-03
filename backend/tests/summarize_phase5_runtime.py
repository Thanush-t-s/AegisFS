"""Summarize the fixed Phase 5 idle profile without publishing raw samples.

Run after profiling: python -m backend.tests.summarize_phase5_runtime
The source and output are fixed local paths. The digest identifies bytes, not origin.
"""
import hashlib
import json
import math
import os
from pathlib import Path
from statistics import median

ROLES = ('electron_main', 'electron_gpu', 'other_child', 'electron_renderer', 'backend_tree')


def summarize(raw):
    if len(raw) > 2_000_000:
        raise ValueError('oversized profile')
    data = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('nonfinite')))
    rows = data['rows']
    if not isinstance(rows, list) or not 1 <= len(rows) <= 200:
        raise ValueError('invalid sample count')
    values = {role: {'rss': [], 'cpu_percent_one_core': []} for role in ROLES}
    total_cpu, total_rss = [], []
    for row in rows:
        if set(row) != set(ROLES):
            raise ValueError('missing process role')
        for role in ROLES:
            for key in ('rss', 'cpu_percent_one_core'):
                value = row[role][key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1e12:
                    raise ValueError('invalid sample')
                values[role][key].append(value)
        total_cpu.append(sum(row[role]['cpu_percent_one_core'] for role in ROLES))
        total_rss.append(sum(row[role]['rss'] for role in ROLES))
    return {'schema_version': 1, 'source_sha256': hashlib.sha256(raw).hexdigest(), 'sample_count': len(rows),
            'role_medians': {role: {key: median(series) for key, series in metrics.items()} for role, metrics in values.items()},
            'summed_rss_median': median(total_rss), 'summed_cpu_percent_one_core_median': median(total_cpu)}


def main():
    source = Path(os.environ['TEMP']) / 'aegisfs-phase5-runtime-idle-final.json'
    destination = Path(os.environ['LOCALAPPDATA']) / 'AegisFS' / 'phase5-runtime-summary.json'
    with source.open('rb') as f:
        raw = f.read(2_000_001)
    result = summarize(raw)
    with destination.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(result, f, indent=2, allow_nan=False)
        f.write('\n')
    print(f"Wrote sanitized summary from {result['sample_count']} samples")


if __name__ == '__main__':
    main()
