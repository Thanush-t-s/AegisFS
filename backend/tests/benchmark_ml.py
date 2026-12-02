"""Repeated processing benchmark; synthetic event records never access paths.

Run: python -m backend.tests.benchmark_ml MODEL_DIR MODEL_UUID
Rule-only includes window aggregation. IF-only starts with a precomputed vector.
Hybrid includes aggregation, vectorization, model inference and fusion. Measurements
include tracemalloc instrumentation; RSS is process working set sampled per call.
"""
import json
import math
import sys
import ctypes
from ctypes import wintypes
from time import perf_counter_ns, process_time
import tracemalloc

from backend.app.core.detection import DetectionEngine
from backend.app.core.hybrid import assess_hybrid
from backend.app.core.ml import ModelRuntime, load_model
from backend.tests.detection_evaluation_fixtures import session


def percentile(values, p):
    values = sorted(values)
    return values[max(0, math.ceil(len(values) * p) - 1)] / 1000


class MemoryCounters(ctypes.Structure):
    _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
                ('PeakWorkingSetSize', ctypes.c_size_t), ('WorkingSetSize', ctypes.c_size_t),
                ('QuotaPeakPagedPoolUsage', ctypes.c_size_t), ('QuotaPagedPoolUsage', ctypes.c_size_t),
                ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t), ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                ('PagefileUsage', ctypes.c_size_t), ('PeakPagefileUsage', ctypes.c_size_t)]


def working_set():
    counters = MemoryCounters()
    counters.cb = ctypes.sizeof(counters)
    current = ctypes.windll.kernel32.GetCurrentProcess
    current.restype = wintypes.HANDLE
    query = ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes = (wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD)
    if not query(current(), ctypes.byref(counters), counters.cb):
        raise ctypes.WinError()
    return counters.WorkingSetSize


def main(directory, model_id):
    runtime = ModelRuntime(load_model(directory, model_id, trusted_local=True))
    _, events, canaries = session('held_out', 2)
    preparation = DetectionEngine()
    features = [preparation.consume(event, canary=i in canaries, assessed_at=event.observed_at).features_short
                for i, event in enumerate(events)]
    from backend.app.core.ml import vectorize
    vectors = [vectorize(f) for f in features]
    report = {}
    for mode in ('rules', 'isolation_forest', 'hybrid'):
        timings = []
        rss_before = working_set()
        rss_peak = rss_before
        tracemalloc.start()
        cpu_start = process_time()
        for _ in range(10):
            engine = DetectionEngine()
            for i, event in enumerate(events):
                start = perf_counter_ns()
                if mode == 'rules':
                    engine.consume(event, canary=i in canaries, assessed_at=event.observed_at)
                elif mode == 'isolation_forest':
                    runtime.assess_vector(vectors[i])
                else:
                    result = engine.consume(event, canary=i in canaries, assessed_at=event.observed_at)
                    ml = runtime.assess(result.features_short)
                    assess_hybrid(result, ml, 'rule_and_anomaly')
                timings.append(perf_counter_ns() - start)
                rss_peak = max(rss_peak, working_set())
        cpu_seconds = process_time() - cpu_start
        _, traced_peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        report[mode] = {'calls': len(timings), 'mean_us': sum(timings) / len(timings) / 1000,
            'p50_us': percentile(timings, .5), 'p95_us': percentile(timings, .95),
            'p99_us': percentile(timings, .99), 'max_us': max(timings) / 1000,
            'process_cpu_seconds': cpu_seconds, 'python_tracemalloc_peak_bytes': traced_peak,
            'rss_before_bytes': rss_before, 'rss_sampled_peak_bytes': rss_peak}
    print(json.dumps({'description': __doc__, 'repetitions': 10, 'results': report}, indent=2))


if __name__ == '__main__':
    main(*sys.argv[1:])
