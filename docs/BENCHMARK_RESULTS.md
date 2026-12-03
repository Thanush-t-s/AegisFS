# Phase 5 benchmark results

Generated from sanitized evaluator output; values are observations of this evaluation, not product or population accuracy claims.

Frozen configuration SHA-256: `f7a6d5c98a366cfcfac7c2dfacc8b24c343140d3d5d00c02ec24e8aa1bc1af3c`. Benign input SHA-256: `75471fe44ae4c1e4320b7b0b7f5924d141d9a037a9f2f3accb792b6ff94caa72`. Synthetic input SHA-256: `1317db7d9526ac05f32c881283b756644288d6e4b3dd533618204bde0553a7a8`. Digests identify bytes, not authenticity.

## Real benign observations

Collected 30 sessions; eligible 30, excluded 0. Eligible observed time 1830.015 seconds; 1851 bounded events, 0 outside observation intervals. Active zero-event sessions: 0 (0.000 seconds).

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 14 / 27 (34.0%–69.3%) | 0 / 3 / 30 | 123 / 1851 | 23 / 45.246 | not applicable | 13 |
| Multi-signal rules | 11 / 27 (24.5%–59.3%) | 0 / 3 / 30 | 185 / 1851 | 22 / 43.278 | not applicable | 16 |
| Isolation Forest | 7 / 27 (13.2%–44.7%) | 0 / 3 / 30 | 33 / 1851 | 14 / 27.541 | not applicable | 20 |
| Experimental hybrid | 4 / 27 (5.9%–32.5%) | 0 / 3 / 30 | 23 / 1851 | 10 / 19.672 | not applicable | 23 |

## Synthetic metadata scenarios

Total sessions: 48. These are constructed metadata, not real attacks.

### Constructed suspicious all

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 23 / 36 (47.6%–77.5%) | 0 / 0 / 36 | 288 / 1161 | 24 / not applicable | 5.333 [2.527, 22.128] (n=23) | 13 |
| Multi-signal rules | 33 / 36 (78.2%–97.1%) | 0 / 0 / 36 | 744 / 1161 | 38 / not applicable | 3.520 [0.612, 29.883] (n=33) | 3 |
| Isolation Forest | 30 / 36 (68.1%–92.1%) | 0 / 0 / 36 | 569 / 1161 | 47 / not applicable | 4.325 [0.440, 29.883] (n=30) | 6 |
| Experimental hybrid | 29 / 36 (65.0%–90.2%) | 0 / 0 / 36 | 536 / 1161 | 43 / not applicable | 4.391 [0.625, 29.883] (n=29) | 7 |

### Constructed suspicious no canary metadata

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 12 / 18 (43.7%–83.7%) | 0 / 0 / 18 | 131 / 552 | 12 / not applicable | 6.039 [2.849, 22.128] (n=12) | 6 |
| Multi-signal rules | 16 / 18 (67.2%–96.9%) | 0 / 0 / 18 | 339 / 552 | 18 / not applicable | 3.683 [0.625, 25.723] (n=16) | 2 |
| Isolation Forest | 14 / 18 (54.8%–91.0%) | 0 / 0 / 18 | 245 / 552 | 21 / not applicable | 4.577 [0.440, 12.702] (n=14) | 4 |
| Experimental hybrid | 14 / 18 (54.8%–91.0%) | 0 / 0 / 18 | 229 / 552 | 20 / not applicable | 4.577 [0.625, 25.723] (n=14) | 4 |

### Constructed suspicious positive canary

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 11 / 18 (38.6%–79.7%) | 0 / 0 / 18 | 157 / 609 | 12 / not applicable | 5.333 [2.527, 9.828] (n=11) | 7 |
| Multi-signal rules | 17 / 18 (74.2%–99.0%) | 0 / 0 / 18 | 405 / 609 | 20 / not applicable | 2.942 [0.612, 29.883] (n=17) | 1 |
| Isolation Forest | 16 / 18 (67.2%–96.9%) | 0 / 0 / 18 | 324 / 609 | 26 / not applicable | 4.069 [0.511, 29.883] (n=16) | 2 |
| Experimental hybrid | 15 / 18 (60.8%–94.2%) | 0 / 0 / 18 | 307 / 609 | 23 / not applicable | 4.391 [0.739, 29.883] (n=15) | 3 |

### Benign confounder all

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 5 / 12 (19.3%–68.0%) | 0 / 0 / 12 | 65 / 375 | 5 / not applicable | 4.067 [2.490, 11.050] (n=5) | 7 |
| Multi-signal rules | 9 / 12 (46.8%–91.1%) | 0 / 0 / 12 | 167 / 375 | 12 / not applicable | 4.121 [0.836, 11.939] (n=9) | 3 |
| Isolation Forest | 9 / 12 (46.8%–91.1%) | 0 / 0 / 12 | 99 / 375 | 11 / not applicable | 8.345 [0.701, 33.479] (n=9) | 3 |
| Experimental hybrid | 8 / 12 (39.1%–86.2%) | 0 / 0 / 12 | 96 / 375 | 10 / not applicable | 7.649 [0.836, 19.738] (n=8) | 4 |

### Benign confounder no canary metadata

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 2 / 6 (9.7%–70.0%) | 0 / 0 / 6 | 38 / 195 | 2 / not applicable | 4.031 [3.995, 4.067] (n=2) | 4 |
| Multi-signal rules | 4 / 6 (30.0%–90.3%) | 0 / 0 / 6 | 86 / 195 | 5 / not applicable | 3.905 [0.836, 11.939] (n=4) | 2 |
| Isolation Forest | 4 / 6 (30.0%–90.3%) | 0 / 0 / 6 | 63 / 195 | 6 / not applicable | 3.905 [0.701, 19.622] (n=4) | 2 |
| Experimental hybrid | 4 / 6 (30.0%–90.3%) | 0 / 0 / 6 | 62 / 195 | 6 / not applicable | 3.905 [0.836, 19.622] (n=4) | 2 |

### Benign confounder positive canary

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 3 / 6 (18.8%–81.2%) | 0 / 0 / 6 | 27 / 180 | 3 / not applicable | 5.165 [2.490, 11.050] (n=3) | 3 |
| Multi-signal rules | 5 / 6 (43.6%–97.0%) | 0 / 0 / 6 | 81 / 180 | 7 / not applicable | 8.345 [2.490, 10.760] (n=5) | 1 |
| Isolation Forest | 5 / 6 (43.6%–97.0%) | 0 / 0 / 6 | 36 / 180 | 5 / not applicable | 17.444 [6.952, 33.479] (n=5) | 1 |
| Experimental hybrid | 4 / 6 (30.0%–90.3%) | 0 / 0 / 6 | 34 / 180 | 4 / not applicable | 12.895 [6.952, 19.738] (n=4) | 2 |

## Benign category breakdown

### archives

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 3 / 4 (30.1%–95.4%) | 0 / 0 / 4 | 9 / 260 | 4 / 56.693 | not applicable | 1 |
| Multi-signal rules | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 260 | 0 / 0.000 | not applicable | 4 |
| Isolation Forest | 2 / 4 (15.0%–85.0%) | 0 / 0 / 4 | 4 / 260 | 2 / 28.346 | not applicable | 2 |
| Experimental hybrid | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 260 | 0 / 0.000 | not applicable | 4 |

### copies

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 218 | 0 / 0.000 | not applicable | 4 |
| Multi-signal rules | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 218 | 0 / 0.000 | not applicable | 4 |
| Isolation Forest | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 218 | 0 / 0.000 | not applicable | 4 |
| Experimental hybrid | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 218 | 0 / 0.000 | not applicable | 4 |

### development

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 3 / 3 (43.9%–100.0%) | 0 / 0 / 3 | 28 / 236 | 6 / 118.033 | not applicable | 0 |
| Multi-signal rules | 3 / 3 (43.9%–100.0%) | 0 / 0 / 3 | 28 / 236 | 6 / 118.033 | not applicable | 0 |
| Isolation Forest | 0 / 3 (0.0%–56.1%) | 0 / 0 / 3 | 0 / 236 | 0 / 0.000 | not applicable | 3 |
| Experimental hybrid | 0 / 3 (0.0%–56.1%) | 0 / 0 / 3 | 0 / 236 | 0 / 0.000 | not applicable | 3 |

### directories

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 4 / 4 (51.0%–100.0%) | 0 / 0 / 4 | 78 / 444 | 8 / 113.386 | not applicable | 0 |
| Multi-signal rules | 4 / 4 (51.0%–100.0%) | 0 / 0 / 4 | 78 / 444 | 8 / 113.386 | not applicable | 0 |
| Isolation Forest | 1 / 4 (4.6%–69.9%) | 0 / 0 / 4 | 5 / 444 | 1 / 14.173 | not applicable | 3 |
| Experimental hybrid | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 444 | 0 / 0.000 | not applicable | 4 |

### documents

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 1 / 4 (4.6%–69.9%) | 0 / 0 / 4 | 1 / 180 | 1 / 15.385 | not applicable | 3 |
| Multi-signal rules | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 180 | 0 / 0.000 | not applicable | 4 |
| Isolation Forest | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 180 | 0 / 0.000 | not applicable | 4 |
| Experimental hybrid | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 180 | 0 / 0.000 | not applicable | 4 |

### idle

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 0 / 0 (unavailable) | 0 / 3 / 3 | 0 / 0 | 0 / 0.000 | not applicable | 0 |
| Multi-signal rules | 0 / 0 (unavailable) | 0 / 3 / 3 | 0 / 0 | 0 / 0.000 | not applicable | 0 |
| Isolation Forest | 0 / 0 (unavailable) | 0 / 3 / 3 | 0 / 0 | 0 / 0.000 | not applicable | 0 |
| Experimental hybrid | 0 / 0 (unavailable) | 0 / 3 / 3 | 0 / 0 | 0 / 0.000 | not applicable | 0 |

### renames

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 3 / 4 (30.1%–95.4%) | 0 / 0 / 4 | 7 / 260 | 4 / 61.538 | not applicable | 1 |
| Multi-signal rules | 4 / 4 (51.0%–100.0%) | 0 / 0 / 4 | 79 / 260 | 8 / 123.077 | not applicable | 0 |
| Isolation Forest | 4 / 4 (51.0%–100.0%) | 0 / 0 / 4 | 24 / 260 | 11 / 169.231 | not applicable | 0 |
| Experimental hybrid | 4 / 4 (51.0%–100.0%) | 0 / 0 / 4 | 23 / 260 | 10 / 153.846 | not applicable | 0 |

### temporary

| Detector | Alerted / complete assessed (95% Wilson CI) | Partial / unavailable / total | Alert windows / available windows | Episodes / observed hour | Detected latency median [min, max] seconds | Not alerted (complete) |
|---|---:|---:|---:|---:|---:|---:|
| Event-rate baseline | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 253 | 0 / 0.000 | not applicable | 4 |
| Multi-signal rules | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 253 | 0 / 0.000 | not applicable | 4 |
| Isolation Forest | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 253 | 0 / 0.000 | not applicable | 4 |
| Experimental hybrid | 0 / 4 (0.0%–49.0%) | 0 / 0 / 4 | 0 / 253 | 0 / 0.000 | not applicable | 4 |

## Benign deterministic rule contributions

Counts are contribution occurrences across rule-alert windows; signals can co-occur and are not independent.

| Signal | Alert windows with contribution |
|---|---:|
| delete_move | 79 |
| rate | 113 |
| spread | 185 |

### Rule contribution observations by benign category

Ranges are observed signal values in rule-alert windows only; thresholds and contributions are the recorded rule values.

| Category | Signal | Alert windows | Observed minimum | Observed maximum | Threshold | Contribution |
|---|---|---:|---:|---:|---:|---:|
| development | rate | 28 | 2.000 | 2.400 | 2.000 | 0.200 |
| development | spread | 28 | 10.000 | 12.000 | 10.000 | 0.200 |
| directories | rate | 78 | 2.000 | 2.500 | 2.000 | 0.200 |
| directories | spread | 78 | 10.000 | 12.000 | 10.000 | 0.200 |
| renames | delete_move | 79 | 5.000 | 6.000 | 5.000 | 0.200 |
| renames | rate | 7 | 2.000 | 2.000 | 2.000 | 0.200 |
| renames | spread | 79 | 10.000 | 12.000 | 10.000 | 0.200 |

### Features observed in benign Isolation Forest anomaly windows

These descriptive model-input ranges in anomaly windows do not identify causes or feature importance. No canaries were registered in the real benign runs; the live monitor passes a negative match (available=true), which is not a canary health test. Missing entropy and signature inputs are imputed zero with availability flags; zero is not proof that content was observed.

| Category | Feature | Anomaly windows with value | Observed minimum | Observed maximum |
|---|---|---:|---:|---:|
| archives | canary_available | 4 | 1.000 | 1.000 |
| archives | canary_events | 4 | 0.000 | 0.000 |
| archives | create_count | 4 | 0.000 | 0.000 |
| archives | delete_count | 4 | 0.000 | 0.000 |
| archives | directory_proportion | 4 | 0.750 | 0.833 |
| archives | duration_seconds | 4 | 10.000 | 10.000 |
| archives | entropy_available | 4 | 0.000 | 0.000 |
| archives | event_rate | 4 | 0.100 | 0.100 |
| archives | mean_entropy | 4 | 0.000 | 0.000 |
| archives | modify_count | 4 | 1.000 | 1.000 |
| archives | move_count | 4 | 0.000 | 0.000 |
| archives | signature_available | 4 | 0.000 | 0.000 |
| archives | signature_mismatches | 4 | 0.000 | 0.000 |
| archives | unique_paths | 4 | 1.000 | 1.000 |
| archives | unknown_proportion | 4 | 0.000 | 0.000 |
| directories | canary_available | 5 | 1.000 | 1.000 |
| directories | canary_events | 5 | 0.000 | 0.000 |
| directories | create_count | 5 | 0.000 | 0.000 |
| directories | delete_count | 5 | 0.000 | 0.000 |
| directories | directory_proportion | 5 | 0.750 | 0.857 |
| directories | duration_seconds | 5 | 10.000 | 10.000 |
| directories | entropy_available | 5 | 0.000 | 0.000 |
| directories | event_rate | 5 | 0.000 | 0.000 |
| directories | mean_entropy | 5 | 0.000 | 0.000 |
| directories | modify_count | 5 | 0.000 | 0.000 |
| directories | move_count | 5 | 0.000 | 0.000 |
| directories | signature_available | 5 | 0.000 | 0.000 |
| directories | signature_mismatches | 5 | 0.000 | 0.000 |
| directories | unique_paths | 5 | 0.000 | 0.000 |
| directories | unknown_proportion | 5 | 0.143 | 0.250 |
| renames | canary_available | 24 | 1.000 | 1.000 |
| renames | canary_events | 24 | 0.000 | 0.000 |
| renames | create_count | 24 | 0.000 | 6.000 |
| renames | delete_count | 24 | 0.000 | 0.000 |
| renames | directory_proportion | 24 | 0.286 | 0.750 |
| renames | duration_seconds | 24 | 10.000 | 10.000 |
| renames | entropy_available | 24 | 0.000 | 0.000 |
| renames | event_rate | 24 | 0.100 | 1.900 |
| renames | mean_entropy | 24 | 0.000 | 0.000 |
| renames | modify_count | 24 | 0.000 | 7.000 |
| renames | move_count | 24 | 1.000 | 6.000 |
| renames | signature_available | 24 | 0.000 | 0.000 |
| renames | signature_mismatches | 24 | 0.000 | 0.000 |
| renames | unique_paths | 24 | 2.000 | 12.000 |
| renames | unknown_proportion | 24 | 0.000 | 0.000 |

## Shared replay profile

Four-way replay: 3387 assessments; wall 7.036 seconds; process CPU 6.953 seconds; peak traced Python allocation 1606697 bytes; mean/max assessment pass 1881.429 / 30543.700 microseconds. Tracing affects timing; these are shared-pass measurements, not per-detector costs or process RSS.

## Interpretation and limitations

- Complete-case session proportions exclude partial and unavailable sessions; missingness can bias results. Event-free idle time has no event-derived assessments. Wilson intervals are illustrative only: one-host repeated workloads and stratified constructed scenarios do not establish population-sampling assumptions.
- Episode grouping resets after a non-alert or an alert gap over 60 seconds; rate denominators use eligible non-overlapping observation time. These short controlled sessions and bursty activity do not establish stable hourly population rates. An unavailable rate is not zero.
- Latency is event-relative, only among detected complete synthetic sessions; missed assessed sessions are shown separately. Windows overlap and are not independent samples.
- Synthetic labels reflect author-constructed scenarios informed by detector inputs, not real-world ransomware detection accuracy. The canary cohort changes both evidence availability and positive match, so their effects cannot be separated.
- Sessions are controlled workloads on one host, not a representative population; unknown upstream loss remains. Rules remain the operational default; ML and hybrid are experimental.
- Signal counts show recorded contributions, not causal proof. This report does not measure isolated detector cost or physical memory. See [methodology](BENCHMARK_METHODOLOGY.md) for design and limitations.
