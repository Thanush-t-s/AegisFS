'use strict';
const { UUID } = require('./supervisor.cjs');
class TelemetryTracker {
  constructor() { this.lossSeen = false; this.begin(); }
  begin() { this.stream = null; this.sequence = null; }
  accept(f) {
    if (!f || f.schema_version !== 1 || !UUID.test(f.stream_id) || !Number.isSafeInteger(f.sequence) || f.sequence < 0 || !['initial_state','health_update','incident_notification','degraded'].includes(f.type) || typeof f.occurred_at !== 'string' || !Number.isFinite(Date.parse(f.occurred_at)) || !Object.hasOwn(f,'data')) throw Error('Invalid telemetry');
    if (this.stream === null && f.type !== 'initial_state') throw Error('Initial state required');
    this.lossSeen ||= this.stream !== null && (this.stream !== f.stream_id || f.sequence !== this.sequence + 1);
    this.stream = f.stream_id; this.sequence = f.sequence;
    return this.lossSeen ? 'gap' : 'connected';
  }
}
module.exports = {TelemetryTracker};
