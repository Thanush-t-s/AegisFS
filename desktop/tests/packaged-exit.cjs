'use strict';
// Exercise owned packaged child exit and shutdown while monitoring an owned fixture.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {execFileSync}=require('node:child_process');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
const assert=require('node:assert/strict');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());
 if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 for(const mode of ['unexpected-exit','shutdown-monitoring']){
  const profile=fs.mkdtempSync(path.join(base,'aegisfs-packaged-exit-'));let app,pid;
  try{
   app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});
   const page=await app.firstWindow();
   await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
   const mainPid=await app.evaluate(()=>process.pid);
   const query=`$p = Get-CimInstance Win32_Process -Filter "ParentProcessId = ${mainPid}" | Where-Object { $_.Name -eq 'AegisFS-backend.exe' }; $p.ProcessId`;
   pid=Number(execFileSync('powershell.exe',['-NoProfile','-Command',query],{encoding:'utf8'}).trim());
   assert.ok(pid>0,'Owned child not found');
   await page.getByRole('button',{name:'Start monitoring'}).click();
   await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled({timeout:15000});
   if(mode==='unexpected-exit'){
    // PID obtained from the owned Electron main process immediately before this action.
    process.kill(pid);
    await expect.poll(async()=>{try{await page.evaluate(()=>window.aegisFS.getHealth());return 'ready'}catch{return 'unavailable'}},{timeout:15000}).toBe('unavailable');
   }
   await app.close();app=null;
   assert.throws(()=>process.kill(pid,0),e=>e.code==='ESRCH','Owned child still running');pid=null;
  }finally{
   if(app)await app.close();
   if(fs.existsSync(profile)&&fs.realpathSync(profile)===profile&&path.dirname(profile)===base&&path.basename(profile).startsWith('aegisfs-packaged-exit-'))fs.rmSync(profile,{recursive:true});
  }
 }
 console.log('PASS: unexpected owned backend exit rejects requests; shutdown while monitoring exits owned backend');
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
