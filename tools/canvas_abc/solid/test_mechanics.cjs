// Offline mechanics regression against an exact uniaxial solution and force reversal.
const assert=require('node:assert/strict')
const fs=require('node:fs')
const path=require('node:path')
const fe=require('./mechanics.js')
const wasm=fs.readFileSync(path.resolve(__dirname,'../../../build/abc/fem/band.wasm'))
const solver=new WebAssembly.Instance(new WebAssembly.Module(wasm)).exports
const p={v:[0,0,0,60,0,0,60,20,0,0,20,0,0,0,10,60,0,10,60,20,10,0,20,10],
 t:[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],
 fix:10,load:6,force:[2000,0,0],E:200000,nu:0,volume:12000}
const near=(a,b,tol=1.e-8)=>assert(Math.abs(a-b)<tol)
assert.throws(()=>fe.mesh({...p,load:10},5))
assert.throws(()=>fe.mesh({...p,load:4},5))
assert.throws(()=>fe.mesh({...p,t:p.t.slice(0,-3)},5))
for(const k of [5,8,12]){
  const m=fe.mesh(p,k)
  const r=fe.solve(solver,p,m)
  near(r.energy,3)
  near(r.reaction[0],-2000)
  r.U.forEach((u,i)=>near(fe.norm(fe.sub(u,[r.X[i][0]*.00005,0,0])),0,1e-12))
  for(const s of r.S)near(Math.hypot(s[0]-10,...s.slice(1)),0)
  for(const z of [5,4.125]){
    const cut=fe.section(r,z)
    let area=0
    for(const [a,b,c,i] of cut.tri){
      assert(r.T[i])
      const points=[a,b,c].map(j=>cut.X[j])
      assert(points.every(x=>x[2]<=z+1e-10))
      if(points.some(x=>Math.abs(x[2]-z)>1e-10))continue
      const [x,y]=points.slice(1).map(p=>fe.sub(p,points[0]))
      area+=Math.abs(x[0]*y[1]-y[0]*x[1])/2
    }
    near(area,1200)
    cut.U.forEach((u,i)=>near(u[0],cut.X[i][0]*.00005,1e-12))
  }
  const bend=force=>fe.solve(solver,{...p,nu:.3,force},m)
  const a=bend([0,20,10]),b=bend([0,-40,-20])
  near(b.energy,4*a.energy)
  near(fe.norm(fe.sum([b.tip,fe.mul(a.tip,2)])),0)
  assert(a.tip[1]>0&&a.tip[2]>0)
}
console.log('SOLID_WASM_OK axial patch, all nodes, IP stress, section area + interpolation, transverse force reversal, bad faces')
