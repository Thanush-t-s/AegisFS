'use strict';
// Explicit packaged executable smoke test, using only an owned disposable fixture.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const assert = require('node:assert/strict');
const {performance} = require('node:perf_hooks');
const { _electron: electron, expect } = require('../../frontend/node_modules/@playwright/test');

async function main() {
  const base = fs.realpathSync(os.tmpdir());
  const fixture = fs.mkdtempSync(path.join(base, 'aegisfs-e2e-'));
  const profile = path.join(fixture, 'profile');
  fs.mkdirSync(profile);
  let watch;
  let app;
  let backendPid;
  try {
    const exe = process.env.AEGISFS_PACKAGED_EXE;
    assert.ok(exe && path.isAbsolute(exe) && fs.existsSync(exe), 'Set AEGISFS_PACKAGED_EXE to the unpacked executable');
    app = await electron.launch({executablePath:exe, args:[`--user-data-dir=${profile}`],
      cwd:base, env:{...process.env, PATH:process.env.SystemRoot + '\\System32', PYTHONPATH:'', NODE_PATH:''}, timeout:30000});
    const page = await app.firstWindow();
    await expect.poll(async () => { try { return (await page.evaluate(async () => (await window.aegisFS.getHealth()).data.backend)); } catch (_) { return 'unavailable'; } }, {timeout:45000}).toBe('ready');
    await expect(page.getByRole('button', {name:'Start monitoring'})).toBeEnabled({timeout:30000});
    const {execFileSync} = require('node:child_process');
    const mainPid = await app.evaluate(() => process.pid);
    const query = `$p = Get-CimInstance Win32_Process -Filter \"ParentProcessId = ${mainPid}\" | Where-Object { $_.Name -eq 'AegisFS-backend.exe' }; $p.ProcessId`;
    backendPid = Number(execFileSync('powershell.exe', ['-NoProfile','-Command',query], {encoding:'utf8'}).trim());
    if (!backendPid) {
      const details = execFileSync('powershell.exe', ['-NoProfile','-Command',"Get-CimInstance Win32_Process -Filter \"Name = 'AegisFS-backend.exe'\" | Select-Object ProcessId,ParentProcessId,ExecutablePath | ConvertTo-Json -Compress"], {encoding:'utf8'});
      throw Error('Owned packaged backend not found; electron pid ' + mainPid + ', candidates ' + details);
    }
    const status = await page.evaluate(async () => (await window.aegisFS.getMonitoringStatus()).data);
    assert.equal(status.authorized_roots.length, 1);
    watch = fs.realpathSync(status.authorized_roots[0].path);
    assert.equal(path.dirname(watch).toLowerCase(), base.toLowerCase());
    assert.ok(path.basename(watch).startsWith('aegisfs-monitored-'));
    await expect(page.getByText(watch, {exact:true})).toBeVisible();
    await page.getByRole('button', {name:'Start monitoring'}).click();
    await expect(page.getByRole('button', {name:'Stop monitoring'})).toBeEnabled({timeout:15000});
    await page.getByRole('link', {name:'Live Activity'}).click();
    const target = path.join(watch, 'benign-separate.txt');
    const events = () => page.evaluate(async () => (await window.aegisFS.getEvents({limit:100, offset:0, order:'desc'})).data.items);
    // The UI is already on the event page before either measured operation.
    const createdAt = performance.now();
    fs.writeFileSync(target, 'Owned test fixture\n', {flag:'wx'});
    const row = operation => page.getByRole('row').filter({hasText:'benign-separate.txt'}).filter({hasText:operation});
    await expect(row('create').first()).toBeVisible({timeout:20000});
    const createVisibleMs = performance.now() - createdAt;
    await expect.poll(async () => (await events()).some(e => e.relative_path === 'benign-separate.txt' && e.operation === 'create'), {timeout:20000}).toBe(true);
    // Allow creation-related notifications to settle, then take a persisted ID baseline.
    // The independent append must produce a new modification event after this point.
    await new Promise(resolve => setTimeout(resolve, 2000));
    const before = new Set((await events()).map(e => e.event_id));
    const modifiedWall = Date.now();
    const modifiedAt = performance.now();
    fs.appendFileSync(target, 'Separate benign edit\n');
    let modification;
    await expect.poll(async () => {
      modification = (await events()).find(e => e.relative_path === 'benign-separate.txt' && e.operation === 'modify' && !before.has(e.event_id) && Date.parse(e.observed_at) >= modifiedWall);
      return Boolean(modification);
    }, {timeout:20000}).toBe(true);
    await expect(row('modify').filter({hasText:modification.observed_at}).first()).toBeVisible({timeout:20000});
    const modificationVisibleMs = performance.now() - modifiedAt;
    const screenshots = path.resolve(__dirname, '../../frontend/screenshots');
    fs.mkdirSync(screenshots, {recursive:true});
    const screenshotPrefix = 'packaged-' + path.basename(fixture);
    await page.screenshot({path:path.join(screenshots, `${screenshotPrefix}-activity.png`)});
    await page.getByRole('link', {name:'Detection Intelligence'}).click();
    const latest = page.locator('section').filter({has:page.getByRole('heading', {name:'Latest assessment'})});
    await expect(latest.getByText('current', {exact:true})).toBeVisible({timeout:20000});
    await expect(latest.getByText('Assessment time').locator('..').locator('strong')).not.toHaveText('Unavailable');
    const assessment = await page.evaluate(async () => (await window.aegisFS.getLatestAssessment()).data);
    assert.equal(assessment.availability, 'current');
    const ml = assessment.isolation_forest;
    assert.ok(ml && ['inlier_observed', 'anomaly_observed'].includes(ml.state) && Number.isFinite(ml.score) && Number.isFinite(ml.threshold) && ml.model_version, 'Actual model inference unavailable');
    const context = page.locator('section').filter({has:page.getByRole('heading', {name:'Model context'})});
    await expect(context.getByText('Raw anomaly score').locator('..').locator('strong')).toHaveText(String(ml.score));
    await expect(context.getByText('Configured threshold').locator('..').locator('strong')).toHaveText(String(ml.threshold));
    await page.screenshot({path:path.join(screenshots, `${screenshotPrefix}-assessment.png`)});
    for (const [label, slug] of [['Overview','overview'], ['Incidents','incidents'],
      ['Benchmark Laboratory','benchmarks'], ['System Diagnostics','diagnostics']]) {
      await page.getByRole('link', {name:label, exact:true}).click();
      await expect(page.getByRole('heading', {name:label, exact:true})).toBeVisible();
      if (slug === 'benchmarks') {
        const benchmark = await page.evaluate(async () => (await window.aegisFS.getBenchmarks()).data);
        assert.ok(['historical', 'current_and_historical'].includes(benchmark.availability), 'Historical benchmark record unavailable');
        if (process.env.AEGISFS_EXPECT_PHASE5 === '1') {
          assert.equal(benchmark.availability, 'current_and_historical', 'Phase 5 benchmark record unavailable');
          assert.ok(benchmark.results.some(r => r.provenance.startsWith('Phase 5 real benign Windows workloads')));
          await expect(page.getByRole('cell', {name:'Benign sessions collected'})).toBeVisible({timeout:20000});
          const comparison = page.locator('section').filter({has:page.getByRole('heading',{name:'Phase 5 controlled comparison'})});
          for (const [name, benign, detected, median] of [['Event-rate baseline','14 / 27','23 / 36','5.333'], ['Multi-signal rules','11 / 27','33 / 36','3.520'], ['Isolation Forest','7 / 27','30 / 36','4.325'], ['Experimental AND hybrid','4 / 27','29 / 36','4.391']]) {
            const entry = comparison.getByRole('row').filter({has:page.getByRole('cell',{name,exact:true})});
            await expect(entry).toContainText(benign); await expect(entry).toContainText(detected); await expect(entry).toContainText(median);
          }
        }
        assert.ok(benchmark.results.length > 0, 'Historical benchmark record empty');
        const historicalSource = benchmark.results.find(r => r.name === 'Benign sessions containing alerts').provenance;
        await page.getByLabel('Filter benchmark dataset').selectOption(historicalSource);
        await expect(page.getByRole('cell', {name:'Benign sessions containing alerts'}).first()).toBeVisible({timeout:20000});
        await page.getByLabel('Filter benchmark dataset').selectOption('');
        await expect(page.getByText('The threshold forced zero validation alerts.', {exact:false})).toBeVisible();
        await expect(page.getByText('Six fresh benign Windows sessions', {exact:false})).toBeVisible();
        // The chart animates on first render; capture only after it settles.
        await page.waitForTimeout(2000);
      }
      await page.screenshot({path:path.join(screenshots, `${screenshotPrefix}-${slug}.png`), fullPage:slug === 'benchmarks'});
    }
    await page.getByRole('link', {name:'Overview', exact:true}).click();
    await page.getByRole('button', {name:'Stop monitoring'}).click();
    await expect(page.getByRole('button', {name:'Start monitoring'})).toBeEnabled({timeout:15000});
    console.log(`PASS: packaged executable; separate create and append observed in UI and persisted event API; current assessment and model ${ml.model_version} score ${ml.score} threshold ${ml.threshold} visible; create UI ${createVisibleMs.toFixed(0)} ms, append UI ${modificationVisibleMs.toFixed(0)} ms (single observations, not a benchmark); screenshot prefix ${screenshotPrefix}`);
  } finally {
    if (app) {
      const processHandle = app.process();
      await app.close();
      assert.ok(processHandle.exitCode !== null || processHandle.signalCode !== null, 'Electron exit unconfirmed');
      if (backendPid) {
        assert.throws(() => process.kill(backendPid, 0), error => error.code === 'ESRCH', 'Backend exit unconfirmed');
      }
    }
    // Clean up only the mkdtemp directory directly created and still owned by this run.
    if (fs.existsSync(fixture) && fs.realpathSync(fixture) === fixture && path.dirname(fixture) === base && path.basename(fixture).startsWith('aegisfs-e2e-')) {
      fs.rmSync(fixture, {recursive:true});
    }
  }
}
main().catch(error => { console.error(error.message); process.exitCode = 1; });
