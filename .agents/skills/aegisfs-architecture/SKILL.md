---
name: aegisfs-architecture
description: Design or review AegisFS module boundaries, shared contracts, persistence and local integration before or during implementation.
---
# Architecture
Activate for AegisFS architectural or contract changes. Read AGENTS.md, PROJECT_SPEC.md, docs/ARCHITECTURE.md and docs/API_CONTRACT.md. Define versioned schemas and error behavior before implementing components; preserve module boundaries, bounded concurrency, ordering and loss semantics. Record dependency choices and changes in docs/DECISIONS.md. Never silently turn observational monitoring into guaranteed prevention or claim unverified functionality.

Acceptance: contracts specify ownership, inputs, outputs, failure and migration behavior; dependencies and compatibility are documented. Verify with schema/negative tests, applicable integration tests, architecture review and regression evidence. Record changes and unresolved issues in docs/PROGRESS.md.
