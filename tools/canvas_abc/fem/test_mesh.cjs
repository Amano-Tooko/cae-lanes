// With a batch directory argument, additionally compare both independent CCX studies.
'use strict'
const fs=require('node:fs')
const path=require('node:path')
const assert=require('node:assert/strict')
const {grid,analyse,review}=require('./engine')
const binary=fs.readFileSync(path.resolve(__dirname,'../../../build/abc/fem/plane.wasm'))
const M=new WebAssembly.Instance(new WebAssembly.Module(binary)).exports
const near=(a,b,tol=1e-10)=>assert.ok(Math.abs(a-b)<tol,[a,b].join(' vs '))
const study=process.argv[2]
const reference={length:300,width:100,diameter:20,thickness:1,traction:10,young:210000,poisson:.3}
for(const val of [null,-1,3,.5,'1',true])assert.throws(()=>grid(reference,12,val))
for(const [name,p] of [['reference',reference],['square',{...reference,length:100,diameter:10,thickness:5}]]){
  for(const refine of [1,2]){
    const dir=study&&path.join(study,'ring-'+refine,name)
    const cc=dir&&JSON.parse(fs.readFileSync(path.join(dir,'report.json')))
    if(cc){
      assert.equal(cc.refine,refine)
      assert.deepEqual(cc.plate,p)
      assert.equal(cc.passed,name==='reference')
      if(name==='square')assert.equal(cc.checks.ccx_edge_strain,false)
    }
    const series=[],errors=[]
    for(const [i,n] of [6,12,24,48].entries()){
      const a=grid(p,n),b=grid(p,n,refine,true)
      const {row,xy,conn}=analyse(M,p,n,refine)
      assert.deepEqual(b.xy,xy)
      assert.deepEqual(b.conn,conn)
      assert.equal(row.nn,b.nn)
      assert.equal(row.ne,a.ne+2*n*b.extra)
      assert.ok(b.minJac>0&&b.first<a.first)
      assert.ok(b.load.every(v=>v===0))
      // The bore is curved, including midside nodes. No node outside the
      // split bands may move, and no orphan node may enter the solve.
      assert.equal(new Set(conn).size,row.nn)
      for(let s=0;s<=2*n;s++){
        const id=s*b.stride*2
        near(Math.hypot(xy[id],xy[id+1]),p.diameter/2)
        for(let j=2*b.extra;j<a.stride;j++){
          const v=2*(a.stride*s+j),w=2*(b.stride*s+j+2*b.extra)
          near(a.xy[v],xy[w]);near(a.xy[v+1],xy[w+1])
        }
      }
      near(row.reaction,-p.traction*p.thickness*p.width/2,1e-5)
      if(cc){
        const raw=JSON.parse(fs.readFileSync(path.join(dir,String(n),'mesh.json')))
        assert.equal(cc.levels[i].arc,n)
        near(b.minJac,raw.min_det,1e-9)
        xy.forEach((v,k)=>near(v,raw.xy[1+(k>>1)][k%2]))
        conn.forEach((v,k)=>assert.equal(v+1,raw.tri[1+Math.floor(k/6)][k%6]))
        errors.push(Math.abs(row.kt/cc.levels[i].ccx.kt_gross-1))
      }
      series.push(row)
    }
    const r=review(p,series),last=series.at(-1)
    assert.ok(r.complete&&r.checks.mesh&&r.checks.edge&&r.checks.equilibrium)
    assert.throws(()=>review(p,[{...series[0],refine:0},...series.slice(1)]))
    if(cc)assert.equal(errors.every(e=>e<=.005),name==='reference')
    console.log(name,refine,last.nn,last.ne,last.crownStress,last.bytes,'relative differences',errors)
  }
}
console.log('MESH_REFINEMENT_OK')
