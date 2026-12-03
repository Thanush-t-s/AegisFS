# Phase 6 release verification

This document records a development-machine package evaluation, not production distribution certification. No clean Windows VM or separately approved offline isolation was available, so those tests remain pending. The application is unsigned; Windows reported `NotSigned`. A successful local hash check does not authenticate its source.

The release manifest lists each file's SHA-256 and byte size. The packaging and security reviewers independently checked the packaged executable and backend respectively; record the final artifact and results in [progress](PROGRESS.md). The package includes Electron notices and `resources/notices/THIRD_PARTY_NOTICES.txt` plus a Python dependency inventory. The build-only npm dependency graph has six moderate `minimatch` audit findings; `npm audit --omit=dev` found none. Trusted build inputs remain required.

Representative verification commands (PowerShell; use a disposable owned test environment):

```powershell
$python = "$env:LOCALAPPDATA\AegisFS\phase1a-venv\Scripts\python.exe"
$env:COVERAGE_FILE = "$env:LOCALAPPDATA\AegisFS\phase6-final.coverage"
& $python -m pytest backend/tests -p no:cacheprovider --cov=backend.app --cov-report=term -rs
& $python -m pip check
cd frontend
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
cd ../desktop
npm test
node tests/electron-live.cjs
node verification/electron-security.cjs
$env:AEGISFS_PACKAGED_EXE = "$env:LOCALAPPDATA\AegisFS\phase6-build-20261203T163154Z\release\win-unpacked\AegisFS.exe"
$env:AEGISFS_EXPECT_PHASE5 = '1'
node tests/electron-packaged.cjs
$env:AEGISFS_PACKAGED_BACKEND = "$env:LOCALAPPDATA\AegisFS\phase6-build-20261203T163154Z\release\win-unpacked\resources\backend\AegisFS-backend.exe"
node tests/packaged-failures.cjs
node tests/packaged-measure.cjs
npm audit
npm audit --omit=dev
cd ..
git diff --check
```

The local build operates on a single Windows host. A process-tree sample is summed RSS, not private physical memory; CPU is percent of one logical core and background work was not controlled. No cross-machine performance claim follows. Clean-machine, independently isolated offline use, full installer lifecycle and update/rollback tests remain future work. Other known limitations are in [security policy](SECURITY_POLICY.md), [threat model](THREAT_MODEL.md) and [progress](PROGRESS.md).

## Observed artifact and measurement

Final evaluated directory: `%LOCALAPPDATA%\AegisFS\phase6-build-20261203T163154Z\release\win-unpacked`. The build took 85.02 seconds and its 648 files total 557,485,469 bytes; the backend resource subtree totals 181,060,181 bytes. `AegisFS.exe` SHA-256: `dc92481ed904229420b6f20d54322e8c29469aa382215f82b90b09bc2988ccca`. Bundled `AegisFS-backend.exe` SHA-256: `2f978432fc7129fdebf78f7b56aac97b9a6e9bb5697162e2f8a9c0977a81cae9`. The adjacent `release-manifest.json` records every packaged file; its independent check found no missing, extra or mismatched paths. No single-file portable build was produced.

For three instrumented starts of this artifact, window time was 467.52, 504.28 and 426.20 ms (median 467.52); first authenticated readiness polling upper bound was 4,788.21, 3,701.39 and 3,538.05 ms (median 3,701.39); usable UI was 4,850.42, 3,737.91 and 3,571.27 ms (median 3,737.91). A 30-second idle sample on the third launch produced 29 intervals, mean 6.44% of one core and median summed RSS 533,258,240 bytes. Instrumentation and other host activity affect results; summed RSS double counts shared pages and may miss exiting children. On one separate real event run, creation and separate append became visible after 184 and 81 ms, respectively; these single observations are not latency guarantees. Raw local measurement is `%LOCALAPPDATA%\AegisFS\phase6-packaged-measure-final.json`.

On the final build, `node tests/packaged-exit.cjs` also confirmed requests fail after the identified owned backend exits and shutdown during monitoring exits that child. `node tests/packaged-failures.cjs` confirmed missing/corrupt model fallback and startup failure for a missing backend or database parent. Actual packaged TLS replacement, WSS interruption/reconnect and the existing-instance scenario were not forced; development tests cover some related logic and are not a substitute for those packaged tests. A separately copied previous candidate ran from a directory containing spaces and a Unicode character, using an isolated profile; the copy differed from the final candidate only in generated notices.
