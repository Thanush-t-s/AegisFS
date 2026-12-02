# Benchmark plan

Use reproducible, labelled synthetic threat-event traces and independently collected benign sessions; separately test actual benign filesystem operations. Record source, generation method, seeds, hardware, Windows version, power state, software versions, settings, workload and exclusions. Freeze splits and thresholds before test. Compare naive rules, multi-signal rules, Isolation Forest and hybrid under identical data, sampling and conditions; compare commercial products only when equivalent functions, permissions and fair conditions can be established. Avoid unsupported superiority claims.

| Measure | Definition and evidence |
|---|---|
| Detection latency | monotonic time from labelled trace onset to first alert, distribution and missed cases |
| False positives, precision, recall | session-level confusion matrix, denominators and uncertainty; false alerts per benign hour |
| File-event coverage | observed unique operations against instrumented benign fixture ground truth; note OS coalescing and losses |
| CPU and memory | sampling interval, process tree, idle baseline, peak and time distribution |
| Incident report time | monotonic time from request to completed report, failure count |
| Recovery time/completeness | start to completion, restored eligible files / requested files, exclusions and failures |
| Integrity | expected vs restored SHA-256 per file, mismatch count |
| Offline | repeat install/launch and core operations with network disconnected and record failures |

Use repeated runs, explicit units, raw results and scripts when implemented. Targets are engineering goals, never measured results. No benchmark has been run.
