# Hackathon evidence — Phase 5

AegisFS is a local observational prototype for explaining filesystem activity and associated detection signals. The restricted desktop runtime supervises an authenticated loopback backend, uses a sandboxed Electron renderer, and displays monitoring health, events and investigation context. Deterministic rules are the operational detector; Isolation Forest and rule-and-anomaly fusion are experimental context, not malware probabilities.

Verified capabilities and their limits are documented in [progress](PROGRESS.md), [desktop runtime](DESKTOP_RUNTIME.md), [model card](ML_MODEL_CARD.md), and [benchmark methodology](BENCHMARK_METHODOLOGY.md). Benchmark results and performance evidence are recorded separately after measurement and review. The system does not provide backup, recovery, automatic containment or definitive process attribution. No superiority over commercial security products is established.

## Controlled Phase 5 observations

| Approach | Benign sessions with alert / assessed | Constructed suspicious sessions detected / total |
| --- | ---: | ---: |
| Baseline | 14 / 27 | 23 / 36 |
| Rules | 11 / 27 | 33 / 36 |
| Isolation Forest | 7 / 27 | 30 / 36 |
| Hybrid AND | 4 / 27 | 29 / 36 |

Three of 30 benign sessions had no assessments and are excluded from those denominators. Sessions were short bursts on one host, while the suspicious cases were constructed inert metadata with known limitations. These counts do not establish real-world detection or false-positive rates. The [full results](BENCHMARK_RESULTS.md) explain alert episodes, latency, subgroup counts and uncertainty; the [performance report](PERFORMANCE_REPORT.md) describes local measurements and their limits.
