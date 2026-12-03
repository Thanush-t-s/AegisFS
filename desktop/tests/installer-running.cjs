'use strict';
// Only operate on the explicit owned Phase 8 test installation and profile.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {execFile}=require('node:child_process');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
function run(file,args){return new Promise((resolve,reject)=>{execFile(file,args,{windowsHide:true,timeout:60000},error=>{if(error&&typeof error.code!=='number')return reject(error);resolve(error?error.code:0)})})}
async function main(){
 const root=process.env.AEGISFS_TEST_INSTALL_ROOT,installer=process.env.AEGISFS_TEST_INSTALLER;
 if(!root||!installer||!path.isAbsolute(root)||!path.isAbsolute(installer))throw Error('Owned root and installer paths required');
 const actual=fs.realpathSync(root),parent=fs.realpathSync(path.join(process.env.LOCALAPPDATA,'AegisFS'));
 assert.equal(path.dirname(actual).toLowerCase(),parent.toLowerCase());assert.ok(path.basename(actual).startsWith('phase8-owned-test-'));
 assert.equal(fs.readFileSync(path.join(actual,'owned-marker.txt'),'utf8'),'AegisFS Phase 8 owned installation test');
 const targetName=process.env.AEGISFS_TEST_INSTALL_DIR_NAME || 'installed2';
 if (!/^installed[0-9]+$/.test(targetName)) throw Error('Invalid owned installation target name');
 const target=path.join(actual,targetName),exe=path.join(target,'AegisFS.exe'),uninstaller=path.join(target,'Uninstall AegisFS.exe'),profile=fs.mkdtempSync(path.join(actual,'running-profile-'));
 let app;
 try{
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:actual,timeout:30000});const page=await app.firstWindow();
  await expect.poll(async()=>{try{return(await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return'unavailable'}},{timeout:45000}).toBe('ready');
  await page.getByRole('button',{name:'Start monitoring'}).click();await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled({timeout:15000});
  const installCode=await run(installer,['/S',`/D=${target}`]);assert.notEqual(installCode,0,'installer should refuse while app is running');
  assert.equal((await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend)),'ready');await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled();
  const uninstallCode=await run(uninstaller,['/S']);await page.waitForTimeout(3000);
  assert.ok(fs.existsSync(exe),'uninstaller removed a running installation');
  assert.equal((await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend)),'ready');await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled();
  await page.getByRole('button',{name:'Stop monitoring'}).click();await expect(page.getByRole('button',{name:'Start monitoring'})).toBeEnabled();
  console.log(`PASS: running app preserved; installer exit ${installCode}, uninstaller launcher exit ${uninstallCode}; backend remains authenticated and monitoring`);
 }finally{if(app)await app.close();if(fs.existsSync(profile)&&fs.realpathSync(profile)===profile&&path.dirname(profile).toLowerCase()===actual.toLowerCase()&&path.basename(profile).startsWith('running-profile-'))fs.rmSync(profile,{recursive:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
