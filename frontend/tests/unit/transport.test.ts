import { describe, expect, it } from "vitest";
import { disconnectedTransport } from "../../lib/transport";
import { parseAssessments, parseBenchmarks, parseDiagnostics, parseEnvelope, parseEventPage, parseIncidentPage, parseMonitoring, parseTelemetryFrame, ValidationError } from "../../lib/validation";
import { advanceTelemetry, initialTelemetryState } from "../../lib/telemetry";

const id = "d97e27f1-cc62-48e9-817f-05d329f8b01d";
const time = "2026-01-01T00:00:00Z";
const event = {schema_version: 1, event_id: id, session_id: id, root_id: id, observed_at: time,
  operation: "create", relative_path: "a.txt", destination_path: null, is_directory: null, source: "watchdog", source_sequence: null};

describe("disconnected boundary", () => {
  it("never supplies fabricated observations", async () => {
    const result = await disconnectedTransport.readSnapshot();
    expect(Object.values(result).every(resource => resource.state === "unavailable")).toBe(true);
  });
  it("validates envelope, bounded pages and unknown classifications", () => {
    const parsed = parseEnvelope({schema_version: 1, request_id: id, data: {items: [event], limit: 100, offset: 0}}, parseEventPage);
    expect(parsed.items[0].is_directory).toBeNull();
    expect(() => parseEnvelope({schema_version: 2, request_id: id, data: {}}, parseEventPage)).toThrow(ValidationError);
    expect(() => parseEventPage({items: [event], limit: 0, offset: 0})).toThrow(ValidationError);
    expect(() => parseEventPage({items: [{...event, operation: "move"}], limit: 1, offset: 0})).toThrow(ValidationError);
    expect(() => parseEventPage({items: [{...event, observed_at: "bad"}], limit: 1, offset: 0})).toThrow(ValidationError);
  });
  it("preserves absent stopped-monitor capacity and degraded health", () => {
    const payload = {state: "stopped", registered_roots: 0, dropped_events: 0, processing_failures: 0, queue_depth: 0, degraded_reasons: []};
    expect(parseMonitoring(payload).queue_capacity).toBeNull();
    expect(parseMonitoring({...payload, state: "degraded", dropped_events: 3}).dropped_events).toBe(3);
    expect(() => parseMonitoring({...payload, dropped_events: -1})).toThrow(ValidationError);
  });
  it("preserves unavailable assessments and rejects unproven benchmark records", () => {
    const empty = {availability: "unavailable", assessment: null, isolation_forest: null, hybrid: null};
    expect(parseAssessments(empty).anomaly_score).toBeNull();
    expect(() => parseAssessments({...empty, assessment: {}})).toThrow(ValidationError);
    expect(parseBenchmarks({availability: "unavailable", results: [], reason: "no runtime provenance configured"}).results).toEqual([]);
    expect(() => parseBenchmarks({availability: "available", results: [{value: 99}]})).toThrow(ValidationError);
    const record = {name: "latency", value: 0.77, unit: "seconds", scope: "synthetic", provenance: "Phase 2B record"};
    const historical = {schema_version: 1, availability: "historical", results: [record], reason: null};
    expect(parseBenchmarks(historical).results).toEqual([record]);
    expect(parseBenchmarks({...historical, availability: "current_and_historical"}).results).toEqual([record]);
    expect(() => parseBenchmarks({...historical, schema_version: 2})).toThrow(ValidationError);
    expect(() => parseBenchmarks({...historical, results: [{...record, value: NaN}]})).toThrow(ValidationError);
    expect(() => parseBenchmarks({...historical, results: Array(513).fill(record)})).toThrow(ValidationError);
    expect(() => parseBenchmarks({...historical, results: [{...record, provenance: ""}]})).toThrow(ValidationError);
  });
  it("keeps current rule and raw anomaly observations distinct", () => {
    const result = parseAssessments({availability: "current", assessment: {assessment: {assessed_at: time, quality: "degraded", severity: "medium", limitations: ["partial"],
      contributions: [{name: "rate", value: 3, threshold: 2, contribution: 0.2, description: "Event rate"}]}, baseline: {event_rate: 3, threshold: 2}},
      isolation_forest: {state: "anomaly_observed", score: -0.7, threshold: -0.6}, hybrid: {alerted: true}});
    expect(result.quality).toBe("degraded");
    expect(result.anomaly_score).toBe(-0.7);
    expect(result.contributions[0].value).toBe(3);
  });
  it("rejects malformed incident evidence rather than inventing an incident", () => {
    const incident = {schema_version: 1, incident_id: id, root_id: id, session_id: id, first_observed: time, latest_observed: time,
      severity: "high", status: "open", affected_paths: ["a.txt"], quality: "degraded", evidence_completeness: "partial", limitations: [], references_truncated: false};
    expect(parseIncidentPage({items: [incident], limit: 1, offset: 0}).items[0].quality).toBe("degraded");
    expect(() => parseIncidentPage({items: [{...incident, severity: "safe"}], limit: 1, offset: 0})).toThrow(ValidationError);
  });
  it("requires real diagnostics measurements and keeps absent memory unknown", () => {
    const value = {health: {backend: "ready", database: "available", detection: {state: "stopped", ml_state: "model_unavailable"},
      evidence_completeness: "partial", upstream_event_loss: "unknown", telemetry_state: "running"},
      resources: {backend_rss_bytes: null, websocket_messages_dropped: 0}};
    expect(parseDiagnostics(value).backend_rss_bytes).toBeNull();
    expect(() => parseDiagnostics({...value, resources: {backend_rss_bytes: -1}})).toThrow(ValidationError);
  });
  it("detects missing or out-of-order telemetry and keeps the gap sticky", () => {
    const frame = (sequence: number, type = "health_update") => parseTelemetryFrame({schema_version: 1, stream_id: id, sequence, type, occurred_at: time, data: {}});
    let state = advanceTelemetry(initialTelemetryState, frame(4, "initial_state"));
    expect(state.gap).toBe(false);
    state = advanceTelemetry(state, frame(6));
    expect(state.gap).toBe(true);
    expect(advanceTelemetry(state, frame(7)).gap).toBe(true);
    expect(() => frame(-1)).toThrow(ValidationError);
  });
});

import { parseMonitoringStatus, readDesktopSnapshot, type DesktopBridge } from "../../lib/transport";
describe("desktop snapshot boundary", () => {
  const envelope = (data: unknown) => ({schema_version: 1, request_id: id, data});
  const monitor = {state: "stopped", registered_roots: 0, dropped_events: 0, processing_failures: 0, queue_depth: 0, degraded_reasons: []};
  it("accepts only bounded authorized identifiers", () => {
    expect(parseMonitoringStatus(envelope({monitoring: monitor, authorized_root_ids: [id], authorized_roots: [{id, path: "C:\\Temp\\fixture"}]})).rootIds).toEqual([id]);
    expect(() => parseMonitoringStatus(envelope({monitoring: monitor, authorized_root_ids: ["C:\\Users"]}))).toThrow(ValidationError);
  });
  it("preserves independent failures instead of fabricating observations", async () => {
    let eventOptions: unknown;
    const bridge = {
      getMonitoringStatus: async () => envelope({monitoring: monitor, authorized_root_ids: [id], authorized_roots: [{id, path: "C:\\Temp\\fixture"}]}),
      getLatestAssessment: async () => { throw new Error("offline"); },
      getEvents: async (options: {offset: number}) => { eventOptions = options; return envelope({items: [], limit: 100, offset: options.offset}); },
      getIncidents: async () => envelope({items: [], limit: 100, offset: 0}),
      getStatus: async () => envelope({invalid: true}),
      getBenchmarks: async () => envelope({availability: "unavailable", results: [], reason: "No provider"}),
    } as unknown as DesktopBridge;
    const {snapshot, rootIds} = await readDesktopSnapshot(bridge, 100);
    expect(eventOptions).toEqual({limit: 100, offset: 100, order: "desc"});
    expect(rootIds).toEqual([id]);
    expect(snapshot.events.state === "ready" && snapshot.events.data.offset).toBe(100);
    expect(snapshot.assessments.state).toBe("failed");
    expect(snapshot.diagnostics.state).toBe("failed");
    expect(snapshot.benchmarks.state).toBe("ready");
  });

  it('rejects malformed root display metadata', () => {
  const status = {monitoring: monitor, authorized_root_ids: [id], authorized_roots: [{id, path: 'C:\\Temp\\fixture'}]};
  expect(parseMonitoringStatus(envelope(status)).rootPaths).toEqual(['C:\\Temp\\fixture']);
  expect(() => parseMonitoringStatus(envelope({...status, authorized_roots: [{id, path: 'bad\u0000path'}]}))).toThrow(ValidationError);
  expect(() => parseMonitoringStatus(envelope({...status, authorized_roots: [{id: 'bad', path: 'C:\\Temp'}]}))).toThrow(ValidationError);
  expect(() => parseMonitoringStatus(envelope({...status, authorized_root_ids: [id,id], authorized_roots: [{id, path: 'C:\\Temp'}, {id, path: 'C:\\Temp'}]}))).toThrow(ValidationError);
});
});
