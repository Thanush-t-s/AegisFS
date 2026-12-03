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


## Phase 2A controlled comparison

`python -m backend.tests.evaluate_detection` compares the same predeclared data-only synthetic development and held-out sessions with fixed default configuration. It reports alerts per assessment and session, first alert elapsed from fixture onset, supporting event counts, evidence/quality, shared-engine processing latency, process CPU time, and peak Python-traced allocation. Timing is for one engine pass producing both results, not isolated detector costs; traced allocation is not process RSS. Labels describe fixture construction, not real attacks. `python -m backend.tests.evaluate_benign_windows` separately captures and replays a small benign disposable Windows session. These small nonrepresentative samples cannot establish population false-positive rates, detection accuracy or superiority. No threshold tuning on held-out fixtures was performed.


## Phase 2B comparison

The freeze script compared rule-only, rule-or-anomaly and rule-and-anomaly on six validation benign sessions and one previously constructed suspicious session; it selected AND by the stated criterion. This apparent validation false-alert difference is circular: the threshold equals the minimum validation session score, forcing zero IF and AND benign validation alerts. The single synthetic validation session includes a canary and the benign fixtures do not. CPU cost was measured afterward, not used for strategy selection. The selected fusion is experimental, not evidence of improved false-positive behavior; rules remain operational default.

The fresh benign set contains six sessions and 142 windows, with only 1.687 seconds combined monitoring time. Per-hour rates are extrapolations from that short duration and not practical population rates. Synthetic suspicious traces were already seen during earlier work, contain canary triggers and are not real attacks or an independent malware test. See PROGRESS.md for denominators, results and timing. Repeated benchmark modes have different work: rules includes feature extraction, IF-only uses a precomputed vector, hybrid includes both. Tracemalloc affects timings; sampled Windows working set is not isolated per-mode memory consumption.


No Phase 3A recovery benchmark is possible without implemented and accepted snapshot/recovery operations. Do not substitute metadata operations or estimated timings for measured recovery. Phase 5 should also address the extremely short Phase 2B benign evaluation duration with longer sessions and independent scenarios.


Investigation-only timing (not recovery): on Intel Core i7-10610U, 8 logical processors, Windows 10.0.26200, Python 3.12.10, `python -m backend.tests.benchmark_investigation` generated and serialized a report for five synthetic event references over ten repetitions using `perf_counter_ns`: mean 12.146 ms, minimum 10.695 ms, maximum 14.825 ms. The SQLite database was a disposable temporary file. This is a small local measurement, not a recovery benchmark or performance target.


## Phase 4B historical record contract

The authenticated benchmark endpoint may return a version 1 historical summary, with at most 32 numeric records, derived from the fixed local evaluation records. Each record has a measure, numeric value, unit, detector/scope and source. The summary is read from the original Phase 2B `fresh_results.json` and `frozen.json` in the documented local freeze directory with bounded reads and fixed integrity digests. Missing, altered or invalid records result in unavailable status. The specific recorded timing summary in PROGRESS.md is read with a size bound and an unambiguous pattern; if it is missing or changed, timing results are omitted. Raw timing output was not located. It contains no paths, event contents, private datasets or live measurements. Original local artifacts are not distributed. Invalid frontend records are rejected. This historical summary cannot establish artifact authenticity or replace a reproducible full benchmark.

The original freeze directory is `%LOCALAPPDATA%/AegisFS/phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77`: `fresh_results.json` identifies fresh dataset SHA-256 `d91447b5aa0b6aca74a6877a96097a40eb8ba25ee33fe501e4c18e698ae0ff9c`; `frozen.json` identifies training dataset SHA-256 `1cfcc9ed195746f0be55a3c81f608aa30c3580fdc72ab91e4b2e2ea0cf24a6cb`. The original raw timing output was not located; the three displayed means are transcribed from the recorded PROGRESS.md summary. Dataset hashes identify inputs but do not authenticate them.

## Phase 4B runtime measurement scope

The controlled desktop harness records five startups, ten event observations and thirty one-second samples for each idle and active interval. Readiness is a polling upper bound; assessment timestamp changes are not event-ID correlated and cannot establish causal per-event assessment latency. Summed RSS can double count shared pages, and CPU sampling may miss exiting children. This small local experiment does not establish operational performance or product superiority.

The final controlled harness correlates each sampled file creation with its persisted event ID in a current assessment and the matching UI timestamp. The time includes backend/API/UI polling and other events may share a window. Raw sampled results and exact trial counts are recorded in PROGRESS.md; they are not generalized performance claims.

## Phase 5 execution

See [methodology](BENCHMARK_METHODOLOGY.md), [results](BENCHMARK_RESULTS.md), and [performance](PERFORMANCE_REPORT.md) for the frozen comparisons, inclusion criteria, exact units, observed results and limitations. Thirty sequential disposable sessions covered 1,830 seconds; three idle sessions had no assessments. Independent synthetic metadata covers controlled variations, not actual malware. Runtime timings use the development desktop on one host; summed RSS includes shared pages.
