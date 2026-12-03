'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {EventEmitter} = require('node:events');

test('main-process WebSocket close schedules reconnection and retains a gap', () => {
  const sockets = [], timers = [], states = [];
  class FakeWebSocket extends EventEmitter {
    constructor() { super(); sockets.push(this); }
    close() { this.emit('close'); }
  }
  const electron = {app:{requestSingleInstanceLock:() => true, whenReady:() => new Promise(() => {}),on() {}}, protocol:{registerSchemesAsPrivileged() {}}};
  const filename = path.resolve(__dirname,'../main.cjs');
  const source = fs.readFileSync(filename,'utf8') + '\nmodule.exports.start = (w,s) => { win=w; supervisor=s; connect(); };';
  const module = {exports:{}};
  const mockRequire = name => name === 'electron' ? electron : name === 'ws' ? FakeWebSocket :
    name === './supervisor.cjs' ? require('../supervisor.cjs') : name === './telemetry.cjs' ? require('../telemetry.cjs') : require(name);
  vm.runInNewContext(source, {module,require:mockRequire,__dirname:path.dirname(filename),process,URL,URLSearchParams,Response,
    setTimeout:fn => {timers.push(fn); return 1;},clearTimeout() {}});
  const win = {isDestroyed:() => false,webContents:{send:(_channel,value) => states.push(value.state)}};
  module.exports.start(win,{ready:true,port:1234,secret:'synthetic',tlsOptions:() => ({})});
  const frame = (n,type) => Buffer.from(JSON.stringify({schema_version:1,stream_id:'00000000-0000-0000-0000-000000000001',sequence:n,type,occurred_at:'2026-12-03T00:00:00Z',data:{}}));
  sockets[0].emit('message',frame(1,'initial_state'));
  sockets[0].emit('message',frame(3,'health_update'));
  sockets[0].emit('close');
  assert.equal(states.at(-1),'disconnected');
  assert.equal(timers.length,1); timers[0]();
  assert.equal(sockets.length,2);
  sockets[1].emit('message',frame(1,'initial_state'));
  assert.equal(states.at(-1),'gap');
});
