'use strict';
// Explicit controlled measurement; use a freshly built frontend and the local trusted backend environment.
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {spawn} = require('node:child_process');
const {performance} = require('node:perf_hooks');
const { _electron: electron, expect } = require('../../frontend/node_modules/@playwright/test');
const python = path.join(process.env.LOCALAPPDATA, 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
function sample(pid, backend) {
  const child = spawn(python, [path.join(__dirname,'resource-sample.py'), String(pid), String(backend), '31'], {windowsHide:true});
  let output = '', error = '';
  child.stdout.on('data', x => output += x); child.stderr.on('data', x => error += x);
  return new Promise((resolve, reject) => {child.on('error', reject); child.on('close', code => code === 0 ? resolve(JSON.parse(output)) : reject(Error(error)));});
}
async function main() {
  const base = fs.realpathSync(os.tmpdir()), startup = [], event = [], assessment = [];
  let samples;
  for (let trial = 0; trial < 5; trial++) {
    const fixture = fs.mkdtempSync(path.join(base, 'aegisfs-e2e-'));
    const watch = path.join(fixture, 'watch'); fs.mkdirSync(watch); fs.mkdirSync(path.join(fixture, 'profile'));
    let app, backend;
    try {
      const start = performance.now();
      app = await electron.launch({executablePath:require('electron'), args:[path.resolve(__dirname,'electron-entry.cjs')], env:{...process.env, AEGISFS_TEST_WATCH_ROOT:watch, PYTHONPATH:path.resolve(__dirname,'fixture-python') + path.delimiter + path.resolve(__dirname,'../..')}, timeout:30000});
      const page = await app.firstWindow();
      await page.waitForLoadState('domcontentloaded');
      const windowMs = performance.now() - start;
      // First successful probe after DOM load is an upper bound on readiness,
      // not the instant at which the server first became ready.
      await expect.poll(async () => {
        try { return Boolean((await page.evaluate(() => window.aegisFS.getHealth())).data); }
        catch (_) { return false; }
      }, {timeout:30000, intervals:[50]}).toBe(true);
      const backendReadyMs = await app.evaluate(() => Number(process.hrtime.bigint() - global.testBackendSpawnNs) / 1e6);
      await expect(page.getByRole('button', {name:'Start monitoring'})).toBeEnabled({timeout:30000});
      const usableMs = performance.now() - start;
      backend = await app.evaluate(() => global.testBackendPid);
      startup.push({window_ms:windowMs, backend_authenticated_ms:backendReadyMs, usable_ms:usableMs});
      if (trial === 4) {
        await page.getByRole('button', {name:'Start monitoring'}).click();
        await expect(page.getByRole('button', {name:'Stop monitoring'})).toBeEnabled({timeout:15000});
        await page.getByRole('link', {name:'Live Activity'}).click();
        for (let i = 0; i < 10; i++) {
          const name = `timing-${i}.txt`, t = performance.now();
          fs.writeFileSync(path.join(watch,name), 'Benign timing fixture\n', {flag:'wx'});
          await expect(page.getByRole('row').filter({hasText:name}).filter({hasText:'create'}).first()).toBeVisible({timeout:20000});
          event.push(performance.now()-t);
        }
        await page.getByRole('link', {name:'Detection Intelligence'}).click();
        const latest = page.locator('section').filter({has:page.getByRole('heading', {name:'Latest assessment'})});
        const stamp = latest.getByText('Assessment time').locator('..').locator('strong');
        await expect(latest.getByText('current', {exact:true})).toBeVisible({timeout:20000});
        // Correlate the persisted create event to the current assessment's
        // short-window event IDs and the exact assessment timestamp in the UI.
        for (let i = 0; i < 10; i++) {
          const name = `assessment-${i}.txt`, t = performance.now();
          fs.writeFileSync(path.join(watch,name), 'Benign assessment fixture\n', {flag:'wx'});
          await expect.poll(async () => {
            const values = await page.evaluate(async () => {
              const events = (await window.aegisFS.getEvents({limit:100, offset:0, order:'desc'})).data.items;
              const current = (await window.aegisFS.getLatestAssessment()).data;
              return {events, current};
            });
            const target = values.events.find(e => e.relative_path === name && e.operation === 'create');
            const result = values.current.assessment;
            return Boolean(target && values.current.availability === 'current' && result &&
              result.features_short.event_ids.includes(target.event_id) &&
              await stamp.innerText() === result.assessment.assessed_at);
          }, {timeout:20000, intervals:[100]}).toBe(true);
          assessment.push(performance.now()-t);
        }
        // Navigation and screenshots are excluded from both sampling intervals.
        const pid = app.process().pid;
        const idle = await sample(pid, backend);
        const activePromise = sample(pid, backend);
        for (let i=0; i<30; i++) { fs.writeFileSync(path.join(watch,`resource-${i}.txt`), 'Ordinary activity\n', {flag:'wx'}); await delay(1000); }
        const active = await activePromise;
        samples = {idle, active};
        await page.getByRole('link', {name:'Overview', exact:true}).click();
        await page.getByRole('button', {name:'Stop monitoring'}).click();
        await expect(page.getByRole('button', {name:'Start monitoring'})).toBeEnabled({timeout:15000});
      }
    } finally {
      if (app) { await app.close(); if (backend) { try {process.kill(backend,0); throw Error('Owned backend still running');} catch (e) {if (e.code !== 'ESRCH') throw e;} } }
      if (fs.existsSync(fixture) && fs.realpathSync(fixture) === fixture && path.dirname(fixture) === base && path.basename(fixture).startsWith('aegisfs-e2e-')) fs.rmSync(fixture,{recursive:true});
    }
  }
  console.log(JSON.stringify({method:'Five owned-root launches; monotonic elapsed times in ms; authenticated readiness is first successful post-DOM health probe and an upper bound; assessment timing requires persisted target create ID in current short-window features and matching visible timestamp, including polling overhead; RSS sums may double-count shared pages; CPU is percent of one logical core and may undercount exited processes.',startup,event,assessment,samples}));
}
main().catch(e => {console.error(e.stack); process.exitCode=1;});
