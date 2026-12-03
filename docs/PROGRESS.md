# Progress and evidence

## Phase 0
Status: documentation and skill foundations created; no application features, models, benchmarks or packaged artifacts. Initial workspace contained only `.git`; Git reported no commits. No teammate-provided files were found. Architecture and security reviews were performed by separate read-only subagents; their findings informed ARCHITECTURE.md and THREAT_MODEL.md. Review is of the design, not a security certification.

Environment observed: Windows, Python 3.12.10, Node v24.19.0, npm 11.17.0 and Git available. `pip show` did not find the requested Python libraries in the active interpreter; PyInstaller command was absent. These are development prerequisites, not proof of incompatibility. `npx playwright --version` resolved Playwright 1.65.2 through npm's temporary cache rather than demonstrating a project installation; the command unexpectedly fetched a package, and no browser or test run was verified. No dependencies were added to the repository. Next.js/Electron/PyInstaller clean-machine compatibility remains untested.

Impeccable 4.3.1 is installed and its instructions and context were read. UI UX Pro Max is installed and its documented guidance inspected, but is optional and was not used for generation. No Taste skill was found in searched local skill roots. No dedicated Context7 or Playwright MCP tool was exposed in the available tool inventory; no dedicated local Playwright skill was found in searched roots. Tool inventory is session-specific. Impeccable context was invoked with its no-download probe; it reported missing product context before creation. User explicitly delegated design choices and limited this phase to documentation, so no design-choice interaction or frontend workflow was performed. A newer Impeccable version was reported by its context command; it was not installed.

The desktop workspace dependency inventory also exposes bundled Node Playwright and playwright-core packages for browser automation; neither was executed or established as a project dependency. No browser test was run.

## Verification record
- `git status --short --branch` and `git log -1 --oneline`: no commits and an initially empty working tree. `rg --files` found no project files.
- `python --version`, `node --version`, `npm --version` and `python -m pip show ...`: versions and missing project Python packages as above. `pyinstaller --version` was unavailable. `npx playwright --version` returned 1.65.2 via temporary npm resolution; this was an unintended network/package-cache side effect.
- Impeccable `impeccable.cmd context` with `IMPECCABLE_LAUNCHER_PROBE=1`: succeeded, before product/design files existed; no download needed.
- Two separate read-only subagents reviewed architecture and security. Recommendations on authentication, backup atomicity, event loss, attribution and artifact trust were incorporated; there is no implementation to audit.
- Python checks confirmed all 15 requested documents exist and their relative Markdown links resolve. A separate Python check passed basic frontmatter/name/description, required instruction wording and trailing whitespace checks for all four skills and Markdown files.
- The skill-creator `quick_validate.py` was attempted with the active and bundled Python interpreters; both failed at import because PyYAML is missing. Basic checks are not a substitute for its full YAML validation; run the official validator when a trusted PyYAML environment is available.
- `git diff --check` returned zero, but the files are untracked, so the separate Markdown whitespace check provided coverage of their content. `git status --short --untracked-files=all` listed the 19 created Markdown files.

Phase 0 verdict: **PASS for the documentation scope**, with the validator limitation above. Phase 1A can start after establishing a pinned development environment; the missing packages and full skill validation remain outstanding. No runtime safety, accuracy or installability has been established.


## Phase 1A — incomplete

**Verdict: FAIL against the requested completion gate.** Shared Pydantic models, configuration, SQLite schema and metadata persistence, entropy, prefix signature inspection and a metadata-only canary registry are implemented. Safe creation and inspection of disposable canary files remain unimplemented: independent security review identified a path-replacement race, and the unsafe file operations were removed. File sampling also lacks handle-relative root containment and timeouts and is suitable only for caller-controlled, stable paths. Do not integrate either into adversarial monitoring. The canary requirement and safe filesystem integration must be completed and verified before the Phase 1A gate or Phase 1B readiness can be claimed.

Environment: Windows 10.0.26200, Python 3.12.10, pip 25.0.1; isolated environment at `%LOCALAPPDATA%\AegisFS\phase1a-venv`, system temp at `%LOCALAPPDATA%\Temp`, both outside OneDrive. This avoids routine sync interference with the venv and disposable pytest fixtures; the initial coverage run generated an ignored coverage file in the checkout, while the final run used `%LOCALAPPDATA%\AegisFS\phase1a.coverage`. Version-pinned runtime and development requirements installed from `https://pypi.org/simple`; `python -m pip install --index-url https://pypi.org/simple -r requirements-dev.txt` and `python -m pip check` succeeded in the venv. Versions are pinned but packages are not hash-locked, and no vulnerability audit was performed. No system security settings were changed.

Official skill validation: the installed skill-creator `quick_validate.py` was run with the venv Python for all four `.agents/skills` directories; all four returned `Skill is valid!`. This resolves the Phase 0 validator dependency limitation.

Final regression command (PowerShell, from repository root):

```powershell
$env:COVERAGE_FILE="$env:LOCALAPPDATA\AegisFS\phase1a.coverage"
& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing
```

Result: **36 passed, 0 failed, 0 skipped**, 98% statement coverage (362 statements, 7 missed), Python 3.12.10, pytest 8.4.2. The missing and changing-file tests include simulated permission and change errors; they do not prove real Windows ACL handling, concurrent path safety, I/O time bounds, or file stability. No adversarial reparse/junction test or production-grade durability test was run. Coverage does not prove security or completeness.

Two independent Terra High reviewers each ran the initial suite (31 passed) and re-reviewed the first corrections (35 passed). Architecture review identified event replay idempotency, read locking, initial migration rollback/restart coverage, incomplete FeatureWindow and explicit connection closure; those were addressed. Security review identified unsafe canary path races and unsafe path assumptions in analyzers; canary file operations were removed, sampling was bounded and restricted to regular files with explicit residual-risk documentation, and safe containment is still outstanding. Both reviewers' results predate the final small sampling-limit, model and connection changes; the final 36-test regression above was run by the primary agent.


## Phase 1A-R — restricted foundation

The Phase 1A-R request replaces the original automatic canary creation requirement for this restricted prototype: creation remains unsupported because separate path checks cannot prevent path replacement, and read-only observation is limited to pre-existing disposable fixtures whose entire path is controlled by the caller. This is **not** a retroactive PASS for the original Phase 1A requirement. The read-only boundary is not a handle-relative sandbox, does not resist adversarial path replacement or hard links, and does not guarantee timely opens. Uncontrolled user directories and event-triggered opens there remain unsupported. Registration is metadata-only. Canary observation distinguishes available, changed, missing, unavailable and rejected; discrepancies are evidence, not malware verdicts.

Baseline before application edits: `& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m pip check` reported no broken requirements; with `$env:COVERAGE_FILE="$env:LOCALAPPDATA\AegisFS\phase1ar-baseline.coverage"`, `& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing` returned **36 passed**, 98% coverage. No dependencies were reinstalled.

Final command:

```powershell
$env:COVERAGE_FILE="$env:LOCALAPPDATA\AegisFS\phase1ar-final.coverage"
& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
```

Result: **47 passed, 1 skipped, 0 failed**, 95% statement coverage (506 statements, 24 missed), Python 3.12.10 on Windows. Real Windows junction creation and rejection passed in disposable fixtures. The actual symlink test was skipped because Windows returned error 1314 (privilege not held); no security policy was changed. Permission failure, change during read, replacement after read, and unavailable identity were simulated. These tests do not prove safe adversarial races, actual ACL denial, hard-link isolation or a bounded open duration. Coverage is not security assurance.

Two independent Terra High reviewers executed the suite and reviewed the restricted boundary. Both approved observational Phase 1B work only within the documented prerequisites; neither approved adversarial paths or active operations. They identified a status ambiguity for a missing observation boundary; it was corrected to unavailable while mismatched registry or root ID remains rejected. The security reviewer independently rechecked the status correction and confirmed the finding resolved.

**Phase 1A-R verdict: PASS WITH RESTRICTED SCOPE**. Observational Phase 1B may be developed only for explicitly controlled disposable roots, without letting event paths authorize file reads or mutations; monitoring must surface loss and failure. Active canary creation, backup and restore require a separately verified platform containment design.


## Phase 1B — observational monitoring

**Verdict: PASS WITH RESTRICTED SCOPE.** Monitoring is limited to explicitly registered, caller-controlled disposable roots. The Watchdog callback-to-consumer application queue is bounded and instrumented; Watchdog's separate upstream queue is unbounded, and events lost or coalesced before callbacks, including queued notifications at shutdown, are not counted. No end-to-end memory bound or complete filesystem coverage is claimed. Canary matching uses exact registered spelling, which can miss case variants on Windows. Canary event evidence does not verify file content. Automatic backup, copying and restore remain deferred; metadata is not a backup.

Baseline before implementation: `git status --short --branch` was clean at `63a7cb8`; Python 3.12.10; `python -m pip check` reported no broken requirements; the full suite reported **47 passed, 1 skipped, 95% coverage**. Watchdog 6.0.0 was installed into the existing venv from `https://pypi.org/simple`, added to `requirements.txt`, and `pip show watchdog` confirmed version 6.0.0; `pip check` passed. No other dependencies were installed. Pinned versions are not hash-locked; vulnerability audit remains outstanding.

Final commands, from repository root in PowerShell:

```powershell
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase1b-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
& $python -m pytest backend/tests/test_monitoring_windows.py -p no:cacheprovider -q -s
& $python -m pip check
& $python -m pip show watchdog
git diff --check
```

Final full run: **64 passed, 0 failed, 1 skipped**, 93% statement coverage (799 statements, 56 missed). The skip is the pre-existing Windows symlink test: Windows error 1314, privilege not held. The separate actual Windows integration test passed and observed persisted create (file and directory), modify (file), move (file), and delete (classification unknown) after harmless create/edit/copy/rename/delete and directory operations. It performed repeated start/stop and checked worker/observer references. Tests use disposable temp fixtures. A Windows deletion may be reported by Watchdog as a file even for a directory; normalized deletion classification is unknown. Coverage is not a security guarantee.

Two independent Terra High reviewers inspected code and ran monitoring tests after fixes (**17 passed** each, including Windows integration). Findings resolved: mutable-root redirection, failure-state overwriting by late callbacks, and potentially unbounded caller wait in Watchdog stop. Stop now uses a tracked helper and reports timeout; the helper can remain alive if Watchdog never returns, and an exception during stop has no automatic recovery. One earlier concurrent full review run had **61 passed, 2 failed, 1 skipped** while changes were in progress: root mutation and a load-sensitive 10-second drain timeout. The root defect was fixed and a bounded 30-second test drain used; the final serial regression above passed. A prior in-progress focused review also had a failing shutdown test whose synchronization was corrected.

Phase 2A may proceed only under the same controlled-disposable-root, observational restrictions. Do not use event paths to initiate filesystem operations; preserve explicit degraded/loss states and do not claim complete coverage. Active backup/recovery requires a separate authorized and reviewed scope.


## Phase 2A — restricted behavioural detection

**Verdict: PASS WITH RESTRICTED SCOPE.** Normalized observations feed bounded sliding windows, a rate baseline, uncalibrated weighted multi-signal rules, explanations and bounded persistent incident groups through a separate bounded worker. This remains an observational prototype limited to controlled disposable roots; no ML, file access from events, prevention, automatic backup or restore was introduced. Detection quality/completeness is distinct from risk; unknown upstream loss remains a limitation. A delayed event can create a historical incident before `latest()` marks the current assessment stale; direct consumers that omit a capture time measure freshness from offer time. Exact-spelling canary matching may miss case variants.

Baseline before implementation: clean Git `7053d6e`, Python 3.12.10; `pip check` passed; **64 passed, 1 skipped, 93% coverage**. No dependencies were installed.

Final commands from repository root (PowerShell):

```powershell
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase2a-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
& $python -m backend.tests.evaluate_detection
& $python -m backend.tests.evaluate_benign_windows
& $python -m pip check
git diff --check
```

Final regression: **86 passed, 0 failed, 1 skipped**, 93% statement coverage (1,244 statements, 85 missed). The skip is the existing Windows symlink test (error 1314, privilege not held). A real Windows live integration test sent benign file events through monitoring into detection and retained persistence; this is not a malware trial. Independent reviewers each ran focused tests and rechecked fixes; architecture's final focused run passed 39 tests including delayed-ingestion and Windows integration. Initial in-progress tests produced failures while interfaces were changing and exposed a dead-worker stale-state defect; this was fixed and the final full run passed.

### Controlled evaluation (one execution; not real-world accuracy)
Fixed defaults were used without tuning on held-out fixtures. The synthetic held-out set comprises two benign sessions (26 assessments per detector in total) and two constructed suspicious sessions (54 assessments per detector). Each detector produced **one alert in one of two benign sessions** (1/26 assessments) and alerted in **both constructed suspicious sessions**. Baseline alert assessments in the suspicious sessions were 11 and 5; multi-signal were 23 and 18. First alert elapsed from fixture onset was 2.09 and 3.80 seconds for baseline, versus 0.77 and 1.20 seconds for multi-signal. On alerts, supporting event counts ranged 20–30 and 20–24 for baseline, 8–30 and 7–24 for multi-signal. These tiny synthetic samples do not estimate real-world false-positive rates, ransomware recall or superiority. Rate, path spread and operation counts can be correlated.

With `tracemalloc` enabled, the held-out **shared engine pass producing both detector results** measured per-session mean per-assessment wall time 387.08–919.25 microseconds, with individual maximum 1,489 microseconds. Session process CPU was 0–31.25 ms at the available timer resolution; peak Python-traced allocation was 8,250–28,495 bytes, not RSS. Offline trace monitoring quality was unavailable and evidence completeness partial; entropy/signature content was missing.

A separate single benign Windows disposable session recorded create/modify/rename/delete, five persisted observations and five assessments per detector, with zero alerts, zero known monitoring drops and zero processing failures. Offline replay quality was unavailable and evidence partial. Mean/max shared-engine processing time was 200.78/266.8 microseconds without tracemalloc. Different instrumentation makes these timings non-comparable. This one session cannot establish an operational false-positive rate.

Independent Terra High reviewers approved restricted progression after corrections for worker liveness and staleness, delayed-ingestion freshness, transactional incident grouping and out-of-order first-observed time, and explicit unknown deletion counts. They noted correlated signals, finite samples, exact-case canary limitations, unknown upstream loss and historical incidents from delayed data. Phase 2B requires a separately provenanced session-split dataset, frozen feature semantics, trusted artifacts and actual ML evaluation; none exists yet.


## Phase 2B — experimental anomaly model

**Verdict: PASS WITH RESTRICTED SCOPE.** This is an engineering validation of an opt-in model, not evidence of real-world ransomware accuracy. Rules remain the operational default and only incident source. The selected experimental rule-and-anomaly fusion is not justified as superior: with six validation sessions the IF threshold is the minimum validation-session score, forcing zero IF/AND validation alerts; the synthetic validation session and previously seen synthetic suspicious sessions have canary triggers absent from benign collection. Inference shares the detection worker and can delay future rule assessments; bounded queue drops and degradation are exposed, but there is no hard inference timeout. Trusted artifact provenance relies on a caller-controlled-directory assertion; the hash is not authentication.

Baseline: clean checkpoint `d096973`, Python 3.12.10, `pip check` passed, **86 passed, 1 skipped, 93% coverage**. Phase 2A synthetic evaluation repeated with the same alert counts. Installed from official PyPI: numpy 2.2.6, scipy 1.15.3, scikit-learn 1.6.1, joblib 1.5.1, threadpoolctl 3.6.0; `pip check` passed. No Pandas or deep-learning framework was added. Requirements are version-pinned but not hash-locked; dependency vulnerability audit remains outstanding.

### Dataset, split and model
Initial controlled collection: **35 independent sessions / 895 observations**: train 18 / 422, validation 6 / 138, prior exploratory test 6 / 146, held-apart simple-development workload 5 / 189. Workloads used disposable Windows roots for document edits, copying, zip create/extract, rename, temporary files, directory activity and small Python compilation. Known queue drops/processing failures were zero; OS/Watchdog loss is unknown. Previous exploratory test was viewed during development and is not treated as untouched. The model and fusion configuration were frozen at 2026-12-02 18:35:01 UTC before **six fresh benign test sessions / 142 observations** were collected at 18:35:14–18:35:15 UTC. Filesystem timestamps support that order but are not tamperproof; scripts validate IDs/hashes, not chronology. Across all 41 sessions, audit reported zero repeated IDs and zero identical full feature sequences, and 259 repeated individual vectors (which can naturally recur). Provenance and no-duplicate audit cannot prove absence of all duplicated source activity.

Frozen model `e73bccd3-cee0-4de9-adf1-c9330eaa2a52`, dataset `2d1d2ef6-47e6-41b1-bf20-dc89ae7ce455`, schema 1, 15 features, seed 42, 32 estimators, max_samples 256, validation threshold -0.6546193187585628 on raw `score_samples` (lower is more anomalous). Candidate 32/64 validation session alert counts were both zero by construction; 32 won the engineering tie. JSON artifact envelope payload SHA-256 `a15dd5cdefcd9692b28b75273bfce011c1a67ccb53553239ef46a241db60f072`, artifact size 112,971 bytes. Training including candidate comparison took **1.507678 s wall / 1.46875 s process CPU** in this run. Numerical tree scores were checked against scikit-learn in tests; no untrusted pickle is loaded. Hash is integrity, not authenticity.

### Four-way comparison
Fresh benign test: six sessions / 142 observations / **1.687 s total monitored time**. Alert session counts and alert windows: baseline 2/6 and 3/142, rules 2/6 and 6/142, IF 0/6 and 0/142, experimental AND hybrid 0/6 and 0/142. Corresponding extrapolated alert windows/hour are 6,401.90, 12,803.79, 0 and 0 respectively; this 1.687-second denominator makes hourly extrapolation unstable and not a credible long-run rate. Prior synthetic suspicious traces were already viewed and are data-only, not attacks: two sessions / 54 observations. All four methods alerted in 2/2, with alert windows baseline 16, rules 41, IF 36, hybrid 36; first-alert seconds from fixture onset baseline 2.09/3.80, rules 0.77/1.20, IF 0.77/1.40, hybrid 0.77/1.40. These two samples and canary confounding cannot establish real-world recall, false-positive rates or superiority.

### Performance and validation
On 300 repeated synthetic calls per mode with `tracemalloc` enabled, this execution measured mean/p95/p99 microseconds: rule processing 864.96/1593.2/1895.5; IF-only with precomputed vector 324.64/435.4/505.0; hybrid including rules, vectorization, IF and fusion 1395.81/1758.5/1947.8. Process CPU per mode was 0.265625/0.109375/0.421875 s; traced Python allocation peaks 136,846/77,112/208,665 bytes. Sampled whole-process working-set peaks were 105,889,792/105,959,424/106,287,104 bytes, sequential in one process and not attributable memory increments. Tracing changes timing; benchmark modes do not perform equivalent work. A deliberate slow-inference test caused visible detection queue overflow; it is not a throughput benchmark.

Final regression command:

```powershell
$base = Join-Path $env:LOCALAPPDATA 'AegisFS'
$python = "$base\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$base\phase2b-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
& $python -m pip check
git diff --check
```

Result: **99 passed, 0 failed, 2 skipped, 93% statement coverage** (1,564 statements, 108 missed). Both skips were Windows symlink creation privilege limitations; no policy was changed. The Windows integration exercised a trained fixture model on benign Watchdog events; it did not establish field performance. Two independent Terra High reviewers ran focused checks and approved restricted progression after fixes; the architecture/security rerun was **22 passed, 1 skipped**, and the statistical review focused run **13 passed, 1 skipped**. Earlier in-progress security review had two fixture failures, fixed by using genuinely distinct sessions. Reviewers explicitly identified threshold circularity, canary confounding, previously seen synthetic tests, tiny-duration rates, trusted-directory provenance limits and shared-worker backlog; all remain limitations.

### Reproduction commands and runtime locations
All generated data, model and evaluation outputs are outside the repository in `%LOCALAPPDATA%\AegisFS`. Use a new output path for collection; the commands below record this run's concrete paths. The dataset and model are local evaluation artifacts, not distributable trusted malware datasets.

```powershell
$base = Join-Path $env:LOCALAPPDATA 'AegisFS'
$python = "$base\phase1a-venv\Scripts\python.exe"
# Original independent collection (new output path):
$dest = Join-Path $base ('phase2b-benign-' + [guid]::NewGuid().ToString() + '.json')
& $python -m backend.tests.collect_ml_benign $dest
# Freeze using the original collected dataset into a new directory:
$data = "$base\phase2b-benign-8456174e-3634-4fc9-8ceb-2bb3bf667425.json"
$dest = Join-Path $base ('phase2b-freeze-' + [guid]::NewGuid().ToString())
& $python -m backend.tests.evaluate_ml $data $dest freeze
# Fresh held-out collection, after freeze:
$dest = Join-Path $base ('phase2b-fresh-test-' + [guid]::NewGuid().ToString() + '.json')
& $python -m backend.tests.collect_ml_benign $dest --fresh-test
# Evaluation writes fresh_results.json exclusively; use a new frozen directory for a rerun.
& $python -m backend.tests.evaluate_ml_fresh "$base\phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77" $data "$base\phase2b-fresh-test-77e3c6f6-1920-46b8-9c9d-95502eee20ce.json"
& $python -m backend.tests.benchmark_ml "$base\phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77" e73bccd3-cee0-4de9-adf1-c9330eaa2a52
& $python -m backend.tests.audit_ml_duplicates $data "$base\phase2b-fresh-test-77e3c6f6-1920-46b8-9c9d-95502eee20ce.json"
```

The cited `evaluate_ml_fresh` invocation was run once successfully; because it creates `fresh_results.json` exclusively, rerunning it at the same directory will fail rather than overwrite. For a reproducible new evaluation use a new freeze output and genuinely fresh test sessions. Phase 3A requires separately reviewed safe process-investigation and recovery work; this phase does not provide backups or restore.


## Phase 3A — investigation subset; recovery blocked

**Verdict: FAIL for the requested Phase 3A recovery gate.** Two independent pre-implementation security design reviews found no existing verified Windows handle-relative containment, reparse and identity handling, atomic vault publication, or safe output mechanism required by the accepted architecture. The existing disposable fixture boundary is path-based and does not establish those guarantees. In accordance with the request's fail-closed instruction, snapshot capture, integrity verification and recovery are unsupported and perform no storage access. No snapshot, hash verification, recovery, recovery assurance report, recovery demonstration or recovery benchmark is claimed. Metadata schemas and legacy records do not establish that captured bytes exist. See RECOVERY_DESIGN.md and RECOVERY_LIMITATIONS.md. This is not a request to weaken the security gate.

Independently implemented: bounded incident investigation and deterministic JSON serialization; existing incident data is reported with missing historical fields explicitly unavailable, observation bounds distinguished from retrievable events and potential paths distinguished from damage. New incidents can retain bounded actual rule/baseline context before optional inference; valid ML and rule-only hybrid context can be attached afterward without replacing a newer context. Enrichment is best effort: null can mean disabled, failure or concurrent update. Experimental hybrid results are not persisted. Process observation with psutil 6.1.1 returns PID, name, creation time and status without command line, environment or executable path; PID/creation time is not file-event attribution. Controlled subprocess and mocked denial/disappearance cases were tested. No process-control interface was added.

Baseline: clean checkpoint `b131bcc`, Python 3.12.10, `pip check` passed, existing trusted local model loaded as `model_ready`; no retraining or frozen-threshold changes. Baseline regression: **99 passed, 2 skipped, 93% coverage**. Installed `psutil==6.1.1` from `https://pypi.org/simple` in the existing venv, added to runtime requirements; `pip check` passed. Dependencies are version-pinned, not hash-locked; vulnerability audit remains outstanding.

Final verification commands (PowerShell, repository root):

```powershell
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase3a-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
& $python -m backend.tests.benchmark_investigation
& $python -m pip check
git diff --check
```

Final regression: **108 passed, 0 failed, 2 skipped**, 93% statement coverage (1,767 statements, 119 missed). Both skips are pre-existing Windows symlink-creation privilege limitations; no security policy was changed. The suite includes actual Windows monitoring and a controlled subprocess; permission denial and process disappearance are also simulated. Independent architecture reviewer ran investigation/unsupported/detection tests (**20 passed**); independent security reviewer ran investigation/unsupported/ML/detection tests (**25 passed**) and verified the final report limitation fix (**6 passed**). These review results support only the implemented investigation and fail-closed subset, not recovery acceptance.

The investigation-only report timing on Intel Core i7-10610U, eight logical processors, Windows 10.0.26200, with five synthetic event references and ten repetitions: mean **12.146 ms**, minimum **10.695 ms**, maximum **14.825 ms** (`perf_counter_ns`; temporary SQLite database). No recovery was performed and this is not a recovery benchmark.

**Checkpoint:** no Phase 3A checkpoint should be created while the requested recovery gate fails. Current work remains uncommitted for review. Phase 3B recovery integration is not ready; any separately authorized read-only investigation API work must represent backup and recovery as unavailable. The extremely short Phase 2B benign ML evaluation remains a Phase 5 benchmarking priority.


## Phase 3A restricted closure — authorized scope revision

The user has explicitly authorized accepting the independently reviewed incident/process investigation subset and deferring active backup, recovery and automatic containment. **Restricted investigation subset: PASS. Original recovery verdict: FAIL and unchanged.** The earlier instruction to leave Phase 3A uncommitted is superseded only for this accepted subset. No snapshot, verification or recovery operation is enabled; metadata is not proof of recoverable content.

Closure verification at b131bcc with the uncommitted subset: `pip check` passed; `python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs` returned **108 passed, 2 skipped, 93% coverage**. Two skips remain Windows symlink privileges. Independent closure review of investigation and unsupported-recovery tests returned **9 passed**, with no process-control or active recovery functionality found. A checkpoint is authorized after Git content review.


## Phase 3B — local API and telemetry

**Verdict: PASS WITH RESTRICTED SCOPE.** The authorized Phase 3A investigation subset was checkpointed at `deb4127`; the original active-recovery verdict remains FAIL. The local API provides authenticated loopback access to monitoring, detection, incidents and model status. Snapshot, recovery and automatic containment remain unsupported. The shipped launcher starts with monitoring stopped and rule-only inference; a trusted caller may inject a validated optional model into the app factory. It binds `127.0.0.1`, uses a capability supplied on a private inherited stdin pipe, disables proxy headers/access logs, and accepts private-pipe shutdown. The supervisor must generate a fresh cryptographic secret and protect the pipe; same-user compromise is outside this boundary. Browser CORS preflight is unsupported.

The WebSocket authenticates before acceptance, checks exact Origin, bounds client count and queues, times out sends and reports sequence gaps/dropped messages. Incident notification scanning is best effort; more than 1,000 persisted incidents sets a sticky gap and degraded health, so it does not claim complete notification delivery. Watchdog's upstream queue is unbounded and prior event loss is unknown. A stalled Watchdog stop helper may remain alive after timeout. Only health, capabilities and event page responses have complete generated response schemas; other payloads are documented dynamic JSON. CPU telemetry is unavailable; RSS is backend-process only. Benchmarks endpoint reports unavailable without a provenance provider; no historical numbers are presented as live telemetry.

Dependency changes from official PyPI: FastAPI 0.115.12, Starlette 0.46.2, Uvicorn 0.34.2, WebSockets 15.0.1, AnyIO 4.9.0, h11 0.16.0, idna 3.10, sniffio 1.3.1, click 8.5.1; HTTPX 0.28.1, httpcore 1.0.9 and certifi 2025.4.26 are development dependencies; colorama 0.4.6 is now also runtime. Existing Python 3.12.10 environment reused; `pip check` passed. Pins are not hash-locked, and no complete vulnerability audit is claimed.

Final commands (PowerShell, repository root):

```powershell
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase3b-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs
& $python -m pytest backend/tests/test_api_network_windows.py -p no:cacheprovider -q -s
& $python -m pip check
git diff --check
```

Final regression after model-readiness and unavailable-RSS fixes: **126 passed, 0 failed, 2 skipped**, 91% statement coverage (2,206 statements, 202 missed). Skips are existing Windows symlink privilege limitations. Coverage shows launcher 0% because it executes in a subprocess not traced by this coverage run; the actual private-pipe launcher network test ran and shut down with exit 0. The real Windows loopback test observed harmless filesystem activity through Watchdog, SQLite, deterministic detection, a trained in-memory test model, REST and authenticated WebSocket telemetry. The actual production model was not retrained. An earlier API review run had two intermittent TestClient cancellation failures; handler cleanup was fixed and four affected tests passed ten repeated runs each.

Independent architecture and security Terra High re-reviews approved restricted progression after fixes; the architecture focused suite reported **15 passed**, security reported **14 passed plus one cancellation test**, and the final suite above includes stale-assessment and model-readiness/RSS regressions. The security reviewer independently verified the latter two tests (**2 passed**). Initial findings fixed included missed/stale telemetry semantics, timeout of initial WebSocket send, cancellation task cleanup, database schema health and incident scan gap visibility. Remaining limitations include partial response typing, incomplete incident notifications beyond 1,000, unknown upstream losses, no browser preflight and the trusted-supervisor/same-user boundary.

Actual Windows loopback measurement (`python -m pytest backend/tests/test_api_network_windows.py -p no:cacheprovider -q -s`): ten sequential requests each had mean health **3.775 ms**, events **3.682 ms**, synthetic-incident report **4.065 ms**; one harmless file write to event-bearing WebSocket update took **74.550 ms**. The backend interpreter showed **29.30% CPU over 0.639 s** and **148,111,360 bytes RSS** in one snapshot. A simulated stalled client with queue size 2 retained the latest two of ten messages and recorded eight drops; this is not an end-to-end slow-network throughput benchmark. These small measurements do not establish sustained performance or commercial superiority.

A reviewer-created disposable probe directory `C:\Users\tstha\AppData\Local\Temp\aegisfs-review-g7td5bve` remains after the automatic policy check blocked its removal; the check returned no further reason. It is outside the repository and is not included in Git.

## Phase 4A — desktop frontend foundation

**Verdict: PASS within disconnected frontend scope.** Six routes and the desktop shell are implemented; the default transport is unavailable and no backend credentials or live stream are present. Event and benchmark charts consume supplied records only. A comparison groups benchmark records by measure and unit; matching units alone do not establish comparable methodology. The frontend does not implement Electron, a privileged bridge, live integration, recovery, containment or process termination. The Phase 4B integration plan is proposed, not implemented.

Baseline and final backend regression against the accepted Phase 3B checkpoint: `python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs` returned **126 passed, 2 skipped, 91% coverage**. The skipped tests require Windows symlink privileges; `pip check` passed. The backend was not modified. The earlier policy-blocked temporary directory remains untouched.

Frontend verification: `npm run typecheck`, `npm run lint`, `npm test` (**8 passed**), `npm run build` (six routes statically generated), and `npm run test:e2e` (**9 passed**) succeeded. `npm audit --audit-level=moderate` reported zero vulnerabilities at the time of the check. A marker search found no test fixture markers in the static export; this is not a formal proof that every possible fixture is absent. Installation used npm's configured script policy and did not approve the pending esbuild postinstall. The package lock pins resolved dependency versions.

Playwright visited six routes at 1024x768, 1280x800, 1366x768, 1440x900 and 1920x1080, checked viewport overflow and saved 30 disconnected-runtime screenshots in ignored `frontend/screenshots/`. The suite checked navigation, focus, local controls and disabled export; isolated synthetic server-rendered fixtures covered degraded/loading/failed state labels, long paths, bounded event rows, incident detail content, telemetry worker versus unavailable sequence gaps, and benchmark provenance. Populated charts and incident selection were not visually exercised in a connected runtime. Browser captures are not evidence of live backend integration.

Independent Terra High design and engineering reviewers approved progression within the disconnected scope. Design review and Impeccable critique identified loading/failed labels, chart accessibility, compact navigation labels and status wrapping; these were corrected. Engineering review identified confusion between worker health and sequence gaps, incident ordering, test discovery and vulnerable development dependencies; fixes were applied and reviewed. Impeccable's detector returned no findings for the reviewed component directory. The populated benchmark chart received source and synthetic rendering review but no independent populated visual inspection. Accessibility checks are targeted and do not constitute a conformance certification.

The implementation uses Next 16.5.0, React 19.3.1, Tailwind 4.3.5, Recharts 3.11.3, Lucide 1.86.0, Playwright 1.65.2, TypeScript 5.9.3, Vitest 5.1.2 and local Inter 5.3.0. Run `cd frontend; npm ci; npm run dev` to start development. See [frontend architecture](FRONTEND_ARCHITECTURE.md) and [integration plan](FRONTEND_INTEGRATION_PLAN.md) for boundaries and limitations.

## Phase 4B — integration in progress

**Verdict: FAIL for the required real Electron runtime gate; implementation is incomplete and unaccepted.** The Electron npm package was installed but its executable was absent after installation; no actual desktop launch, end-to-end desktop telemetry, shutdown verification or desktop performance measurement is claimed. Do not create a phase checkpoint. The Phase 4A local development server was already running during baseline browser verification; the initial Playwright run could not start a second Next server, and a subsequent run against the existing server had 7 passes and 2 failures with HMR WebSocket and sidebar interaction errors. This was not a clean baseline.

The backend baseline regression returned 126 passed, 2 Windows symlink privilege skips and 91% statement coverage; `pip check` passed. Initial frontend typecheck, lint and 8 unit tests passed; static export build succeeded. These baseline results do not verify Phase 4B integration.

Work in progress includes a desktop supervisor and narrow bridge and a modified backend launcher that binds an exclusive loopback socket before announcing its port on inherited stdout. An independent review identified a prior port reservation race that could disclose the capability and a startup cancellation race; both were changed and the cancellation case was independently rechecked. Telemetry connection and sequence-gap handling were also revised after review; the review has not granted full acceptance and IPC/telemetry failure coverage remains incomplete. No manual Electron installation workaround was attempted. The blocked earlier temporary directory remains untouched. The existing ML launcher remains rule-only and benchmarks remain unavailable without verified provenance.

## Phase 4B-R — installation and verification continuation

**Verdict: FAIL — acceptance remains incomplete.** Electron 45.6.0 defers its executable download until first use; its installed package has no postinstall script. Node v24.19.0/npm 11.17.0 on win32 x64 reported `ignore-scripts=false`. The first local official `desktop\node_modules\.bin\install-electron.cmd --no` attempt failed with `TypeError: terminated` in the TLS connection; a second identical attempt succeeded. The package installer uses embedded SHA-256 checksums by default; no override was configured. `desktop\node_modules\.bin\electron.cmd --version` returned `v45.6.0`. No Windows policy rejection was established. Code Integrity event inspection returned no matching Electron event among the queried recent records; this is not a comprehensive policy audit.

An actual Electron window launched on Windows using `cd desktop; npm start`, displayed `Connected · ready`, and its controls changed the disposable monitor state from stopped to running and back to stopped. The application exited with code 0 after closing the owned window. The screenshot was viewed interactively but not saved as an artifact. This does not establish the end-to-end event-to-dashboard pipeline: the launcher creates an undisclosed disposable root and no controlled fixture harness has been completed. The shipped launcher reports ML unavailable. No integrated performance measurements were collected.

Playwright was isolated on port 3199 with its own Next build directory and server reuse disabled; 9 tests passed while the existing port 3000 server remained running. Earlier runs showed HMR WebSocket errors and a sidebar interaction failure; their original artifacts are unavailable, so individual root causes cannot be proven. The isolated run did not weaken assertions. A reviewer found that default event retrieval used the oldest page; explicit bounded descending ordering was added with ascending default preserved. A single observed chart interval now displays its count instead of an empty state. Offset pages may shift while events arrive.

The backend regression run reported 127 passed, 2 skips and 91% coverage, with two test-fixture Pydantic serialization warnings; skips require Windows symlink privileges. `pip check` passed. Desktop tests reported 9 passed, including supervisor lifecycle, telemetry tracker and stubbed IPC sender/frame/argument checks. These IPC stubs do not verify actual Electron isolation or application protocol enforcement. Security review identified and fixed unconfirmed child shutdown handling; the application now presents a retry choice when shutdown is not confirmed; that failure dialog has not been exercised in Electron. A possible port replacement race after child listener closure remains unproven and requires investigation. Independent reviewers have not approved the full runtime or security gates. Do not proceed to Phase 5 or create a checkpoint.

### Subsequent real Electron evidence

After the initial window check, a test-only Python startup shim and isolated Electron profile supplied an owned disposable monitoring root without adding renderer file APIs. `cd desktop; node tests/electron-live.cjs` displayed a real benign create event and a current deterministic assessment. A separate integration reviewer repeated the test successfully and verified cleanup of that test's temporary root. The author measured 646 ms from writes to visible activity and 1,875 ms to assessment; the independent run measured 448 ms and 1,438 ms respectively. These single runs include navigation and screenshot work and are not performance benchmarks. Fixture captures are under ignored `frontend/screenshots/aegisfs-e2e-G87mAI-{activity,assessment}.png` and `aegisfs-e2e-Q7109H-{activity,assessment}.png`. The test-only shim does not establish normal root provisioning or ML inference.

`cd desktop; node verification/electron-security.cjs` passed actual Electron checks of renderer preferences and lack of exposed Node/secret, invalid bridge argument and foreign-window rejection, selected protocol restrictions, blocked frame and cross-origin navigation. The security reviewer approved progression within the existing restricted threat boundary. The actual same-window subframe IPC branch remains covered only with stubs because the CSP blocked the frame; CSP permits inline scripts; shutdown-failure dialog and possible port replacement after listener closure remain unverified. The integration reviewer approved the narrow event/assessment demonstration, not the full phase. An earlier security harness execution used the app's default local database before profile isolation was verified; it did not start monitoring or intentionally alter user files. The final harness uses a disposable profile.

The final isolated frontend Playwright suite passed 10 tests. Frontend typecheck, lint, unit tests (10) and static build passed; frontend and desktop `npm audit --audit-level=moderate` reported zero vulnerabilities at the time of checking. Full Phase 4B-R acceptance remains open pending complete requested runtime/failure checks, available ML integration, measurements and both reviewers' overall approval. No checkpoint is authorized.

The expanded fixture harness subsequently verified visible create and modify rows, a current assessment, monitoring stop, and exit of the owned Electron and backend processes. `cd desktop; node tests/electron-live.cjs` exited 0 and removed its owned fixture/profile. Six connected fixture-session captures use prefix `frontend/screenshots/aegisfs-e2e-X9cz18-` and suffixes `overview`, `activity`, `assessment`, `incidents`, `benchmarks` and `diagnostics`. No ML or benchmark values were fabricated. One sample measured 514 ms to visible activity and 1,539 ms to the assessment, including navigation and screenshots; these are not benchmark measurements. One earlier run failed because an Incidents locator was ambiguous; the exact-match locator fixed that test and the rerun passed.

An independent expanded harness rerun also exited 0, showed a modify event and current assessment, stopped monitoring, verified the Electron and owned backend processes exited, and removed the fixture directory. It captured six screens under `frontend/screenshots/aegisfs-e2e-RXrpkW-` and measured 177 ms and 601 ms to event and assessment visibility including navigation and screenshots. The test writes during initial file creation; it does not separately modify a file afterward. The independent integration reviewer approved this narrow evidence but did not approve the full phase, citing unavailable ML, remaining performance and failure-path checks, and lack of populated benchmark evidence. The final verdict remains FAIL; Phase 5 is not ready.

## Phase 4B final completion — verification record

The original Phase 2B freeze `e73bccd3-cee0-4de9-adf1-c9330eaa2a52` is loaded by the normal supervisor from its fixed local directory after the existing bounded JSON validation and the recorded payload digest check. It has 32 trees, 15 features and frozen threshold -0.6546193187585628. Missing, corrupt or changed data falls back to rules. The hash is an integrity pin, not proof of provenance or protection against same-user compromise. The controlled Electron harness, with a test-only disposable root/profile but normal model configuration, performed separate create and later append, checked new persisted event identities, and displayed current rules and real model `iforest-json-1` score -0.49018569314162613 against the frozen threshold. It stopped monitoring and confirmed owned process exit. Six actual fixture-session captures use ignored `frontend/screenshots/aegisfs-e2e-5gZF80-`; the populated benchmark screenshot has suffix `benchmarks.png`.

A reproduced loopback replacement attack led to per-launch pinned HTTPS/WSS. Public certificate transfer uses the inherited child pipe; verification precedes capability transmission. Independent tests rejected replacement HTTPS and WebSocket servers. On this host, a restricted current-user identity directory is created atomically under verified local AegisFS ancestry; writable disposable parent ACLs were rejected. An actual symlink test is skipped because Windows privilege 1314 is unavailable. Ancestry checking is path-based, unusual ACLs fail closed, same-user/admin compromise remains out of scope, and abnormal termination can leave an ACL-protected ephemeral key. CSP permits inline scripts for static Next output; actual same-window subframe IPC was not exercised because frame-src blocks the frame. The shutdown-failure dialog was not forced in actual Electron.

Historical benchmark data is read from bounded local Phase 2B summaries with recorded digests; timing means are parsed from this document because raw timing output was not found. The interface identifies the six benign sessions' 1.687 seconds, previously viewed data-only suspicious traces, forced validation threshold and absence of demonstrated hybrid superiority. No hourly extrapolation is displayed. Hashes are not authenticity guarantees.

Controlled post-ACL measurements used five launches, ten event observations and 30 one-second idle/active samples; raw observations are in `%TEMP%\aegisfs-measure-acl-final.json`, outside Git. Median (range): window DOM readiness 1,033.68 ms (734.17–1,533.60); backend authenticated readiness upper bound 4,950.25 ms (4,417.06–5,835.81); usable interface 6,181.27 ms (5,708.28–7,516.41); create-to-visible 1,282.94 ms (106.04–2,349.88). Subsequent assessment-update timing was 1,957.17 ms (423.64–2,939.93), but updates were not event-ID correlated and are not per-event inference latency. Median idle/active backend RSS was 152,950,784/154,804,224 bytes, Electron process-tree RSS 405,301,248/412,758,016, total RSS 558,170,112/568,072,192; CPU was 24.62%/32.86% of one core across 29 intervals. RSS may double count shared pages; CPU may undercount exited children. Small documentation writes occurred during measurement; these are local observations, not isolated-system benchmarks.

Final regression: `python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing -rs` returned 136 passed, 3 skipped, 91% coverage; the three skips require Windows symlink privilege. `pip check` passed. Frontend TypeScript, lint, 10 unit tests, static build and isolated Playwright 10 tests passed. Desktop tests passed 11, and `node tests/electron-live.cjs` passed. Real Electron security checks previously passed selected IPC, navigation and protocol restrictions; stubbed tests cover sender/frame rejection. Independent security and integration reviewers approved restricted progression subject to final regression. Exact operational coverage gaps are recorded separately; no security or performance guarantee is implied.

Final additional failure checks: desktop `npm test` returned 15 passed, including occupied port, TLS replacement, malformed response, timeout, unexpected owned-child exit and capability invalidation, startup cancellation and shutdown failure. The main-process WebSocket close/retry and gap-retention check uses simulated sockets/timers, not a real network interruption. Backend tests exercise stale assessment and database/monitor degradation; not every failure was forced through the actual Electron UI. `node verification/electron-security.cjs` passed after the final TLS change. Frontend and desktop npm audits each returned zero vulnerabilities at the time of checking. Chart labels were shortened to keep all four category ticks visible; full names remain in the table and tooltip.

### Final correlated measurement and review

The earlier assessment-update timings above are superseded by a new run matching each unique persisted create event ID against `features_short.event_ids` in a current assessment and verifying its exact timestamp in the interface. `node desktop/tests/electron-measure.cjs > $env:TEMP\aegisfs-measure-correlated.json` passed ten observations: operation to matching visible assessment median 1,477.16 ms (316.29–2,104.33); create to visible event median 1,540.97 ms (258.73–2,166.39). Other events may share each window; API/UI polling is included. Five starts: DOM window median 781.00 ms (700.92–1,370.45); authenticated backend readiness polling upper bound 4,651.68 ms (4,035.42–5,294.05); usable interface 5,928.96 ms (5,118.18–6,442.02).

For 30 idle/active RSS samples, medians and ranges in bytes: backend 153,182,208 (150,388,736–153,649,152) / 154,019,840 (151,511,040–155,934,720); Electron tree 415,735,808 (406,499,328–445,157,376) / 415,313,920 (407,375,872–417,914,880); total 568,266,752 (560,087,040–598,188,032) / 568,940,544 (561,041,408–571,695,104). Median CPU for 29 intervals was 20.60% of one core (0–50.02%) idle and 30.90% (4.48–73.13%) active. RSS sums include shared pages, CPU may omit exiting processes, and one small documentation write overlapped sampling. These are local development observations, not population benchmarks.

Final focused Electron run after chart-label fix: `cd desktop; node tests/electron-live.cjs` passed; screenshot `frontend/screenshots/aegisfs-e2e-5gZF80-benchmarks.png` shows all four abbreviated chart ticks and the full names in the table. Desktop `npm test` passed 15/15, including simulated reconnect and real TLS replacement/timeout/port-conflict cases. Security reviewer approved restricted progression with documented residuals; integration reviewer approved subject to final results. Actual WSS disconnection/reconnect and the shutdown-failure dialog were not forced in Electron, and the three symlink privilege skips remain.

**Final Phase 4B verdict: PASS WITH RESTRICTED SCOPE**, superseding the earlier Phase 4B/4B-R failures above. The independent integration reviewer approved the original-model and real Electron workflow, then checked the revised ten-event correlation harness and 37 targeted detection/API tests; the full measurement run was not independently repeated. The separate security reviewer approved the pinned transport and restricted identity boundary and independently passed 15 desktop tests. Final regression evidence is recorded above. This is a development runtime, not an installer or production security certification. Actual network disconnect/reconnect and the shutdown-failure dialog were not forced in Electron, the inline-script CSP exception remains, Windows symlink tests are skipped for privilege, and ACL ancestry checks are path-based. SHA-256 pins do not authenticate origin. Rules remain the operational default; the small historical datasets do not establish operational accuracy. Phase 5 may begin its separately scoped benchmark work with those limits.


## Phase 5: restricted benchmark acceptance — 2026-12-03

**Verdict: PASS WITH RESTRICTED SCOPE.** The previous accepted Phase 4B checkpoint was `f243707`; its recorded final regression was 136 passed, three symlink-privilege skips and 91% backend statement coverage, alongside the desktop and frontend checks above. The original 32-tree, 15-feature numerical model and threshold -0.6546193187585628, deterministic defaults, and experimental AND fusion were frozen before Phase 5 scoring; no training or threshold tuning occurred. Freeze SHA-256 is `f7a6d5c98a366cfcfac7c2dfacc8b24c343140d3d5d00c02ec24e8aa1bc1af3c`.

Thirty sequential, disposable-root Windows sessions comprised 1,830.015 seconds and 1,851 sanitized events, with no known application drops or processing failures; upstream loss remains unknown. Three idle sessions had no assessments and are excluded from session alert denominators. One host, reused workload recipes and short activity bursts limit representativeness. The 48 independently constructed inert metadata sessions include 36 suspicious and 12 benign confounders; their author knew detector inputs and canary availability and positive matches are confounded. Pre-score review binds fixture SHA-256 `1317db7d9526ac05f32c881283b756644288d6e4b3dd533618204bde0553a7a8` to the freeze. Sanitized aggregate SHA-256 is `a033127d0b2f7711e132c4d2542c5582729676235f0d9fa8484aeef6203c957e`. See [methodology](BENCHMARK_METHODOLOGY.md), [dataset](PHASE5_SYNTHETIC_DATASET.md), [results](BENCHMARK_RESULTS.md), and [performance](PERFORMANCE_REPORT.md) for commands, definitions, per-group details, and limitations. The private raw benign replay dataset and local model are excluded from Git.

Across assessed benign sessions, baseline alerted in 14/27, rules 11/27, IF 7/27 and hybrid 4/27; across constructed suspicious sessions they alerted in 23/36, 33/36, 30/36 and 29/36, respectively. These are controlled observations, not field false-positive rates or ransomware detection accuracy. Rules remain the operational default. Three-minute idle profiling observed repeated refreshes, but no safe, causal optimization was established, so no performance optimization or before/after improvement is claimed. Sampled RSS includes shared pages, host background activity was uncontrolled and the idle/active comparison overlapped collection.

Independent pre-score ML review and independent performance/security/integration review approved restricted progression; reviewers inspected the actual frozen inputs, results, implementation, and populated Electron screen. Their checks included 36 passed and one skipped focused evaluation tests, and 22 passed final API/reader tests, respectively. A pre-score fixture defect and group imbalance were corrected before final scoring. The first in-progress final backend regression found the historical-only API test had not been extended for Phase 5 (`155 passed, 1 failed, 3 skipped`); its contract assertion was updated, and the final complete regression below passed. A prior screenshot exposed ambiguous benign latency wording and overly precise display values; both were corrected and independently rechecked.

Final verification, Windows Python 3.12.10: `$env:COVERAGE_FILE=Join-Path $env:LOCALAPPDATA 'AegisFS\phase5-final.coverage'; & (Join-Path $env:LOCALAPPDATA 'AegisFS\phase1a-venv\Scripts\python.exe') -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term -rs` returned **156 passed, 3 skipped, 91% coverage**; the suite includes the two real Windows network tests. Symlink privilege 1314 caused all skips. The same Python `-m pip check` reported no broken requirements. In `frontend`, `npm run typecheck`, `npm run lint`, `npm test` (10 passed), `npm run build`, and `npm run test:e2e` (12 passed) succeeded. In `desktop`, `npm test` passed 15, `$env:AEGISFS_EXPECT_PHASE5='1'; node tests/electron-live.cjs` passed with the actual model, events and populated benchmark display, and `node verification/electron-security.cjs` passed. `npm audit --audit-level=moderate` returned zero vulnerabilities in both frontend and desktop at the time of checking. The populated actual Electron screenshot is `frontend/screenshots/aegisfs-e2e-Vcpsis-benchmarks.png` and is intentionally excluded from Git. Security and operational limitations recorded for Phase 4B continue to apply.

This accepts controlled Phase 5 evaluation only; a future standalone Windows executable requires separately scoped packaging, clean-machine, offline, installation, update and rollback verification. No production-readiness, actual ransomware detection, recovery, containment or commercial superiority is established.
