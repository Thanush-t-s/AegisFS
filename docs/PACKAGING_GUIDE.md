# Windows packaging guide — Phase 6

AegisFS is an unsigned, restricted research prototype. The deliverable is a Windows x64 **directory**, not an installer: keep `AegisFS.exe` together with the entire `win-unpacked` directory. Python, Node and npm are build requirements, not runtime prerequisites. The included model is the original Phase 2B numerical JSON, whose canonical model payload SHA-256 is `a15dd5cdefcd9692b28b75273bfce011c1a67ccb53553239ef46a241db60f072`; the bounded loader validates it. A digest does not authenticate the publisher.

The build was made with Python 3.12.10, Node 24.19.0, npm 11.17.0, Electron 45.6.0, PyInstaller 6.22.3, hooks 2026.10 and electron-builder 26.18.1. Use trusted PyPI and npm sources. Python build pins are in `packaging/requirements-build.txt`, runtime pins are in `requirements.txt`, and npm transitive versions are locked in `desktop/package-lock.json`. Dependencies are not hash-locked. The build needs the original reviewed Phase 2B local freeze; it fails if missing, changed or invalid. Do not replace it with a new model.

From the repository root in Windows PowerShell, using the existing Python 3.12 installation:

```powershell
python -m venv "$env:LOCALAPPDATA\AegisFS\phase6-packaging-venv"
$buildPython = "$env:LOCALAPPDATA\AegisFS\phase6-packaging-venv\Scripts\python.exe"
& $buildPython -m pip install --index-url https://pypi.org/simple -r requirements.txt -r packaging/requirements-build.txt
cd frontend
npm ci
cd ../desktop
npm ci
cd ..
& $buildPython packaging/build_release.py
```

The script verifies declared Python versions and dependency consistency, Electron and builder versions, the model and reviewed benchmark inputs; builds the static frontend; freezes the backend; packages the directory; validates expected executables; and emits a per-file SHA-256 manifest under a new `%LOCALAPPDATA%\AegisFS\phase6-build-<UTC timestamp>\release-manifest.json`. Generated builds and private model/data are not checked into Git. See [release verification](RELEASE_VERIFICATION.md) for the actual artifact, sizes, commands and evidence. Builds have not been shown bit-for-bit reproducible.

To launch the produced bundle in Explorer, open `release\win-unpacked\AegisFS.exe` from the chosen build directory. Alternatively:

```powershell
& "$env:LOCALAPPDATA\AegisFS\phase6-build-20261203T163154Z\release\win-unpacked\AegisFS.exe"
```

The executable is unsigned. Windows SmartScreen or Application Control may restrict execution; do not disable or bypass those controls. No publisher authentication or Microsoft endorsement is claimed. Desktop state and SQLite are stored in Electron's per-user data directory; per-launch TLS identity is protected under `%LOCALAPPDATA%\AegisFS`, and the disposable monitored root is created in the user's OS temporary directory. No personal directory is automatically monitored. The backend and reviewed resources live under `resources` and must remain with the executable. The installed directory need not be writable. Model failures report ML unavailable with deterministic rule fallback.

Offline and clean-machine testing are separate pending release gates. This is not a production installer, system service, automatic updater, recovery tool or prevention system. Preserve OS security policies. See [security policy](SECURITY_POLICY.md) and [model card](ML_MODEL_CARD.md).

## Phase 7 audited build

The earlier Phase 6 artifact above remains intact. The newer audited internal directory is `%LOCALAPPDATA%\AegisFS\phase6-build-20261203T170717Z\release\win-unpacked`; preserve the full directory. Its checksums, profile-lock behavior, tests and outstanding clean-machine/offline/signing gates are in [release readiness](RELEASE_READINESS.md). The Phase 6 build workflow still creates a new timestamped output and does not overwrite prior builds.
