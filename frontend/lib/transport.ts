import type { AppSnapshot } from "./domain";

/** A future bridge owns authentication and exposes only scoped operations. */
export interface AegisTransport {
  readSnapshot(): Promise<AppSnapshot>;
}

const unavailable = { state: "unavailable", reason: "The desktop connection is not available in Phase 4A." } as const;
export const disconnectedSnapshot: AppSnapshot = {
  monitoring: unavailable,
  assessments: unavailable,
  events: unavailable,
  incidents: unavailable,
  diagnostics: unavailable,
  benchmarks: unavailable,
};

/** No network access, credential handling, or fabricated runtime observations. */
export const disconnectedTransport: AegisTransport = {
  async readSnapshot() { return disconnectedSnapshot; },
};
