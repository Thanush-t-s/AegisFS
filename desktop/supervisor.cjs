'use strict';
const { spawn } = require('node:child_process');
const crypto = require('node:crypto');
const https = require('node:https');
const tls = require('node:tls');
const path = require('node:path');
const ORIGIN = 'app://aegisfs';
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
function envelope(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value) || value.schema_version !== 1 || !UUID.test(value.request_id) || !Object.hasOwn(value, 'data') || Object.hasOwn(value, 'error')) throw Error('Invalid backend response');
  return value;
}
class Supervisor {
  constructor({root, database, python, packaged = null, onExit = () => {}, shutdownGraceMs = 6500, killWaitMs = 1000}) {
    this.root = root; this.database = database; this.python = python; this.packaged = packaged; this.onExit = onExit;
    this.child = null; this.secret = null; this.port = null; this.certificate = null; this.stopping = false; this.ready = false;
    this.diagnosticBytes = 0;
    this.shutdownGraceMs = shutdownGraceMs; this.killWaitMs = killWaitMs;
    this.stopPromise = null; this.spawnFailed = false; this.pending = new Set();
  }
  async start() {
    if (this.stopping || this.child) throw Error('Backend lifecycle unavailable');
    this.secret = crypto.randomBytes(32).toString('base64url');
    const args = [...(this.packaged ? [] : ['-m', 'backend.app.server']), '--database', this.database, '--port', '0', '--announce-port', '--supervisor-tls', '--origin', ORIGIN];
    if (this.packaged) args.push('--model-directory', this.packaged.modelDirectory);
    else if (process.env.LOCALAPPDATA) args.push('--model-directory', path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase2b-freeze-f8e4b635-7347-4515-82c9-110fad0d2a77'));
    const child = spawn(this.packaged ? this.packaged.executable : this.python, args, {cwd:this.packaged ? path.dirname(this.packaged.executable) : this.root, shell:false, stdio:['pipe','pipe','pipe'], windowsHide:true});
    this.child = child;
    let exited = false, announced = '', badAnnouncement = false;
    child.stdout.on('data', data => {
      this.diagnosticBytes = Math.min(65536, this.diagnosticBytes + data.length);
      if (this.stopping || exited || this.port !== null || badAnnouncement) return;
      announced += data.toString('ascii');
      if (announced.length > 8192) { badAnnouncement = true; return; }
      if (announced.includes('\n')) {
        const match = /^AEGISFS_PORT=([0-9]{1,5});CERT=([A-Za-z0-9+/=]+)\r?\n$/.exec(announced);
        const port = match && Number(match[1]);
        try {
          if (!port || port > 65535) throw Error();
          const certificate = Buffer.from(match[2], 'base64').toString('ascii');
          new crypto.X509Certificate(certificate);
          this.certificate = certificate; this.port = port;
        } catch (_) { badAnnouncement = true; }
        announced = '';
      }
    });
    child.stderr.on('data', data => { this.diagnosticBytes = Math.min(65536, this.diagnosticBytes + data.length); });
    child.on('error', () => { if (child.pid === undefined) this.spawnFailed = true; exited = true; this.invalidate(); if (!this.stopping) this.onExit(); });
    child.on('exit', () => { exited = true; this.invalidate(); if (!this.stopping) this.onExit(); });
    child.stdin.on('error', () => {});
    child.stdin.write(this.secret + '\n');
    const deadline = Date.now() + 15000;
    while (Date.now() < deadline && !exited && !badAnnouncement && !this.stopping) {
      if (this.port !== null) {
        try {
          const health = await this.request('GET', '/api/v1/health');
          if (health.data && health.data.backend === 'ready' && !exited && !this.stopping && child.exitCode === null) { this.ready = true; return; }
        } catch (_) { /* Wait only for the private announcement from the owned child. */ }
      }
      await delay(200);
    }
    await this.stop();
    throw Error('Backend startup failed or timed out');
  }
  invalidate() {
    this.ready = false; this.secret = null; this.port = null; this.certificate = null;
    for (const req of this.pending) req.destroy(Error('Backend unavailable'));
    this.pending.clear();
  }
  request(method, endpoint, body) {
    if (this.stopping || !this.secret || !this.port || !this.certificate || !this.child || this.child.exitCode !== null) return Promise.reject(Error('Backend unavailable'));
    return new Promise((resolve, reject) => {
      const payload = body === undefined ? null : JSON.stringify(body);
      const req = https.request({host:'127.0.0.1', port:this.port, path:endpoint, method, ...this.tlsOptions(), headers:{'X-AegisFS-Capability':this.secret, ...(payload ? {'Content-Type':'application/json','Content-Length':Buffer.byteLength(payload)} : {})}}, res => {
        let chunks = []; let size = 0;
        res.on('data', chunk => { size += chunk.length; if (size > 1024 * 1024) { req.destroy(Error('Backend response too large')); return; } chunks.push(chunk); });
        res.on('end', () => {
          if (!this.secret || !this.port || this.stopping) return reject(Error('Backend unavailable'));
          if (res.statusCode !== 200) return reject(Error('Backend request failed'));
          try { resolve(envelope(JSON.parse(Buffer.concat(chunks).toString('utf8')))); } catch (_) { reject(Error('Invalid backend response')); }
        });
        res.on('error', () => reject(Error('Backend response failed')));
      });
      this.pending.add(req);
      req.on('close', () => this.pending.delete(req));
      req.setTimeout(3000, () => req.destroy(Error('Backend request timed out')));
      req.on('error', () => reject(Error('Backend request failed')));
      if (payload) req.write(payload); req.end();
    });
  }
  tlsOptions() {
    if (!this.certificate) throw Error('Backend unavailable');
    const expected = new crypto.X509Certificate(this.certificate).fingerprint256;
    return {ca:this.certificate, rejectUnauthorized:true, checkServerIdentity:(host, cert) => {
      const error = tls.checkServerIdentity(host, cert);
      if (error) return error;
      if (cert.fingerprint256 !== expected) return Error('Backend identity mismatch');
    }};
  }
  stop() {
    if (this.stopPromise) return this.stopPromise;
    this.stopPromise = this.stopChild().finally(() => { this.stopPromise = null; });
    return this.stopPromise;
  }
  async stopChild() {
    this.stopping = true; this.invalidate();
    const child = this.child;
    const finished = () => !child || child.exitCode !== null || child.signalCode != null || this.spawnFailed;
    const waitForExit = ms => new Promise(resolve => {
      if (finished()) return resolve();
      const done = () => { clearTimeout(timeout); child.removeListener('exit', done); child.removeListener('error', done); resolve(); };
      const timeout = setTimeout(done, ms);
      child.once('exit', done); child.once('error', done);
      if (finished()) done();
    });
    try {
      if (!finished()) {
        try { child.stdin.end('shutdown\n'); } catch (_) {}
        await waitForExit(this.shutdownGraceMs);
        if (!finished()) {
          try { child.kill(); } catch (_) {}
          await waitForExit(this.killWaitMs);
        }
      }
      if (!finished()) throw Error('Backend shutdown could not be confirmed');
      this.child = null;
    } finally {
      this.secret = null; this.port = null;
    }
  }
}
module.exports = {Supervisor, ORIGIN, UUID, envelope};
