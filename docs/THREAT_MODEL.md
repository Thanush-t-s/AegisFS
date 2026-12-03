# Threat model (proposed)

Assets: user files, backup versions and hashes, incident evidence, local capability secret, model artifacts and application integrity. Actors include an accidental operator, untrusted web origin, unrelated local process, malicious file names or filesystem content, and same-user malware. The design offers no reliable protection from an administrator or same-user malware that can modify the app, data or process memory.

| Threat | Mitigation to implement and verify | Residual risk |
|---|---|---|
| Browser or local process calls backend | per-launch capability, protected channel, Host/Origin checks, loopback and authenticated WebSockets | secret theft or same-user compromise |
| Path traversal, junction or race | root-bound handle-based validation, no-follow and recheck, deny ambiguity | OS race and platform support limitations |
| Bad backup or interrupted write | temp write, hash, atomic publish, immutable metadata and recovery verification | both blob and manifest can be altered; unavailable earlier version |
| Missed or duplicated events | bounded queue, loss counters, health and reconciliation, idempotence | events may be lost before observation; history cannot be reconstructed |
| Wrong process association | confidence, PID plus creation time and no automatic termination | attribution remains probabilistic |
| Poisoned model/dependency | trusted provenance, pinned artifacts and offline dependency review | compromised trusted source or host |
| Sensitive telemetry disclosure | minimization, ACLs, retention limits, no secrets in logs | authorized local users may access data |

Verify each mitigation in the relevant phase; none has been implemented or tested. Treat detection as observation, not prevention.

## Restricted prototype boundary

Trusted disposable roots are explicitly caller-controlled, including their parent path and leaves; this assumption is not verified by string normalization. User-selected directories and paths that another actor can replace are outside the supported read-only fixture threat model. Symlink, junction and reparse checks catch observed cases but cannot close check/use races. Metadata observation and bounded reads do not authorize creation, deletion, modification or restore. Same-user attackers, hard links to outside content, and concurrent adversarial replacement remain unsupported. Canary anomalies indicate evidence only. Before any broader operational access, verify an appropriate OS-supported containment mechanism rather than relying on lexical or pre-open checks.


## Monitoring threat boundary

The monitor accepts only registered disposable roots under the restricted fixture assumptions. The underlying Watchdog/OS stream may duplicate, coalesce or lose events; application queue overflow and processing failures are counted separately from unknown pre-delivery loss. Untrusted event paths must never authorize filesystem operations. Root replacement and reparse races by a hostile actor remain out of scope; checks are not atomic containment. Persistence contains relative names and requires appropriate local protection.


Detection adds risks of missed or duplicated notifications, correlated benign bursts triggering rules, stale assessments, bounded-state evictions and fabricated certainty. Explicit monitoring/consumer health, missingness, timestamps and bounded references reduce ambiguity but cannot establish completeness. High entropy, signature mismatch and canary events are supporting observations, never proof of malware.


ML adds training-data contamination, untrusted model replacement, schema drift, false anomalies, missing-data bias and inference backlog. Only explicitly trusted local artifacts and reviewed benign session manifests are eligible. Hashes are not authenticity, data provenance is not a defense against same-user tampering, and no adversarial ML robustness is claimed. Model anomalies cannot authorize containment or file actions.


Phase 3A design reviews identified unresolved active-operation risks: path replacement after checks, hard links, reparse points, unsafe vault/output publication and inadvertent overwrite. No verified handle-relative Windows containment exists in the current implementation. Capture, verification and recovery remain unsupported rather than assuming a disposable path is a security boundary. Process metadata cannot establish file-event causation.


Phase 3B introduces risks from loopback callers, browser origins, DNS rebinding, leaked capabilities, oversized inputs and slow WebSocket clients. Peer/Host checks, exact Origins, capability authentication, body limits, bounded client queues and send timeouts mitigate the reviewed cases; a stolen secret, same-user malware, trusted-supervisor compromise and loss upstream of telemetry remain outside claimed protection. Notification scans are capped and explicitly mark overflow.

## Phase 4B local identity residuals

A replacement listener can otherwise capture a bearer capability. The supervised client now pins a per-launch TLS certificate delivered through its owned child pipe; failure prevents capability transmission. Its private key is written under a verified restricted Windows ACL, but ancestry checks are path-based and a crash may leave protected key material. Same-user/admin compromise and arbitrary modification of trusted local artifacts are not excluded. Certificate pinning and artifact hashes do not prove model provenance.

## Phase 6 bundled resources

Release binaries, frontend, numerical model and sanitized benchmark summaries are bundled separately from user data. A modified same-user-accessible bundle or compromised build tool can change them; local checksums are not signatures. Missing backend fails startup, and missing/corrupt model leaves rules operational. Packaging does not remove the existing same-user, ACL ancestry race, event-loss or CSP limitations. Offline and clean-machine claims require separate tests.

## Phase 7 audit residuals

The local renderer now receives the configured disposable root path over the existing authenticated bridge so the operator can find it. That path may reveal part of the user's profile and is display metadata, never a file-operation authority; same-user compromise and path races remain out of scope. One application owner per same user-data profile was tested with normal and failed-start recovery. Packaged TLS identity mismatch and actual WSS reconnect were tested under controlled local conditions; a real lost-sequence condition was not forced. Remaining unsigned, inline-script CSP, build-tool advisory, offline and clean-machine limitations are detailed in [final security audit](FINAL_SECURITY_AUDIT.md).
