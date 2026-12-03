# AegisFS demonstration script

Use the installed application only after its installation has actually been verified on the demonstration machine. Open the displayed application-managed temporary folder, and create only disposable notes inside it. The folder is removed on normal shutdown. Do not use personal documents or malware. Never promise that these ordinary operations will trigger an incident.

## Three minutes

**0:00–0:25 — Problem.** Signature-based methods and single thresholds can miss novel behavior or raise alerts on benign bursts. AegisFS is a research prototype for observing file activity and explaining rule and anomaly signals, not a replacement for antivirus.

**0:25–0:50 — Architecture.** Windows Watchdog supplies events to a bounded queue and SQLite. Sliding windows feed deterministic rules and a frozen Isolation Forest. A supervised FastAPI backend communicates with Electron over authenticated loopback TLS pinned to its per-launch certificate. Unknown upstream loss and path-race limits remain.

**0:50–1:40 — Live workflow.** Launch the verified installed app; show the actual temporary root in Overview. Start monitoring. In that root create an ordinary note, wait for the event, then separately append a line. Open Live Activity and Detection Intelligence. Point out that a rule score is uncalibrated and that the model's anomaly score is not a malware probability. Stop monitoring when finished. If an event is delayed, use the troubleshooting plan rather than claiming success.

**1:40–2:20 — Benchmark Laboratory.** Show the four-row Phase 5 table. Rules alerted on 33/36 constructed suspicious sessions and 11/27 assessed benign sessions; hybrid alerted on 29/36 and 4/27. These are controlled metadata cases and one-host benign workloads, not real-world malware accuracy. The three idle sessions without assessments are excluded. First-alert medians cover only each method's detected synthetic subset, and those subsets differ.

**2:20–2:45 — Incidents.** If a real benign incident is present, label its source and inspect potential paths, evidence quality and timeline. Process attribution is unavailable. Otherwise, if the previously verified screenshot is available and its use is authorized, show it as historical evidence, not live telemetry; never imply a benign incident is an attack. JSON export, automatic containment and recovery are unavailable.

**2:45–3:00 — Close.** This is a local, explainable prototype with real controlled monitoring and experimental model context. It is unsigned, has unknown upstream loss, and needs clean-machine, offline-isolation, security and release validation before any external distribution.

## Five-minute extension

Add 30 seconds explaining queue health, known drops versus unknown upstream loss and the read-only observation boundary. Spend 45 seconds on the original model's 32 trees, 15 features, benign training and fixed threshold; its score is not a probability. Spend 45 seconds on all four benchmark rows, missing synthetic sessions, author knowledge and canary confounding. Use the final 30 seconds for unsupported recovery/containment and the documented future validation gates.
