'use strict';
// Bind our own loopback listener and verify frozen backend cannot steal it.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
async function main(){
 const exe=process.env.AEGISFS_PACKAGED_BACKEND,base=fs.realpathSync(os.tmpdir());if(!exe||!path.isAbsolute(exe))throw Error('Set AEGISFS_PACKAGED_BACKEND');
 const dir=fs.mkdtempSync(path.join(base,'aegisfs-package-port-'));const listener=net.createServer();let child;
 try{
  await new Promise(resolve=>listener.listen(0,'127.0.0.1',resolve));
  child=spawn(exe,['--database',path.join(dir,'test.sqlite3'),'--port',String(listener.address().port),'--announce-port','--supervisor-tls'],{cwd:dir,stdio:['pipe','pipe','pipe'],windowsHide:true});
  let out='';child.stdout.on('data',b=>out+=b);child.stderr.resume();child.stdin.end('synthetic-capability-for-conflict-test-1234567890\n');
  const code=await Promise.race([new Promise((resolve,reject)=>{child.on('error',reject);child.on('exit',resolve)}),new Promise((_,reject)=>setTimeout(()=>reject(Error('Owned child timed out')),20000))]);
  assert.notEqual(code,0);assert.ok(!out.includes('AEGISFS_PORT='));
  console.log('PASS: owned occupied loopback port prevents frozen backend startup and announcement');
 }finally{if(child&&child.exitCode===null)child.kill();await new Promise(resolve=>listener.close(resolve));if(fs.existsSync(dir)&&fs.realpathSync(dir)===dir&&path.dirname(dir)===base&&path.basename(dir).startsWith('aegisfs-package-port-'))fs.rmSync(dir,{recursive:true})}
}
main().catch(e=>{console.error(e.stack);process.exitCode=1});
