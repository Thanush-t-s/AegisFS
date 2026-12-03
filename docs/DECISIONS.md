# Decision record

- **D01 â€” Phase scope:** Phase 0 is documentation and skills only; no code, model, executable or installer. Rationale: explicit brief.
- **D02 â€” Local architecture:** Python services plus a Next.js UI in Electron, isolated modules, SQLite and bounded queues. Rationale: requested stack and offline operation; exact package versions deferred until compatibility testing.
- **D03 â€” Observation:** Watchdog observes rather than intercepts; no guaranteed complete event stream or pre-change snapshot. Surface loss, staleness and recovery gaps.
- **D04 â€” Security:** authenticated per-launch local capability, origin/host checks, renderer isolation, explicit recovery and containment approval, least privilege. Same-user compromise is outside claimed protection.
- **D05 â€” Backup:** immutable version records, best-effort baseline/capture, atomic publication and SHA-256 checks; local hashes are integrity checks, not authenticity guarantees. Retention design remains open.
- **D06 â€” ML:** Isolation Forest only when trusted trained model exists; rule-only fallback with unavailable state. Supervised classification deferred pending representative data.
- **D07 â€” Design:** warm, restrained light Operate direction, brief-derived, with Impeccable as primary design authority; no frontend implementation or visual validation in Phase 0.
- **D08 â€” Skill placement:** `.agents/skills/<name>/SKILL.md` is the repository-local convention; session discovery may require reload. Validate files independently and never install unreviewed third-party skills.

- **D09 â€” Phase 1A environment:** use a per-user virtual environment and OS temporary roots outside OneDrive; SQLite and runtime data should also be outside sync. Pin runtime and development transitive dependencies separately; package hashes and vulnerability audit remain outstanding.
- **D10 â€” Persistence:** schema version 1, explicit connection-per-unit-of-work transactions and per-connection foreign keys. Defer WAL and a dedicated single writer until integration and interruption tests. Identical event replays are idempotent; conflicting payloads with the same ID are rejected.
- **D11 â€” Canaries and sampling:** Canary file operations are deferred following a path-race review; only metadata registration and comparison are implemented. File samples are bounded but require caller-controlled stable paths; unavailable and changed observations are not interpreted as malware.

- **D12 — Restricted fixture boundary:** Phase 1A-R uses an explicit read-only boundary for pre-existing controlled disposable fixtures. Registration is metadata-only; creation is unsupported. The original automatic-creation requirement is deferred because path checks cannot eliminate replacement races. Uncontrolled directories, adversarial access and active operations require a separately verified platform mechanism.

- **D13 — Observational ingestion:** Watchdog 6.0.0 on controlled disposable roots, bounded application queue, single per-event SQLite writer, explicit health and loss accounting. OS notification loss cannot be derived from application counters. No event-triggered file operations.
- **D14 — Backup deferral:** Phase 1B implements no automatic backup or restore; metadata alone cannot protect data. Active backup requires a separate security-reviewed and authorized scope.

- **D15 — Behavioural windows:** monotonic session-relative 10/60-second hypothesis windows, bounded by stream/event caps; retain unknown classifications and signal capacity/late limitations.
- **D16 — Risk and quality:** deterministic rate baseline and weighted rules share observations; score is not a probability, signals can be correlated, and monitoring/evidence quality is separate from risk.
- **D17 — Incidents and comparisons:** persist bounded root/session incident groups under SQLite v2, with explicit lifecycle and no automatic closure; fixed synthetic held-out comparisons and separate real benign observations do not establish real-world performance.

- **D18 — ML data and artifacts:** session-separated, reviewed benign data; schema v1 fixed feature order, zero-plus-availability for missing evidence. Export bounded numerical JSON, no pickle loading; a trusted local directory is an explicit caller assumption and SHA-256 is not authenticity.
- **D19 — Limited validation:** 32/64 candidates tie under a validation-minimum threshold with six sessions; no meaningful model ranking can be claimed. An AND hybrid was selected experimentally on circular and canary-confounded validation, and rules remain the operational default.
- **D20 — Worker limitations:** optional bounded numerical inference shares detection worker, so slow inference can delay rule processing and produce visible queue loss; no automatic retraining or hard timeout.

- **D21 — Recovery containment gate:** two independent pre-implementation design reviews found no existing verified Windows handle-relative mechanism for safe snapshot publication or recovery. Keep all active snapshot, integrity and restore operations unsupported rather than silently weakening the accepted threat model.
- **D22 — Investigation and privacy:** inspect persisted incident evidence with explicit missing fields; psutil observations are read-only process metadata, not file-event attribution. No command line, environment or process-control interface.

- **D23 — Authorized Phase 3A restricted closure:** accept the independently reviewed read-only investigation subset while preserving the original recovery FAIL. Active backup, verification, restore and automatic containment remain unsupported and deferred.

- **D24 — Local API boundary:** capability over private supervisor pipe and header, loopback peer/Host, exact WS origin, no permissive browser CORS, bounded queues and inputs. Electron main-process proxy remains future work.
- **D25 — Honest telemetry:** notifications are best effort, sticky gap over 1,000 incidents; stale results are historical; no recovery, containment or unproven model/benchmark data is invented.

## Phase 4A frontend decisions

The desktop application uses a static-export-compatible Next.js shell and pinned local dependencies, with Inter and Lucide assets bundled. Normal runtime uses an unavailable snapshot: no fixtures, credentials, direct browser API connection or placeholder telemetry are shipped as live data. The event chart summarizes only the supplied bounded page; benchmark records require explicit provenance. Report export and unsupported response/recovery functions are unavailable. The backend telemetry worker state is distinct from sequence-gap status; the latter is unavailable until a future bridge supplies it. Incident lists describe retrieved pages rather than claiming newest-first order.

A future supervised transport is deliberately deferred to Phase 4B: the trusted host must generate and protect per-launch capability credentials, preserve exact Origin, validate payloads and surface sequence gaps. Browser CORS preflight remains unsupported. Dependencies come from npm and are pinned in the lockfile; npm install script approval was not bypassed. Existing Phase 3A/3B limits and the previously policy-blocked temporary directory remain unchanged.

## Phase 4B work in progress

A proposed supervisor changes launcher startup to bind a loopback socket in the owned child and announce the selected port through inherited stdout before authenticated readiness checks. This replaces a reviewed probe-and-release design that could send a capability to an unrelated listener. Startup cancellation and telemetry gap reporting need continued verification. The real Electron runtime gate is currently unverified because its executable was absent after installation. No security or live integration acceptance follows from these provisional changes.

## Phase 4B-R decisions

Electron 45.6.0 installation uses its official local on-demand command with embedded checksum verification. The original missing binary was consistent with deferred installation, not an established policy block. A transient TLS termination occurred before a successful retry. The browser suite uses an isolated Next build directory and a separate loopback port; the user-owned development server is not terminated. Live event pages request descending observation order; the API defaults to ascending for compatibility and pagination remains offset-based.

## Phase 4B final integration decisions

The supervisor selects the original local Phase 2B freeze by fixed path and passes it to the backend; the renderer cannot select model paths. The backend uses the bounded numerical JSON loader and checks the recorded payload digest before enabling inference. Missing, damaged or mismatched artifacts leave the deterministic rules active and report the model unavailable. A digest checks identity/integrity against a recorded value; it does not establish authenticity or defend against a same-user attacker.

To address a reproduced loopback replacement attack, the owned backend binds its socket and creates a per-launch TLS certificate. The supervisor receives the public certificate over the inherited child pipe and validates the TLS chain, loopback identity and exact certificate fingerprint for HTTPS and WSS before sending the capability. Credentials and pending HTTP requests are invalidated on child exit or shutdown. On Windows, the private key is created beneath the verified local AegisFS parent in an atomically restricted current-user ACL directory. Ancestor checks are path-based and fail closed for unsupported or unsafe ACLs; administrator and same-user compromise remain outside the threat boundary, and abnormal termination may leave a protected ephemeral key behind.

## Phase 5 benchmark decisions

Freeze the existing rules, original numerical Isolation Forest and AND fusion before examining Phase 5 outcomes; do not retrain or tune on these data. Record the frozen configuration and metric definitions in `benchmarks/phase5/freeze.json`, and require the independent pre-score review to bind its digest and the final synthetic fixture digest. Replay complete eligible sessions identically for each approach; report unassessed idle sessions and unknown upstream loss separately. The synthetic fixture is inert metadata, constructed with knowledge of detector inputs, and is not evidence of malware detection in the wild.

Keep deterministic rules as the operational default. No performance optimization was accepted: observed refresh activity was not sufficient causal evidence to change freshness behavior. Runtime profiles and computational microbenchmarks are measurements, not a before/after improvement claim. The interface exposes bounded sanitized aggregates, with absent local artifacts reported as unavailable.

## Phase 6 release decisions

Use a one-directory PyInstaller backend and an Electron Builder unpacked Windows x64 directory, no installer or update mechanism. The console subsystem remains enabled to preserve supervised pipes; the child is hidden. Development and packaged resource selection are explicit, with no packaged fallback to developer Python. Runtime NumPy, SciPy and scikit-learn remain bundled because original model validation imports them. Pin the bundled sanitized Phase 2B and Phase 5 records and include the Phase 2A controlled summary with its limitations. The existing disposable root stays under OS temp because TrustedFixtureRoot deliberately requires it; no containment boundary was broadened.

The unsigned build is for internal research, and its file manifest identifies bytes rather than publisher origin. `tar` 8.0.2 is pinned as a build dependency override after the npm audit identified high-severity advisories; six moderate minimatch build-tool advisories remain for trusted build inputs. The initial notices collector included unrelated package files and exposed developer paths in an intermediate local build; it was narrowed to distribution license files and the next artifact was scanned again. Phase 5 profiling did not implement optimization despite the historical checkpoint title.

## Phase 7 decisions

Use Electron's user-data-profile single-instance lock before startup. Display only the authenticated, server-provisioned temporary root paired with its existing ID; renderer path input remains unsupported. Publish median first-alert latencies computed from validated frozen synthetic records and explicitly disclose that detected subsets differ. Preserve the established Inter-based design, no security weakening, no retraining and no Phase 5 optimization claim. The six moderate minimatch advisories remain in the build-only dependency graph; a major override or npm's breaking suggested downgrade was not assumed safe.


## Phase 8 installer decisions — 2026-12-03

Use the pinned electron-builder NSIS per-user target on a separately verified copy of the accepted Phase 7 bundle. Disable shortcuts, launch after install, elevation helper and automatic app-data deletion. A narrow running-process check replaces the default process-killing behavior; a target guard refuses populated unregistered folders. Generate an explicit per-file uninstall list from the accepted manifest and remove directories only if empty. When removal fails, report the error and retain registration; prior deletions may still make the install partial. Silent unattended removal is unsupported because the child may show an error dialog and the launcher exit status does not prove completion. Reinstall can repair the tested locked-file case; general interruption recovery is not established. Record unsigned same-host evidence and preserve clean-machine, isolated offline, signed external distribution, upgrade and rollback as gates.
