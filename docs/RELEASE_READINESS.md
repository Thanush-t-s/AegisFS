# Phase 7 release readiness

**PASS WITH RESTRICTED SCOPE** for the audited, unsigned internal Windows x64 directory on the development machine. It is not production release or distribution acceptance. The two independent Terra High reviewers approved restricted progression for security/release and product/UX/reliability, contingent on final regressions, which passed. Review limits are stated in [security audit](FINAL_SECURITY_AUDIT.md), [UX audit](FINAL_UX_AUDIT.md) and [progress](PROGRESS.md).

Audited application: `%LOCALAPPDATA%\AegisFS\phase6-build-20261203T170717Z\release\win-unpacked\AegisFS.exe`; keep the complete `win-unpacked` directory together. The earlier Phase 6 bundle remains untouched. Build duration 97.80 seconds, 648 files, 557,490,289 bytes. Executable SHA-256 `9513b78f7c05649a5049c0aad5c09a026eea86c51c2f34eeee34db415b7aa87b`; frozen backend `8420e57c94bb43e46ea1a848085be77250d40deddd77ddd15aa71350077aa95bc`; app ASAR `0dcf9fab33e8a9d762bda07e752a0b7c9a55d9bbe9040561d5fadd3451f18658`; manifest `c7203fb0527fa95745c43498030e9c8ab83b6fb4735cb64cadd6fef145e14aaa`. The per-file manifest was independently checked; hashes are not signatures. The executable is `NotSigned`.

Required remaining gates: authorized clean Windows machine/VM without development runtimes; independently isolated offline execution; signing and organizational trust; full installer lifecycle, update compatibility and rollback; broader accessibility and security testing. No authorized clean VM or offline-isolated environment was available. Do not alter endpoint security or Application Control to run the build. Backup, recovery, automatic containment, arbitrary roots and definitive process attribution are unsupported.

## Reproduction commands

From repository root, with the Phase 6 packaging environment and reviewed original local model:

```powershell
$buildPython = "$env:LOCALAPPDATA\AegisFS\phase6-packaging-venv\Scripts\python.exe"
& $buildPython packaging/build_release.py
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase7-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term -rs
& $python -m pip check
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
npm audit --audit-level=moderate
cd ../desktop
npm test
node tests/electron-live.cjs
node verification/electron-security.cjs
$env:AEGISFS_PACKAGED_EXE = "$env:LOCALAPPDATA\AegisFS\phase6-build-20261203T170717Z\release\win-unpacked\AegisFS.exe"
$env:AEGISFS_PACKAGED_BACKEND = "$env:LOCALAPPDATA\AegisFS\phase6-build-20261203T170717Z\release\win-unpacked\resources\backend\AegisFS-backend.exe"
$env:AEGISFS_EXPECT_PHASE5 = '1'
node tests/electron-packaged.cjs
node verification/electron-security.cjs
node tests/packaged-instance.cjs
node tests/packaged-recovery.cjs
node tests/packaged-tls-replacement.cjs
node tests/packaged-reconnect.cjs
node tests/packaged-failures.cjs
node tests/packaged-port-conflict.cjs
node tests/packaged-exit.cjs
node tests/packaged-incident.cjs
npm audit --omit=dev
npm audit --audit-level=moderate
cd ..
git diff --check
```

The recorded full desktop audit exits nonzero for six moderate build-tool advisories; do not treat that command as a pass. `pip check` is dependency consistency, not a vulnerability scan. Full checks and exceptions are recorded in [progress](PROGRESS.md).


## Phase 8 internal installer — 2026-12-03

**PASS WITH RESTRICTED SCOPE** for same-host internal demonstration, subject to the limits in the [final release report](FINAL_RELEASE_REPORT.md). An actual unsigned NSIS installer and installed application were exercised; data retention was verified with a dedicated profile. Clean-machine and isolated offline verification, signing, external distribution, cross-version upgrade and rollback remain open. Unattended uninstall is unsupported: locked-file failure can leave a partial install, display a dialog even with `/S`, and the launcher can return zero. See [installation guide](INSTALLATION_GUIDE.md) and [known limitations](KNOWN_LIMITATIONS.md). Both independent Terra High reviewers approved restricted progression.
