# Phase 5 performance report

## Scope and method

The initial development Electron runtime measurements were taken while the separately controlled Phase 5 benign collection was running. This overlap and other host activity limit attribution and comparison. The 31-second idle/active runs used the existing `desktop/tests/electron-measure.cjs` workflow: five launches, ten event visibility observations and ten correlated assessment observations. CPU is expressed as percent of one logical core; summed RSS double counts shared pages and can omit short-lived children. Backend readiness is a first authenticated probe upper bound. The earlier Phase 4B measurements were not collected under identical conditions and are not a valid before/after optimization experiment.

A three-minute diagnostic (`cd desktop; node tests/electron-profile.cjs`) recorded 178 one-second intervals, 89 WebSocket messages and 149 requests to each of six REST endpoints. It overlapped collection and instrumentation adds overhead. The recorded process-role grouping combined the real backend and Electron main with other children, so it cannot attribute their CPU or RSS separately; the later corrected grouping has not been measured in a comparable run. The request counts indicate a possible refresh opportunity, not demonstrated CPU cost or proof that a change preserves event freshness.

On the 31-second run, medians were 561.43 ms first window, 2,555.98 ms authenticated backend probe upper bound and 3,318.54 ms usable UI. Median visible event and correlated assessment observations were 1,402.69 ms and 1,241.72 ms, respectively. Median idle/active summed RSS was 569,208,832 / 570,413,056 bytes, and one-core CPU was 4.62% / 7.69%. The corresponding CPU means were 5.69% / 9.54%. These are small local observations under overlapping collection, not representative runtime guarantees. Raw local files: `%TEMP%\aegisfs-phase5-runtime-baseline.json` and `%TEMP%\aegisfs-phase5-runtime-profile.json`.

No production optimization has been accepted: the measurements do not isolate the cost of REST, WebSocket processing, SQLite, React or charts, nor demonstrate a safe change preserving freshness. No before/after performance improvement is claimed. Separate model-load trials after server import reported 834.27 ms first call and 31.31–35.86 ms subsequent calls; imports, validation and cache effects are mixed, so these are not independent cold-start disk measurements. Remaining work includes a comparable, uncontaminated profiling protocol if a concrete optimization is proposed.

## Component diagnostic

A separate 31-second instrumented idle run overlapped the ongoing benign collection. Its revised process grouping reported mean one-core CPU of 2.46% backend tree, 1.54% Electron main, 0.77% renderer, and approximately 0% GPU and other processes. Median summed RSS was 150,638,592 bytes backend tree, 123,619,328 main, 103,577,600 renderer, 100,872,192 GPU and 50,315,264 other; shared pages may be counted repeatedly and exiting processes may be missed. This is a single local sample with measurement overhead, not physical memory consumption.

Across 26 successful requests per endpoint, median/max main-process HTTPS request wall times in milliseconds were: monitoring 14.92/23.52, latest assessment 13.35/22.07, events 15.25/28.13, incidents 14.81/26.12, status 14.67/26.23 and benchmarks 11.90/20.84. These include transport, backend work and scheduling; they do not isolate SQLite or CPU cost. Sixteen WebSocket frames were observed. Browser performance counters increased by 0.0575 s task time and 0.0213 s script time; reported layout/style deltas were zero, on an empty overview chart. React component renders and populated chart updates were not isolated.

For five fresh empty disposable SQLite databases after imports, `Runtime.initialize` took 17.14, 8.23, 8.12, 8.31 and 6.42 ms (median 8.23 ms); this excludes process launch, model loading, TLS, populated databases and server startup. Raw component data is `%TEMP%\aegisfs-phase5-runtime-components.json`. These observations are insufficient to justify an optimization or to claim independent component costs. No code path or monitoring freshness requirement was weakened.

## Four-policy offline cost on the final inputs

The cost harness replayed the same eligible benign and reviewed synthetic observations for each policy, ten passes per policy, after collection completed. Timed passes and traced-allocation passes were separate. Wall and process CPU means below are microseconds per observation; traced peaks are Python allocations in a separate pass, not process RSS or a detector-attributable memory peak. Baseline and rules both execute the full shared engine; Isolation Forest adds feature conversion and inference; hybrid adds fusion. These timings exclude model loading and live collection, include replay overhead, and are not equivalent to end-to-end desktop latency.

| Input | Policy | Observations/pass | Wall µs/observation | CPU µs/observation | Traced peak bytes |
|---|---|---:|---:|---:|---:|
| Real benign | Baseline | 1851 | 206.06 | 205.97 | 39360 |
| Real benign | Rules | 1851 | 210.45 | 208.50 | 39360 |
| Real benign | Isolation Forest | 1851 | 372.62 | 370.58 | 42192 |
| Real benign | Experimental hybrid | 1851 | 369.86 | 369.73 | 42144 |
| Inert synthetic | Baseline | 1536 | 230.89 | 223.80 | 24508 |
| Inert synthetic | Rules | 1536 | 185.87 | 183.11 | 24572 |
| Inert synthetic | Isolation Forest | 1536 | 423.36 | 406.90 | 26116 |
| Inert synthetic | Experimental hybrid | 1536 | 429.08 | 413.00 | 26068 |

Raw sanitized pass timings and start/end RSS samples are in [cost-results.json](../benchmarks/phase5/cost-results.json). Sequential passes, allocator/cache effects and possible CPU clock quantization limit interpretation; the figures do not show independent real-world detector efficiency or establish that the hybrid is faster. Command: `python -m backend.tests.benchmark_phase5_cost --benign <local-jsonl> --synthetic backend/tests/fixtures/phase5_synthetic_records.json --review benchmarks/phase5/prescore-review.json --collection-complete --repetitions 10`.

## Corrected sustained idle profile

After the benign collection ended, `cd desktop; node tests/electron-profile.cjs 180` completed with owned subprocess shutdown. Across 176 approximately one-second CPU intervals, summed process-tree CPU averaged 4.83% of one logical core (median 4.61%, range 0–22.73%); median summed RSS was 538,023,936 bytes (range 519,741,440–547,987,456). Initial overlap with UI editing/build is uncertain, ordinary host activity was uncontrolled, instrumentation adds overhead, and summed RSS can count shared pages repeatedly.

Grouped mean CPU/median RSS: backend tree 3.04%/151,713,792 bytes; Electron main 1.34%/132,255,744; renderer 0.44%/110,268,416; GPU 0.01%/92,205,056; other 0.01%/49,942,528. Grouping relies on process command lines and parentage; exited processes may be omitted. The profiler recorded 89 WebSocket frames and 149 successful calls to each of six endpoints, with no recorded failures. Median/max HTTPS request wall times in ms: monitoring 21.40/53.31; latest assessment 19.54/50.31; events 22.11/64.38; incidents 21.40/67.93; status 21.38/66.71; benchmarks 19.23/62.54. These include TLS, backend work and scheduling and are not isolated SQLite timings.

Browser counters increased by 0.4187 s task, 0.1216 s script, 0.0005 s layout and 0.0001 s style recalculation, with an empty idle chart. React render and populated chart costs were not isolated. The monitor remained running with no observed events, known drops or failures; upstream loss is unknown. Raw data is `%TEMP%\aegisfs-phase5-runtime-idle-final.json`. This is not a controlled before/after comparison, and no production optimization or percentage improvement is claimed.
