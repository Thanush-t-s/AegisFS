# Phase 7 final security audit

Scope: source and Windows x64 packaged research prototype, not a penetration test of every Windows configuration or a production certification. The security reviewer independently examined implementation, the built application, bundle and manifest. The accepted boundary excludes same-user/admin compromise and adversarial path replacement. Monitoring is observational, upstream loss is unknown and event paths are metadata, never authority to read or mutate files.

## Findings and disposition

| Severity | Finding | Disposition and evidence |
| --- | --- | --- |
| Critical | None confirmed within accepted scope. | No claim of exhaustive security assurance. |
| High | None confirmed within accepted scope. | Independent reviewer approved restricted progression. |
| Medium | Two application launches using one profile could each start a backend against one SQLite database. Actual corruption was not demonstrated. | Resolved: lock before IPC/window/child startup; `packaged-instance.cjs` confirms the second same-profile launch exits, the first keeps monitoring, and a later launch reacquires the lock. `packaged-recovery.cjs` verifies release after a failed missing-backend launch. Separate profiles may run independently. |
| Medium | Six npm audit findings in the electron-builder build graph, including minimatch 9.0.9 and 10.2.6. | Open build-time exposure; production `npm audit --omit=dev` reported zero findings. [GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249) concerns pattern amplification; [GHSA-c859-jr93-m5j4](https://github.com/advisories/GHSA-c859-jr93-m5j4) concerns literal escaping. Both affect these versions; their respective fixes are 11.0.1 and 11.0.8. They are transitive through app-builder-lib and @electron/universal, not shipped as production npm dependencies. Builds must use controlled inputs; a major-version override or the suggested breaking downgrade was not assumed safe. |
| Medium | Inline-script CSP exception weakens script-injection defense. | Existing known residual; static Next export requires inline hydration under the current CSP. No CSP bypass was added. |
| Medium | Unsigned local executable, no independent publisher authentication. | Open distribution gate; Windows reports `NotSigned`. Hashes identify bytes and do not prove origin. Do not bypass platform controls. |
| Low | Disposable root was not visible to an operator. | Resolved with authenticated, bounded display-only path paired to its opaque ID. Renderer cannot submit arbitrary paths; only ID-authorized start is supported. The path can include the local username, is shown locally, and must not be logged. Normal shutdown removes the temporary root; a crash can leave residue. |

## Security and failure evidence

Packaged security harness passed context isolation, renderer sandbox, disabled Node integration, web security, restricted protocol/navigation, sender checks, malformed IPC and narrow preload bridge. Independent checks confirmed no credential or generic process/shell/FS bridge in renderer. `packaged-tls-replacement.cjs` invoked the actual packaged supervisor and WebSocket client against a controlled replacement TLS service with a synthetic capability: HTTPS and WSS failed before the service received a request or upgrade. This is a packaged transport-code test, not a live replacement of the running backend listener.

`packaged-reconnect.cjs` identified the owned backend listener and one matching active WebSocket TLS socket, interrupted that connection only, and observed disconnect plus a later generation reconnect with the backend ready. A forced real sequence gap was not generated; sticky gap behavior is verified by the simulated telemetry tests. Packaged tests covered missing/corrupt model, missing backend, database initialization failure, an owned occupied port, unexpected owned-child exit and shutdown during monitoring. Startup cancellation, stale assessment and degradation have development/unit coverage; each was not separately forced through the packaged UI.

The independent reviewer verified all 648 bundle files against the manifest, inspected packaged main/supervisor/preload source and checked original model canonical digest `a15dd5cdefcd9692b28b75273bfce011c1a67ccb53553239ef46a241db60f072` and 32 trees. Filename scans and build-time scans for the developer profile and private-key markers found no checked matches. These are targeted scans, not proof of absence of all private data or secrets. Python `pip check` found no broken requirements; `pip-audit` was not installed, so no Python vulnerability-audit result is claimed. Frontend npm audit and desktop production npm audit reported zero findings; zero reports do not establish security.

Signing, clean-machine and isolated offline verification remain outstanding. See [release readiness](RELEASE_READINESS.md), [threat model](THREAT_MODEL.md) and [progress](PROGRESS.md).
