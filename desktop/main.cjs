'use strict';
const { app, BrowserWindow, ipcMain, protocol, net, session, dialog } = require('electron');
const path = require('node:path');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const WebSocket = require('ws');
const { Supervisor, ORIGIN, UUID } = require('./supervisor.cjs');
const { TelemetryTracker } = require('./telemetry.cjs');

protocol.registerSchemesAsPrivileged([{scheme:'app', privileges:{standard:true, secure:true, supportFetchAPI:true}}]);
const project = path.resolve(__dirname, '..');
const assets = app.isPackaged ? path.join(process.resourcesPath, 'frontend') : path.join(project, 'frontend', 'out');
let win, supervisor, socket, timer, generation = 0, retry = 0, quitting = false;
let connectionState = 'connecting';
const tracker = new TelemetryTracker();
let roots = new Set();
function state(value) { connectionState = value; if (win && !win.isDestroyed()) win.webContents.send('aegis:telemetry', {state:value, generation}); }
function connect() {
  if (quitting || !supervisor?.ready) return;
  generation++; tracker.begin(); state('connecting');
  const ws = new WebSocket(`wss://127.0.0.1:${supervisor.port}/ws/telemetry`, {...supervisor.tlsOptions(), headers:{'X-AegisFS-Capability':supervisor.secret, Origin:ORIGIN}, maxPayload: 1024 * 1024, handshakeTimeout:3000});
  socket = ws;
  ws.on('open', () => { if (socket === ws) retry = 0; });
  ws.on('message', raw => {
    try {
      state(tracker.accept(JSON.parse(raw.toString())));
    } catch (_) { ws.close(); }
  });
  ws.on('error', () => {});
  ws.on('close', () => { if (socket !== ws || quitting) return; state('disconnected'); timer = setTimeout(connect, Math.min(10000, 250 * 2 ** Math.min(retry++, 6))); });
}
function validSender(event) {
  return win && !win.isDestroyed() && event.sender === win.webContents && event.senderFrame === win.webContents.mainFrame && event.senderFrame.url.startsWith(`${ORIGIN}/`);
}
function register(name, fn) {
  ipcMain.handle(`aegis:${name}`, async (event, ...args) => {
    if (!validSender(event)) throw Error('Unauthorized sender');
    try { if (!supervisor?.ready) throw Error(); return await fn(...args); } catch (_) { throw Error('Request unavailable or invalid'); }
  });
}
function page(input = {}) {
  if (!input || typeof input !== 'object' || Array.isArray(input) || Object.keys(input).some(k => !['limit','offset','rootId','operation','order'].includes(k))) throw Error();
  const {limit=100, offset=0, rootId, operation, order} = input;
  if (!Number.isInteger(limit) || limit < 1 || limit > 100 || !Number.isInteger(offset) || offset < 0 || offset > 100000 || (rootId !== undefined && (!UUID.test(rootId) || !roots.has(rootId))) || (operation !== undefined && !['create','modify','delete','move'].includes(operation)) || (order !== undefined && !['asc','desc'].includes(order))) throw Error();
  const q = new URLSearchParams({limit:String(limit), offset:String(offset)});
  if (rootId) q.set('root_id', rootId); if (operation) q.set('operation', operation); if (order) q.set('order', order); return q;
}
function id(value) { if (typeof value !== 'string' || !UUID.test(value)) throw Error(); return value; }
function registerHandlers() {
  ipcMain.handle('aegis:telemetryStatus', event => {
    if (!validSender(event)) throw Error('Unauthorized sender');
    return {state:connectionState, generation};
  });
  const get = endpoint => () => supervisor.request('GET', endpoint);
  for (const [name, endpoint] of Object.entries({getHealth:'/api/v1/health', getStatus:'/api/v1/status', getCapabilities:'/api/v1/capabilities', getLatestAssessment:'/api/v1/detection/latest', getDetectionHistory:'/api/v1/detection/history', getMLStatus:'/api/v1/ml/status', getBenchmarks:'/api/v1/benchmarks'})) register(name, get(endpoint));
  register('getMonitoringStatus', async () => {
    const result = await supervisor.request('GET','/api/v1/monitoring/status');
    if (!result.data || !Array.isArray(result.data.authorized_root_ids) || result.data.authorized_root_ids.length > 16 || !result.data.authorized_root_ids.every(x => typeof x === 'string' && UUID.test(x)) || new Set(result.data.authorized_root_ids).size !== result.data.authorized_root_ids.length) throw Error();
    if (!Array.isArray(result.data.authorized_roots) || result.data.authorized_roots.length !== result.data.authorized_root_ids.length || !result.data.authorized_roots.every((x, index) => x && typeof x === 'object' && UUID.test(x.id) && x.id === result.data.authorized_root_ids[index] && typeof x.path === 'string' && x.path.length > 0 && x.path.length <= 4096 && !/[\x00-\x1f]/.test(x.path))) throw Error();
    roots = new Set(result.data.authorized_root_ids); return result;
  });
  register('startMonitoring', root => { if (typeof root !== 'string' || !roots.has(root)) throw Error(); return supervisor.request('POST','/api/v1/monitoring/start',{root_id:root}); });
  register('stopMonitoring', () => supervisor.request('POST','/api/v1/monitoring/stop'));
  register('getEvents', options => supervisor.request('GET', `/api/v1/events?${page(options)}`));
  register('getIncidents', options => { if (options && (options.rootId !== undefined || options.operation !== undefined || options.order !== undefined)) throw Error(); return supervisor.request('GET', `/api/v1/incidents?${page(options)}`); });
  register('getIncidentDetails', value => supervisor.request('GET', `/api/v1/incidents/${id(value)}`));
  register('getIncidentReport', value => supervisor.request('GET', `/api/v1/incidents/${id(value)}/report`));
}
async function asset(request) {
  try {
    const url = new URL(request.url);
    if (url.hostname !== 'aegisfs' || url.port || url.username || url.password || url.search) return new Response('Not found', {status:404});
    const decoded = decodeURIComponent(url.pathname);
    if (decoded.includes('\\') || decoded.includes('\0') || decoded.split('/').some(x => x === '..' || x === '.')) return new Response('Not found', {status:404});
    let file = path.join(assets, decoded);
    if (decoded.endsWith('/')) file = path.join(file, 'index.html');
    const root = await fs.promises.realpath(assets); const actual = await fs.promises.realpath(file);
    if (!actual.startsWith(root + path.sep)) return new Response('Not found', {status:404});
    return net.fetch(pathToFileURL(actual).href);
  } catch (_) { return new Response('Not found', {status:404}); }
}
const ownsProfile = app.requestSingleInstanceLock();
if (!ownsProfile) {
  app.quit();
} else {
app.on('second-instance', () => {
  if (!win || win.isDestroyed()) return;
  if (win.isMinimized()) win.restore();
  win.show(); win.focus();
});
app.whenReady().then(async () => {
  protocol.handle('app', asset);
  session.defaultSession.setPermissionRequestHandler((_wc, _permission, callback) => callback(false));
  session.defaultSession.setPermissionCheckHandler(() => false);
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => callback({responseHeaders:{...details.responseHeaders, 'Content-Security-Policy':["default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-src 'none'; form-action 'none'"]}}));
  win = new BrowserWindow({width:1440,height:960,show:true,webPreferences:{preload:path.join(__dirname,'preload.cjs'), contextIsolation:true,sandbox:true,nodeIntegration:false,webSecurity:true}});
  win.webContents.setWindowOpenHandler(() => ({action:'deny'}));
  win.webContents.on('will-navigate', (event, url) => { if (!url.startsWith(`${ORIGIN}/`)) event.preventDefault(); });
  registerHandlers();
  const python = path.join(process.env.LOCALAPPDATA || '', 'AegisFS', 'phase1a-venv', 'Scripts', 'python.exe');
  const packaged = app.isPackaged ? {executable:path.join(process.resourcesPath, 'backend', 'AegisFS-backend.exe'), modelDirectory:path.join(process.resourcesPath, 'model')} : null;
  supervisor = new Supervisor({root:project, database:path.join(app.getPath('userData'),'aegisfs.sqlite3'), python, packaged, onExit:() => { roots.clear(); if (socket) socket.terminate(); state('disconnected'); }});
  await win.loadURL(`${ORIGIN}/`);
  supervisor.start().then(connect).catch(() => state('disconnected'));
});
app.on('window-all-closed', () => app.quit());
app.on('before-quit', event => {
  if (quitting) return;
  event.preventDefault(); quitting = true; clearTimeout(timer); if (socket) socket.terminate();
  Promise.resolve(supervisor?.stop()).then(() => app.quit()).catch(() => { const choice = dialog.showMessageBoxSync({type:'error', title:'Shutdown incomplete', message:'The backend did not confirm shutdown.', detail:'Retry shutdown or keep the application running.', buttons:['Retry shutdown','Keep running'], defaultId:0, cancelId:1}); quitting = false; if (choice === 0) app.quit(); });
});

}
