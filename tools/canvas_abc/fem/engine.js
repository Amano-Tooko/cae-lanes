// No network or DOM dependencies. Shared by the mobile document, desktop worker and tests.
const levels=[6,12,24,48]
function validate(p,geometryOnly=false) {
  const limits={length:[20,1200],width:[20,500],diameter:[1,250],thickness:[.1,25],
    young:[1000,500000],poisson:[0,.48],traction:[.01,500]}
  for(const [k,[a,b]] of Object.entries(limits)){
    if(geometryOnly&&!['length','width','diameter'].includes(k))continue
    if(!Number.isFinite(p[k])||p[k]<a||p[k]>b)throw Error('请检查尺寸、材料或载荷的输入范围。')
  }
  if(p.length<p.width || p.length>4*p.width)throw Error('本例需要 1 ≤ 长宽比 ≤ 4。')
  if(p.diameter<.05*p.width||p.diameter>.5*p.width)throw Error('孔径应为板宽的 5% 至 50%。')
  if(geometryOnly)return
  if(p.thickness>.1*p.width)throw Error('板厚超过板宽的 10%，请改用三维模型。')
  if(p.traction/p.young>.001)throw Error('名义应变过大，不适合本线弹性小变形演示。')
}
// Symmetric bias toward the two axes. Radial grading resolves the near-hole stress gradient.
const phi=a=>a-.11*Math.sin(4*a)
// Bisect only the first radial bands. Original outer nodes stay fixed.
function grid(p,n,refine=0,geometryOnly=false){
  validate(p,geometryOnly)
  if(![0,1,2].includes(refine))throw Error('未知孔边加密方式。')
  if(!levels.includes(n))throw Error('网格等级无效')
  const base=Math.round(.75*n),extra=Math.ceil(n*refine/8),m=base+extra, stride=2*m+1, nn=stride*(2*n+1), ne=2*n*m
  const xy=new Float64Array(nn*2), conn=new Uint32Array(ne*6), load=new Float64Array(nn*2)
  const R=p.diameter/2, L=p.length/2,W=p.width/2
  const id=(i,j)=>i*stride+j
  const grade=k=>(Math.pow(3*W/R,k/base)-1)/(3*W/R-1)
  const radial=Array.from({length:m+1},(_,k)=>k>=2*extra?grade(k-extra):
    k%2?(grade((k-1)/2)+grade((k+1)/2))/2:grade(k/2))
  for(let i=0;i<=2*n;i+=2){
    const a=phi(Math.PI*i/(4*n)), c=Math.cos(a),s=Math.sin(a), h=Math.max(c,s)
    for(let j=0;j<=2*m;j+=2){
      const t=radial[j/2]
      const k=2*id(i,j)
      xy[k]=i===2*n?0:c*(R*(1-t)+t*(W+(L-W)*t)/h)
      xy[k+1]=i===0?0:s*(R*(1-t)+t*W/h)
    }
  }
  function mid(a,b,k){
    xy[2*k]=(xy[2*a]+xy[2*b])/2
    xy[2*k+1]=(xy[2*a+1]+xy[2*b+1])/2
  }
  let e=0
  for(let i=0;i<2*n;i+=2) {
    for(let j=0;j<2*m;j+=2) {
      const a=id(i,j), b=a+2, c=id(i+2,j+2), d=c-2
      const ab=a+1,bc=b+stride,cd=c-1,da=a+stride,ac=da+1
      mid(a,b,ab); mid(b,c,bc); mid(c,d,cd); mid(d,a,da); mid(a,c,ac)
      if(!j){
        const angle=phi(Math.PI*(i+1)/(4*n))
        xy[2*da]=R*Math.cos(angle)
        xy[2*da+1]=R*Math.sin(angle)
      }
      conn.set([a,b,c,ab,bc,ac,a,c,d,ac,cd,da],e)
      e+=12
      if(!geometryOnly&&j===2*m-2 && i<n){
        const force=p.traction*p.thickness*(xy[2*c+1]-xy[2*b+1])/6
        load[2*b]+=force;load[2*bc]+=4*force;load[2*c]+=force
      }
    }
  }
  // With at most one curved side per triangle, the mapping determinant is
  // affine. Test all vertices, including the one opposite that side.
  let minJac=Infinity
  for(let i=0;i<conn.length;i+=6){
    const a=2*conn[i],b=2*conn[i+1],c=2*conn[i+2],ac=2*conn[i+5]
    const x=xy[b]-xy[a],y=xy[b+1]-xy[a+1],u=xy[c]-xy[a],v=xy[c+1]-xy[a+1]
    const dx=4*(xy[ac]-(xy[a]+xy[c])/2),dy=4*(xy[ac+1]-(xy[a+1]+xy[c+1])/2)
    minJac=Math.min(minJac,x*v-u*y,x*(v+dy)-(u+dx)*y,(x-dx)*(v-dy)-(y-dy)*(u-dx))
  }
  if(!(minJac>0))throw Error('曲边单元出现翻转，请降低局部加密范围或增加孔弧分段。')
  return {n,base,extra,refine,minJac,first:xy[4]-xy[0],m,stride,nn,ne,xy,conn,load,crown:id(2*n,0)}
}
function analyse(wasm,p,n,refine=0){
  const start=performance.now()
  const {nn,ne,xy,conn,load,crown,stride,minJac,extra,first}=grid(p,n,refine)
  const f64=(i,size)=>new Float64Array(wasm.memory.buffer,wasm.address(i),size)
  f64(0,2*nn).set(xy)
  new Uint32Array(wasm.memory.buffer,wasm.address(1),conn.length).set(conn)
  f64(2,2*nn).set(load)
  const det=wasm.solve(nn,ne,p.young,p.poisson,p.thickness)
  if(!(det>0))throw Error('求解失败，网格或刚度矩阵无效 · '+det)
  const u=f64(3,2*nn).slice(), ip=f64(5,9*ne).slice(), internal=f64(4,2*nn)
  const stress=new Float64Array(nn*3), count=new Uint16Array(nn)
  const fields=new Float64Array(nn*7)
  for(let e=0;e<ne;e++){
    for(let j=0;j<6;j++){
      const k=conn[6*e+j]
      count[k]++
      for(let a=0;a<3;a++){
        const index=9*e+a, mean=(ip[index]+ip[index+3]+ip[index+6])/3
        const s=ip[index+3*(j%3)]
        stress[3*k+a]+=(j<3 ? 2*s : s+ip[index+3*((j+1)%3)])-mean
      }
    }
  }
  let applied=0,reaction=0,clamp=0,residual=0,maxU=0,work=0
  for(let k=0;k<nn;k++){
    for(let c=0;c<3;c++)stress[3*k+c]/=count[k]
    const sx=stress[3*k], sy=stress[3*k+1], tau=stress[3*k+2]
    const vm=Math.sqrt(sx*sx+sy*sy-sx*sy+3*tau*tau)
    const amp=Math.hypot(u[k*2],u[k*2+1])
    maxU=Math.max(maxU,amp)
    fields.set([vm,sx,sy,tau,amp,u[2*k],u[2*k+1]],7*k)
    applied+=load[2*k]
    if(Math.abs(xy[2*k])<1e-7)reaction+=internal[2*k]
    for(const d of [2*k,2*k+1]){
      work+=load[d]*u[d]
      if(Math.abs(xy[d])<1e-7)clamp=Math.max(clamp,Math.abs(u[d]))
      else residual=Math.max(residual,Math.abs(internal[d]-load[d]))
    }
  }
  const force=p.traction*p.thickness*p.width/2
  const tangent=a=>-3*a[2*crown]+4*a[2*(crown-stride)]-a[2*(crown-2*stride)]
  const edge=p.young*tangent(u)/tangent(xy)
  const crownStress=stress[3*crown], kt=crownStress/p.traction
  const q=p.diameter/p.width, ref=(3-3.14*q+3.667*q*q-1.527*q*q*q)/(1-q)
  const row={n,nn,ne,refine,extra,first,minJac,kt,net:kt*(1-q),edge,crownStress,force,reaction,clamp,
    balance:Math.abs(reaction/force+1),residual:residual/force,energy:work/2,maxU,
    ref,refError:Math.abs(kt/ref-1),edgeError:Math.abs(crownStress/edge-1),
    minGaussJac:det,ms:performance.now()-start,bytes:wasm.memory.buffer.byteLength}
  if(Math.abs(applied/force-1)>1e-9 || !(work>0 && kt>0) ||
      !Object.values(row).every(Number.isFinite)||!fields.every(Number.isFinite)||!ip.every(Number.isFinite))
    throw Error('结果不完整或无效。')
  if(p.length<2*p.width)row.ref=row.refError=null
  return {row,xy,conn,ip,fields,crown}
}

function review(p,rows) {
  if(!rows.length||rows.length>levels.length||rows.some((r,i)=>r.n!==levels[i]||r.refine!==rows[0].refine))throw Error('网格序列不完整。')
  const last=rows.at(-1)
  const changes=rows.map((r,i)=>i?Math.abs(rows[i-1].kt/r.kt-1):null)
  const eligible=p.length/p.width>=2
  const checks={
    equilibrium:rows.every(r=>r.balance<.001&&r.clamp<1e-8&&r.residual<1e-8&&r.minGaussJac>0),
    edge:last.edgeError<=.005,
    mesh:changes.length>=3&&changes.slice(-2).every(x=>x<=.003),
    theory:eligible ? last.refError<=.015 && (p.diameter/p.width>.05 || Math.abs(last.kt/3-1)<=.01) : null
  }
  return {changes,checks,complete:rows.length===levels.length}
}
async function run(bytes,p,progress,refine=0){
  const {instance}=await WebAssembly.instantiate(bytes,{})
  // The WASM kernel grows its own band storage before factorization.
  // Acquire output views after solve, since growth detaches prior buffers.
  const rows=[]
  for(const n of levels){
    const field=analyse(instance.exports,p,n,refine)
    rows.push(field.row)
    progress(field,review(p,rows))
  }
}
if(typeof module!=='undefined')module.exports={grid,analyse,review,run}
