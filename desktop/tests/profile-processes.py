"""Bounded one-second process samples for an owned Electron harness tree."""
import json, sys, time
import psutil

root, backend, seconds = map(int, sys.argv[1:])
if not 1 <= seconds <= 600:
    raise ValueError('sampling must be bounded to at most 600 seconds')
rows, previous = [], {}
end = time.monotonic() + seconds
while time.monotonic() < end:
    t = time.monotonic()
    try:
        processes = [psutil.Process(root)] + psutil.Process(root).children(recursive=True)
        backend_ids = {backend} | {p.pid for p in psutil.Process(backend).children(recursive=True)}
    except psutil.Error:
        break
    current, groups = {}, {}
    for p in processes:
        try:
            cmd = p.cmdline()
            if p.pid in backend_ids:
                group = 'backend_tree'
            elif any('--type=renderer' in arg for arg in cmd):
                group = 'electron_renderer'
            elif any('--type=gpu-process' in arg for arg in cmd):
                group = 'electron_gpu'
            elif p.pid == root or (p.name().lower() == 'electron.exe' and not any(arg.startswith('--type=') for arg in cmd)):
                group = 'electron_main'
            else:
                group = 'other_child'
            key = (p.pid, p.create_time())
            cpu = sum(p.cpu_times()[:2])
            current[key] = (t, cpu)
            item = groups.setdefault(group, {'rss': 0, 'cpu_percent_one_core': 0})
            item['rss'] += p.memory_info().rss
            if key in previous:
                old_t, old_cpu = previous[key]
                item['cpu_percent_one_core'] += max(0, 100 * (cpu - old_cpu) / (t - old_t))
        except (psutil.Error, OSError):
            pass
    if previous:
        rows.append(groups)
    previous = current
    time.sleep(1)
print(json.dumps(rows))
