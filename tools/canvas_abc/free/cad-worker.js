// Trusted code only. One short-lived worker per request, no filesystem or network access.
const MAX=150000
const check=(ok,why)=>{if(!ok)throw Error(why)}
function checked(vertices,indices){
  const v=new Float32Array(vertices),t=new Uint32Array(indices)
  check(t.length>=3&&!(t.length%3)&&t.length<=3*MAX,'三角片为空或超过 15 万片，请简化后重试。')
  check(!(v.length%3)&&v.length<=9*MAX&&v.every(x=>Number.isFinite(x)&&Math.abs(x)<1e6)&&t.every(i=>i<v.length/3),'文件坐标或索引不合法。')
  return {v,t}
}
function stl(buf){
  const data=new DataView(buf),xyz=[]
  const n=buf.byteLength>=84?data.getUint32(80,true):0
  if(n>0&&n*50+84===buf.byteLength){
    check(n<=MAX,'STL 超过 15 万片。')
    for(let j=0;j<n;j++)for(let k=0;k<9;k++)xyz.push(data.getFloat32(96+50*j+k*4,true))
  }else{
    const raw=new TextDecoder().decode(buf)
    check(/^\s*solid\b/i.test(raw)&&/\bendsolid\b/i.test(raw),'不完整的 STL。')
    let facets=0
    for(const s of raw.split(/\r?\n/)){
      const row=s.trim().split(/\s+/)
      if(row[0].toLowerCase()==='vertex'){
        check(row.length===4&&xyz.length<MAX*9,'STL 顶点有误或模型过大。')
        xyz.push(...row.slice(1).map(Number))
      }else if(row[0].toLowerCase()==='endfacet')facets++
    }
    check(facets*9===xyz.length,'STL 三角片不完整。')
  }
  return checked(xyz,Uint32Array.from({length:xyz.length/3},(_,i)=>i))
}
async function step(buf,wasmBinary){
  const occ=await occtimportjs({wasmBinary,locateFile:x=>x})
  const result=occ.ReadStepFile(new Uint8Array(buf),{linearUnit:'millimeter',linearDeflectionType:'bounding_box_ratio',linearDeflection:.001,angularDeflection:.35})
  check(result.success&&result.meshes?.length,'STEP 没有可读的三维表面。')
  const v=[],t=[]
  for(const m of result.meshes){
    const origin=v.length/3
    check(m.attributes.position.array.length+v.length<=9*MAX&&m.index.array.length+t.length<=3*MAX,'STEP 三角片过多。')
    for(const x of m.attributes.position.array)v.push(x)
    for(const i of m.index.array)t.push(i+origin)
  }
  return checked(v,t)
}
function bounds(v){
  const lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
  v.forEach((x,i)=>{const j=i%3;lo[j]=Math.min(lo[j],x);hi[j]=Math.max(hi[j],x)})
  const mm=hi.map((x,i)=>x-lo[i])
  check(Math.max(...mm)>1e-6,'模型退化。')
  return {mm,center:hi.map((x,i)=>(x+lo[i])/2)}
}
function primitive(M,s){
  const {kind:k,x,y,z,w,h,r,l}=s
  if(k==='lift')return M.extrude(s.outline,h)
  if(k==='spin'){
    const section=s.outline.map(a=>a.map(([u,v])=>[u-s.axis,v]))
    check(section.every(a=>a.every(q=>q[0]>=-1e-8)),'轮廓不能跨旋转轴。请减小轴 X。')
    check(section.reduce((n,q)=>n+q.length,0)<=640,'旋转轮廓过于复杂。')
    return M.revolve(section,96,s.angle)
  }
  if(k==='box')return M.cube([l,w,h]).translate(x-l/2,y-w/2,z)
  if(k==='cyl')return M.cylinder(h,r,r,96).translate(x,y,z)
  if(k==='ball')return M.sphere(r,64).translate(x,y,z+r)
  if(k==='hole'){
    const [a,b,c]=s.normal
    const angle=Math.acos(Math.max(-1,Math.min(1,c)))*180/Math.PI
    return M.cylinder(s.depth,r,r,96,true).rotate(0,angle,0).rotate(0,0,Math.atan2(b,a)*180/Math.PI).translate(x,y,z)
  }
  throw Error('未知建模操作。')
}
async function build(req){
  const mod=await Module({wasmBinary:req.wasm,locateFile:x=>x});mod.setup()
  const M=mod.Manifold
  let base=req.input,shape=null
  if(req.file){
    base=req.type==='stl'?stl(req.file):await step(req.file,req.occ)
  }
  if(base){
    const {v,t}=checked(base.v,base.t)
    try{
      const c=new mod.Mesh({numProp:3,vertProperties:v,triVerts:t})
      shape=new M(c.merge())
      check(shape.status()==='NoError'&&shape.volume()>0,'开口或方向不一致。')
    }catch{
      check(!req.ops.length,'开放曲面或非流形模型仅支持查看。')
      return {v,t,...bounds(v),input:base,volume:null}
    }
  }
  for(const op of req.ops){
    let feature=op
    if(shape&&op.kind==='hole'){
      // Earlier features can be resized. Recompute the tool length on every rebuild.
      const {min,max}=shape.boundingBox()
      const reach=Math.hypot(...[op.x,op.y,op.z].map((x,i)=>Math.max(Math.abs(min[i]-x),Math.abs(max[i]-x))))
      feature={...op,depth:Math.max(op.depth,2.1*reach)}
    }
    const body=primitive(M,feature)
    check(body.status()==='NoError'&&body.volume()>0,'形体构建失败，请检查轮廓和尺寸。')
    if(!shape)shape=body
    else{
      const before=shape.volume()
      shape=op.mode==='cut'?shape.subtract(body):op.mode==='common'?shape.intersect(body):shape.add(body)
      check(shape.status()==='NoError'&&shape.numTri()<=MAX&&shape.volume()>0,'运算后为空、几何无效或面数超限。')
      if(op.mode==='cut')check(shape.volume()<before-1e-10,'切除体未穿过原模型。')
    }
  }
  check(shape&&shape.numTri()<=MAX,'请选择模型，或减少建模特征。')
  const mesh=shape.getMesh()
  const {v,t}=checked(mesh.vertProperties,mesh.triVerts)
  const volume=shape.volume()
  check(Number.isFinite(volume)&&volume>0,'无法验证实体体积。')
  return {v,t,...bounds(v),volume,input:base}
}
self.onmessage=async e=>{
  try{postMessage({ok:await build(e.data)})}
  catch(err){postMessage({error:err.message||'几何内核未能读取模型。'})}
}
