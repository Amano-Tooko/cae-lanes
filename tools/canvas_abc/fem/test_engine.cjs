'use strict'
const fs=require('node:fs')
const assert=require('node:assert/strict')
const path=require('node:path')
const {review,analyse,grid}=require('./engine')
const out=path.resolve(__dirname,'../../../build/abc/fem')
const binary=fs.readFileSync(path.join(out,'plane.wasm'))
const moduleWasm=new WebAssembly.Module(binary)
assert.deepEqual(WebAssembly.Module.imports(moduleWasm),[])
const M=new WebAssembly.Instance(moduleWasm).exports
const vec=(i,n)=>new Float64Array(M.memory.buffer,M.address(i),n)
const eq=(x,y,tol=1e-9)=>assert.ok(Math.abs(x-y)<tol,JSON.stringify({x,y,tol}))

// Analytical biaxial patch: two straight-sided CPS6 triangles, no hole.
// Check every displacement and integration point (including shear), and reject inversions.
const E=210000,nu=.27,t=4
const X=[0,0, 3,0, 3,2, 0,2, 1.5,0, 3,1, 1.5,1, 1.5,2, 0,1]
const conn=new Uint32Array(M.memory.buffer,M.address(1),12)
conn.set([0,1,2,4,5,6, 0,2,3,6,7,8])
vec(0,18).set(X)
const F=vec(2,18);F.fill(0)
for(const [i,v] of [[1,1],[5,4],[2,1]])F[2*i]=10*2*t*v/6
for(const [i,v] of [[3,1],[7,4],[2,1]])F[2*i+1]=4*3*t*v/6
eq(M.solve(9,2,E,nu,t),6)
const U=vec(3,18),S=vec(5,18)
X.forEach((x,i)=>eq(U[i],x*(i%2?4-10*nu:10-4*nu)/E,1e-14))
S.forEach((s,i)=>eq(s,[10,4,0][i%3]))
new Uint32Array(M.memory.buffer,M.address(1),12).set([0,2,1,6,5,4])
assert(M.solve(9,2,E,nu,t)<0)
console.log('CPS6 biaxial patch and inverted element OK')
const p={length:100,width:100,diameter:10,thickness:5,traction:10,young:E,poisson:.3}
for(const args of [{diameter:0},{thickness:22},{length:20},{poisson:.5},{traction:NaN}])
  assert.throws(()=>grid({...p,...args},6))
assert.throws(()=>grid(p,36))
for(const [name,v] of [['square',p],['reference',{...p,length:300,diameter:20,thickness:1}]]){
  const result=[6,12,24,48].map(n=>analyse(M,v,n))
  const rows=result.map(r=>r.row),last=rows.at(-1)
  const checks=review(v,rows).checks
  assert.equal(checks.theory,name==='square'?null:true)
  assert(checks.mesh&&checks.edge&&checks.equilibrium)
  assert(!review(v,rows.slice(0,2)).checks.mesh)
  assert.throws(()=>review(v,rows.slice(1)))
  assert(!review(v,[...rows.slice(0,3),{...last,kt:last.kt*1.04}]).checks.mesh)
  assert(!review(v,[{...rows[0],balance:.002},...rows.slice(1)]).checks.equilibrium)
  const doubled=analyse(M,{...v,traction:20},12).row
  eq(doubled.kt,rows[1].kt);eq(doubled.maxU,2*rows[1].maxU)
  const elastic=analyse(M,{...v,young:E/2},12).row
  eq(elastic.kt,rows[1].kt);eq(elastic.maxU,2*rows[1].maxU)
  if(process.argv[2]){
    const dir=path.join(process.argv[2],name)
    const raw=JSON.parse(fs.readFileSync(path.join(dir,'report.json')))
    const errors=[]
    for(const [i,r] of result.entries()){
      const cc=raw.levels[i],g=JSON.parse(fs.readFileSync(path.join(dir,String(r.row.n),'mesh.json')))
      assert.equal(cc.arc,r.row.n);assert.equal(cc.nodes,r.row.nn);assert.equal(cc.elements,r.row.ne)
      r.xy.forEach((x,j)=>eq(x,g.xy[1+(j>>1)][j%2],1e-10))
      r.conn.forEach((node,j)=>assert.equal(node+1,g.tri[1+Math.floor(j/6)][j%6]))
      errors.push(Math.abs(r.row.kt/cc.ccx.kt_gross-1))
    }
    assert.equal(errors.every(x=>x<=.005),name==='reference')
    console.log(name,'exact connectivity, coordinates within 1e-10 mm, relative errors',errors)
  }
  console.log(name,rows.map(x=>x.kt),checks)
}
console.log('WASM_TEST_OK')
