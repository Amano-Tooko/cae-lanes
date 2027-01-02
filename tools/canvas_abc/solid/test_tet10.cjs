// Synthetic uniform traction and transverse shear on the same discretization.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const fe=require('./advanced.js'),tet=require('./tet10.js'),base=require('./mechanics.js')
const root=path.resolve(__dirname,'../../../build')
const M=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(path.join(root,'abc/fem/band.wasm')))).exports
const bar={v:[0,0,0,60,0,0,60,20,0,0,20,0,0,0,10,60,0,10,60,20,10,0,20,10],
  t:[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],
  E:200000,nu:0,volume:12000}
const left={part:0,face:5,kind:'fix',v:[0,0,0]}
function study(b,v,kind='force'){
  return {analysis:'static',element:'TET10',bodies:[b],conditions:[left,{part:0,face:3,kind,v}]}
}
const close=(a,b,t=1e-8)=>assert(Math.abs(a-b)<t,a+' vs '+b)
function solve(p){
  const a=[5,8,12].map(k=>{
    const start=performance.now(),r=fe.solve(M,p,k)
    r.resources.solveMs=performance.now()-start
    return r
  })
  assert(fe.assessment(p,a).ok)
  return a
}
const axial=study(bar,[2000,0,0])
const flex=study({...bar,nu:.3},[0,0,-100])
for(const r of solve(axial)){
  r.X.forEach(([x],i)=>close(r.U[i][0],x*.003/60))
  for(const q of r.S)close(q[0],10)
  close(r.reaction[0],-2000);close(r.energy,3)
}
for(const [kind,v,tip] of [['pressure',10,-.003],['ux',.003,.003]]){
  const r=fe.solve(M,study(bar,[v,0,0],kind),5)
  close(r.probes[0][0],tip);close(r.energy,3)
}
const a=solve(flex),r=a[2]
assert.equal(r.X.length,1125)
assert.equal(r.resources.free,3240)
assert.equal(r.T.length,576)
for(const f of a){
  close(f.reaction[2],100)
  close(f.reactionMoment[1],-6000,1e-5)
  close(f.energy,-50*f.probes[0][2])
  assert(f.S.some((q,i)=>i%4&&Math.abs(q[0]-f.S[i-1][0])>.01))
  const m=fe.prepare(flex,f.level)
  assert(!m.F.slice(0,f.corners*3).some(x=>x!==0))
  for(const z of [null,4.82]){
    const v=tet.surface(f,z,base)
    assert(v.tri.length>0&&v.stress.every(q=>q.every(Number.isFinite)))
    for(const [i,,,k] of v.tri){
      if(z!==null)assert(v.X[i][2]<=z+1e-10)
      else for(const d of [0,1,2])close(v.U[i][d],f.U[f.T[k].find(j=>base.norm(base.sub(v.X[i],f.X[j]))<1e-10)][d])
    }
  }
  console.log(f.level,f.probes[0][2],f.reaction[2],f.reactionMoment[1],f.energy,JSON.stringify(f.resources))
}
// Manufactured polynomial sampled at a cut not aligned with the original nodes.
const polynomial=([x,y,z])=>[z*z,x*y,x*z]
const slice=tet.surface({...r,U:r.X.map(polynomial)},4.82,base)
assert(slice.X.some(x=>Math.abs(x[2]-4.82)<1e-12))
for(let i=r.X.length;i<slice.X.length;i++)
  polynomial(slice.X[i]).forEach((v,d)=>close(slice.U[i][d],v))
const linear=fe.solve(M,{...flex,element:'TET4'},24)
const locations=b=>b.X.map(x=>x.join('/')).sort()
assert.deepEqual(locations(r),locations(linear))
const rev=fe.solve(M,study(flex.bodies[0],[0,0,100]),12)
r.U.forEach((u,i)=>u.forEach((v,j)=>close(v,-rev.U[i][j])))
const other=fe.solve(M,study({...bar,E:100000,nu:.3,v:bar.v.map(x=>2*x),volume:96000},[0,0,-100]),12)
close(other.probes[0][2],r.probes[0][2])
const nearly=study({...bar,nu:.45},[0,0,-100])
const difficult=fe.assessment(nearly,[5,8,12].map(k=>fe.solve(M,nearly,k)))
assert(!difficult.ok&&difficult.changes.every(c=>c.energy>.02&&c.displacement>.02))
console.log('DIAGNOSTIC',JSON.stringify(difficult))
const grid=base.mesh({...bar,advanced:true},5)
;[grid.T[0][0],grid.T[0][1]]=[grid.T[0][1],grid.T[0][0]]
assert.throws(()=>fe.solve(M,flex,5,[grid]),/负体积/)
for(const opt of [{analysis:'modal'},{bodies:[bar,bar]},{joint:{}},{geometryOrder:2},{element:'TET11'},
  {conditions:[{...left,kind:'ux'},flex.conditions[1]]}]){
  assert.throws(()=>fe.solve(M,{...flex,...opt},5),/单件|曲边|单元类型|刚体|奇异/)
}
assert.throws(()=>fe.solve(M,flex,24),/2500/)
for(const damage of [f=>f.S.pop(),f=>f.S[3][2]+=1,f=>f.X[f.corners][0]+=1,f=>f.T[1].pop(),
  f=>f.reactionMoment[1]+=2,f=>f.probes[0][2]*=.9,f=>delete f.resources]){
  const x=structuredClone(a)
  damage(x[2])
  assert.throws(()=>fe.assessment(flex,x))
}
assert.throws(()=>fe.assessment(axial,a))
const verd=fe.assessment(flex,a)
const report={verdict:verd,TET4:linear.probes[0][2],TET10:r.probes[0][2],nodePeakKiB:process.resourceUsage().maxRSS}
fs.mkdirSync(path.join(root,'tet-qa'),{recursive:true})
fs.writeFileSync(path.join(root,'tet-qa/node.json'),JSON.stringify(report))
console.log('TET10_KERNEL_OK',JSON.stringify(report))
