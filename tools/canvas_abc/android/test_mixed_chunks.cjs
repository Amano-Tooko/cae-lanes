const assert=require('node:assert/strict')
const crypto=require('node:crypto'),fs=require('node:fs')
const code=fs.readFileSync(__dirname+'/licensed.js','utf8')
const start=code.indexOf('  async function mixedRead('),end=code.indexOf('  function mixedFields(')
assert(start>=0&&end>start)
const payload=Buffer.from(JSON.stringify({rows:'x'.repeat(382623)}))
const hash=crypto.createHash('sha256').update(payload).digest('hex')
const j={jobId:'a',requestId:'b',digest:'c',proof:'d',mixedHash:hash}
async function test(change) {
  let delivered=false
  const rpc=async (_,q)=>{
    const n=q.mixedChunk
    const f={...j,mixedChunk:n,count:5,payload:payload.subarray(n*90000,(n+1)*90000).toString('base64')}
    return {ok:true,json:async()=>n===1?{...f,...change}:f}
  }
  const read=new Function('crypto','nativeRequest','mixedFields',
    'const line=()=>({}),header=()=>{},L=a=>a,desk={open:true},epoch=1,ref=v=>v;'+
    code.slice(start,end)+';return mixedRead')(crypto.webcrypto,rpc,(_,data)=>{
      assert.equal(data.rows.length,382623);delivered=true
    })
  if(change)await assert.rejects(read(j,1))
  else await read(j,1)
  assert.equal(delivered,!change)
}
;(async()=>{
  for(const delta of [null,{jobId:'old'},{requestId:'old'},{digest:'wrong'},{proof:'wrong'},
    {mixedChunk:0},{count:4},{mixedHash:'0'.repeat(64)},{payload:Buffer.alloc(90000).toString('base64')}])
    await test(delta)
  console.log('mixed read: 5 chunks and 8 rejection cases passed')
})().catch(e=>{console.error(e);process.exitCode=1})
