'use strict';
// Controlled diagnostic, not loaded by the application.
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {spawn} = require('node:child_process');
const { _electron: electron, expect } = require('../../frontend/node_modules/@playwright/test');
const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
async function main() {
  const seconds = Number(process.argv[2] || 180);
  if (!Number.isInteger(seconds) || seconds < 30 || seconds > 600) throw Error('Sample duration must be 30 to 600 seconds');
  const base = fs.realpathSync(os.tmpdir());
  const fixture = fs.mkdtempSync(path.join(base, 'aegisfs-e2e-'));
  const watch = path.join(fixture, 'watch'); fs.mkdirSync(watch); fs.mkdirSync(path.join(fixture, 'profile'));
  let app, backend;
  try {
    app = await electron.launch({executablePath:require('electron'), args:[path.resolve(__dirname,'profile-entry.cjs')], env:{...process.env, AEGISFS_TEST_WATCH_ROOT:watch, PYTHONPATH:path.resolve(__dirname,'fixture-python') + path.delimiter + path.resolve(__dirname,'../..')}, timeout:30000});
    const page = await app.firstWindow();
    await expect(page.getByRole('button', {name:'Start monitoring'})).toBeEnabled({timeout:30000});
    backend = await app.evaluate(() => global.testBackendPid);
    await page.getByRole('button', {name:'Start monitoring'}).click();
    await expect(page.getByRole('button', {name:'Stop monitoring'})).toBeEnabled({timeout:15000});
    const cdp = await page.context().newCDPSession(page);
    await cdp.send('Performance.enable');
    const browserBefore = await cdp.send('Performance.getMetrics');
    await app.evaluate(() => { global.profileTimings = {}; });
    const before = await app.evaluate(() => ({requests:{...global.profileRequests}, messages:global.profileMessages}));
    const child = spawn(python, [path.join(__dirname,'profile-processes.py'), String(app.process().pid), String(backend), String(seconds)], {windowsHide:true});
    let output = '', error = '';
    child.stdout.on('data', x => output += x); child.stderr.on('data', x => error += x);
    const rows = await new Promise((resolve, reject) => { child.on('error', reject); child.on('close', code => code === 0 ? resolve(JSON.parse(output)) : reject(Error(error))); });
    const browserAfter = await cdp.send('Performance.getMetrics');
    const after = await app.evaluate(() => ({requests:{...global.profileRequests}, messages:global.profileMessages, timings:global.profileTimings}));
    const health = await page.evaluate(async () => (await window.aegisFS.getMonitoringStatus()).data);
    console.log(JSON.stringify({method:`${seconds}-second idle monitoring; one-second samples; process role RSS sums include shared pages, CPU is percent of one logical core and may omit exited processes; counters and CDP add overhead. Endpoint elapsed times include IPC-side HTTPS, transport, backend processing and contention, not isolated SQLite cost.`,before,after,browserBefore,browserAfter,rows,monitoring:health.monitoring}));
    await page.getByRole('button', {name:'Stop monitoring'}).click();
  } finally {
    if (app) { await app.close(); if (backend) { try { process.kill(backend,0); throw Error('Owned backend still running'); } catch (e) { if (e.code !== 'ESRCH') throw e; } } }
    if (fs.existsSync(fixture) && fs.realpathSync(fixture) === fixture && path.dirname(fixture) === base && path.basename(fixture).startsWith('aegisfs-e2e-')) fs.rmSync(fixture,{recursive:true});
  }
}
main().catch(e => {console.error(e.stack); process.exitCode=1;});
