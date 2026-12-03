# Development plan

Every gate requires documented design, automated tests appropriate to the phase, independent review where supported, verified fixes, regression tests, documentation and an evidence-based report. Tests below are future acceptance requirements, not results. Each phase depends on all listed predecessors passing its gate; incomplete prerequisites block dependent completion.

| Phase | Dependencies | Deliverables | Tests and completion gate |
|---|---|---|---|
| 0 | Brief | contracts, threat model, skills, plans | validate documents/skills, review architecture and security, report gaps |
| 1A | 0 | versioned models, SQLite migrations, entropy/signature analyzers | schema round trips and invalid data, migration rollback/restart, bounded reads, empty/inaccessible/changing files; independent review |
| 1B | 1A-R | observational monitor, normalization, bounded queue, event-only canary evidence | benign Windows operations in disposable roots, overflow/degraded cases, database failures, lifecycle and shutdown; no claim of complete coverage |
| 2A | 1B | windows, explainable multi-signal rules and incidents | labelled benign and synthetic traces, window boundaries, duplicates, missing features, evidence and false alerts; no accuracy claims beyond data |
| 2B | 2A | reproducible Isolation Forest training/inference and evaluation | session split/leakage checks, seeded reruns, artifact compatibility, fallback, independent held-out comparisons and limitations |
| 3A | 1B, 2A | process investigation, versioned verified recovery | PID reuse/unknown attribution, safe destinations, corrupt blobs, mismatch, interruption, no overwrite without consent; disposable fixtures only |
| 3B | 2A, 3A | authenticated API, WebSocket, audit | authentication, origin/host, unauthorized handshake, invalid inputs, sequence gaps, slow clients, integration and shutdown |
| 4A | 0 | Operate mode design system and accessible frontend | visual review, keyboard, contrast, states, responsive desktop and offline assets; no fake production data |
| 4B | 3B, 4A | live dashboard and investigation/recovery flow | Playwright integration, disconnected/stale/reconnect, telemetry truth, failures and verified recovery in fixtures |
| 5 | 2B, 3A, 4B | benchmark harness, raw results and report | reproducibility, equal datasets, timing/coverage denominators, integrity checks, resource measurement, no superiority claims |
| 6 | 4B | Electron supervisor, packaged backend and installer pipeline | sandbox/IPC/auth security, offline start/stop, tray, upgrade/uninstall and clean Windows VM testing |
| 7 | 5, 6 | independent security and UX audit | scoped independent review, exploit/negative tests, triaged findings and fixes; rerun affected checks |
| 8 | 7 | final regression, AegisFS.exe and Windows installer | full automated and clean-machine smoke tests, artifact integrity, documented known limitations and evidence |

Final artifacts are objectives, not present. No phase may claim complete based on a proposed test alone. Maintain a reproducible environment and record any blocker or justified stack change.

## Phase 1A-R scope revision and Phase 1B gate

Original Phase 1A required safe creation and inspection of disposable canaries. Restricted acceptance defers creation and supports observation only for explicitly controlled pre-existing fixtures; it does not imply the original requirement was met. The reason is an independently identified path-replacement race and the absence of a verified handle-relative Windows boundary. Phase 1B may implement observational monitoring only after reviewers accept the restricted foundation; event paths must not cause reads or mutations in uncontrolled trees. Any backup, restore or expanded directory support requires a separate design and tests for platform containment, races and failures before implementation.


Phase 1B deliberately defers rolling backup, automatic copying and restoration. Backup metadata is not a backup or evidence of recoverability. A separately reviewed, explicitly authorized scope must establish safe containment, retention, atomicity and verified recovery before active backup work.


Phase 2A evaluates fixed data-only synthetic sessions and separately collected benign Windows observations. Its heuristic defaults are not calibrated security claims. Phase 2B requires consented/provenanced normal training data, session-separated splits, a versioned feature contract, reproducible artifacts and a fresh independent test; Phase 2A data-only scenarios do not establish ransomware accuracy.


Phase 2B uses a small real benign disposable-session dataset and a separately collected fresh benign test set; it does not establish production or malware performance. Supervised Random Forest remains deferred until representative, independently labeled data and an independent test exist. Phase 3A remains subject to its own approved scope and containment/recovery safety prerequisites.


Phase 3A recovery acceptance is blocked: two pre-implementation security reviews found no existing verified handle-relative Windows containment and safe publication mechanism. Investigation and fail-closed contracts can be developed independently, but metadata is not a snapshot. Do not mark active backup, integrity verification, recovery demonstration or recovery benchmark complete without a separately reviewed design and real tests.


Phase 3A scope was expressly revised to accept the reviewed investigation subset, while the original active recovery verdict remains FAIL. Phase 3B is a local backend only. Frontend work must honor unavailable recovery, partial API typing, private capability bridging and telemetry loss semantics; no Restore control should imply an operation exists.

## Phase 4A implementation scope

The frontend implements the six observational screens, locally bundled visual assets, a disconnected transport and static export configuration. It does not implement an Electron host, privileged supervisor, live integration, response or recovery. Progression requires the independent review and verification evidence in [progress](PROGRESS.md); Phase 4B is the proposed narrowly privileged integration boundary in [integration plan](FRONTEND_INTEGRATION_PLAN.md).

## Phase 4B final acceptance status

The final integration uses the existing model and recorded historical benchmarks; acceptance depends on the evidence and independent review recorded in [progress](PROGRESS.md). No installer, recovery or containment is included. Phase 5 does not begin as a consequence of implementation alone.

## Phase 5 evaluation scope

The frozen detector comparison, controlled collection, performance measurements and benchmark display are documented in [progress](PROGRESS.md). Acceptance is restricted to the recorded evidence and does not authorize a future phase, retraining, response, recovery, or deployment.

## Phase 6 directory packaging

The Windows x64 directory build and restricted development-machine acceptance are recorded in [release verification](RELEASE_VERIFICATION.md) and [progress](PROGRESS.md). Clean-machine and independently isolated offline execution remain pending. The unsigned build is not an installer or release certification; installer lifecycle and updates remain later gates.
