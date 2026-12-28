// Full-domain plane stress. Coordinates in mm, forces N, stresses MPa.
const FEA=(()=>{
'use strict'
const fail=m=>{throw Error(m)}
const requireThat=(v,m)=>{if(!v)fail(m)}
const pi=Math.PI,tau=pi*2,levels=[12,20,32,48],eps=1e-7
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1],sub=(a,b)=>[a[0]-b[0],a[1]-b[1]]
const cross=(a,b)=>a[0]*b[1]-a[1]*b[0],mag=a=>Math.hypot(a[0],a[1])
const dist=(a,b)=>mag(sub(a,b)),mix=(a,b,f)=>[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f]
const orient=(a,b,c)=>cross(sub(b,a),sub(c,a))
function segment(p,a,b){
  const v=sub(b,a)
  return dist(p,mix(a,b,Math.min(1,Math.max(0,dot(sub(p,a),v)/(dot(v,v)||1)))))
}
function intersects(a,b,c,d){
  if(Math.min(segment(a,c,d),segment(b,c,d),segment(c,a,b),segment(d,a,b))<eps)return true
  return orient(a,b,c)*orient(a,b,d)<0&&orient(c,d,a)*orient(c,d,b)<0
}
function inside(p,poly){
  let yes=false
  for(let i=0,j=poly.length-1;i<poly.length;j=i++){
    const a=poly[i],b=poly[j]
    if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<a[0]+(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1]))yes=!yes
  }
  return yes
}
function arc(key,o,r,angle,sweep){
  const at=t=>[o[0]+r*Math.cos(angle+sweep*t),o[1]+r*Math.sin(angle+sweep*t)]
  return {key,o,r,sweep,at,len:r*Math.abs(sweep),tangent:t=>{
    const a=angle+sweep*t,k=Math.sign(sweep)
    return [-k*Math.sin(a),k*Math.cos(a)]
  }}
}
function edges(m){
  const out=[],P=m.pts
  if(m.round)out.push(arc('O',m.round,m.round[2],0,tau))
  else for(let i=0;i<(m.closed?P.length:P.length-1);i++){
    const a=P[i],b=P[(i+1)%P.length],d=dist(a,b),s=a[2]||0,key='E'+i
    requireThat(d>eps,key+' 两端重合，请移动或删除顶点。')
    const v=[(b[0]-a[0])/d,(b[1]-a[1])/d]
    if(Math.abs(s)<eps)out.push({key,len:d,at:t=>mix(a,b,t),tangent:()=>v})
    else{
      requireThat(Math.abs(s)<=d/2+eps,key+' 弓高超出半圆，请分段绘制。')
      const r=d*d/(8*s)+s/2,c=mix(a,b,.5),o=[c[0]-v[1]*(r-s),c[1]+v[0]*(r-s)]
      out.push(arc(key,o,Math.abs(r),Math.atan2(a[1]-o[1],a[0]-o[0]),4*Math.atan(2*s/d)))
    }
  }
  for(let i=0;i<m.holes.length;i++)out.push(arc('H'+i,m.holes[i],m.holes[i][2],0,tau))
  return out
}
function count(e){return e.r?Math.max(3,Math.ceil(72*Math.abs(e.sweep)/tau)):1}
const sample=(e,n=count(e))=>Array.from({length:n},(_,i)=>e.at(i/n))
// A chord-only test misses near-tangencies in a concave arc. Check the
// supporting line/circle analytically and filter candidates to the actual arc.
function onCurve(e,p){
  if(!e.r)return segment(p,e.at(0),e.at(1))<eps
  if(Math.abs(dist(p,e.o)-e.r)>eps)return false
  if(Math.abs(e.sweep)===tau||[0,1].some(t=>dist(p,e.at(t))<eps))return true
  const a=sub(e.at(0),e.o),b=sub(p,e.o)
  return (Math.sign(e.sweep)*Math.atan2(cross(a,b),dot(a,b))+tau)%tau<Math.abs(e.sweep)
}
function curvedContact(a,b,adjacent){
  if(!a.r)return curvedContact(b,a,adjacent)
  const test=p=>onCurve(a,p)&&onCurve(b,p)&&!(adjacent&&[0,1].some(t=>dist(a.at(t),p)<eps)
    &&[0,1].some(t=>dist(b.at(t),p)<eps))
  const p=b.r?b.o:b.at(0),v=b.r?sub(b.o,a.o):sub(b.at(1),p),d=mag(v)
  if(b.r&&d<eps)return Math.abs(b.r-a.r)<eps&&[0,.5,1].some(t=>test(a.at(t))||test(b.at(t)))
  const n=v.map(x=>x/d)
  const h=b.r?(a.r*a.r-b.r*b.r+d*d)/(2*d):dot(sub(a.o,p),n)
  const o=b.r?a.o:p,c=[o[0]+h*n[0],o[1]+h*n[1]]
  const r2=a.r*a.r-dot(sub(c,a.o),sub(c,a.o))
  if(r2< -eps*Math.max(a.r,1))return false
  const axis=b.r?[-n[1],n[0]]:n
  return [-1,1].some(sign=>test(c.map((x,j)=>x+sign*axis[j]*Math.sqrt(Math.max(0,r2)))))
}
function geometry(m){
  requireThat(m.closed&&(m.round||m.pts.length>=3),'外轮廓未闭合。请至少画三点后点「闭合」。')
  requireThat(!(m.round&&m.pts.length)&&m.pts.length<=80&&m.holes.length<=12,'仅支持单一外轮廓、80 个顶点及 12 个圆孔。')
  for(const a of [...m.pts,...m.holes,...(m.round?[m.round]:[])]){
    requireThat(a.length>=2&&a.length<=3&&a.every(v=>Number.isFinite(v)&&Math.abs(v)<=5000),'坐标须为有效毫米数，范围 ±5000。')
  }
  for(const r of [...m.holes,...(m.round?[m.round]:[])])requireThat(r[2]>.05,'圆半径应大于 0.05 mm。')
  const list=edges(m),outer=list.filter(e=>e.key[0]!=='H'),poly=[],ids=[]
  for(const e of outer)for(const v of sample(e)){poly.push(v);ids.push(e.key)}
  for(let i=0;i<outer.length;i++)for(let j=i+1;j<outer.length;j++){
    const a=outer[i],b=outer[j]
    if(a.r||b.r)requireThat(!curvedContact(a,b,j===i+1||j-i===outer.length-1),a.key+' 与 '+b.key+' 相交或重叠。')
  }
  const size=poly.length
  requireThat(size<=1400,'曲线太多，请简化轮廓。')
  let area=0
  for(let i=0;i<size;i++){
    const a=poly[i],b=poly[(i+1)%size],c=poly[(i+2)%size]
    area+=cross(a,b)/2
    requireThat(segment(c,a,b)>eps&&segment(a,b,c)>eps,ids[i]+' 附近存在重叠或折返。')
    for(let j=i+2;j<size;j++)if(!(i===0&&j===size-1))
      requireThat(!intersects(a,b,poly[j],poly[(j+1)%size]),ids[i]+' 与 '+ids[j]+' 自交或重叠。')
  }
  requireThat(Math.abs(area)>eps,'外轮廓没有面积。')
  for(const [i,h] of m.holes.entries()){
    const wall=list[outer.length+i]
    requireThat(outer.every(e=>!e.r||!curvedContact(wall,e,false))&&inside(h,poly)&&poly.every((p,j)=>segment(h,p,poly[(j+1)%size])>h[2]+eps),'孔 H'+i+' 越界或与外轮廓相切。')
    for(let j=0;j<i;j++)requireThat(dist(h,m.holes[j])>h[2]+m.holes[j][2]+eps,'孔 H'+i+' 与 H'+j+' 相交、相切或重叠。')
  }
  for(const e of list){
    e.side=e.key[0]==='H'?-1:Math.sign(area)
    e.normal=t=>{const [x,y]=e.tangent(t);return [y*e.side,-x*e.side]}
  }
  const box=[0,1].map(i=>Math.min(...poly.map(p=>p[i]))).concat([0,1].map(i=>Math.max(...poly.map(p=>p[i]))))
  const span=Math.max(box[2]-box[0],box[3]-box[1])
  requireThat(span>=1,'零件过小，最小跨度 1 mm。')
  return {list,box,span,area,poly}
}
const kinds={fix:'固定',ux:'约束 Ux',uy:'约束 Uy',roller:'法向滑移',dx:'给定 Ux',dy:'给定 Uy',point:'点力',line:'线载荷',traction:'面力',pressure:'法向压力',total:'分配总力'}
const units={fix:'mm',ux:'mm',uy:'mm',roller:'mm',dx:'mm',dy:'mm',point:'N',line:'N/mm',traction:'MPa',pressure:'MPa',total:'N'}
const support=k=>['fix','ux','uy','roller','dx','dy'].includes(k)
function stamp(m,keys){
  return JSON.stringify(keys.map(k=>{
    const i=Number(k.slice(1))
    if(k==='O')return m.round
    if(k[0]==='V')return m.pts[i]?.slice(0,2)
    if(k[0]==='H')return m.holes[i]
    return [m.pts[i],m.pts[(i+1)%m.pts.length]?.slice(0,2)]
  }))
}
function boundary(m,type,keys,a=0,b=0,lo=0,hi=1,local=false){
  return {type,keys,a,b,lo,hi,local,unit:units[type],stamp:stamp(m,keys)}
}
function validateBC(m,g,bc,index){
  const {keys,type,lo,hi,a,b,unit,local}=bc,tag='条件 '+(index+1)+' · '
  requireThat(Object.hasOwn(kinds,type)&&unit===units[type]&&typeof local==='boolean',tag+'类型或单位无效。')
  requireThat([a,b,lo,hi].every(x=>Number.isFinite(x)&&Math.abs(x)<=1e8)&&lo>=0&&hi<=1&&hi-lo>=.001,tag+'边段起止或数值无效。')
  requireThat(Array.isArray(keys)&&keys.length&&new Set(keys).size===keys.length,tag+'请选择有效且不重复的对象。')
  requireThat(!local||['line','traction'].includes(type),tag+'局部方向仅适用于线载荷与面力。')
  for(const key of keys){
    const v=/^V(0|[1-9]\d*)$/.test(key)&&!!m.pts[Number(key.slice(1))]
    requireThat(v||g.list.some(e=>e.key===key),tag+key+' 已删除，请重选。')
    requireThat(v?((support(type)&&type!=='roller'||type==='point')&&lo===0&&hi===1):type!=='point',tag+key+' 不适用，请检查边或顶点。')
  }
  requireThat(stamp(m,keys)===bc.stamp,tag+'几何已变化，请重新选择 '+keys.join('、')+'。')
  if(type==='point')requireThat(keys.length===1,'一次点力只能选择一个顶点。')
  requireThat(!support(type)||b===0,tag+'位移只能输入所选分量。')
  requireThat(!['fix','ux','uy','roller'].includes(type)||a===0,tag+'零位移约束不接受非零数值。')
  if(type==='pressure')requireThat(b===0,'压力只接受法向标量。')
}
function base(){
  return {pts:[],closed:false,round:null,holes:[],bc:[],zone:null,E:200000,nu:.3,t:2,watch:1}
}
function example(name='strip'){
  const m=base()
  m.pts=[[0,0],[120,0],[120,40],[0,40]];m.closed=true
  if(name==='bracket')m.pts=[[0,0],[100,0],[100,30],[42,30],[28,44],[28,80],[0,80]]
  if(name==='offset')m.holes=[[42,14,6],[78,27,4]]
  if(name==='arc')m.pts[2]=[120,40,18]
  if(name==='slope')m.pts[2]=[96,40]
  const put=(...args)=>m.bc.push(boundary(m,...args))
  if(name==='bracket'){put('fix',['E5']);put('line',['E1'],0,-3);return m}
  if(name==='slope'||name==='arc'){
    put('roller',['E0']);put('ux',['V0']);put('pressure',[name==='arc'?'E2':'E1'],2)
    return m
  }
  put('ux',['E3']);put('uy',['V0'])
  if(name==='offset')put('traction',['E1'],10,0,.2,.65)
  else if(name==='total')put('total',['E1'],800)
  else if(name==='disp')put('dx',['E1'],.006)
  else put('traction',['E1'],10)
  return m
}
const edgeID=(i,j)=>i<j?i*10000+j:j*10000+i
// Incremental Delaunay, sorted along X. Retire a circle only once all
// subsequent points are outside it. Recover missing contour edges by splitting.
function triangulate(X,box,span){
  const n=X.length,B=span*1024,[a,b]=box
  const P=X.concat([[a-B,b-B],[a+B,b-B],[a,b+B]])
  const ids=X.map((_,i)=>i).sort((i,j)=>X[i][0]-X[j][0]||X[i][1]-X[j][1])
  let open=[]
  const done=[]
  function insert(i,j,k){
    const p=P[i],u=sub(P[j],p),v=sub(P[k],p),d=cross(u,v)*2
    if(Math.abs(d)<1e-14)return
    const l=dot(u,u),r=dot(v,v),x=(l*v[1]-r*u[1])/d,y=(r*u[0]-l*v[0])/d
    open.push({t:d>0?[i,j,k]:[j,i,k],x:x+p[0],y:y+p[1],r:x*x+y*y})
  }
  insert(n,n+1,n+2)
  for(const i of ids){
    const p=X[i],rim=new Map(),left=[]
    for(const cell of open){
      const {x,y,r,t}=cell,dx=p[0]-x,dy=p[1]-y
      if(dx>0&&dx*dx>r+1e-10){done.push(t);continue}
      if(dx*dx+dy*dy>r+1e-11){left.push(cell);continue}
      for(let j=0;j<3;j++){
        const a=t[j],b=t[(j+1)%3],key=edgeID(a,b)
        if(!rim.delete(key))rim.set(key,[a,b])
      }
    }
    open=left
    for(const [a,b] of rim.values())insert(a,b,i)
  }
  return done.concat(open.map(c=>c.t)).filter(t=>t.every(k=>k<n))
}
function mesh(m,level){
  const g=geometry(m)
  requireThat(levels.includes(level),'未知网格等级。')
  const {span,box,list}=g,h=span/level,z=m.zone
  if(z)requireThat(z.length===3&&z.every(Number.isFinite)&&z[2]>0&&z[2]<=span,'请核对加密圆半径。')
  m.bc.forEach((b,i)=>validateBC(m,g,b,i))
  const X=[],walls=[],map={},parts=[],paths=[],vertices=[]
  function point(p){
    requireThat(X.length<4400,'超出本机 4400 节点限制，请缩小加密范围。')
    X.push(p);return X.length-1
  }
  const boundaryPoints=new Map()
  function boundaryNode(p){
    const k=p.map(x=>Math.round(x*1e7)).join(',')
    if(!boundaryPoints.has(k))boundaryPoints.set(k,point(p))
    return boundaryPoints.get(k)
  }
  for(const p of m.pts)vertices.push(boundaryNode(p.slice(0,2)))
  const cuts=list.map(e=>{
    const values=[0,1]
    for(const b of m.bc)if(b.keys.includes(e.key))values.push(b.lo,b.hi)
    const sorted=[...new Set(values)].sort((x,y)=>x-y),out=[0]
    for(let j=1;j<sorted.length;j++){
      const a=sorted[j-1],b=sorted[j],len=(b-a)*e.len
      const segments=Math.max(1,Math.ceil(len/h),e.r?Math.ceil((b-a)*Math.abs(e.sweep)*Math.max(16,level)/tau):0)
      requireThat(segments<=300,'边界过密。')
      for(let k=1;k<=segments;k++){
        const u=out.at(-1),v=k===segments?b:a+(b-a)*k/segments
        if(z&&dist(e.at((u+v)/2),z)<z[2])out.push((u+v)/2)
        out.push(v)
      }
    }
    return out
  })
  function pathData(){
    parts.length=0;paths.length=0;walls.length=0
    const outer=[]
    for(const [i,e] of list.entries()){
      const nodes=cuts[i].map(u=>boundaryNode(e.at(u)))
      if(e.key.startsWith('H'))paths.push(nodes.slice(0,-1).map(j=>X[j]))
      else outer.push(...nodes.slice(0,-1).map(j=>X[j]))
      const group=map[e.key]=[]
      for(let j=1;j<nodes.length;j++){
        const a=nodes[j-1],b=nodes[j]
        requireThat(a!==b,'边界过短，请调整 '+e.key)
        const s={a,b,i,u:cuts[i][j-1],v:cuts[i][j],len:dist(X[a],X[b])}
        parts.push(s);group.push(s);walls.push([X[a],X[b]])
      }
    }
    paths.unshift(outer)
  }
  pathData()
  const within=p=>inside(p,paths[0])&&!paths.slice(1).some(poly=>inside(p,poly))
  const [x0,y0,x1,y1]=box
  let added=0
  for(let j=1;y0+j*h/2<y1;j++)for(let i=1;x0+i*h/2<x1;i++){
    const p=[x0+i*h/2,y0+j*h/2],local=z&&dist(p,z)<z[2]
    if(!local&&(i%2||j%2))continue
    if(within(p)&&walls.every(([a,b])=>segment(p,a,b)>h*(local ? .21 : .38))){
      point(p)
      if(local&&(i%2||j%2))added++
    }
  }
  if(z&&!added&&!parts.some(s=>dist(mix(X[s.a],X[s.b],.5),z)<z[2]))fail('加密圆未覆盖可细化区域，请扩大或移动。')
  let tri,quality,minArea
  for(let pass=0;pass<8;pass++){
    const all=triangulate(X,box,span),pairs=new Set()
    for(const t of all)for(let j=0;j<3;j++)pairs.add(edgeID(t[j],t[(j+1)%3]))
    const lost=parts.filter(s=>!pairs.has(edgeID(s.a,s.b)))
    if(!lost.length){
      tri=all.filter(t=>within([0,1].map(k=>t.reduce((v,i)=>v+X[i][k],0)/3)))
      break
    }
    for(const s of lost)cuts[s.i].push((s.u+s.v)/2)
    cuts.forEach(a=>a.sort((x,y)=>x-y));pathData()
  }
  requireThat(tri?.length,'无法恢复全部边界，请增大过小间隙。')
  const degree=new Map(),adj=X.map(()=>new Set())
  quality=1;minArea=Infinity
  let area=0
  for(const t of tri){
    const A=orient(...t.map(i=>X[i]))/2
    let s=0
    for(let j=0;j<3;j++){
      const a=t[j],b=t[(j+1)%3],key=edgeID(a,b)
      degree.set(key,(degree.get(key)||0)+1)
      adj[a].add(b);adj[b].add(a)
      s+=dist(X[a],X[b])**2
    }
    area+=A;quality=Math.min(quality,4*Math.sqrt(3)*A/s);minArea=Math.min(minArea,A)
  }
  for(const s of parts){
    const id=edgeID(s.a,s.b)
    requireThat(degree.get(id)===1,'边或孔壁未映射 '+list[s.i].key)
    degree.delete(id)
  }
  requireThat([...degree.values()].every(v=>v===2)&&adj.every(a=>a.size)&&X.length-degree.size-parts.length+tri.length===1-m.holes.length,'存在裂缝或孤立单元，请修正轮廓。')
  const exact=paths.reduce((a,p,i)=>a+(i?-1:1)*Math.abs(p.reduce((v,x,j)=>v+cross(x,p[(j+1)%p.length])/2,0)),0)
  requireThat(Math.abs(exact-area)<1e-8*Math.max(1,area)&&minArea>0&&quality>.004,'网格质量过低，请调整局部边段、加密圆或小间隙。')
  // Two traversal candidates and a coordinate order. Pick the smaller bandwidth.
  const order=X.map((_,i)=>i),axis=x1-x0>=y1-y0?0:1
  order.sort((a,b)=>X[a][axis]-X[b][axis]||X[a][1-axis]-X[b][1-axis])
  function walk(start){
    const seen=new Set([start]),q=[start]
    for(const i of q)for(const j of [...adj[i]].sort((a,b)=>adj[a].size-adj[b].size)){
      if(!seen.has(j)){q.push(j);seen.add(j)}
    }
    requireThat(q.length===X.length,'网格未连通。')
    return q.reverse()
  }
  let rank,band=Infinity
  for(const q of [order,walk(order[0]),walk(order.at(-1))]){
    const r=[];q.forEach((id,i)=>r[id]=i)
    let w=0
    for(const [i,a] of adj.entries())for(const j of a)w=Math.max(w,2*(1+Math.abs(r[i]-r[j])))
    if(w<band){band=w;rank=r}
  }
  requireThat(band*2*X.length<=6400000,'超出本机矩阵内存上限，请降低加密范围。')
  return {level,X,tri,vertices,parts,map,g,area,minArea,quality,added,rank,band}
}
function sums(X,F){
  const s=[0,0,0]
  for(let i=0;i<X.length;i++){
    s[0]+=F[i][0];s[1]+=F[i][1];s[2]+=cross(X[i],F[i])
  }
  return s
}
function mapBC(m,G){
  requireThat(m.t>0&&m.t<=100&&m.E>0&&m.E<=1e8&&m.nu>-.99&&m.nu<.5&&[m.t,m.E,m.nu].every(Number.isFinite),'厚度、弹性模量或泊松比无效。')
  const {g,X,map,vertices}=G
  const f=X.map(()=>[0,0]),locks=X.map(()=>[]),records=[],basis=[]
  let hasLoad=false
  const axis=[[1,0],[0,1]]
  for(const [idx,bc] of m.bc.entries()){
    validateBC(m,g,bc,idx)
    const {type,keys,a,b,lo,hi,local}=bc
    const paths=keys.filter(k=>k[0]!=='V').map(k=>g.list.find(e=>e.key===k))
    const length=paths.reduce((s,e)=>s+e.len*(hi-lo),0)
    let measured=0
    const nodes=new Set(),total=[0,0,0],integral=[0,0,0]
    const apply=(i,v,weight)=>{
      for(const j of [0,1]){const x=weight*v[j];total[j]+=x;f[i][j]+=x}
      total[2]+=weight*cross(X[i],v)
    }
    function lock(i,n){
      if(type==='fix')locks[i].push([axis[0],0],[axis[1],0])
      else if(type==='roller')locks[i].push([n,0])
      else locks[i].push([axis[type.endsWith('x')?0:1],a])
    }
    for(const k of keys)if(k[0]==='V'){
      const id=vertices[Number(k.slice(1))]
      requireThat(X[id]&&dist(X[id],m.pts[Number(k.slice(1))])<eps,'顶点漂移 '+k+'，请重新选取。')
      nodes.add(id)
      if(support(type))lock(id)
      else{apply(id,[a,b],1);integral[0]=a;integral[1]=b;integral[2]=cross(X[id],[a,b])}
    }
    for(const e of paths){
      const selected=map[e.key].filter(s=>s.u>=lo-1e-10&&s.v<=hi+1e-10)
      let cursor=lo
      for(const s of selected){
        requireThat(Math.abs(cursor-s.u)<1e-9&&dist(X[s.a],e.at(s.u))<eps&&dist(X[s.b],e.at(s.v))<eps,'边界漂移 '+e.key+'，请重新选取。')
        cursor=s.v
        nodes.add(s.a);nodes.add(s.b)
        const ds=e.len*(s.v-s.u)
        measured+=ds
        if(support(type)){
          lock(s.a,e.normal(s.u));lock(s.b,e.normal(s.v));continue
        }
        // Integrate the specified line density on the physical curve and
        // project it onto the two Lagrange nodes. Check induced moment separately.
        for(const [xi,w] of [[-.7745966692414834,5/18],[0,4/9],[.7745966692414834,5/18]]){
          const q=(xi+1)/2,t=s.u+(s.v-s.u)*q,N=e.normal(t),T=e.tangent(t)
          const density=type==='total'?1/length:type==='line'?1:m.t
          const v=[0,1].map(j=>density*(type==='pressure'?-a*N[j]:local?a*N[j]+b*T[j]:[a,b][j]))
          const l=ds*w
          apply(s.a,v,(1-q)*l);apply(s.b,v,q*l)
          integral[0]+=v[0]*l;integral[1]+=v[1]*l;integral[2]+=l*cross(e.at(t),v)
        }
      }
      requireThat(Math.abs(cursor-hi)<1e-9,'加载段不完整 '+e.key)
    }
    requireThat(nodes.size&&Math.abs(length-measured)<1e-7*Math.max(1,length),'边界长度变化，请重选。')
    const scale=type==='pressure'?Math.abs(a)*length*m.t:mag([a,b])*(type==='line'?length:type==='traction'?length*m.t:1)
    const drift=Math.abs(total[2]-integral[2])/Math.max(1,scale*g.span)
    requireThat(dist(total,integral)<1e-8*Math.max(1,scale),'合力映射偏差过大，请检查边段。')
    requireThat(drift<=.005,'边界力矩映射偏差过大，请细化或重选。')
    records.push({idx,type,nodes:[...nodes],length,total,integral,drift})
    if((!support(type)&&scale>0)||(['dx','dy'].includes(type)&&a!==0))hasLoad=true
  }
  // Resolve a one- or two-dimensional set of constraints at each node and
  // check global rank against rigid translation in X, Y and rotation.
  const rigid=[]
  for(const [i,rows] of locks.entries()){
    const e=rows[0]?.[0]||axis[0],v=[-e[1],e[0]],d=rows[0]?.[1]??null
    let h=null
    for(const [n,x] of rows){
      const q=dot(n,v),b=x-dot(n,e)*d
      if(Math.abs(q)>1e-8&&h===null)h=b/q
      requireThat(Math.abs(b-q*(h??0))<1e-9,'节点 N'+(i+1)+' 的约束或给定位移冲突。')
      const z=[...n,cross(sub(X[i],g.box),n)/g.span]
      for(const y of rigid){
        const k=z.reduce((a,b,j)=>a+b*y[j],0)
        z.forEach((_,j)=>z[j]-=k*y[j])
      }
      const L=Math.hypot(...z)
      if(L>1e-8)rigid.push(z.map(a=>a/L))
    }
    basis.push({dir:[e,v],d:[d,h]})
  }
  requireThat(rigid.length===3,'欠约束：仍有平移或转动自由度。请补充支撑。')
  requireThat(hasLoad,'请施加非零载荷或给定位移。')
  return {f,basis,records,applied:sums(X,f)}
}
function solve(M,m,G){
  const {X,tri,rank,band:B,g,vertices}=G,{f,basis,records,applied}=mapBC(m,G)
  const n=X.length*2,E=m.E,nu=m.nu,D=E/(1-nu*nu),shear=E/(2*(1+nu))
  const offset=M.buffer(),need=Math.ceil((offset+8*n*(B+1))/65536)
  const grow=need-M.memory.buffer.byteLength/65536
  if(grow>0)M.memory.grow(grow)
  const rhs=new Float64Array(M.memory.buffer,offset,n),K=new Float64Array(M.memory.buffer,offset+8*n,n*B)
  K.fill(0)
  const id=(k,j)=>rank[k]*2+j
  for(let i=0;i<X.length;i++)for(let c=0;c<2;c++){
    const a=id(i,c),d=basis[i].d[c]
    rhs[a]=d??dot(f[i],basis[i].dir[c])
    if(d!==null)K[B*a]=1
  }
  const cells=tri.map(t=>{
    const det=orient(...t.map(i=>X[i])),w=m.t*det/2
    const dirs=[]
    for(let l=0;l<3;l++){
      const i=t[l],p=X[t[(l+1)%3]],q=X[t[(l+2)%3]],dx=(p[1]-q[1])/det,dy=(q[0]-p[0])/det
      for(let c=0;c<2;c++){
        const [ux,uy]=basis[i].dir[c]
        dirs.push({i,c,k:id(i,c),d:basis[i].d[c],x:dx*ux,y:dy*uy,z:dy*ux+dx*uy})
      }
    }
    for(const a of dirs)if(a.d===null)for(const b of dirs){
      const k=w*(D*(a.x*(b.x+nu*b.y)+a.y*(b.y+nu*b.x))+shear*a.z*b.z)
      if(b.d!==null)rhs[a.k]-=k*b.d
      else if(b.k>=a.k)K[B*a.k+b.k-a.k]+=k
    }
    return {w,dirs}
  })
  requireThat(M.factor(n,B)===1,'刚度矩阵求解失败，请检查约束与狭小特征。')
  const u=X.map((_,i)=>[0,1].map(j=>basis[i].dir[0][j]*rhs[id(i,0)]+basis[i].dir[1][j]*rhs[id(i,1)]))
  const residual=f.map(a=>[-a[0],-a[1]])
  let energy=0,maxStrain=0
  const stress=cells.map(({w,dirs})=>{
    let x=0,y=0,z=0
    for(const a of dirs){x+=a.x*rhs[a.k];y+=a.y*rhs[a.k];z+=a.z*rhs[a.k]}
    maxStrain=Math.max(maxStrain,Math.abs(x),Math.abs(y),Math.abs(z))
    const sx=D*(x+nu*y),sy=D*(y+nu*x),tau=shear*z
    energy+=.5*w*(x*sx+y*sy+z*tau)
    for(const a of dirs){
      const k=w*(a.x*sx+a.y*sy+a.z*tau)
      for(let j=0;j<2;j++)residual[a.i][j]+=k*basis[a.i].dir[a.c][j]
    }
    return [sx,sy,tau,Math.sqrt(sx*sx+sy*sy-sx*sy+3*tau*tau)]
  })
  let free=0,clamp=0
  const reactions=X.map((_,i)=>{
    const r=[0,0]
    for(let j=0;j<2;j++){
      const e=basis[i].dir[j],d=basis[i].d[j],v=dot(residual[i],e)
      if(d===null)free=Math.max(free,Math.abs(v))
      else{
        clamp=Math.max(clamp,Math.abs(dot(e,u[i])-d))
        r[0]+=e[0]*v;r[1]+=e[1]*v
      }
    }
    return r
  })
  const reaction=sums(X,reactions),balance=applied.map((a,i)=>a+reaction[i])
  const force=Math.max(1,[...f,...reactions].reduce((s,v)=>s+mag(v),0))
  const work=u.reduce((s,v,i)=>s+dot(v,f[i])+dot(v,reactions[i]),0)
  const checks={force:mag(balance)/force,moment:Math.abs(balance[2])/(force*g.span),free:free/force,clamp,
    work:Math.abs(2*energy-work)/Math.max(1e-10,Math.abs(work))}
  const ok=checks.force<1e-6&&checks.moment<1e-6&&checks.free<1e-7&&clamp<1e-8&&checks.work<1e-6
  const watch=m.round?G.map.O[0].a:vertices[m.watch]
  requireThat(Number.isInteger(watch)&&[energy,maxStrain,...Object.values(checks),...u.flat(),...stress.flat()].every(Number.isFinite),'测点不存在或结果非有限。')
  const {level,quality,area,minArea,parts,added}=G
  return {level,X,tri,parts,quality,area,minArea,added,u,stress,reactions,f,records,applied,reaction,
    watch,probe:u[watch],energy,checks,ok,maxStrain,bytes:M.memory.buffer.byteLength}
}
function summary(r){
  const {level,area,minArea,quality,applied,reaction,probe,energy,maxStrain,checks,ok,bytes}=r
  return {level,area,minArea,quality,applied,reaction,probe,energy,maxStrain,checks,ok,bytes,nn:r.X.length,ne:r.tri.length}
}
function review(rs){
  requireThat(rs.length===4&&rs.every((r,i)=>r.level===levels[i]),'缺少完整网格序列。')
  const changes=rs.map((r,i)=>{
    if(!i)return null
    const b=rs[i-1]
    return {u:dist(r.probe,b.probe)/Math.max(mag(r.probe),1e-10),energy:Math.abs(r.energy-b.energy)/Math.max(r.energy,1e-12)}
  })
  const latest=rs.at(-1)
  const unobserved=rs.every(r=>mag(r.probe)<1e-12)
  return {...(unobserved?{unobserved:true}:{}),checks:rs.every(r=>r.ok),mesh:!unobserved&&changes.slice(-2).every(d=>d.u<=.02&&d.energy<=.02)&&latest.energy>1e-12,
    diagnostic:latest.maxStrain>.01||latest.energy<=1e-12,changes}
}
async function run(bytes,m,progress=()=>{}){
  const {instance}=await WebAssembly.instantiate(bytes,{})
  const results=[]
  for(const l of levels){
    const r=solve(instance.exports,m,mesh(m,l))
    results.push(r);progress(summary(r))
  }
  return {version:1,model:m,results,review:review(results)}
}
return {mesh,geometry,triangulate,edges,inside,dist,sub,segment,mag,stamp,kinds,units,support,levels,boundary,base,example,run,solve,summary,review,validateBC,mapBC,sample}
})()
if(typeof module!=='undefined')module.exports=FEA
