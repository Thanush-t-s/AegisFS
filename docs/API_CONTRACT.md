# Local API contract v1 (proposed)

All endpoints bind loopback only and require a per-launch capability via a protected main-process bridge. Validate Host, Origin and WebSocket handshake; no credential in URLs, logs or browser-accessible renderer storage. Reject invalid credentials and origins. Threat boundaries and protected transport require proof in Phase 3B and 6.

JSON uses UTF-8, RFC 3339 UTC timestamps, explicit schema_version and opaque IDs. Success envelope: {schema_version, data, request_id}. Error: {schema_version, error: {code, message, retryable}, request_id}; never return stack traces or sensitive paths unnecessarily. Document pagination, filters and limits at implementation. Representative read endpoints: GET /v1/health, /v1/events, /v1/incidents, /v1/incidents/{id}, /v1/versions and /v1/benchmarks. Health distinguishes starting, healthy, degraded and unavailable, with queue loss, monitor freshness and model status. Reads have bounded pages.

POST /v1/recoveries accepts version_id, selected destination and explicit overwrite consent if relevant; returns an operation ID, never claims success before verified completion. Validate allowed destinations, reject reparse/traversal ambiguity, and audit outcomes. Any containment operation needs separately scoped, explicit operator approval and process identity validation; no automatic production action. GET /v1/operations/{id} reports pending/running/succeeded/failed plus verification details.

Authenticated /v1/telemetry WebSocket sends {schema_version, stream_id, sequence, type, occurred_at, data}. Client reconnects and fetches snapshots after gaps; sequence is per stream, not a filesystem ordering guarantee. Bound queues, payload size and slow-client behavior. No API is implemented or tested yet.

## Phase 1A model clarification
Internal model JSON uses `schema_version: 1` (integer), UUID identifiers, UTC-aware timestamps and explicit nulls for unavailable data. This version tags the model, not a deployed HTTP envelope; no API or WebSocket is implemented. Entropy of an empty sample is 0 with sample_size 0, distinct from unavailable. Threat scores are optional and require context when present. Identical event replays are idempotent and conflicting event IDs are rejected; other duplicate IDs produce integrity errors. No network idempotency behavior is defined yet.


## Phase 1B internal consumer contract

`FileEvent` adds optional `is_directory`; null denotes unknown. `MonitoringStatus` reports lifecycle, registered roots, received/accepted/persisted counts, known application queue drops, processing failures, queue capacity/depth, last observed/persisted timestamps and degradation reasons. Counters are session-process measurements; OS-level loss is unknown. `Database.list_events(limit, offset)` gives bounded, timestamp/ID-ordered pages, not a stable live cursor or guarantee of event ordering. This is a Python interface, not an implemented API or WebSocket.

`MonitoringStatus.state` transitions from stopped to starting to running, or to failed on startup failure. Queue overflow or processing failure degrades a running monitor; shutdown moves through stopping to stopped, or failed on timeout/error. Reasons and counters are retained by the service instance across restarts. A failed or timed-out stop is not a guarantee that all underlying Watchdog threads have terminated.


## Phase 2A internal contracts

`Features` schema version 1, `BaselineAssessment`, and `Assessment` are Python data structures, not HTTP endpoints. Feature intervals are based on event observation time and session-relative monotonic elapsed time; assessment time is separately recorded. Results provide scores, severity, measured contributing values, event references, potential paths, quality, completeness and limitations. Monitoring unavailability and detection worker/queue failures must not be represented as a safe state. SQLite user_version 2 adds behavioral incident records; existing event JSON remains readable.


## Phase 2B internal ML contract

The ML vector schema v1 has a fixed named order documented in ML_MODEL_CARD.md. `MLAssessment` exposes model version, raw `score_samples`, threshold, anomaly/inlier or unavailable/failed state, feature values and missingness; the score is not a probability or causal explanation. Optional `DetectionConsumer` ML and experimental hybrid accessors are internal only. Rules remain operational default; absent/failed ML falls back to rules. No HTTP or WebSocket endpoint is implemented.


## Phase 3A internal investigation and recovery contracts

Investigation returns bounded structured local evidence and explicit missing observations; no HTTP endpoint exists. Historical detection or process values absent from persistence are unavailable, not reconstructed guesses. Capture, verification and recovery requests accept identifiers and explicit intent only, return unsupported, and do not access storage or persist a success. Caller assertions are not authenticated authorization. Backup metadata does not establish that a snapshot exists.
