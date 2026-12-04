# AegisFS

AegisFS is an offline-first Windows research prototype for observing disposable filesystem activity and explaining experimental detection signals. It is not an antivirus replacement or production security product. An unsigned Windows x64 directory build has been tested on the development machine; active recovery, backup and containment remain unsupported. See the [packaging guide](docs/PACKAGING_GUIDE.md) and [release verification](docs/RELEASE_VERIFICATION.md).

Start with [PROJECT_SPEC.md](PROJECT_SPEC.md), [architecture](docs/ARCHITECTURE.md), [build plan](docs/BUILD_PLAN.md), [security policy](docs/SECURITY_POLICY.md), and [progress](docs/PROGRESS.md). Development uses Python 3.12, Node.js and Windows, with pinned dependencies and a disposable test workspace. No remote service is required by the local prototype. The directory build is not an installer or a production release.

## Phase 1A development setup (Windows PowerShell)

Python 3.12.10 was tested. Keep the virtual environment and test fixtures outside OneDrive to reduce sync interference. The following commands use the official PyPI index and an isolated per-user environment; downloads require network access. Runtime operation of these modules does not require a network connection.

```powershell
python -m venv "$env:LOCALAPPDATA\AegisFS\phase1a-venv"
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
& $python -m pip install --index-url https://pypi.org/simple -r requirements-dev.txt
& $python -m pip check
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase1a.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term-missing
```

Dependencies and transitives are version-pinned, but packages are not hash-locked; review source and security advisories before distribution. SQLite files and temporary fixtures should also remain outside synced folders. The database API requires an existing parent directory; creating it is the caller's explicit responsibility. No filesystem work occurs on import. The canary registry stores metadata. Read-only observation of pre-existing fixtures is supported only through an explicitly authorized, caller-controlled disposable root. Automatic creation is unsupported. This prototype boundary is not safe against adversarial path replacement and must not be used for uncontrolled event paths. These components are experimental and provide no prevention or guaranteed recovery.


## Restricted filesystem prototype

An explicit `TrustedFixtureRoot` is required for filesystem analyzer calls and canary observation; pure byte analyzers do not access disk. The caller must control the disposable root and its entire path, including ancestors and leaves, throughout each operation. The boundary validates paths and detects some identity changes; these checks cannot prove containment against races or prevent a blocking open. Monitoring is limited to application-managed disposable roots; arbitrary user-selected roots, automatic canary creation, backup, and restore are unsupported. See [architecture](docs/ARCHITECTURE.md) and [security policy](docs/SECURITY_POLICY.md) for prerequisites.


## Observational monitoring

`MonitorService` in `backend/app/core/monitoring.py` explicitly registers `TrustedFixtureRoot` instances with identifiers and uses `start()` / `stop()`; imports do not start a service. The caller must control each disposable temporary root and its full path for the entire session. Events provide root-relative metadata only; no event opens or mutates files. `status()` reports queue and lifecycle health, while `Database.list_events()` returns bounded pages. Canary matches are registry metadata observations, not verified content changes. A running observer does not guarantee complete coverage. Database files must be outside monitored roots.

Automatic backup, recovery, unrestricted directories and production filesystem guarantees remain unsupported. See [architecture](docs/ARCHITECTURE.md) and [progress](docs/PROGRESS.md) for behavior and test evidence.


## Experimental behavioural detection

Phase 2A adds bounded, per-root/session event windows, an event-rate baseline, uncalibrated weighted rules and grouped incident metadata. These consume normalized observations rather than opening event paths. Scores are not malware probabilities and a signal or incident does not establish damage. Unknown monitoring loss and missing content evidence remain visible; an unavailable or stale detector is not a clean bill of health. See [architecture](docs/ARCHITECTURE.md) and [benchmark plan](docs/BENCHMARK_PLAN.md). Phase 2A did not train a model; Phase 2B added the experimental model described below.


## Experimental anomaly model

Phase 2B adds an opt-in Isolation Forest and hybrid assessments. Rules remain the operational default. Generated datasets and models belong under `%LOCALAPPDATA%\AegisFS`, not in Git. The model is trained on very short controlled benign sessions and is not a ransomware detector or a probability of maliciousness. Use only caller-controlled trusted artifact directories; hashes do not authenticate origin. Slow inference shares the detection worker and can cause reported backlog/loss. See [model card](docs/ML_MODEL_CARD.md) and [progress](docs/PROGRESS.md).


## Phase 3A investigation

Incident and process investigation are observational. Process presence is not file-operation attribution; existing incidents may lack assessment details that were never persisted. Active snapshots, integrity checks and recovery remain unsupported because the required verified Windows filesystem containment is not available. Backup metadata alone does not protect files or prove recovery. See [recovery design](docs/RECOVERY_DESIGN.md) and [limitations](docs/RECOVERY_LIMITATIONS.md).


## Local backend (Phase 3B)

The backend is an offline-first experimental service for preconfigured disposable roots. It requires a fresh capability supplied through a protected inherited stdin pipe by a trusted supervisor; do not put it in command arguments, URLs or logs. The future Electron main process must own that pipe and proxy narrowly scoped calls for its isolated renderer. The shipped launcher listens only on `127.0.0.1`, starts monitoring stopped, and accepts `shutdown` on the private pipe. It does not provide a browser-facing CORS/preflight flow.

Launcher command (requires the private supervisor pipe described above, an existing database parent directory, and an exact WebSocket origin):

```powershell
& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m backend.app.server --database "$env:LOCALAPPDATA\AegisFS\api.sqlite" --port 8765 --origin http://localhost:3000
```

This command is not a standalone credential bootstrap: the supervisor must first send a cryptographically random capability as one line and keep stdin open; closing stdin shuts the server down. The capability is sent on API requests as `X-AegisFS-Capability`. See [API contract](docs/API_CONTRACT.md). Recovery, snapshots and automatic containment remain unsupported.

## Phase 4A frontend

The desktop-first frontend is in `frontend/`. It is a static-export-compatible Next.js application with six routes. In the Electron application a narrowly scoped bridge connects it to the authenticated backend; a normal browser uses the disconnected transport. Unavailable data is not interpreted as a zero-risk or healthy result. Backup, recovery, containment and process termination remain unsupported. See [frontend architecture](docs/FRONTEND_ARCHITECTURE.md) and [integration plan](docs/FRONTEND_INTEGRATION_PLAN.md).

With Node.js and npm installed, from PowerShell:

```powershell
cd frontend
npm ci
npm run dev
```

For verification, run `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`, and `npm run test:e2e`. Installation uses npm; locally bundled assets do not require a remote font or image service at runtime. The browser application cannot access the authenticated API until the separately scoped supervisor and bridge exist.


## Windows internal demonstration installer

Phase 8 provides an unsigned per-user installer and a controlled hackathon demo. See [installation guide](docs/INSTALLATION_GUIDE.md), [release report](docs/FINAL_RELEASE_REPORT.md), [known limitations](docs/KNOWN_LIMITATIONS.md), and [demonstration script](demo/DEMO_SCRIPT.md). Independent clean-machine and isolated offline tests and trusted signing remain outstanding; this prototype is not production antivirus.

## Phase 8 release and demonstration

The v0.4.0 Windows x64 installer is an unsigned, per-user internal demonstration build. It is not production antivirus and is not a ransomware prevention tool. macOS is unsupported. Clean-machine and isolated offline verification are pending; automatic containment and recovery are unsupported.

See [installation](docs/INSTALLATION_GUIDE.md), [release notes](docs/RELEASE_NOTES.md), [known limitations](docs/KNOWN_LIMITATIONS.md), and the complete [release report](docs/FINAL_RELEASE_REPORT.md). The [three-minute demonstration](demo/DEMO_SCRIPT.md), [checklist](demo/DEMO_CHECKLIST.md), [slide outline](demo/SLIDE_OUTLINE.md), and [judges' Q&A](demo/JUDGES_QA.md) describe the verified workflow. Release screenshots are included with the private GitHub release, labeled as historical test evidence; no screenshot is embedded here.

### Architecture and stack

Windows Watchdog events flow through bounded ingestion into SQLite and per-root sliding windows. Explainable deterministic rules remain the operational default; a frozen Isolation Forest is experimental. FastAPI runs as an owned local backend supervised by Electron, with a narrow preload bridge, authenticated loopback TLS and a static Next.js interface. The backend uses Python; the desktop uses Electron/Node.js and TypeScript/React.

### Phase 5 controlled benchmark

| Method | Constructed suspicious sessions detected | Assessed benign sessions with alerts | Median first alert among detected synthetic sessions |
| --- | ---: | ---: | ---: |
| Event-rate baseline | 23/36 | 14/27 | 5.333 s |
| Multi-signal rules | 33/36 | 11/27 | 3.520 s |
| Isolation Forest | 30/36 | 7/27 | 4.325 s |
| Experimental hybrid | 29/36 | 4/27 | 4.391 s |

These are controlled one-host research results, not real-world ransomware accuracy or production false-positive rates. The synthetic inputs include 12 benign confounders; their author knew detector inputs and canary features are confounded. Methods detected different subsets; medians cover detected sessions only. Thirty benign sessions covered 1,830.015 seconds and 1,851 events; three idle sessions had no assessments. Rules remain the operational default. See [methodology](docs/BENCHMARK_METHODOLOGY.md) and [results](docs/BENCHMARK_RESULTS.md).

### Development

For backend setup, tests and the desktop workflow, follow the commands in this README and [packaging guide](docs/PACKAGING_GUIDE.md). Frontend development uses Node.js and npm from `frontend/`: `npm ci`, then `npm run dev`. Verification commands are listed in the package scripts and [release readiness](docs/RELEASE_READINESS.md).
