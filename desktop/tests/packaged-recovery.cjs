'use strict';
// Deliberately damage only a temporary owned package copy, then recover using the original.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 const dir=fs.mkdtempSync(path.join(base,'aegisfs-recover-launch-')),profile=path.join(dir,'profile'),copy=path.join(dir,'copy');fs.mkdirSync(profile);let app;
 try{
  fs.cpSync(path.dirname(exe),copy,{recursive:true,errorOnExist:true});
  const backend=path.join(copy,'resources','backend','AegisFS-backend.exe');fs.renameSync(backend,backend+'.missing');
  app=await electron.launch({executablePath:path.join(copy,'AegisFS.exe'),args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});
  let page=await app.firstWindow();await expect(page.getByText('Disconnected',{exact:true})).toBeVisible({timeout:30000});
  await expect.poll(async()=>{try{await page.evaluate(()=>window.aegisFS.getHealth());return 'ready'}catch{return 'unavailable'}},{timeout:10000}).toBe('unavailable');
  await app.close();app=null;
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});page=await app.firstWindow();
  await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
  console.log('PASS: failed missing-backend launch released profile lock and original package started successfully');
 }finally{if(app)await app.close();if(fs.existsSync(dir)&&fs.realpathSync(dir)===dir&&path.dirname(dir)===base&&path.basename(dir).startsWith('aegisfs-recover-launch-'))fs.rmSync(dir,{recursive:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
