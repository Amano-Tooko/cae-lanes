const fs = require('node:fs')
const assert = require('node:assert/strict')
const {webcrypto, createHash} = require('node:crypto')
const {gzipSync} = require('node:zlib')
const src=fs.readFileSync(__dirname+'/android/licensed.js','utf8')
const hash=v=>createHash('sha256').update(v).digest('hex')
const j={jobId:'job',requestId:'req',digest:hash('input'),proof:hash('proof'),mixedHash:hash('source')}
const compressed=gzipSync('[1,2,3]')
const parts=[compressed.subarray(0,8),compressed.subarray(8)]
const key='M/3/0'
function read(change,active=()=>true){
  const rpc=async(path,q)=>{
    const i=q.pageIndex,m=[...Object.values(j),key,7,'',parts.map(hash)]
    const f={pageIndex:i,payload:parts[i].toString('base64')}
    change(m,f,i)
    f.manifest=JSON.stringify(m)
    f.manifestHash=hash(f.manifest)
    return {ok:true,json:async()=>f}
  }
  const load=new Function('crypto','nativeRequest','ref','L',
    src.slice(src.indexOf('  async function atlasData('),src.indexOf('  function atlasMesh('))+
    ';return atlasData')(webcrypto,rpc,()=>j,x=>x)
  return load(j,key,active,()=>{})
}
async function run(){
  assert.deepEqual((await read(()=>{})).data,[1,2,3])
  for(let i=0;i<6;i++)await assert.rejects(read(m=>m[i]='wrong'))
  await assert.rejects(read((m,f)=>f.pageIndex++))
  await assert.rejects(read((m,f,i)=>f.payload=parts[1-i].toString('base64')))
  await assert.rejects(read((m,f,i)=>{if(i)m[7]='changed'}))
  await assert.rejects(read(m=>m[6]=8000001))
  await assert.rejects(read(m=>m[6]=6))
  let live=true
  await assert.rejects(read(()=>live=false,()=>live))
  console.log('Cloud viewer: 2 blocks and 12 negative cases OK')
}
run().catch(err=>{console.error(err);process.exitCode=1})
