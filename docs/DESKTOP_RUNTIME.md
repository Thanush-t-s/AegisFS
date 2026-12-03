# Desktop runtime — Phase 4B work in progress

This development runtime is not accepted as a finished Phase 4B integration. On Windows, install the pinned desktop dependencies and build the frontend, then run:

```powershell
cd frontend
npm run build
cd ..\desktop
npm install
.\node_modules\.bin\install-electron.cmd --no
npm start
```

Electron 45.6.0 downloads its binary on demand using its bundled installer and default embedded checksums. A network connection is needed for dependency and binary installation; the application assets are local after the frontend build. No production installer is provided.

The main process supervises the existing Python backend in the per-user AegisFS virtual environment. A fresh capability is passed over inherited stdin; the child binds an exclusive loopback socket and announces its port through inherited stdout. Requests use the capability header, and WebSocket Origin is configured exactly. The renderer receives named preload methods, not the credential. The shutdown failure dialog offers a retry; its failure path has not been exercised in Electron.

Monitoring controls use the backend's configured disposable root ID. The launcher creates that root internally; no arbitrary folder selection is provided. The existing launcher does not inject an ML model. Backup, recovery, containment and process termination remain unsupported. Same-user compromise remains outside the threat boundary.

An Electron window showed authenticated connected state and start/stop transitions on the disposable root. Real event display, full IPC and protocol security, application failure handling, performance and independent acceptance are still outstanding. See [progress](PROGRESS.md) for commands and evidence.

A subsequent isolated test harness displayed real benign events and a current deterministic assessment in Electron. It replaces the launcher's temporary root only in a test subprocess and uses an owned profile; this does not verify normal root provisioning or available ML inference. Actual Electron security checks cover selected IPC, renderer and navigation restrictions, with residual limits recorded in progress.

## Supervised TLS and original model

The development desktop supervisor uses per-launch HTTPS and WSS pinned to the certificate supplied by its owned backend over inherited stdout; the capability is sent only after certificate verification. Windows identity files are placed beneath the verified local AegisFS parent with a protected current-user ACL; a failed ancestry check stops startup. Abrupt termination can leave an ACL-protected ephemeral key. These checks are path-based and do not protect against a compromised same-user or administrator.

The fixed local Phase 2B numerical JSON freeze is loaded using the existing bounded loader and its recorded digest. Missing or invalid data falls back to deterministic rules. Digest matching detects changes, not authenticity. The model remains experimental and its output is not a malware probability. Historical benchmark records are read from pinned local evaluation summaries and the documented timing summary; missing or changed records remain unavailable.

For a fresh development environment, install the pinned Python requirements into `%LOCALAPPDATA%\AegisFS\phase1a-venv` with `& "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe" -m pip install -r requirements-dev.txt`, install the pinned desktop npm dependencies, and build the frontend before `cd desktop; npm start`. The runtime also requires the original local Phase 2B freeze at the fixed supervisor-selected path; if absent or invalid, rules continue and ML is unavailable. Python pins include cryptography 45.0.7, cffi 1.17.1, pycparser 2.22 and Windows pywin32 311. The TLS identity uses an atomically protected current-user directory under the checked local AegisFS parent, with no writable-temp fallback.

The final Phase 4B restricted development-runtime gate passed with the limitations and evidence in [progress](PROGRESS.md). This does not provide a packaged installer, automatic containment, backup or recovery, or a production security certification. Actual network reconnect and the shutdown-failure dialog retain the verification limits recorded there.

## Phase 5 benchmark display

The authenticated desktop Benchmark Laboratory presents bounded, provenance-labeled Phase 5 aggregates and earlier historical records, with dataset filtering and pagination. Numeric display is rounded to three decimals; the underlying values are retained. Local result and runtime summary files may be absent, in which case the corresponding records are unavailable. See [benchmark results](BENCHMARK_RESULTS.md) and [performance report](PERFORMANCE_REPORT.md); the latter is observational and does not claim an optimization.

## Phase 6 directory runtime

The packaged x64 executable starts the frozen backend from fixed bundled resources; it does not use development Python or a Next.js server. The database remains under the Electron user-data directory, TLS material under the protected local AegisFS parent, and disposable monitored roots under the OS user temporary directory. The original model is bundled and validated; missing or corrupt model reports rules-only fallback. The internal build is unsigned. Exact build and verification evidence is in [packaging guide](PACKAGING_GUIDE.md) and [release verification](RELEASE_VERIFICATION.md).

## Phase 7 audited runtime

The owner takes a single-instance lock per Electron user-data profile before creating its window or backend. A second launch for that profile exits and focuses the owner; separately isolated profiles can run independently. The authenticated interface displays the generated temporary fixture directory and still starts observation by opaque ID only. The audited unsigned bundle and tests are described in [release readiness](RELEASE_READINESS.md).
