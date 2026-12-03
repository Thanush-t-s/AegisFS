# Verification playbook

Record date, environment, command, exit code, relevant output, fixture scope and commit/artifact identity. Distinguish execution from a planned command. For each phase run meaningful positive, negative, concurrency, failure/restart and regression checks appropriate to its scope. Review architecture/security independently where supported; record reviewer findings, disposition, and fixes. Never claim a tool, model, interface or security measure is verified without evidence.

Use isolated temporary directories with explicit ownership and cleanup; include link/junction escape tests without accessing real user data. For live monitoring compare benign create/write/rename/delete operations with captured records and health/loss signals, acknowledging OS coalescing. Restore only to disposable paths and verify SHA-256 independently. Exercise malformed API inputs, origin/host/auth failures and WebSocket reconnect gaps. UI tests must distinguish disconnected and stale data from healthy states. Measure resources and timings only with documented methods in BENCHMARK_PLAN.md. Before release, test offline operation and installer on a clean Windows machine, including failure and rollback paths.

Phase 0 checks: inspect repository and installed tools; validate required docs, skill frontmatter/names and internal links; read the documents for consistency; run separate architecture and security review passes; inspect `git diff --check` and status, accounting for untracked files. Record actual commands and unresolved gaps in PROGRESS.md.

## Phase 5 evidence

Use the recorded commands and identities in [methodology](BENCHMARK_METHODOLOGY.md), [results](BENCHMARK_RESULTS.md), [performance](PERFORMANCE_REPORT.md), and [progress](PROGRESS.md). Preserve the pre-score freeze and review, separately report missing assessments and loss uncertainty, and treat synthetic labels and host-specific performance as controlled observations.
