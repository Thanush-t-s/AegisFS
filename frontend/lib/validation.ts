import type { Assessments, Benchmarks, Diagnostics, EventPage, FileEvent, Incident, IncidentPage, Monitoring, Signal } from "./domain";

/** Invalid wire data is rejected rather than converted to a healthy or empty state. */
export class ValidationError extends Error {
  constructor() { super("Invalid or unsupported backend response"); this.name = "ValidationError"; }
}
const fail = (): never => { throw new ValidationError(); };
const object = (v: unknown): Record<string, unknown> => v !== null && typeof v === "object" && !Array.isArray(v) ? v as Record<string, unknown> : fail();
const string = (v: unknown): string => typeof v === "string" && v.length > 0 && v.length <= 4096 ? v : fail();
const integer = (v: unknown): number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0 ? v : fail();
const uuid = (v: unknown): string => { const s = string(v); return /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(s) ? s : fail(); };
const timestamp = (v: unknown): string => { const s = string(v); return /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/.test(s) && Number.isFinite(Date.parse(s)) ? s : fail(); };
const choice = <T extends string>(v: unknown, values: readonly T[]): T => typeof v === "string" && values.includes(v as T) ? v as T : fail();
const strings = (v: unknown, max: number): string[] => Array.isArray(v) && v.length <= max ? v.map(string) : fail();
const nullable = <T>(v: unknown, parser: (x: unknown) => T): T | null => v == null ? null : parser(v);
const bool = (v: unknown): boolean => typeof v === "boolean" ? v : fail();
const finite = (v: unknown): number => typeof v === "number" && Number.isFinite(v) ? v : fail();
const version = (v: unknown): void => { if (v !== 1) fail(); };

/** Validate the v1 success envelope before parsing a specific payload. */
export function parseEnvelope<T>(value: unknown, parseData: (data: unknown) => T): T {
  const o = object(value); version(o.schema_version); uuid(o.request_id);
  if (!("data" in o) || "error" in o) fail();
  return parseData(o.data);
}

export function parseMonitoring(value: unknown): Monitoring {
  const o = object(value);
  if (o.schema_version !== undefined) version(o.schema_version);
  return {
    state: choice(o.state, ["stopped", "starting", "running", "degraded", "stopping", "failed"] as const),
    registered_roots: integer(o.registered_roots), dropped_events: integer(o.dropped_events),
    processing_failures: integer(o.processing_failures), queue_depth: integer(o.queue_depth),
    queue_capacity: nullable(o.queue_capacity, integer), degraded_reasons: strings(o.degraded_reasons, 256),
  };
}

export function parseFileEvent(value: unknown): FileEvent {
  const o = object(value); version(o.schema_version);
  const operation = choice(o.operation, ["create", "modify", "delete", "move"] as const);
  const destination_path = nullable(o.destination_path, string);
  if ((operation === "move") !== (destination_path !== null)) fail();
  return { event_id: uuid(o.event_id), root_id: uuid(o.root_id), session_id: uuid(o.session_id),
    observed_at: timestamp(o.observed_at), operation, relative_path: string(o.relative_path), destination_path,
    is_directory: nullable(o.is_directory, bool), source: string(o.source), source_sequence: nullable(o.source_sequence, integer) };
}

function page<T>(value: unknown, parseItem: (item: unknown) => T): {items: T[]; limit: number; offset: number} {
  const o = object(value); const limit = integer(o.limit); const offset = integer(o.offset);
  if (limit < 1 || limit > 100 || offset > 100000 || !Array.isArray(o.items) || o.items.length > limit) fail();
  return {items: (o.items as unknown[]).map(parseItem), limit, offset};
}
export const parseEventPage = (v: unknown): EventPage => page(v, parseFileEvent);

export function parseIncident(value: unknown): Incident {
  const o = object(value); version(o.schema_version);
  return { incident_id: uuid(o.incident_id), root_id: uuid(o.root_id), session_id: uuid(o.session_id),
    first_observed: timestamp(o.first_observed), latest_observed: timestamp(o.latest_observed),
    severity: choice(o.severity, ["medium", "high", "critical"] as const),
    status: choice(o.status, ["open", "investigating", "closed"] as const),
    affected_paths: strings(o.affected_paths, 256), quality: choice(o.quality, ["complete", "degraded", "unavailable"] as const),
    evidence_completeness: string(o.evidence_completeness), limitations: strings(o.limitations, 64),
    references_truncated: bool(o.references_truncated) };
}
export const parseIncidentPage = (v: unknown): IncidentPage => page(v, parseIncident);

/** Normalize only the inspected /detection/latest fields used by the UI. */
export function parseAssessments(value: unknown): Assessments {
  const o = object(value);
  const availability = choice(o.availability, ["current", "historical", "unavailable"] as const);
  if (availability === "unavailable") {
    if (o.assessment !== null || o.isolation_forest !== null || o.hybrid !== null) fail();
    return {availability, assessed_at: null, quality: null, severity: null, contributions: [], baseline_event_rate: null,
      baseline_threshold: null, anomaly_state: null, anomaly_score: null, anomaly_threshold: null, hybrid_state: null, limitations: []};
  }
  const result = object(o.assessment); const assessment = object(result.assessment); const baseline = object(result.baseline);
  if (!Array.isArray(assessment.contributions) || assessment.contributions.length > 64) fail();
  const contributions: Signal[] = (assessment.contributions as unknown[]).map(value => {
    const signal = object(value);
    return {name: string(signal.name), value: finite(signal.value), threshold: finite(signal.threshold),
      contribution: finite(signal.contribution), description: string(signal.description)};
  });
  const ml = o.isolation_forest === null ? null : object(o.isolation_forest);
  const hybrid = o.hybrid === null ? null : object(o.hybrid);
  return { availability, assessed_at: timestamp(assessment.assessed_at), quality: string(assessment.quality), severity: string(assessment.severity),
    contributions, baseline_event_rate: finite(baseline.event_rate), baseline_threshold: finite(baseline.threshold),
    anomaly_state: ml ? string(ml.state) : null, anomaly_score: ml ? nullable(ml.score, finite) : null,
    anomaly_threshold: ml ? nullable(ml.threshold, finite) : null, hybrid_state: hybrid ? (bool(hybrid.alerted) ? "alerted" : "not_alerted") : null,
    limitations: strings(assessment.limitations, 256) };
}

/** Normalize the health and resource subset of the dynamic /status payload. */
export function parseDiagnostics(value: unknown): Diagnostics {
  const o = object(value); const health = object(o.health); const detection = object(health.detection); const resources = object(o.resources);
  return { backend: string(health.backend), database: string(health.database), detection_state: string(detection.state),
    model_state: string(detection.ml_state), evidence_completeness: string(health.evidence_completeness),
    upstream_event_loss: string(health.upstream_event_loss), telemetry_state: string(health.telemetry_state),
    backend_rss_bytes: nullable(resources.backend_rss_bytes, integer),
    websocket_messages_dropped: nullable(resources.websocket_messages_dropped, integer) };
}

/** Accept only bounded, versioned benchmark summaries or an unavailable response. */
export function parseBenchmarks(value: unknown): Benchmarks {
  const o = object(value);
  if (o.availability === "unavailable") {
    if (!Array.isArray(o.results) || o.results.length !== 0) fail();
    return {availability: "unavailable", results: [], reason: nullable(o.reason, string)};
  }
  version(o.schema_version);
  if (!(["historical", "current", "current_and_historical"].includes(String(o.availability))) || !Array.isArray(o.results) || o.results.length === 0 || o.results.length > 512 || o.reason !== null) fail();
  const results = (o.results as unknown[]).map(value => {
    const r = object(value); const n = finite(r.value); if (n < 0) fail();
    return {name: string(r.name), value: n, unit: string(r.unit), scope: string(r.scope), provenance: string(r.provenance)};
  });
  return {availability: string(o.availability), results, reason: null};
}

export interface TelemetryFrame {
  stream_id: string; sequence: number; type: "initial_state" | "health_update" | "incident_notification" | "degraded";
  occurred_at: string; data: unknown;
}
export function parseTelemetryFrame(value: unknown): TelemetryFrame {
  const o = object(value); version(o.schema_version);
  if (!("data" in o)) fail();
  return {stream_id: uuid(o.stream_id), sequence: integer(o.sequence),
    type: choice(o.type, ["initial_state", "health_update", "incident_notification", "degraded"] as const),
    occurred_at: timestamp(o.occurred_at), data: o.data};
}

/** Validate the bounded fields used to display an investigation report. */
export function parseIncidentReport(value: unknown) {
  const o = object(value); version(o.schema_version); uuid(o.incident_id); timestamp(o.generated_at);
  if (!Array.isArray(o.timeline) || o.timeline.length > 256) fail();
  const timeline = (o.timeline as unknown[]).map(value => {
    const event = object(value);
    return {event_id: uuid(event.event_id), observed_at: timestamp(event.observed_at),
      operation: choice(event.operation, ["create", "modify", "delete", "move"] as const),
      relative_path: string(event.relative_path), classification: choice(event.classification, ["unknown", "file", "directory"] as const)};
  });
  return {incident_id: uuid(o.incident_id), timeline, evidence_completeness: string(o.evidence_completeness),
    limitations: strings(o.limitations, 256), json: JSON.stringify(o, null, 2)};
}
