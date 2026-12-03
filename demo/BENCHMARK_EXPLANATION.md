# Benchmark explanation

| Method | Constructed suspicious detected | Assessed benign with alerts | Median first alert among detected synthetic sessions |
|---|---:|---:|---:|
| Baseline | 23 / 36 | 14 / 27 | 5.333 s |
| Multi-signal rules | 33 / 36 | 11 / 27 | 3.520 s |
| Isolation Forest | 30 / 36 | 7 / 27 | 4.325 s |
| Experimental hybrid | 29 / 36 | 4 / 27 | 4.391 s |

Thirty real benign sessions contributed 1,830.015 seconds and 1,851 events on one host. Three idle sessions had no assessment, so the alert denominator is 27. The synthetic fixture contained 48 inert metadata sessions, including 36 constructed suspicious cases and 12 benign confounders. Its author knew detector inputs; canary availability and positive matches were confounded. Upstream loss remains unknown. Fixed detector configurations were scored without retraining. Different methods detected different subsets, so their latency medians do not describe identical cases.

These are controlled evaluation outcomes, not real-world ransomware recall or population false-positive rates. Rules remain the operational default; the hybrid is experimental. Phase 5 measured profiling data but did not implement or prove a runtime optimization. The detailed evidence is [here](../docs/BENCHMARK_RESULTS.md).
