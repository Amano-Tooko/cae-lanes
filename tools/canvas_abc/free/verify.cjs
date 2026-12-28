// Replay exports without trusting cached status, topology, units, fields or reactions.
'use strict'
const path=require('node:path'),fs=require('node:fs'),assert=require('node:assert/strict')
const F=require('./core.js')
const bytes=fs.readFileSync(path.resolve(__dirname,'../../../build/abc/fem/band.wasm'))
function same(a,b,k='data'){
  if(typeof b==='number'){
    if(!Number.isFinite(a)||Math.abs(a-b)>1e-10*Math.max(1,Math.abs(b)))throw Error('mismatch '+k)
  }else if(b!==null&&typeof b==='object'){
    assert.equal(Array.isArray(a),Array.isArray(b),k)
    if(Array.isArray(b))assert.equal(a.length,b.length,k)
    for(const key of Object.keys(b))same(a[key],b[key],k+'.'+key)
  }else assert.equal(a,b,k)
}
async function verify(file,offset=false,negatives=false){
  const data=JSON.parse(fs.readFileSync(file,'utf8'))
  if(data.revision!==undefined||data.units!==undefined){
    assert.equal(data.units,'mm N MPa')
    assert.equal(data.independent,'not-run')
    assert.ok(Number.isInteger(data.revision))
  }
  if(offset)assert.deepEqual(data.model,F.example('offset'))
  const expected=await F.run(bytes,data.model)
  same(data,expected)
  if(negatives){
    for(const change of [
      d=>d.results.pop(), d=>d.results[1].X[0][1]++,
      d=>d.results[3].stress[0][0]++,d=>d.results[0].reaction[0]++,
      d=>d.review.mesh=!d.review.mesh,d=>d.results[0].records[0].nodes.shift(),
      d=>delete d.results[2].checks,d=>d.results[1].tri[0].reverse()
    ]){
      const c=JSON.parse(JSON.stringify(data));change(c)
      assert.throws(()=>same(c,expected))
    }
    console.log('REJECTED 8 damaged exports')
  }
  console.log('MATCH',path.basename(file),data.results.map(r=>r.X.length),data.review.checks,data.review.mesh)
}
async function main(){
  const args=process.argv.slice(2),files=args.filter(a=>!a.startsWith('--'))
  if(!files.length)throw Error('Pass at least one export path')
  for(const file of files)await verify(file,args.includes('--offset'),args.includes('--negative'))
}
main().catch(e=>{console.error(e);process.exitCode=1})
