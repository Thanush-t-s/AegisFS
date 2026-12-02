import type { TelemetryFrame } from "./validation";

/** A stream gap requires a fresh snapshot; no filesystem ordering is inferred. */
export interface TelemetryState { streamId: string | null; sequence: number | null; gap: boolean }
export const initialTelemetryState: TelemetryState = {streamId: null, sequence: null, gap: false};
export function advanceTelemetry(state: TelemetryState, frame: TelemetryFrame): TelemetryState {
  if (state.streamId !== frame.stream_id) {
    return {streamId: frame.stream_id, sequence: frame.sequence, gap: frame.type !== "initial_state"};
  }
  const gap = state.gap || state.sequence === null || frame.sequence !== state.sequence + 1;
  return {streamId: frame.stream_id, sequence: frame.sequence, gap};
}
