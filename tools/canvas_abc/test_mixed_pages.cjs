const fs = require('node:fs')
const assert = require('node:assert/strict')
const {webcrypto, createHash} = require('node:crypto')
const src = fs.readFileSync(__dirname+'/android/licensed.js','utf8')
const verify = new Function('crypto', src.slice(src.indexOf('  async function verifyMixedPage('),
    src.indexOf('  function mixedPages('))+';return verifyMixedPage')(webcrypto)
const hash = v=>createHash('sha256').update(v).digest('hex')
async function run(){
  const j={jobId:'one',requestId:'two',digest:hash('input'),proof:hash('deck'),mixedHash:hash('source')}
  const rows=JSON.stringify(Array.from({length:256},(_,i)=>['I7',i+1,0.1]))
  const end=JSON.stringify([['I7',257,-1]])
  const manifest=JSON.stringify([...Object.values(j),'0/U/0',257,'',[hash(rows),hash(end)]])
  const f={manifest,manifestHash:hash(manifest),rows,pageIndex:0}
  const first=await verify(f,j,'0/U/0',0,'')
  const g={...f,pageIndex:1,rows:end}
  assert.equal((await verify(g,j,'0/U/0',1,first.stamp)).rows[0][2],-1)
  for(const k of Object.keys(j))await assert.rejects(verify(f,{...j,[k]:hash('wrong')},'0/U/0',0,''))
  for(const bad of [{rows:end},{pageIndex:1},{manifest:manifest+' '},{manifestHash:hash('bad')}]){
    await assert.rejects(verify({...f,...bad},j,'0/U/0',0,''))
  }
  await assert.rejects(verify(f,j,'1/U/0',0,''))
  await assert.rejects(verify(g,j,'0/U/0',1,''))
  await assert.rejects(verify(g,j,'0/U/0',1,hash('old')))
  console.log('Phone page verifier: two pages + 12 rejections OK')
}
run().catch(err=>{console.error(err);process.exitCode=1})
