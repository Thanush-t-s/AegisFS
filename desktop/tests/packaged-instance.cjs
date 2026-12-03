'use strict';
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {spawn,execFileSync}=require('node:child_process');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function ready(page){await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready')}
function children(pid){const q=`Get-CimInstance Win32_Process -Filter "ParentProcessId = ${pid}" | Where-Object { $_.Name -eq 'AegisFS-backend.exe' } | Select-Object -ExpandProperty ProcessId`;return execFileSync('powershell.exe',['-NoProfile','-Command',q],{encoding:'utf8'}).trim().split(/\s+/).filter(Boolean).map(Number)}
async function launch(exe,profile,base){return electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000})}
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 const profile=fs.mkdtempSync(path.join(base,'aegisfs-instance-'));let app;
 try{
  app=await launch(exe,profile,base);let page=await app.firstWindow();await ready(page);
  await page.getByRole('button',{name:'Start monitoring'}).click();await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled({timeout:15000});
  const mainPid=await app.evaluate(()=>process.pid), initial=children(mainPid);assert.equal(initial.length,1);
  const second=spawn(exe,[`--user-data-dir=${profile}`],{cwd:base,windowsHide:true,stdio:'ignore'});
  const exit=await Promise.race([new Promise((resolve,reject)=>{second.on('error',reject);second.on('exit',(code,signal)=>resolve({code,signal}))}),new Promise((_,reject)=>setTimeout(()=>reject(Error('Second launch did not exit')),15000))]);
  assert.equal(exit.code,0);assert.deepEqual(children(mainPid),initial);await ready(page);
  await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled();
  await app.close();app=null;assert.throws(()=>process.kill(initial[0],0),e=>e.code==='ESRCH');
  app=await launch(exe,profile,base);page=await app.firstWindow();await ready(page);
  const next=children(await app.evaluate(()=>process.pid));assert.equal(next.length,1);
  await app.close();app=null;assert.throws(()=>process.kill(next[0],0),e=>e.code==='ESRCH');
  console.log('PASS: same-profile second launch exits; original monitoring and owned backend remain; next launch reacquires lock and closes cleanly');
 }finally{
  if(app)await app.close();
  if(fs.existsSync(profile)&&fs.realpathSync(profile)===profile&&path.dirname(profile)===base&&path.basename(profile).startsWith('aegisfs-instance-'))fs.rmSync(profile,{recursive:true});
 }
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
