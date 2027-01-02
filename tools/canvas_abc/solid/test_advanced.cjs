const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const fe=require('./advanced.js')
const root=path.resolve(__dirname,'../../../build/abc')
const M=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(path.join(root,'fem/band.wasm')))).exports
const bar={v:[0,0,0,60,0,0,60,20,0,0,20,0,0,0,10,60,0,10,60,20,10,0,20,10],
 t:[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],
 E:200000,nu:0,volume:12000,rho:7850}
const left={part:0,face:5,kind:'fix',v:[0,0,0]}
const load={part:0,face:3,kind:'force',v:[2000,0,0]}
const joint={kind:'contact',a:3,b:5,gap:0,offset:[0,0]}
const push={part:1,face:3,kind:'pressure',v:[10,0,0]}
const guide=['uy','uz'].map(kind=>({...push,kind,v:[0,0,0]}))
const pair={analysis:'static',bodies:[bar,bar],joint,conditions:[left,...guide,push]}
const check=(a,b,t=1e-7)=>assert(Math.abs(a-b)<t, a+' vs '+b)
function run(name,p,verify){
  console.time(name)
  const fields=[5,8,12].map(k=>fe.solve(M,p,k))
  const verdict=fe.assessment(p,fields)
  for(const r of fields)verify(r)
  if(process.env.MECH_OUT)fs.writeFileSync(path.join(process.env.MECH_OUT,name+'.json'),JSON.stringify({p,fields,verdict}))
  console.timeEnd(name)
  console.log(name,fields.map(r=>r.modes?r.modes.map(v=>v.hz.toFixed(2)):[r.energy,r.joint?.normal]),JSON.stringify(verdict))
  return fields
}
const press=run('press',pair,r=>{check(r.joint.normal,2000);check(r.probes[0][0],-.006);check(r.energy,6);check(r.reaction[0],2000)})
run('gap',{...pair,joint:{...joint,gap:.001}},r=>{check(r.probes[0][0],-.007);check(r.energy,6)})
run('bond',{...pair,joint:{...joint,kind:'bond'},conditions:[left,{...load,part:1}]},r=>{check(r.joint.normal,-2000);check(r.probes[0][0],.006)})
const modal={analysis:'modal',bodies:[bar],conditions:[left]}
const cantilever=run('modal',modal,r=>assert(r.modes.every(e=>e.residual<1e-6)))
assert(!fe.assessment(modal,cantilever).ok)
assert(fe.assessment(pair,press).ok)
const move=v=>({...push,kind:'ux',v:[v,0,0]})
const opening={...pair,conditions:[left,...guide,move(.001)]}
const opened=run('open',opening,r=>{
  assert(r.zeroWork&&r.joint.closed===0)
  for(const q of r.joint.contact){check(q.gap,.001);check(q.normal,0)}
})
assert(!fe.assessment(opening,opened).ok)
const displaced={...pair,conditions:[left,...guide,move(-.006)]}
run('movement',displaced,r=>{check(r.joint.normal,2000);check(r.energy,6)})
run('mixed',{...pair,bodies:[bar,{...bar,E:100000}]},r=>{
  check(r.probes[0][0],-.009);check(r.energy,9);check(r.joint.normal,2000)
})
const partial={...pair,conditions:[...pair.conditions,{...load,part:1,face:2,v:[0,400,0]}]}
const split=run('partial',partial,r=>{
  const j=r.joint
  check(j.normal,2000)
  assert(j.closed>0&&j.closed<j.contact.length)
  assert(j.contact.some(q=>q.gap>1e-5))
  assert(j.contact.every(q=>q.gap>=-1e-9&&q.normal>=-1e-7&&Math.abs(q.gap*q.normal)<1e-9))
})
assert(!fe.assessment(partial,split).ok)
const rigid={...modal,bodies:[bar,bar],joint:{...joint,kind:'bond'}}
run('tied-mode',rigid,r=>assert(r.modes[0].hz<cantilever[2].modes[0].hz))
const reject=(p,re)=>assert.throws(()=>fe.solve(M,p,5),re)
reject({...modal,bodies:[{...bar,rho:null}]},/密度/)
reject({...modal,conditions:[left,load]},/静力载荷/)
reject({...pair,analysis:'modal'},/接触预应力/)
reject({...pair,joint:{...joint,gap:-.001}},/初始穿透/)
reject({...pair,joint:{...joint,offset:[2,0]}},/完全落在/)
reject({...pair,conditions:[left,push]},/刚体运动/)
reject({...pair,conditions:[left,...guide,{...load,part:1}]},/刚体运动/)
reject({...pair,conditions:[...pair.conditions,{...left,kind:'ux',v:[.5,0,0]}]},/矛盾/)
assert.throws(()=>fe.assessment(pair,press.slice(1)),/级数不完整/)
const damaged=structuredClone(cantilever)
damaged[1].modes[0].U.pop()
assert.throws(()=>fe.assessment(modal,damaged),/振型复核失败/)
const bad=structuredClone(press)
bad[2].joint.contact[0].pressure*=2
assert.throws(()=>fe.assessment(pair,bad),/接触状态复核失败/)
const shifted=structuredClone(cantilever)
shifted[2].modes[0].hz*=1.01
assert.throws(()=>fe.assessment(modal,shifted),/场数据/)
const forged=structuredClone(press)
forged[0].S[0][2]=1
assert.throws(()=>fe.assessment(pair,forged),/场数据/)
assert.throws(()=>fe.solve(M,pair,5,[null,null]),/体网格/)
console.log('MECH_KERNEL_OK')
