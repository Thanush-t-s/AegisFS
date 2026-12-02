# Local API contract v1 (proposed)

All endpoints bind loopback only and require a per-launch capability via a protected main-process bridge. Validate Host, Origin and WebSocket handshake; no credential in URLs, logs or browser-accessible renderer storage. Reject invalid credentials and origins. Threat boundaries and protected transport require proof in Phase 3B and 6.

JSON uses UTF-8, RFC 3339 UTC timestamps, explicit schema_version and opaque IDs. Success envelope: {schema_version, data, request_id}. Error: {schema_version, error: {code, message, retryable}, request_id}; never return stack traces or sensitive paths unnecessarily. Document pagination, filters and limits at implementation. Representative read endpoints: GET /v1/health, /v1/events, /v1/incidents, /v1/incidents/{id}, /v1/versions and /v1/benchmarks. Health distinguishes starting, healthy, degraded and unavailable, with queue loss, monitor freshness and model status. Reads have bounded pages.

POST /v1/recoveries accepts version_id, selected destination and explicit overwrite consent if relevant; returns an operation ID, never claims success before verified completion. Validate allowed destinations, reject reparse/traversal ambiguity, and audit outcomes. Any containment operation needs separately scoped, explicit operator approval and process identity validation; no automatic production action. GET /v1/operations/{id} reports pending/running/succeeded/failed plus verification details.

Authenticated /v1/telemetry WebSocket sends {schema_version, stream_id, sequence, type, occurred_at, data}. Client reconnects and fetches snapshots after gaps; sequence is per stream, not a filesystem ordering guarantee. Bound queues, payload size and slow-client behavior. No API is implemented or tested yet.

## Phase 1A model clarification
Internal model JSON uses `schema_version: 1` (integer), UUID identifiers, UTC-aware timestamps and explicit nulls for unavailable data. This version tags the model, not a deployed HTTP envelope; no API or WebSocket is implemented. Entropy of an empty sample is 0 with sample_size 0, distinct from unavailable. Threat scores are optional and require context when present. Identical event replays are idempotent and conflicting event IDs are rejected; other duplicate IDs produce integrity errors. No network idempotency behavior is defined yet.
