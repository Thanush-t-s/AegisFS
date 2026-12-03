# Security policy (requirements, not verified controls)

Operate least privilege; monitor only operator-selected roots. Tests and canaries use disposable, explicitly owned directories; never traverse junctions or links outside roots. No real ransomware, encryption simulator, automatic process termination, antivirus changes, or personal-file restores in tests. Containment outside controlled test subprocesses requires explicit informed operator approval and verified process identity; uncertain attribution cannot authorize termination.

Require authenticated loopback API and WebSockets, host/origin checks, restricted IPC and secure Electron defaults described in ARCHITECTURE.md. Never log credentials, file contents or unnecessary paths; bound retention and protect local data with OS ACLs. Validate paths at use, defend traversal and reparse points, consider concurrent replacement and fail closed if safety cannot be established. Store versions without overwriting verified versions and verify hashes at publication and both sides of recovery. Neither local storage nor SHA-256 alone protects against a same-user attacker. Treat model files as executable-trust artifacts: load only locally trusted, provenance-checked artifacts because pickle/joblib deserialization can execute code. Pin dependencies, inspect provenance and audit vulnerabilities before release. Disclose limitations; no production-grade claim.

## Restricted Phase 1A-R boundary

Read-only fixture observation is allowed only inside caller-controlled disposable test roots with stable ancestors and leaves. Reject unsupported operations and paths that fail boundary checks. Path checks are not a security sandbox: no resistance to adversarial replacement, same-user tampering, blocking opens or user-selected uncontrolled trees is claimed. The registry does not authenticate metadata. File creation, deletion, backup and restore are unavailable. No event path may automatically authorize a filesystem operation. Phase 1B remains observational; active filesystem operations require a separately verified containment design.


## Phase 1B monitoring restrictions

Only explicitly registered, stable, caller-controlled disposable temporary roots are supported. Monitoring is observational and event paths are data; never use them to open, hash, copy, modify, delete or restore files. Registry matches do not verify canary content. Keep the database and its sidecars outside monitored roots. Health reports known application loss, not undetectable OS loss. Do not treat the observer as a preventive or production-grade control.


Phase 2A detection treats paths as opaque metadata; it must not initiate file access from events. Canary and signature/entropy signals do not prove maliciousness. Monitoring degradation and missing observations remain visible independently of risk. An incident denotes potentially affected paths, not verified damage or process attribution.


Phase 2B loads only numerical JSON from an explicitly asserted trusted local directory; it never loads arbitrary pickle/joblib artifacts. The assertion is a trust boundary, not proof of origin. Bounds and hashes reduce malformed/corrupt input risk but do not authenticate artifacts or prevent same-user replacement, path races or poisoned training data. Never convert runtime observations into trusted training data automatically. Optional inference shares the bounded detector worker and can delay rule processing; loss must remain visible.


Phase 3A investigation is observational and process attribution remains unavailable unless independently supported. Do not expose process command lines or environments. Active snapshot, integrity verification and recovery remain disabled pending the verified containment gate in RECOVERY_DESIGN.md. Opaque IDs and explicit caller assertions do not themselves establish authorization.


Phase 3B binds the launcher to IPv4 loopback, requires a per-launch supervisor-provided capability, checks loopback peer/Host and exact allowed origins, and disables proxy headers and access logs. The supervisor must generate a cryptographically random capability and protect the inherited pipe; same-user compromise and a malicious supervisor remain outside this control. Browser preflight is unsupported. Never add arbitrary path, process control, recovery or shell APIs. Bounded WebSocket queues may lose messages; expose sequence gaps rather than claiming delivery.

## Phase 4B local server identity

The supervised desktop path pins an ephemeral per-launch TLS certificate received through the child pipe before sending capability credentials. A restricted identity directory is created under checked Windows local ancestry, and missing or unsafe prerequisites fail closed. Path-based ancestry checks do not establish handle-relative race resistance; same-user/admin compromise and abnormal-exit residue remain limitations. SHA-256 model and benchmark pins are integrity checks, not proof of origin.

The current static export contains inline hydration scripts (six in the inspected Overview HTML). The desktop CSP therefore retains `script-src 'unsafe-inline'`; this weakens protection against injected inline script and is a documented residual rather than a claim of strict script isolation. The security reviewer accepted restricted progression with that exception, the path-based Windows ancestry checks, and same-user/admin exclusions. A build-time hash or nonce design remains future hardening and was not verified in this phase.

## Phase 6 distribution boundary

The internal Windows directory build is unsigned; hashes detect changes relative to recorded values but do not authenticate a publisher. Do not bypass SmartScreen, Application Control or endpoint security. Packaged Electron selects only its bundled backend and model, and preserves capability bootstrap, pinned per-launch TLS and renderer isolation; individual checks and remaining gaps are recorded in [release verification](RELEASE_VERIFICATION.md). The full build-tool npm audit reported six moderate minimatch findings; use trusted local build inputs. Path-based ancestry, same-user compromise and the existing inline-script CSP exception remain limitations.

## Phase 7 audit

A profile-scoped single-instance lock prevents duplicate supervised backends sharing one profile under the tested normal and failed-start paths. Authenticated status may expose the configured disposable directory to the local renderer for operator display; it does not authorize renderer-chosen paths. Controlled TLS replacement, real WSS reconnect and scoped security evidence, with outstanding risks, are in [final security audit](FINAL_SECURITY_AUDIT.md). Same-user/admin attackers, path races, the inline-script exception and unsigned distribution remain limitations.
