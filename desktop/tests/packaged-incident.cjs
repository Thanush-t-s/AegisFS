'use strict';
// Ordinary notes and renames in the app-owned disposable root; no synthetic telemetry.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 const profile=fs.mkdtempSync(path.join(base,'aegisfs-incident-'));let app;
 try{
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});const page=await app.firstWindow();
  await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
  const data=await page.evaluate(async()=>(await window.aegisFS.getMonitoringStatus()).data);assert.equal(data.authorized_roots.length,1);
  const watch=fs.realpathSync(data.authorized_roots[0].path);assert.equal(path.dirname(watch).toLowerCase(),base.toLowerCase());assert.ok(path.basename(watch).startsWith('aegisfs-monitored-'));
  await page.getByRole('button',{name:'Start monitoring'}).click();await expect(page.getByRole('button',{name:'Stop monitoring'})).toBeEnabled({timeout:15000});
  for(let i=0;i<15;i++)fs.writeFileSync(path.join(watch,`note-${i}.txt`),'A harmless note.\n',{flag:'wx'});
  for(let i=0;i<5;i++)fs.renameSync(path.join(watch,`note-${i}.txt`),path.join(watch,`renamed-${i}.txt`));
  await expect.poll(async()=> (await page.evaluate(async()=>(await window.aegisFS.getIncidents({limit:100,offset:0})).data.items)).length,{timeout:30000}).toBeGreaterThan(0);
  await page.getByRole('link',{name:'Incidents',exact:true}).click();
  const item=page.locator('.incident-item').first();await expect(item).toBeVisible({timeout:20000});await item.click();
  await page.getByText('Potentially affected paths',{exact:true}).click();await page.getByText('Evidence and limitations',{exact:true}).click();
  await expect(page.getByText('Process attribution is unavailable.')).toBeVisible();
  const details=page.getByText('Investigation report and evidence timeline',{exact:true});await expect(details).toBeVisible({timeout:20000});await details.click();
  await page.getByText('View JSON report',{exact:true}).click();await expect(page.locator('pre')).toBeVisible();
  await expect(page.getByRole('button',{name:'Export JSON'})).toBeDisabled();
  const screenshots=path.resolve(__dirname,'../../frontend/screenshots');fs.mkdirSync(screenshots,{recursive:true});const target=path.join(screenshots,'phase7-packaged-incident.png');
  await page.screenshot({path:target,fullPage:true});
  await page.getByRole('link',{name:'Overview',exact:true}).click();await page.getByRole('button',{name:'Stop monitoring'}).click();await expect(page.getByRole('button',{name:'Start monitoring'})).toBeEnabled({timeout:15000});
  console.log('PASS: real benign incident, paths, evidence, timeline and JSON viewed; export disabled; screenshot phase7-packaged-incident.png');
 }finally{if(app)await app.close();if(fs.existsSync(profile)&&fs.realpathSync(profile)===profile&&path.dirname(profile)===base&&path.basename(profile).startsWith('aegisfs-incident-'))fs.rmSync(profile,{recursive:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
