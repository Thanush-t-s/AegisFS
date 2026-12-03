'use strict';
// Real Electron verification of the production window. A separate, deliberately
// privileged test window acts as an untrusted IPC sender; app settings are unchanged.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {_electron} = require('../../frontend/node_modules/playwright');

(async () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'aegisfs-electron-security-'));
  let app;
  try {
    const desktop = path.resolve(__dirname, '..');
    const packaged = process.env.AEGISFS_PACKAGED_EXE;
    if (packaged && (!path.isAbsolute(packaged) || !fs.existsSync(packaged))) throw Error('Invalid packaged executable');
    app = await _electron.launch({executablePath:packaged || path.join(desktop, 'node_modules/electron/dist/electron.exe'),
      args:[...(packaged ? [] : [path.join(desktop, 'main.cjs')]), `--user-data-dir=${path.join(temp, 'user-data')}`], env:{...process.env, APPDATA:temp}, timeout:30000});
    const userData = await app.evaluate(({app}) => app.getPath('userData'));
    const relative = path.relative(temp, userData);
    assert.ok(relative && !relative.startsWith('..') && !path.isAbsolute(relative), 'Electron userData must be under the disposable test root');
    const page = await app.firstWindow();
    await page.waitForURL('app://aegisfs/**');
    await page.waitForFunction(async () => { try { return !!(await window.aegisFS.getHealth()); } catch { return false; } }, null, {timeout:30000});
    const prefs = await app.evaluate(({BrowserWindow}) => BrowserWindow.getAllWindows()[0].webContents.getLastWebPreferences());
    assert.equal(prefs.contextIsolation, true); assert.equal(prefs.sandbox, true);
    assert.equal(prefs.nodeIntegration, false); assert.equal(prefs.webSecurity, true);
    const exposed = await page.evaluate(() => ({require:typeof window.require, process:typeof window.process,
      ipcRenderer:typeof window.ipcRenderer, capability:typeof window.aegisFS.secret,
      keys:Object.keys(window.aegisFS).sort()}));
    assert.equal(exposed.require, 'undefined'); assert.equal(exposed.process, 'undefined');
    assert.equal(exposed.ipcRenderer, 'undefined'); assert.equal(exposed.capability, 'undefined');
    assert.ok(!exposed.keys.some(key => /send|invoke|secret|capability/i.test(key)));
    assert.equal(await page.evaluate(async () => { try { await window.aegisFS.getEvents({order:'desc&limit=999'}); return false; } catch { return true; } }), true);
    const unauthorized = await app.evaluate(async ({BrowserWindow}) => {
      const attacker = new BrowserWindow({show:false, webPreferences:{nodeIntegration:true, contextIsolation:false, sandbox:false}});
      try {
        await attacker.loadURL('data:text/html,<title>IPC test sender</title>');
        return await attacker.webContents.executeJavaScript(`require('electron').ipcRenderer.invoke('aegis:getHealth').then(() => false, e => /Unauthorized sender/.test(e.message))`);
      } finally { attacker.destroy(); }
    });
    assert.equal(unauthorized, true);
    const denied = await app.evaluate(async ({net}) => {
      const urls = ['app://evil/', 'app://aegisfs/%5coutside', 'app://aegisfs/?unexpected=1'];
      return Promise.all(urls.map(async url => { try { return (await net.fetch(url)).status; } catch { return 0; } }));
    });
    assert.ok(denied.every(status => status === 404 || status === 0));
    const frameDenied = await page.evaluate(() => new Promise(resolve => {
      const timer = setTimeout(() => resolve(false), 3000);
      document.addEventListener('securitypolicyviolation', event => {
        if (event.violatedDirective === 'frame-src') { clearTimeout(timer); resolve(true); }
      }, {once:true});
      const frame = document.createElement('iframe'); frame.src = 'app://aegisfs/'; document.body.append(frame);
    }));
    assert.equal(frameDenied, true);
    await page.evaluate(() => { location.href = 'app://evil/'; });
    await page.waitForTimeout(500);
    assert.ok(page.url().startsWith('app://aegisfs/'));
    console.log('PASS: real Electron production renderer isolation, named bridge, invalid IPC argument, foreign sender rejection, protocol restrictions, CSP frame denial, and external navigation denial');
  } finally {
    if (app) await app.close();
    fs.rmSync(temp, {recursive:true, force:true});
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
