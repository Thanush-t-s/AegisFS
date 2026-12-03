'use strict';
// Create a real event and retain the profile for the owned installer lifecycle test.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const root=process.env.AEGISFS_TEST_INSTALL_ROOT;if(!root||!path.isAbsolute(root))throw Error('Owned root required');
 const actual=fs.realpathSync(root),base=fs.realpathSync(path.join(process.env.LOCALAPPDATA,'AegisFS'));
 assert.equal(path.dirname(actual).toLowerCase(),base.toLowerCase());assert.ok(path.basename(actual).startsWith('phase8-owned-test-'));
 assert.equal(fs.readFileSync(path.join(actual,'owned-marker.txt'),'utf8'),'AegisFS Phase 8 owned installation test');
 const profile=path.join(actual,'retained-profile'),exe=path.join(actual,'installed2','AegisFS.exe');fs.mkdirSync(profile,{recursive:false});let app;
 try{
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:actual,timeout:30000});const page=await app.firstWindow();
  assert.equal((await app.evaluate(({app})=>app.getPath('userData'))).toLowerCase(),profile.toLowerCase());
  await expect.poll(async()=>{try{return(await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return'unavailable'}},{timeout:45000}).toBe('ready');
  const status=await page.evaluate(async()=>(await window.aegisFS.getMonitoringStatus()).data);const watch=fs.realpathSync(status.authorized_roots[0].path);
  assert.equal(path.dirname(watch).toLowerCase(),fs.realpathSync(os.tmpdir()).toLowerCase());assert.ok(path.basename(watch).startsWith('aegisfs-monitored-'));
  await page.getByRole('button',{name:'Start monitoring'}).click();await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled();
  fs.writeFileSync(path.join(watch,'retention-test-note.txt'),'Owned ordinary note\n',{flag:'wx'});
  await expect.poll(async()=> (await page.evaluate(async()=>(await window.aegisFS.getEvents({limit:100,offset:0})).data.items)).some(x=>x.relative_path==='retention-test-note.txt'),{timeout:20000}).toBe(true);
  await page.getByRole('button',{name:'Stop monitoring'}).click();await expect(page.getByRole('button',{name:'Start monitoring'})).toBeEnabled();
  await app.close();app=null;assert.ok(fs.existsSync(path.join(profile,'aegisfs.sqlite3')));
  fs.writeFileSync(path.join(profile,'retained-sentinel.txt'),'preserve owned test data',{flag:'wx'});
  console.log('PASS: isolated retained profile contains real persisted event database and owned sentinel');
 }finally{if(app)await app.close()}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
