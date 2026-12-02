/** Presentation contracts. Null means a measurement was not supplied. */
export type Resource<T> =
  | { state: "loading" | "unavailable" | "failed"; reason: string }
  | { state: "ready"; data: T };

export type MonitoringState = "stopped" | "starting" | "running" | "degraded" | "stopping" | "failed";
export interface Monitoring {
  state: MonitoringState;
  registered_roots: number;
  dropped_events: number;
  processing_failures: number;
  queue_depth: number;
  queue_capacity: number | null;
  degraded_reasons: string[];
}
export type Operation = "create" | "modify" | "delete" | "move";
export interface FileEvent {
  event_id: string;
  root_id: string;
  session_id: string;
  observed_at: string;
  operation: Operation;
  relative_path: string;
  destination_path: string | null;
  is_directory: boolean | null;
  source: string;
  source_sequence: number | null;
}
export interface EventPage { items: FileEvent[]; limit: number; offset: number }
export interface Incident {
  incident_id: string;
  root_id: string;
  session_id: string;
  first_observed: string;
  latest_observed: string;
  severity: "medium" | "high" | "critical";
  status: "open" | "investigating" | "closed";
  affected_paths: string[];
  quality: "complete" | "degraded" | "unavailable";
  evidence_completeness: string;
  limitations: string[];
  references_truncated: boolean;
}
export interface IncidentPage { items: Incident[]; limit: number; offset: number }
export interface Signal { name: string; value: number; threshold: number; contribution: number; description: string }
export interface Assessments {
  availability: "current" | "historical" | "unavailable";
  assessed_at: string | null;
  quality: string | null;
  severity: string | null;
  contributions: Signal[];
  baseline_event_rate: number | null;
  baseline_threshold: number | null;
  anomaly_state: string | null;
  anomaly_score: number | null;
  anomaly_threshold: number | null;
  hybrid_state: string | null;
  limitations: string[];
}
export interface Diagnostics {
  backend: string;
  database: string;
  detection_state: string;
  model_state: string;
  evidence_completeness: string;
  upstream_event_loss: string;
  telemetry_state: string;
  backend_rss_bytes: number | null;
  websocket_messages_dropped: number | null;
}
/** Only provenance-backed benchmark records may populate this list. */
export interface BenchmarkRecord { name: string; value: number; unit: string; provenance: string; scope: string }
export interface Benchmarks { availability: string; results: BenchmarkRecord[]; reason: string | null }
export interface AppSnapshot {
  monitoring: Resource<Monitoring>;
  assessments: Resource<Assessments>;
  events: Resource<EventPage>;
  incidents: Resource<IncidentPage>;
  diagnostics: Resource<Diagnostics>;
  benchmarks: Resource<Benchmarks>;
}
