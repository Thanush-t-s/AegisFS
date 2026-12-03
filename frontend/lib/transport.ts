import type { AppSnapshot, Monitoring } from "./domain";
import { parseEnvelope, parseMonitoring, parseAssessments, parseEventPage, parseIncidentPage, parseDiagnostics, parseBenchmarks, ValidationError } from "./validation";

export interface AegisTransport { readSnapshot(): Promise<AppSnapshot> }
export interface DesktopBridge {
  getHealth(): Promise<unknown>; getStatus(): Promise<unknown>; getCapabilities(): Promise<unknown>;
  getMonitoringStatus(): Promise<unknown>; startMonitoring(rootId: string): Promise<unknown>; stopMonitoring(): Promise<unknown>;
  getEvents(options: {limit: number; offset: number; operation?: string; order?: "asc" | "desc"}): Promise<unknown>;
  getLatestAssessment(): Promise<unknown>; getDetectionHistory(): Promise<unknown>;
  getIncidents(options: {limit: number; offset: number}): Promise<unknown>;
  getIncidentDetails(id: string): Promise<unknown>; getIncidentReport(id: string): Promise<unknown>;
  getMLStatus(): Promise<unknown>; getBenchmarks(): Promise<unknown>;
  subscribeToTelemetry(callback: (status: {state: "connecting" | "connected" | "disconnected" | "gap"; generation: number}) => void): () => void;
}
declare global { interface Window { aegisFS?: DesktopBridge } }
const unavailable = { state: "unavailable", reason: "The desktop connection is unavailable." } as const;
export const disconnectedSnapshot: AppSnapshot = { monitoring: unavailable, assessments: unavailable, events: unavailable, incidents: unavailable, diagnostics: unavailable, benchmarks: unavailable };
export const disconnectedTransport: AegisTransport = { async readSnapshot() { return disconnectedSnapshot; } };
export const loadingSnapshot: AppSnapshot = Object.fromEntries(Object.keys(disconnectedSnapshot).map(key => [key, {state: "loading", reason: "Connecting to the desktop backend."}])) as unknown as AppSnapshot;

export function parseMonitoringStatus(value: unknown): {monitoring: Monitoring; rootIds: string[]; rootPaths: string[]} {
  return parseEnvelope(value, data => {
    if (!data || typeof data !== "object" || Array.isArray(data)) throw new ValidationError();
    const d = data as Record<string, unknown>;
    if (!Array.isArray(d.authorized_root_ids) || d.authorized_root_ids.length > 100 || !d.authorized_root_ids.every(id => typeof id === "string" && /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(id))) throw new ValidationError();
    const rootIds = d.authorized_root_ids as string[];
    if (new Set(rootIds).size !== rootIds.length) throw new ValidationError();
    if (!Array.isArray(d.authorized_roots) || d.authorized_roots.length !== rootIds.length || d.authorized_roots.length > 16) throw new ValidationError();
    const rootPaths = d.authorized_roots.map((value: unknown, index: number) => {
      if (!value || typeof value !== "object" || Array.isArray(value)) throw new ValidationError();
      const item = value as Record<string, unknown>;
      if (item.id !== rootIds[index] || typeof item.path !== "string" || !item.path.length || item.path.length > 4096 || /[\x00-\x1f]/.test(item.path)) throw new ValidationError();
      return item.path;
    });
    return {monitoring: parseMonitoring(d.monitoring), rootIds, rootPaths};
  });
}
async function resource<T>(call: () => Promise<unknown>, parser: (value: unknown) => T): Promise<{state: "ready"; data: T} | {state: "failed"; reason: string}> {
  try { return {state: "ready", data: parser(await call())}; }
  catch { return {state: "failed", reason: "The backend response could not be retrieved or validated."}; }
}
export async function readDesktopSnapshot(bridge: DesktopBridge, offset = 0): Promise<{snapshot: AppSnapshot; rootIds: string[]; rootPaths: string[]}> {
  const [monitor, assessments, events, incidents, diagnostics, benchmarks] = await Promise.all([
    resource(() => bridge.getMonitoringStatus(), parseMonitoringStatus),
    resource(() => bridge.getLatestAssessment(), v => parseEnvelope(v, parseAssessments)),
    resource(() => bridge.getEvents({limit: 100, offset, order: "desc"}), v => parseEnvelope(v, parseEventPage)),
    resource(() => bridge.getIncidents({limit: 100, offset: 0}), v => parseEnvelope(v, parseIncidentPage)),
    resource(() => bridge.getStatus(), v => parseEnvelope(v, parseDiagnostics)),
    resource(() => bridge.getBenchmarks(), v => parseEnvelope(v, parseBenchmarks)),
  ]);
  return {snapshot: {monitoring: monitor.state === "ready" ? {state: "ready", data: monitor.data.monitoring} : monitor, assessments, events, incidents, diagnostics, benchmarks}, rootIds: monitor.state === "ready" ? monitor.data.rootIds : [], rootPaths: monitor.state === "ready" ? monitor.data.rootPaths : []};
}
