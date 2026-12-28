'use strict'
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const F=require('./core.js')
const bytes=fs.readFileSync(path.resolve(__dirname,'../../../build/abc/fem/band.wasm'))
const eq=(v,r,t=1e-5)=>assert.ok(Math.abs(v-r)<=t,v+' vs '+r)
const sumLeft=r=>r.reactions.reduce((s,a,i)=>s+(Math.abs(r.X[i][0])<1e-8?a[0]:0),0)
const add=(m,...args)=>m.bc.push(F.boundary(m,...args))
let rejected=0
function refuse(change,re){
  const m=F.example()
  change(m)
  assert.throws(()=>F.mapBC(m,F.mesh(m,20)),re)
  rejected++
}
async function main(){
  assert.deepEqual(WebAssembly.Module.imports(new WebAssembly.Module(bytes)),[])
  for(const name of ['strip','total','disp'])for(const t of [2,4]){
    const m=F.example(name);m.t=t
    const data=await F.run(bytes,m)
    assert.ok(data.review.mesh&&data.review.checks&&!data.review.diagnostic)
    for(const r of data.results){
      const stress=name==='total'?800/(40*t):10
      eq(r.probe[0],120*stress/m.E,1e-8);eq(sumLeft(r),-40*stress*t)
      eq(r.applied[0],name==='disp'?0:40*t*stress);eq(r.applied[2],-20*r.applied[0])
      for(const s of r.stress){eq(s[0],stress);eq(s[1],0);eq(s[2],0);eq(s[3],stress)}
    }
    const r=data.results.at(-1)
    console.log(name,t,r.probe[0],sumLeft(r))
  }
  // A stationary displacement probe must not be counted as a converged observation.
  const clamped=F.example('strip')
  clamped.watch=0
  const locked=await F.run(bytes,clamped)
  assert.ok(locked.review.checks&&locked.review.unobserved&&!locked.review.mesh)
  console.log('STATIONARY_PROBE_REJECTED')
  const m=F.example('offset')
  const baseline=await F.run(bytes,m)
  assert.equal(baseline.review.mesh,false)
  m.zone=[42,14,12]
  const refined=await F.run(bytes,m)
  for(const [i,r] of refined.results.entries()){
    assert.ok(r.X.length>baseline.results[i].X.length)
    for(const a of [baseline.results[i],r]){
      assert.ok(a.ok);eq(a.applied[0],360);eq(a.applied[2],-6120);eq(sumLeft(a),-360)
      eq(a.reaction[2],6120);eq(a.records[2].length,18)
      for(const j of a.records[2].nodes){eq(a.X[j][0],120);assert.ok(a.X[j][1]>=8&&a.X[j][1]<=26)}
      for(const h of m.holes)for(const x of a.X)assert.ok(F.dist(x,h)>=h[2]-1e-6)
    }
  }
  assert.throws(()=>F.review(refined.results.slice(1)),/完整/)
  for(const name of ['slope','arc','bracket']){
    const data=await F.run(bytes,F.example(name))
    assert.ok(data.review.checks)
    const a=data.results.at(-1).applied
    if(name==='arc'){eq(a[0],0);eq(a[1],-480)}
    if(name==='slope'){eq(a[0],-160);eq(a[1],-96)}
    console.log(name,a,data.review.mesh)
  }
  const multi=F.example()
  multi.bc.pop()
  add(multi,'total',['E0','E1'],300,-20)
  add(multi,'traction',['E1'],2,1,.25,.5,true)
  add(multi,'point',['V2'],20,50)
  multi.holes=[[50,16,5]]
  add(multi,'pressure',['H0'],3,0,0,.5)
  const superposed=await F.run(bytes,multi)
  assert.ok(superposed.review.checks)
  for(const r of superposed.results){
    eq(r.applied[0],360);eq(r.applied[1],110)
    eq(r.records[0].length,40);eq(r.records[2].length,160);eq(r.records[5].length,Math.PI*5)
  }
  const circle=F.base()
  circle.closed=true;circle.round=[0,0,50];circle.holes=[[8,9,6]]
  add(circle,'fix',['O'],0,0,.4,.6);add(circle,'pressure',['H0'],1)
  assert.ok((await F.run(bytes,circle)).review.checks)
  const high=F.example();high.bc[2].a=10000
  assert.ok((await F.run(bytes,high)).review.diagnostic)
  refuse(x=>x.closed=false,/闭合/)
  refuse(x=>x.pts.reverse().splice(1,2,[120,0],[120,40]),/自交/)
  refuse(x=>x.pts[2]=[20,0],/重叠/)
  refuse(x=>x.holes=[[10,10,5],[15,10,4]],/相交/)
  refuse(x=>x.holes=[[1,10,3]],/越界/)
  refuse(x=>x.bc.shift(),/欠约束/)
  refuse(x=>add(x,'dx',['V0'],.1),/冲突/)
  refuse(x=>x.pts.splice(1,1),/删除|变化/)
  refuse(x=>x.pts[2][0]++,/变化/)
  refuse(x=>x.bc[2].unit='N',/单位/)
  refuse(x=>x.bc[2].hi=0,/边段/)
  refuse(x=>x.bc[2].keys=[],/请选择/)
  refuse(x=>x.t=null,/厚度/)
  refuse(x=>x.nu=.5,/泊松/)
  refuse(x=>x.zone=[600,400,5],/加密/)
  refuse(x=>x.pts[2][2]=70,/弓高/)
  const G=F.mesh(m,48);G.map.E1.find(s=>s.u===.2).u+=.01
  assert.throws(()=>F.mapBC(m,G),/漂移/)
  const G2=F.mesh(m,48);G2.vertices[0]=G2.vertices[1]
  assert.throws(()=>F.mapBC(m,G2),/顶点漂移/)
  refuse(x=>{x.pts[2][2]=-12;x.holes=[[60,25,3.01]]},/越界/)
  console.log('DOMAIN_OK',rejected+3,'rejections')
}
main().catch(e=>{console.error(e);process.exitCode=1})
