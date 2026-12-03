"""Measure a known Electron process tree; invoked only by the controlled harness."""
import json, sys, time
import psutil
root, backend, seconds = map(int, sys.argv[1:])
rows = []
previous = None
end = time.monotonic() + seconds
while time.monotonic() < end:
    t = time.monotonic()
    try:
        processes = [psutil.Process(root)] + psutil.Process(root).children(recursive=True)
        values = [(p.pid, p.memory_info().rss, sum(p.cpu_times()[:2])) for p in processes]
        rss = sum(v[1] for v in values)
        backend_process = psutil.Process(backend)
        backend_ids = {backend} | {p.pid for p in backend_process.children(recursive=True)}
        backend_rss = sum(v[1] for v in values if v[0] in backend_ids)
        cpu = sum(v[2] for v in values)
        pct = None if previous is None else max(0, 100 * (cpu - previous[1]) / (t - previous[0]))
        rows.append({'total_rss': rss, 'backend_rss': backend_rss, 'electron_tree_rss': rss - backend_rss if backend_rss is not None else None, 'cpu_percent_one_core': pct})
        previous = t, cpu
    except (psutil.Error, OSError):
        pass
    time.sleep(1)
print(json.dumps(rows))
