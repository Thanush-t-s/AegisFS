'use strict';
// Exercise the actual handler code with an Electron stub. This does not verify
// Chromium isolation, custom protocol enforcement, or Electron's IPC plumbing.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function harness() {
  const handlers = new Map(), events = new Map(), calls = [];
  const frame = {url:'app://aegisfs/'};
  const contents = {mainFrame:frame};
  const win = {webContents:contents, isDestroyed:() => false};
  const root = '00000000-0000-0000-0000-000000000001';
  const supervisor = {ready:true, request:async (...args) => {
    calls.push(args);
    return {data:{authorized_root_ids:[root], authorized_roots:[{id:root,path:'C:\\Temp\\fixture'}]}};
  }};
  const electron = {
    app:{requestSingleInstanceLock:() => true, whenReady:() => new Promise(() => {}), on:(name, fn) => events.set(name, fn), quit() {}},
    protocol:{registerSchemesAsPrivileged() {}}, ipcMain:{handle:(name, fn) => handlers.set(name, fn)},
    dialog:{showErrorBox() {}}
  };
  const filename = path.resolve(__dirname, '../main.cjs');
  const source = fs.readFileSync(filename, 'utf8') + '\nmodule.exports = {setup(w, s) { win = w; supervisor = s; registerHandlers(); }};';
  const module = {exports:{}};
  const mockRequire = name => name === 'electron' ? electron : name === 'ws' ? class {} :
    name === './supervisor.cjs' ? require('../supervisor.cjs') :
    name === './telemetry.cjs' ? require('../telemetry.cjs') : require(name);
  vm.runInNewContext(source, {module, require:mockRequire, __dirname:path.dirname(filename), URL, URLSearchParams, Response, process, setTimeout, clearTimeout});
  module.exports.setup(win, supervisor);
  return {handlers, frame, contents, win, root, calls};
}

test('IPC rejects other senders, subframes, and non-application frame URLs', async () => {
  const h = harness();
  const invoke = h.handlers.get('aegis:getHealth');
  await invoke({sender:h.contents, senderFrame:h.frame});
  assert.equal(h.calls.length, 1);
  for (const event of [
    {sender:{}, senderFrame:h.frame},
    {sender:h.contents, senderFrame:{url:'app://aegisfs/'}},
    {sender:h.contents, senderFrame:null}
  ]) await assert.rejects(invoke(event), /Unauthorized sender/);
  h.frame.url = 'app://aegisfs.evil/';
  await assert.rejects(invoke({sender:h.contents, senderFrame:h.frame}), /Unauthorized sender/);
  assert.equal(h.calls.length, 1);
});

test('IPC bounds event arguments and allows only explicit sort directions', async () => {
  const h = harness();
  const event = {sender:h.contents, senderFrame:h.frame};
  const invoke = h.handlers.get('aegis:getEvents');
  await h.handlers.get('aegis:getMonitoringStatus')(event);
  for (const order of ['asc', 'desc']) {
    await invoke(event, {limit:5, offset:1, rootId:h.root, operation:'create', order});
    const endpoint = h.calls.at(-1)[1];
    assert.match(endpoint, new RegExp(`order=${order}`));
  }
  const count = h.calls.length;
  for (const options of [{order:'DESC'}, {order:'desc&limit=999'}, {limit:101}, {offset:-1}, {operation:'open'}, {extra:'x'}, {rootId:'bad'}]) {
    await assert.rejects(invoke(event, options), /invalid/);
  }
  await assert.rejects(h.handlers.get('aegis:getIncidents')(event, {order:'desc'}), /invalid/);
  await assert.rejects(h.handlers.get('aegis:startMonitoring')(event, '00000000-0000-0000-0000-000000000002'), /invalid/);
  await assert.rejects(h.handlers.get('aegis:getIncidentDetails')(event, '../health'), /invalid/);
  assert.equal(h.calls.length, count);
});
