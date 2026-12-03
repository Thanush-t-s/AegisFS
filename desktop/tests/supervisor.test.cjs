'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const os = require('node:os');
const fs = require('node:fs');
const path = require('node:path');
const https = require('node:https');
const WebSocket = require('ws');
const {execFileSync, spawn} = require('node:child_process');
const net = require('node:net');
const {EventEmitter} = require('node:events');
const {Supervisor, envelope} = require('../supervisor.cjs');
function cleanupTestDirectory(dir) {
  const actual = fs.realpathSync(dir), parent = fs.realpathSync(os.tmpdir());
  assert.equal(path.dirname(actual).toLowerCase(), parent.toLowerCase());
  assert.match(path.basename(actual), /^aegisfs-(tls-test|tls-replacement|request-errors|child-exit|port-conflict)-/);
  fs.rmSync(actual,{recursive:true,force:true});
}

test('rejects malformed success envelopes', () => {
  assert.throws(() => envelope({schema_version:1, data:{}, request_id:'bad'}));
  assert.throws(() => envelope({schema_version:1, data:{}, error:{}, request_id:'00000000-0000-0000-0000-000000000000'}));
});
test('retains an unconfirmed child and reports shutdown failure', async () => {
  const supervisor = new Supervisor({shutdownGraceMs:5, killWaitMs:5});
  const child = new EventEmitter();
  Object.assign(child, {exitCode:null, signalCode:null, killed:false, stdin:{end() {}}});
  child.kill = () => { child.killed = true; return true; };
  supervisor.child = child; supervisor.secret = 'private'; supervisor.port = 1234;
  const first = supervisor.stop();
  assert.equal(supervisor.stop(), first);
  await assert.rejects(first, /shutdown could not be confirmed/);
  assert.equal(supervisor.child, child);
  assert.equal(supervisor.secret, null);
  assert.equal(supervisor.port, null);
  assert.equal(supervisor.ready, false);
  child.signalCode = 'SIGTERM';
  await supervisor.stop();
  assert.equal(supervisor.child, null);
});
test('supervises the real launcher and rejects unauthenticated requests', {timeout:30000}, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-desktop-test-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  const supervisor = new Supervisor({root:path.resolve(__dirname,'../..'), database:path.join(tmp,'test.sqlite3'), python});
  try {
    await supervisor.start();
    const owned = supervisor.child;
    assert.equal((await supervisor.request('GET','/api/v1/health')).data.backend, 'ready');
    assert.equal((await supervisor.request('GET','/api/v1/ml/status')).data.state, 'model_ready');
    const status = await new Promise((resolve,reject) => { const req=https.get({host:'127.0.0.1',port:supervisor.port,path:'/api/v1/health',...supervisor.tlsOptions()}, res => {res.resume(); resolve(res.statusCode);}); req.on('error',reject); });
    assert.equal(status, 401);
    assert.ok(supervisor.diagnosticBytes <= 65536);
    await supervisor.stop();
    assert.notEqual(owned.exitCode, null);
    assert.equal(supervisor.secret, null);
  } finally {
    await supervisor.stop();
    for (const name of fs.readdirSync(tmp)) fs.unlinkSync(path.join(tmp,name));
    fs.rmdirSync(tmp);
  }
});

test('shutdown cancels startup and leaves no owned child', {timeout:20000}, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-desktop-cancel-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  const supervisor = new Supervisor({root:path.resolve(__dirname,'../..'), database:path.join(tmp,'test.sqlite3'), python});
  try {
    const started = supervisor.start();
    const rejection = assert.rejects(started);
    await supervisor.stop();
    await rejection;
    assert.equal(supervisor.ready, false);
    assert.equal(supervisor.child, null);
    assert.equal(supervisor.secret, null);
  } finally {
    await supervisor.stop();
    for (const name of fs.readdirSync(tmp)) fs.unlinkSync(path.join(tmp,name));
    fs.rmdirSync(tmp);
  }
});
test('failed launcher cannot produce a ready connection', {timeout:20000}, async () => {
  const supervisor = new Supervisor({root:path.resolve(__dirname,'../..'), database:path.join(os.tmpdir(),'unused-aegisfs.sqlite3'), python:path.join(os.tmpdir(),'nonexistent-aegisfs-python.exe')});
  await assert.rejects(supervisor.start());
  assert.equal(supervisor.ready, false);
  assert.equal(supervisor.secret, null);
});


test('invalidation aborts a pending request and clears credentials', async () => {
  let received;
  const arrived = new Promise(resolve => { received = resolve; });
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-tls-test-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  execFileSync(python, ['-c', 'from backend.app.server import create_ephemeral_certificate; import sys; create_ephemeral_certificate(sys.argv[1])', tmp], {cwd:path.resolve(__dirname,'../..')});
  const certificate = fs.readFileSync(path.join(tmp,'cert.pem'));
  const server = https.createServer({cert:certificate,key:fs.readFileSync(path.join(tmp,'key.pem'))}, (_req, _res) => received());
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const supervisor = new Supervisor({});
  supervisor.child = {exitCode:null}; supervisor.secret = 'private'; supervisor.port = server.address().port; supervisor.certificate = certificate;
  try {
    const pending = supervisor.request('GET', '/api/v1/health');
    const rejected = assert.rejects(pending);
    await arrived;
    supervisor.invalidate();
    await rejected;
    assert.equal(supervisor.secret, null);
    assert.equal(supervisor.port, null);
    assert.equal(supervisor.pending.size, 0);
  } finally { await new Promise(resolve => server.close(resolve)); cleanupTestDirectory(tmp); }
});

test('replacement TLS server cannot receive capability or forge readiness', async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-tls-replacement-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  const trusted = path.join(tmp,'trusted'), replacement = path.join(tmp,'replacement');
  fs.mkdirSync(trusted); fs.mkdirSync(replacement);
  for (const dir of [trusted,replacement]) execFileSync(python, ['-c','from backend.app.server import create_ephemeral_certificate; import sys; create_ephemeral_certificate(sys.argv[1])',dir], {cwd:path.resolve(__dirname,'../..')});
  let received = false, upgraded = false;
  const server = https.createServer({cert:fs.readFileSync(path.join(replacement,'cert.pem')),key:fs.readFileSync(path.join(replacement,'key.pem'))}, (_req,res) => { received = true; res.end('{}'); });
  server.on('upgrade', (_req, socket) => { upgraded = true; socket.destroy(); });
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  const supervisor = new Supervisor({});
  Object.assign(supervisor, {child:{exitCode:null}, secret:'synthetic', port:server.address().port, certificate:fs.readFileSync(path.join(trusted,'cert.pem'))});
  try {
    await assert.rejects(supervisor.request('GET','/api/v1/health'));
    await new Promise((resolve,reject) => {
      const ws = new WebSocket(`wss://127.0.0.1:${supervisor.port}/ws/telemetry`, {...supervisor.tlsOptions(),headers:{'X-AegisFS-Capability':supervisor.secret}});
      ws.once('open', () => { ws.terminate(); reject(Error('Replacement WebSocket accepted')); });
      ws.once('error', () => resolve());
    });
    assert.equal(received,false);
    assert.equal(upgraded,false);
  }
  finally { await new Promise(resolve => server.close(resolve)); cleanupTestDirectory(tmp); }
});

test('TLS request times out and rejects malformed responses', {timeout:15000}, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-request-errors-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  execFileSync(python, ['-c','from backend.app.server import create_ephemeral_certificate; import sys; create_ephemeral_certificate(sys.argv[1])',tmp], {cwd:path.resolve(__dirname,'../..')});
  const cert = fs.readFileSync(path.join(tmp,'cert.pem'));
  const server = https.createServer({cert,key:fs.readFileSync(path.join(tmp,'key.pem'))}, (req,res) => {
    if (req.url === '/malformed') res.end('{invalid json');
  });
  await new Promise(resolve => server.listen(0,'127.0.0.1',resolve));
  const supervisor = new Supervisor({});
  Object.assign(supervisor, {child:{exitCode:null}, secret:'synthetic', port:server.address().port, certificate:cert});
  try {
    await assert.rejects(supervisor.request('GET','/malformed'), /Invalid backend response/);
    await assert.rejects(supervisor.request('GET','/timeout'), /Backend request failed/);
    await Promise.all([...supervisor.pending].map(req => new Promise(resolve => req.once('close',resolve))));
    assert.equal(supervisor.pending.size,0);
  } finally { await new Promise(resolve => server.close(resolve)); cleanupTestDirectory(tmp); }
});

test('unexpected owned child exit invalidates transport credentials', {timeout:20000}, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-child-exit-'));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  let notify;
  const exited = new Promise(resolve => { notify = resolve; });
  const supervisor = new Supervisor({root:path.resolve(__dirname,'../..'), database:path.join(tmp,'test.sqlite3'), python, onExit:notify});
  try {
    await supervisor.start();
    const child = supervisor.child;
    child.stdin.end(); // Owned child exits without a supervisor stop request.
    await exited;
    assert.equal(supervisor.ready,false);
    assert.equal(supervisor.secret,null);
    assert.equal(supervisor.certificate,null);
    assert.equal(supervisor.port,null);
    await assert.rejects(supervisor.request('GET','/api/v1/health'), /Backend unavailable/);
  } finally { await supervisor.stop(); cleanupTestDirectory(tmp); }
});

test('owned port conflict prevents backend startup', {timeout:15000}, async () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-port-conflict-'));
  const listener = net.createServer();
  await new Promise(resolve => listener.listen(0,'127.0.0.1',resolve));
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  try {
    const child = spawn(python,['-m','backend.app.server','--database',path.join(tmp,'test.sqlite3'),'--port',String(listener.address().port),'--announce-port','--supervisor-tls'],{cwd:path.resolve(__dirname,'../..'),stdio:['pipe','pipe','pipe'],windowsHide:true});
    child.stdout.resume(); child.stderr.resume(); child.stdin.end('synthetic-capability-for-conflict-test-1234567890\n');
    const code = await new Promise((resolve,reject) => { child.once('error',reject); child.once('exit',resolve); });
    assert.notEqual(code,0);
  } finally { await new Promise(resolve => listener.close(resolve)); cleanupTestDirectory(tmp); }
});

test('packaged mode does not fall back to development Python when backend is missing', {timeout:20000}, async () => {
  const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  const supervisor = new Supervisor({root:path.resolve(__dirname,'../..'), database:path.join(os.tmpdir(),'unused-aegisfs-packaged.sqlite3'), python,
    packaged:{executable:path.join(os.tmpdir(),'nonexistent-aegisfs-backend.exe'), modelDirectory:path.join(os.tmpdir(),'nonexistent-model')}});
  await assert.rejects(supervisor.start());
  assert.equal(supervisor.ready, false);
  assert.equal(supervisor.secret, null);
});
