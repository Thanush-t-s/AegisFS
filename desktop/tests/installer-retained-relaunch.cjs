'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const base=fs.realpathSync(process.env.AEGISFS_TEST_INSTALL_ROOT);const parent=fs.realpathSync(path.join(process.env.LOCALAPPDATA,'AegisFS'));
 assert.equal(path.dirname(base).toLowerCase(),parent.toLowerCase());assert.ok(path.basename(base).startsWith('phase8-owned-test-'));
 assert.equal(fs.readFileSync(path.join(base,'owned-marker.txt'),'utf8'),'AegisFS Phase 8 owned installation test');
 const profile=path.join(base,'retained-profile'); assert.equal(fs.readFileSync(path.join(profile,'retained-sentinel.txt'),'utf8'),'preserve owned test data');
 const app=await electron.launch({executablePath:path.join(base,'installed3','AegisFS.exe'),args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});
 try{assert.equal((await app.evaluate(({app})=>app.getPath('userData'))).toLowerCase(),profile.toLowerCase());const page=await app.firstWindow();
 await expect.poll(async()=>{try{return(await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return'unavailable'}},{timeout:45000}).toBe('ready');
 await expect.poll(async()=>{try{return(await page.evaluate(async()=>(await window.aegisFS.getEvents({limit:100,offset:0})).data.items)).some(x=>x.relative_path==='retention-test-note.txt')}catch{return false}},{timeout:30000}).toBe(true);
 console.log('PASS: final installed application reopened retained profile and retrieved prior real event');
 }finally{await app.close()}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
