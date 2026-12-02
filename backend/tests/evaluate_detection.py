"""Reproducible data-only comparison; never operates on fixture event paths.

Run: python -m backend.tests.evaluate_detection
Fixed default configuration and both session sets are defined before execution.
Latencies cover a shared engine pass producing both detectors, not separate
implementations. Allocation is Python tracemalloc peak, not process RSS.
"""
from dataclasses import asdict
import json
from time import perf_counter_ns, process_time_ns
import tracemalloc

from backend.app.core.detection import DetectionConfig, DetectionEngine
from backend.tests.detection_evaluation_fixtures import SESSIONS, session


def main():
    config = DetectionConfig()
    results = []
    for split in ('development', 'held_out'):
        for index in range(len(SESSIONS[split])):
            label, events, canaries = session(split, index)
            engine = DetectionEngine(config)
            times = []
            first = {'baseline': None, 'multisignal': None}
            alerts = {'baseline': 0, 'multisignal': 0}
            supporting = {'baseline': [], 'multisignal': []}
            tracemalloc.start()
            cpu_start = process_time_ns()
            for i, event in enumerate(events):
                started = perf_counter_ns()
                result = engine.consume(event, canary=(i in canaries), assessed_at=event.observed_at)
                times.append(perf_counter_ns() - started)
                for detector, triggered, ids in (
                    ('baseline', result.baseline.alerted, result.baseline.event_ids),
                    ('multisignal', result.assessment.severity in ('medium', 'high', 'critical'), result.assessment.event_ids),
                ):
                    if triggered:
                        alerts[detector] += 1
                        supporting[detector].append(len(ids))
                        if first[detector] is None:
                            first[detector] = event.elapsed_ns / 1e9
            cpu_ns = process_time_ns() - cpu_start
            _, peak_bytes = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            results.append({'split': split, 'session_index': index, 'label': label,
                'assessments_each': len(events), 'alerts': alerts,
                'first_alert_seconds_from_fixture_onset': first,
                'supporting_event_count_range_on_alert': {key: [min(v), max(v)] if v else None for key, v in supporting.items()},
                'quality': result.assessment.quality, 'evidence_completeness': result.assessment.evidence_completeness,
                'limitations': result.assessment.limitations,
                'shared_engine_latency_us_mean': round(sum(times) / len(times) / 1000, 2),
                'shared_engine_latency_us_max': round(max(times) / 1000, 2),
                'process_cpu_ms': round(cpu_ns / 1e6, 3), 'tracemalloc_peak_bytes': peak_bytes})
    print(json.dumps({'description': 'Fixed synthetic data-only sessions; no real attacks or filesystem operations',
        'config': asdict(config), 'results': results}, indent=2))


if __name__ == '__main__':
    main()
