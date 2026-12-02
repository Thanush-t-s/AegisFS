---
name: aegisfs-verification
description: Plan or conduct AegisFS phase verification, regression testing, live telemetry checks and evidence-based completion reports.
---
# Verification
Read docs/VERIFICATION_PLAYBOOK.md and the current phase gate in docs/BUILD_PLAN.md. Establish acceptance criteria first; use meaningful unit, integration, negative, failure and regression tests and harmless disposable fixtures. Validate live telemetry against instrumented benign operations, including health, loss and reconnect states. Seek independent review when supported and authorized, resolve verified defects and retest.

Never report unexecuted tests as passed, use personal files for destructive tests, or conceal missing coverage. Acceptance: each claim maps to a recorded command, environment and result; limitations and unresolved failures remain visible. Verify the evidence against recorded results, and update docs/PROGRESS.md with the actual phase verdict.
