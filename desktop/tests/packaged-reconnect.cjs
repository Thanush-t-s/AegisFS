'use strict';
// Interrupt only the identified owned WebSocket TLS socket; no host network policy changes.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 const profile=fs.mkdtempSync(path.join(base,'aegisfs-reconnect-'));let app;
 try{
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});const page=await app.firstWindow();
  await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
  await page.evaluate(()=>{window.__phase7States=[];window.__phase7Unsubscribe=window.aegisFS.subscribeToTelemetry(v=>window.__phase7States.push(v))});
  await expect.poll(()=>page.evaluate(()=>window.__phase7States.some(x=>x.state==='connected')),{timeout:15000}).toBe(true);
  const generation=await page.evaluate(()=>window.__phase7States.at(-1).generation);
  const mainPid=await app.evaluate(()=>process.pid);
  const query=`$p = Get-CimInstance Win32_Process -Filter "ParentProcessId = ${mainPid}" | Where-Object { $_.Name -eq 'AegisFS-backend.exe' }; $p.ProcessId`;
  const pid=Number(execFileSync('powershell.exe',['-NoProfile','-Command',query],{encoding:'utf8'}).trim());assert.ok(pid>0);
  const python=path.join(process.env.LOCALAPPDATA,'AegisFS','phase1a-venv','Scripts','python.exe');
  const queryPort='import psutil,sys,json; p=psutil.Process(int(sys.argv[1])); print(json.dumps([x.laddr.port for x in p.net_connections(kind="tcp") if x.status=="LISTEN" and x.laddr.ip=="127.0.0.1"]))';
  const ports=JSON.parse(execFileSync(python,['-c',queryPort,String(pid)],{encoding:'utf8'}));assert.equal(ports.length,1,'Expected one owned backend listener');
  const match=await app.evaluate((_electron,port)=>{
    const sockets=process._getActiveHandles().filter(h=>h.encrypted && h.remoteAddress==='127.0.0.1' && h.remotePort===port && h.listeners('data').some(f=>f.name==='socketOnData') && h.listeners('close').some(f=>f.name==='socketOnClose'));
    if(sockets.length!==1)return sockets.length;
    sockets[0].destroy();return 1;
  },ports[0]);
  assert.equal(match,1,'WebSocket socket not uniquely identified; no interruption attempted');
  await expect.poll(()=>page.evaluate(()=>window.__phase7States.some(x=>x.state==='disconnected')),{timeout:15000}).toBe(true);
  await expect.poll(()=>page.evaluate(g=>window.__phase7States.some(x=>x.generation>g && (x.state==='connected'||x.state==='gap')),generation),{timeout:20000}).toBe(true);
  assert.equal((await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend)),'ready');
  console.log('PASS: identified packaged WSS connection interrupted; disconnected then reconnected on new generation while backend remained ready');
 }finally{if(app)await app.close();if(fs.existsSync(profile)&&fs.realpathSync(profile)===profile&&path.dirname(profile)===base&&path.basename(profile).startsWith('aegisfs-reconnect-'))fs.rmSync(profile,{recursive:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
