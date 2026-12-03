'use strict';
// Test-only counters; no request payloads, credentials, or telemetry contents are recorded.
require('./electron-entry.cjs');
const {Supervisor} = require('../supervisor.cjs');
const request = Supervisor.prototype.request;
global.profileRequests = {};
global.profileTimings = {};
Supervisor.prototype.request = function(method, endpoint, body) {
  const key = method + ' ' + endpoint.split('?')[0];
  global.profileRequests[key] = (global.profileRequests[key] || 0) + 1;
  const started = process.hrtime.bigint();
  return request.call(this, method, endpoint, body).then(
    result => { record(true); return result; },
    error => { record(false); throw error; }
  );
  function record(ok) {
    const entries = global.profileTimings[key] ||= [];
    if (entries.length < 2000) entries.push({ms:Number(process.hrtime.bigint() - started) / 1e6, ok});
  }
};
const WebSocket = require('ws');
const emit = WebSocket.prototype.emit;
global.profileMessages = 0;
WebSocket.prototype.emit = function(event, ...args) {
  if (event === 'message') global.profileMessages++;
  return emit.call(this, event, ...args);
};
