'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const {TelemetryTracker} = require('../telemetry.cjs');
const frame = (sequence, type='health_update') => ({schema_version:1, stream_id:'00000000-0000-0000-0000-000000000001', sequence, type, occurred_at:'2026-12-03T00:00:00Z', data:{}});
test('requires a valid initial frame', () => {
  const tracker = new TelemetryTracker();
  assert.throws(() => tracker.accept(frame(1)));
  assert.throws(() => tracker.accept({...frame(1,'initial_state'), schema_version:2}));
  assert.equal(tracker.accept(frame(1,'initial_state')), 'connected');
});
test('retains loss after subsequent frames and reconnection', () => {
  const tracker = new TelemetryTracker();
  tracker.accept(frame(1,'initial_state'));
  assert.equal(tracker.accept(frame(3)), 'gap');
  assert.equal(tracker.accept(frame(4)), 'gap');
  tracker.begin();
  assert.equal(tracker.accept(frame(1,'initial_state')), 'gap');
});
