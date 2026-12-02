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
