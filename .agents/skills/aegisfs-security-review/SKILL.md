---
name: aegisfs-security-review
description: Review AegisFS security design or changes involving paths, backups, local communication, containment, Electron or sensitive data.
---
# Security review
Read docs/SECURITY_POLICY.md and docs/THREAT_MODEL.md. Trace trust boundaries and failure paths, including traversal, reparse points and races, immutable verified backups, least privilege, probabilistic process attribution, explicit operator-approved containment, API and WebSocket authentication, Electron isolation, dependency and model provenance. Check safe, isolated test scope and sensitive logging.

Never authorize destructive actions against personal files, unidentified processes or system directories, disable defenses, or create ransomware or malicious encryption simulators. Acceptance: actionable risks and residual limitations are documented and relevant controls are implemented and tested before being claimed. Verify with negative tests using disposable owned fixtures, independent review when available and regression tests; record evidence and unresolved findings.
