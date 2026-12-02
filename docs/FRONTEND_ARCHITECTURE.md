# Frontend architecture — Phase 4A

The static-export-compatible Next.js App Router workspace implements Overview, Live Activity, Detection Intelligence, Incidents, Benchmark Laboratory and System Diagnostics. The shared shell provides labelled navigation, a compact sidebar, focus indicators and a skip link. The workspace renders typed snapshots; the normal entry points use an unavailable snapshot and do not invent observations.

`frontend/lib/domain.ts` defines presentation resources and domain records; `validation.ts` validates narrow inspected backend payloads, `telemetry.ts` tracks sequence state, and `transport.ts` defines an interface with a disconnected implementation. The current transport does not connect to the API. Not every backend endpoint has a complete OpenAPI schema; the dynamic validators are narrow and future integration must explicitly map and validate payloads. Unknown data stays unavailable. Benchmark records require provenance and do not represent live measurements.

The event explorer filters and paginates a bounded supplied page locally. Incident records can be selected and evidence expanded; report export is disabled. Event charts are derived from the supplied event page, not a complete stream. The chart and experimental assessment do not establish a security verdict. The frontend contains no response, recovery or process-control implementation.

Build dependencies are locked in `frontend/package-lock.json`. Assets and fonts are local; installation requires the npm registry but the application does not require external font or image services. Static export is configured; the future desktop host and integration are outside this phase. See [integration plan](FRONTEND_INTEGRATION_PLAN.md).
