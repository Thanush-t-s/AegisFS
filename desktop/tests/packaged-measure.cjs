'use strict';
// Local diagnostic only; the measurement helper is not an application dependency.
const fs=require('node:fs'), os=require('node:os'), path=require('node:path');
const {execFileSync,spawn}=require('node:child_process');
const {performance}=require('node:perf_hooks');
const { _electron:electron,expect }=require('../../frontend/node_modules/@playwright/test');
async function main(){
  const exe=process.env.AEGISFS_PACKAGED_EXE;
  if(!exe || !path.isAbsolute(exe)) throw Error('Set AEGISFS_PACKAGED_EXE');
  const base=fs.realpathSync(os.tmpdir()), results=[];
  for(let i=0;i<3;i++){
    const fixture=fs.mkdtempSync(path.join(base,'aegisfs-measure-')); let app, backend;
    try{
      const start=performance.now();
      app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${fixture}`],cwd:base,env:{...process.env,PATH:process.env.SystemRoot+'\\System32',PYTHONPATH:'',NODE_PATH:''},timeout:30000});
      const page=await app.firstWindow(); const windowMs=performance.now()-start;
      await expect.poll(async()=>{try{return await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend)}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
      const readyMs=performance.now()-start;
      await expect(page.getByRole('button',{name:'Start monitoring'})).toBeEnabled();
      const usableMs=performance.now()-start;
      const mainPid=await app.evaluate(()=>process.pid);
      const query=`$p = Get-CimInstance Win32_Process -Filter "ParentProcessId = ${mainPid}" | Where-Object { $_.Name -eq 'AegisFS-backend.exe' }; $p.ProcessId`;
      backend=Number(execFileSync('powershell.exe',['-NoProfile','-Command',query],{encoding:'utf8'}).trim());
      if(!backend)throw Error('Owned backend not found');
      let rows=[];
      if(i===2){
        const python=path.join(process.env.LOCALAPPDATA,'AegisFS','phase1a-venv','Scripts','python.exe');
        const child=spawn(python,[path.join(__dirname,'profile-processes.py'),String(mainPid),String(backend),'30'],{windowsHide:true});
        let out='',err=''; child.stdout.on('data',x=>out+=x); child.stderr.on('data',x=>err+=x);
        rows=await new Promise((resolve,reject)=>{child.on('error',reject);child.on('close',c=>c===0?resolve(JSON.parse(out)):reject(Error(err)))});
      }
      results.push({windowMs,readyMs,usableMs,rows});
    }finally{
      if(app){await app.close();if(backend){try{process.kill(backend,0);throw Error('Backend exit unconfirmed')}catch(e){if(e.code!=='ESRCH')throw e}}}
      if(fs.existsSync(fixture)&&fs.realpathSync(fixture)===fixture&&path.dirname(fixture)===base&&path.basename(fixture).startsWith('aegisfs-measure-'))fs.rmSync(fixture,{recursive:true});
    }
  }
  console.log(JSON.stringify({method:'Three launches; readiness is first successful authenticated polling upper bound; 30-second idle sample on third launch; summed RSS includes shared pages; background activity not controlled.',results}));
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
