'use strict';
// Test the bundled supervisor against an owned mismatched loopback TLS service.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),https=require('node:https'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
const {_electron:electron,expect}=require('../../frontend/node_modules/@playwright/test');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_EXE,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_EXE');
 const dir=fs.mkdtempSync(path.join(base,'aegisfs-package-tls-')),profile=path.join(dir,'profile');fs.mkdirSync(profile);
 const python=path.join(process.env.LOCALAPPDATA,'AegisFS','phase1a-venv','Scripts','python.exe');let server,app;
 try{
  for(const name of ['trusted','replacement']){const p=path.join(dir,name);fs.mkdirSync(p);execFileSync(python,['-c','from backend.app.server import create_ephemeral_certificate; import sys; create_ephemeral_certificate(sys.argv[1])',p],{cwd:path.resolve(__dirname,'../..')});}
  const read=(part,name)=>fs.readFileSync(path.join(dir,part,name));let requests=0,upgrades=0;
  server=https.createServer({cert:read('replacement','cert.pem'),key:read('replacement','key.pem')},(req,res)=>{requests++;res.end('{}')});
  server.on('upgrade',(_req,socket)=>{upgrades++;socket.destroy()});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  app=await electron.launch({executablePath:exe,args:[`--user-data-dir=${profile}`],cwd:base,timeout:30000});
  const page=await app.firstWindow();await expect.poll(async()=>{try{return (await page.evaluate(async()=>(await window.aegisFS.getHealth()).data.backend))}catch{return 'unavailable'}},{timeout:45000}).toBe('ready');
  const result=await app.evaluate(async (_electron, input)=>{
   const path=process.getBuiltinModule('path');const {createRequire}=process.getBuiltinModule('module');const root=path.join(process.resourcesPath,'app.asar');
   const packagedRequire=createRequire(path.join(root,'main.cjs'));const {Supervisor}=packagedRequire('./supervisor.cjs');const WebSocket=packagedRequire('ws');
   const s=new Supervisor({});Object.assign(s,{child:{exitCode:null},secret:'synthetic-test-capability',port:input.port,certificate:input.cert});
   let httpRejected=false,wssRejected=false;try{await s.request('GET','/api/v1/health')}catch{httpRejected=true}
   await new Promise((resolve,reject)=>{const ws=new WebSocket(`wss://127.0.0.1:${input.port}/ws/telemetry`,{...s.tlsOptions(),headers:{'X-AegisFS-Capability':s.secret}});ws.once('open',()=>{ws.terminate();reject(Error('Unexpected WSS success'))});ws.once('error',()=>{wssRejected=true;resolve()})});
   return {httpRejected,wssRejected};
  },{port:server.address().port,cert:read('trusted','cert.pem').toString('ascii')});
  assert.deepEqual(result,{httpRejected:true,wssRejected:true});assert.equal(requests,0);assert.equal(upgrades,0);
  console.log('PASS: packaged supervisor rejected HTTPS and WSS replacement identity before synthetic capability transmission');
 }finally{
  if(app)await app.close();if(server)await new Promise(resolve=>server.close(resolve));
  if(fs.existsSync(dir)&&fs.realpathSync(dir)===dir&&path.dirname(dir)===base&&path.basename(dir).startsWith('aegisfs-package-tls-'))fs.rmSync(dir,{recursive:true});
 }
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
