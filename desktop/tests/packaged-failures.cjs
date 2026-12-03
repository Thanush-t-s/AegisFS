'use strict';
// Negative checks against the actual frozen backend, within owned temporary data.
const assert=require('node:assert/strict'),fs=require('node:fs'),os=require('node:os'),path=require('node:path');
const {Supervisor}=require('../supervisor.cjs');
async function main(){
 const root=fs.realpathSync(os.tmpdir()),dir=fs.mkdtempSync(path.join(root,'aegisfs-package-negative-'));
 const exe=process.env.AEGISFS_PACKAGED_BACKEND;
 if(!exe||!path.isAbsolute(exe)||!fs.existsSync(exe))throw Error('Set AEGISFS_PACKAGED_BACKEND');
 const model=path.join(dir,'model');fs.mkdirSync(model);
 const python=path.join(process.env.LOCALAPPDATA,'AegisFS','phase1a-venv','Scripts','python.exe');
 async function run(modelDirectory,database,executable=exe){
   const s=new Supervisor({root:dir,python,database,packaged:{executable,modelDirectory}});
   try{await s.start();const state=(await s.request('GET','/api/v1/ml/status')).data;return state;}finally{await s.stop()}
 }
 try{
   let value=await run(model,path.join(dir,'missing-model.sqlite3'));
   assert.equal(value.state,'model_unavailable');assert.equal(value.operational_detector,'deterministic_rules');
   fs.writeFileSync(path.join(model,'e73bccd3-cee0-4de9-adf1-c9330eaa2a52.json'),'{corrupted');
   value=await run(model,path.join(dir,'corrupted-model.sqlite3'));
   assert.equal(value.state,'model_unavailable');assert.equal(value.operational_detector,'deterministic_rules');
   await assert.rejects(run(model,path.join(dir,'missing-parent','no.sqlite3')));
   await assert.rejects(run(model,path.join(dir,'missing-backend.sqlite3'),path.join(dir,'missing.exe')));
   console.log('PASS: missing and corrupt model fail to rule-only; missing database parent and missing packaged backend fail startup without Python fallback');
 }finally{
   if(fs.existsSync(dir)&&fs.realpathSync(dir)===dir&&path.dirname(dir)===root&&path.basename(dir).startsWith('aegisfs-package-negative-'))fs.rmSync(dir,{recursive:true});
 }
}
main().catch(e=>{console.error(e.message);process.exitCode=1});
