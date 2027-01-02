// Small-strain, isotropic C3D4 systems. Keep the two meshes independent.
// All dimensions in mm, forces in N, E in MPa, input density in kg/m^3.
const PocketMechanics=(()=>{
const fe=typeof SolidFE==='undefined'?require('./mechanics.js'):SolidFE
const quadratic=typeof Tet10==='undefined'?require('./tet10.js'):Tet10
const {norm,sub,sum,mul,cross,dot,jac}=fe
const xyz=[0,1,2],vec=n=>new Float64Array(n),mag=a=>Math.sqrt(inner(a,a))
function inner(a,b){let v=0;for(let i=0;i<a.length;i++)v+=a[i]*b[i];return v}
function check(ok,t){if(!ok)throw Error(t)}
const finite=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite)
const at=(x,i)=>[x[3*i],x[3*i+1],x[3*i+2]]
const centroid=([a,b,c])=>mul(sum([a,b,c]),1/3)
const area=([a,b,c])=>norm(cross(sub(b,a),sub(c,a)))/2
function locate(p,tri,X,tol){
  for(const t of tri){
    const [a,b,c]=t.map(i=>X[i]),e=sub(b,a),f=sub(c,a),u=sub(p,a)
    const n=cross(e,f),d=dot(n,n)
    if(d<=0||Math.abs(dot(u,n))>tol*Math.sqrt(d))continue
    const v=dot(cross(u,f),n)/d,w=dot(cross(e,u),n)/d
    if(v>=-1e-7&&w>=-1e-7&&v+w<=1+1e-7){
      const weights=[1-v-w,v,w].map(x=>Math.max(0,x))
      const s=weights.reduce((a,b)=>a+b)
      return t.map((i,k)=>[i,weights[k]/s]).filter(([,x])=>x>1e-12)
    }
  }
}
function geometry(p){
  const J=p.joint
  check(p.bodies?.length===(J?2:1),'装配需要两个有效实体。')
  const bodies=p.bodies.map(b=>{
    check(b.volume>0&&b.v?.length<=9000&&b.t?.length<=9000&&b.v.every(Number.isFinite)&&b.t.every(i=>Number.isInteger(i)&&i>=0&&3*i<b.v.length),'零件数据不完整。')
    const r=fe.surface(b)
    check(r.groups.length<=512&&r.groups.every(g=>g.area>0)&&r.span>0,'零件表面无效或分面过多。')
    r.shift=[0,0,0]
    return r
  })
  if(J){
    const [A,B]=bodies,a=A.groups[J.a],b=B.groups[J.b]
    check(['contact','bond'].includes(J.kind)&&a&&b&&dot(a.normal,b.normal)<-1+1e-10,'请选择法向相反的两个装配面。')
    const axis=a.normal.findIndex(x=>Math.abs(x)>1-1e-10)
    check(axis>=0&&a.normal.every((x,i)=>axis===i||Math.abs(x)<1e-9),'装配面须平行于坐标平面。')
    for(const [part,face] of [[A,a],[B,b]]){
      check(part.X.every(x=>dot(sub(x,face.base),face.normal)<part.span*1e-7),'请选最外侧平面，避免装配干涉。')
    }
    check(Number.isFinite(J.gap)&&J.gap>=0&&J.gap<=Math.min(A.span,B.span)*.05&&(!J.gap||J.kind==='contact'),'不能初始穿透，粘结间隙须为零，接触间隙不能超过短件跨度的 5%。')
    check(finite(J.offset,2),'请填写两个面内偏移。')
    function center(part,g){
      return mul(sum(g.faces.map(i=>{
        const tri=part.T[i].map(k=>part.X[k])
        return mul(centroid(tri),area(tri))
      })),1/g.area)
    }
    const offset=mul(a.normal,J.gap)
    xyz.filter(i=>i!==axis).forEach((i,k)=>offset[i]=J.offset[k])
    B.shift=sum([sub(center(A,a),center(B,b)),offset])
    B.X=B.X.map(x=>sum([x,B.shift]))
    for(const g of B.groups)g.base=sum([g.base,B.shift])
    const patch=a.faces.map(i=>A.T[i]),tol=A.span*1e-6
    // A must cover the entire slave face. Restrict the support patch to a
    // convex closed boundary without holes so vertex containment is sufficient.
    const edges=new Map()
    for(const t of patch)t.forEach((u,i)=>{
      const v=t[(i+1)%3]
      if(!edges.delete(v+','+u))edges.set(u+','+v,[u,v])
    })
    const verts=new Set(patch.flat())
    for(const [u,v] of edges.values()){
      const d=sub(A.X[v],A.X[u]),left=cross(a.normal,d)
      check([...verts].every(i=>dot(left,sub(A.X[i],A.X[u]))>=-tol*norm(d)),'A 接口须为无孔凸平面，可交换零件。')
    }
    const project=x=>sub(x,mul(a.normal,J.gap))
    check(b.faces.every(i=>B.T[i].every(k=>locate(project(B.X[k]),patch,A.X,tol))),'B 接口必须完全落在 A 接口内。请检查尺寸和偏移。')
  }
  return bodies
}
function prepare(p,level,meshes){
  const high=quadratic.options(p)
  const bodies=geometry(p),J=p.joint,modal=p.analysis==='modal'
  check(['static','modal'].includes(p.analysis)&&(!modal||J?.kind!=='contact'),'模态需单件或粘结装配，不支持接触预应力。')
  const X=[],T=[],parts=[],ranges=[],supports=new Map(),forces=[],targets=[],interfaces=[]
  const span=Math.max(...bodies.map(b=>b.span)),tol=span*1e-6
  check(Array.isArray(p.conditions)&&p.conditions.length>0&&p.conditions.length<=40,'请添加支承与工况。')
  let corners
  const fixedFaces=new Map()
  const sets=bodies.map((s,i)=>{
    const b=p.bodies[i],offset=X.length
    check(b.E>=1&&b.E<=1e6&&Number.isFinite(b.E)&&b.nu>=0&&b.nu<=.45&&Number.isFinite(b.nu),'请核对弹性模量和泊松比。')
    if(modal)check(Number.isFinite(b.rho)&&b.rho>0&&b.rho<=1e6,'模态分析需要正密度，单位 kg/m³。')
    if(meshes)check(meshes.length===bodies.length&&meshes[i]?.X&&meshes[i]?.T,'工作站体网格与工况不匹配。')
    const m=meshes?.[i]||fe.mesh({...b,advanced:true},level)
    check(m.X.length>=4&&m.X.length+offset<=2500&&m.T.length<=15000&&m.X.every(x=>finite(x,3))&&m.T.every(t=>finite(t,4)&&t.every(k=>Number.isInteger(k)&&k>=0&&k<m.X.length)),'体网格无效或超过 2500 节点。')
    X.push(...m.X.map(x=>sum([x,s.shift])))
    const local=m.T.map(t=>t.map(k=>k+offset))
    corners=X.length
    const mids=high?quadratic.elevate(X,local):null
    ranges.push({from:offset,to:X.length,first:T.length,count:local.length,shift:s.shift})
    T.push(...local);parts.push(...local.map(()=>i))
    const skin=fe.faces(local).map(t=>t.slice(0,3))
    const patches=new Map()
    return f=>{
      if(patches.has(f))return patches.get(f)
      const g=s.groups[f]
      check(Number.isInteger(f)&&g,'面已改变，请重新选择。')
      const source=g.faces.map(k=>s.T[k]),weights=new Map(),tri=[]
      let total=0
      for(const face of skin){
        const pts=face.map(k=>X[k])
        if(pts.some(x=>Math.abs(dot(sub(x,g.base),g.normal))>tol)||!locate(centroid(pts),source,s.X,tol))continue
        const size=area(pts)
        tri.push(face);total+=size
        // TRI6 corner functions integrate to zero but corner DOFs still need supports.
        if(mids)for(const k of face)weights.set(k,weights.get(k)||0)
        for(const k of mids?mids(face):face)weights.set(k,(weights.get(k)||0)+size/3)
      }
      check(Math.abs(total/g.area-1)<1e-5,'网格与选面面积不一致。')
      const data={tri,weights,area:total,n:g.normal}
      patches.set(f,data)
      return data
    }
  })
  let interfaceTriangles
  const n=3*X.length,F=vec(n)
  if(J){
    const a=sets[0](J.a),b=sets[1](J.b),axis=a.n.findIndex(v=>Math.abs(v)>.999999)
    interfaceTriangles=b.tri
    for(const [i,weight] of b.weights){
      const map=locate(sub(X[i],mul(a.n,J.gap)),a.tri,X,tol)
      check(map,'装配面插值失败。')
      interfaces.push({i,map,weight,axis,sign:Math.sign(a.n[axis])})
    }
  }
  for(const bc of p.conditions){
    const {part,face,kind,v}=bc
    check(Number.isInteger(part)&&sets[part]&&finite(v,3),'条件中有空白或无效数值。')
    check(!J||face!==(part?J.b:J.a),'装配界面不能重复施加边界条件。')
    const patch=sets[part](face)
    if(kind==='force'||kind==='pressure'){
      check(!modal,'模态只使用齐次支承，请移除静力载荷。')
      const f=kind==='force'?v:mul(patch.n,-v[0]*patch.area)
      check(norm(f)>1e-9&&norm(f)<=1e6,'单项合力须非零且不超过 10⁶ N。')
      for(const [k,w] of patch.weights)xyz.forEach(d=>F[3*k+d]+=f[d]*w/patch.area)
      forces.push(f);targets.push({...patch,face,part,f})
    }else{
      if(high&&kind==='fix')fixedFaces.set(face,patch)
      const d=['ux','uy','uz'].indexOf(kind)
      check(kind==='fix'||d>=0,'未知约束类型。')
      const u=d<0?0:v[0]
      check((!modal||u===0)&&Math.abs(u)<=span,'模态支承位移须为零，静力位移请检查单位。')
      for(const k of patch.weights.keys())for(const j of (d<0?xyz:[d])){
        const I=k*3+j
        check(!supports.has(I)||supports.get(I)===u,'共享节点存在矛盾的位移约束。')
        supports.set(I,u)
      }
      if(u)targets.push({...patch,face,part})
    }
  }
  check(supports.size>0,'缺少支承，存在刚体运动。')
  check(modal||targets.length,'静力分析需要非零力、压力或给定位移。')
  let quality=1
  const volumes=bodies.map(()=>0)
  const cells=T.map((t,k)=>{
    const {G,V}=jac(X,t),b=p.bodies[parts[k]]
    check(V>0,'负体积单元。')
    volumes[parts[k]]+=V
    let sq=0
    for(let a=0;a<4;a++)for(let j=0;j<a;j++)sq+=norm(sub(X[t[a]],X[t[j]]))**2
    quality=Math.min(quality,12*(3*V)**(2/3)/sq)
    const mu=b.E/(2*(1+b.nu)),la=2*mu*b.nu/(1-2*b.nu)
    return {G,V,mu,la,rho:b.rho}
  })
  check(quality>.002&&volumes.every((v,i)=>Math.abs(v/p.bodies[i].volume-1)<2e-5),'网格质量过低或体积不符。')
  const origin=[0,0,0]
  if(fixedFaces.size){
    const total=[...fixedFaces.values()].reduce((s,b)=>s+b.area,0)
    for(const face of fixedFaces.values())for(const [k,w] of face.weights)
      for(const d of xyz)origin[d]+=w*X[k][d]/total
  }
  return {p,X,T,cells,level,ranges,high,corners,origin,supports,forces,F,targets,interfaces,interfaceTriangles,span,quality,volume:volumes.reduce((a,b)=>a+b)}
}
// Enforce supports and active contact equations by exact DOF elimination.
// u = P q + c. No penalty springs, implicit pinning or shared node IDs.
function factor(M,m,active){
  const {X,T,cells,p,F,supports,interfaces,ranges,span}=m
  const modal=p.analysis==='modal',nd=X.length*3,rows=Array(nd),c=vec(nd)
  const nulls=[],nr=6*ranges.length
  function basis(i){
    const v=vec(nr),j=i%3,k=Math.floor(i/3),h=k>=ranges[0].to?6:0
    v[h+j]=1
    const w=cross(mul(sub(X[k],X[0]),1/span),xyz.map(d=>+(d===j)))
    for(const d of xyz)v[h+3+d]=w[d]
    return v
  }
  function constrain(i,map){
    const v=basis(i)
    for(const [k,w] of map){
      const u=basis(k)
      for(let j=0;j<nr;j++)v[j]-=w*u[j]
    }
    for(const e of nulls){
      const h=inner(v,e)
      for(let j=0;j<nr;j++)v[j]-=h*e[j]
    }
    const h=mag(v)
    if(h>1e-9)nulls.push(v.map(x=>x/h))
  }
  for(const [i,v] of supports){rows[i]=[];c[i]=v;constrain(i,[])}
  for(const k of active){
    const {i,map,axis,sign}=interfaces[k]
    for(const d of (p.joint.kind==='bond'?xyz:[axis])){
      const a=i*3+d
      check(!supports.has(a),'B 接口节点与支承重复约束，请改选支承面。')
      const weights=map.map(([j,w])=>[3*j+d,w])
      constrain(a,weights)
      c[a]=-sign*p.joint.gap
      rows[a]=[]
      for(const [j,w] of weights){
        if(supports.has(j))c[a]+=w*c[j]
        else rows[a].push([j,w])
      }
    }
  }
  check(nulls.length===nr,'约束不足或接触张开后存在刚体运动。请检查各零件支承。')
  const graph=new Map()
  for(let i=0;i<nd;i++)if(!rows[i]){rows[i]=[[i,1]];graph.set(i,new Set())}
  const local=T.map(t=>t.flatMap(k=>[3*k,3*k+1,3*k+2]))
  for(const D of local){
    const nodes=D.flatMap(i=>rows[i].map(v=>v[0]))
    for(const i of nodes)for(const j of nodes)graph.get(i).add(j)
  }
  const order=[],seen=new Set(),sort=(i,j)=>graph.get(i).size-graph.get(j).size||i-j
  for(const i of [...graph.keys()].sort(sort)){
    if(seen.has(i))continue
    let q=order.length
    order.push(i);seen.add(i)
    for(;q<order.length;q++)for(const j of [...graph.get(order[q])].sort(sort)){
      if(!seen.has(j)){seen.add(j);order.push(j)}
    }
  }
  const rank=[],n=order.length
  check(n>0&&n<=7500,'需要保留可求解的自由度。')
  order.forEach((i,k)=>rank[i]=k)
  let b=1
  for(const [i,set] of graph)for(const j of set)b=Math.max(b,1+rank[j]-rank[i])
  check(b<=1200&&n*b<=(modal?2200000:4000000),m.high?'TET10 带状矩阵超限。请简化模型或手动选择 TET4。':'矩阵超出本机容量，请简化模型。')
  for(const row of rows)for(const e of row)e[0]=rank[e[0]]
  const start=M.buffer(),pages=Math.ceil((start+8*n*(1+b))/65536)
  if(M.memory.buffer.byteLength<pages*65536)M.memory.grow(pages-M.memory.buffer.byteLength/65536)
  const rhs=new Float64Array(M.memory.buffer,start,n),K=new Float64Array(M.memory.buffer,start+n*8,n*b)
  const mass=modal?vec(n*b):null
  K.fill(0);rhs.fill(0)
  rows.forEach((entries,i)=>{for(const [j,v] of entries)rhs[j]+=F[i]*v})
  local.forEach((D,k)=>{
    const {G:linear,V:volume,mu,la,rho}=cells[k]
    const V=m.high?volume/4:volume
    for(const point of m.high?quadratic.quadrature:[null]){
      const G=point?quadratic.gradients(linear,point):linear
      for(let u=0;u<G.length;u++)for(let v=0;v<G.length;v++){
        const g=G[u],h=G[v],a=mu*dot(g,h)
        for(let i=0;i<3;i++)for(let j=0;j<3;j++){
          const I=D[3*u+i],J=D[3*v+j],s=V*((i===j?a:0)+la*g[i]*h[j]+mu*g[j]*h[i])
          for(const [r,w] of rows[I]){
            rhs[r]-=w*s*c[J]
            for(const [z,l] of rows[J])if(z>=r){
              const loc=r*b+z-r
              K[loc]+=s*w*l
              if(modal&&i===j)mass[loc]+=V*rho*1e-12*(u===v?2:1)/20*w*l
            }
          }
        }
      }
    }
  })
  if(m.high)m.resources={free:n,bandwidth:b,bandBytes:K.byteLength,wasmBytes:M.memory.buffer.byteLength}
  const stiff=modal?K.slice():null
  check(M.factor(n,b)===1,'刚度矩阵奇异，请检查约束与接触。')
  const lift=q=>X.map((_,k)=>xyz.map(d=>rows[3*k+d].reduce((s,[j,w])=>s+q[j]*w,c[3*k+d])))
  return {n,b,stiff,mass,lift,U:lift(rhs),inverse:v=>{
    rhs.set(v)
    check(M.again(n,b)===1,'模态迭代失败。')
    return rhs.slice()
  }}
}
function stress(m,U){
  const internal=m.X.map(()=>[0,0,0])
  let strain=0,energy=0
  const S=[]
  m.T.forEach((t,k)=>{
    const {G:linear,V:volume,mu,la}=m.cells[k]
    const V=m.high?volume/4:volume
    for(const point of m.high?quadratic.quadrature:[null]){
      const G=point?quadratic.gradients(linear,point):linear
      const d=xyz.map(i=>sum(t.map((v,j)=>mul(G[j],U[v][i]))))
      const trace=d[0][0]+d[1][1]+d[2][2]
      const sigma=d.map((g,i)=>g.map((x,j)=>{
        const e=(x+d[j][i])/2
        strain=Math.max(strain,Math.abs(e))
        const s=(i===j?la*trace:0)+2*mu*e
        energy+=.5*s*e*V
        return s
      }))
      t.forEach((a,i)=>sigma.forEach((s,j)=>internal[a][j]+=dot(s,G[i])*V))
      S.push([sigma[0][0],sigma[1][1],sigma[2][2],sigma[0][1],sigma[0][2],sigma[1][2]])
    }
  })
  return {internal,S,strain,energy}
}
function base(m){
  const {level,X,T,quality,volume,ranges}=m
  return {level,X,T,quality,volume,ranges}
}
function statics(M,m){
  const {X,F,p,targets,span,interfaces,supports}=m
  const bond=p.joint?.kind==='bond'
  const active=new Set(interfaces.map((_,i)=>i)),history=new Set()
  for(let it=1;it<=25;it++){
    const signKey=[...active].sort((a,b)=>a-b).join(',')
    check(!history.has(signKey),'接触状态反复切换，未收敛。')
    history.add(signKey)
    const {U}=factor(M,m,active),{internal,S,energy,strain}=stress(m,U)
    const ext=X.map((_,i)=>at(F,i)),R=X.map(()=>[0,0,0])
    // An unloaded prescribed translation can open the interface with no strain.
    const zeroWork=mag(F)===0&&strain<1e-12&&energy<1e-16&&Math.max(...internal.map(norm))<1e-7
    const scale=Math.max(zeroWork?1:1e-8,...internal.map(norm),...ext.map(norm))
    const contact=interfaces.map(({i,map,weight,axis,sign},k)=>{
      const jump=sub(U[i],sum(map.map(([j,w])=>mul(U[j],w))))
      const gap=p.joint.gap+sign*jump[axis]
      const force=active.has(k)?sub(internal[i],ext[i]).map((v,d)=>bond||axis===d?v:0):[0,0,0]
      const normal=sign*force[axis]
      return {i,gap,normal,force,pressure:normal/weight,area:weight,closed:active.has(k)}
    })
    if(!bond&&contact.length){
      let changed=false
      contact.forEach((q,k)=>{
        if(q.closed&&q.normal< -scale*1e-9){active.delete(k);changed=true}
        if(!q.closed&&q.gap< -span*1e-11){active.add(k);changed=true}
      })
      if(changed)continue
    }
    const applied=ext.map(a=>a.slice())
    for(const [k,q] of contact.entries()){
      const {i,map}=interfaces[k]
      applied[i]=sum([applied[i],q.force])
      for(const [j,w] of map)applied[j]=sub(applied[j],mul(q.force,w))
    }
    for(const I of supports.keys()){
      const i=Math.floor(I/3),d=I%3
      R[i][d]=internal[i][d]-applied[i][d]
      applied[i][d]=internal[i][d]
    }
    const work=applied.reduce((v,f,i)=>v+dot(f,U[i])/2,0)
    const external=ext.map((a,i)=>sum([a,R[i]]))
    const errors={force:norm(sum(external))/scale,
      moment:norm(sum(external.map((a,i)=>cross(sub(X[i],X[0]),a))))/(scale*span),
      residual:Math.max(...applied.map((a,i)=>norm(sub(a,internal[i]))))/scale,
      energy:Math.abs(work-energy)/Math.max(zeroWork?1:1e-14,energy),
      fixed:Math.max(...[...supports].map(([i,v])=>Math.abs(U[Math.floor(i/3)][i%3]-v)))}
    check((energy>1e-16||zeroWork)&&Object.values(errors).every(x=>x<1e-7),'无有效应变能，或平衡、残差与能量复核失败。')
    const probes=targets.map(q=>mul(sum([...q.weights].map(([i,w])=>mul(U[i],w))),1/q.area))
    const extra=m.high?{element:'TET10',corners:m.corners,resources:m.resources,
      momentOrigin:m.origin,reactionMoment:sum(X.map((x,i)=>cross(sub(x,m.origin),R[i])))}:{}
    return {...base(m),...extra,U,S,errors,strain,energy,zeroWork,probes,reaction:sum(R),forces:sum(ext),R,
      joint:p.joint?{kind:p.joint.kind,tri:m.interfaceTriangles,iterations:it,contact,closed:active.size,
        force:sum(contact.map(q=>q.force)),normal:contact.reduce((v,q)=>v+q.normal,0)}:null}
  }
  throw Error('接触迭代超过上限，未取得平衡。')
}
// Consistent tetrahedral mass. Inverse subspace iteration and symmetric
// Rayleigh-Ritz projection. Shapes retained at every node, max |phi| = 1.
function product(K,x,n,b){
  const y=vec(n)
  for(let i=0;i<n;i++){
    let s=K[i*b]*x[i]
    for(let j=i+1;j<Math.min(i+b,n);j++){
      const v=K[i*b+j-i]
      if(v){s+=v*x[j];y[j]+=v*x[i]}
    }
    y[i]+=s
  }
  return y
}
function axpy(x,a,y){for(let i=0;i<x.length;i++)x[i]+=a*y[i]}
function diagonalize(A){
  const l=A.length,V=A.map((_,i)=>A.map((_,j)=>+(j===i)))
  const scale=Math.max(...A.map((a,i)=>Math.abs(a[i])))
  for(let pass=0;pass<40;pass++){
    let done=true
    for(let i=0;i<l;i++)for(let j=i+1;j<l;j++){
      if(Math.abs(A[i][j])<=scale*1e-14)continue
      done=false
      const angle=.5*Math.atan2(2*A[i][j],A[j][j]-A[i][i]),c=Math.cos(angle),s=Math.sin(angle)
      const rotate=(a,b)=>[c*a-s*b,s*a+c*b]
      for(const row of A)[row[i],row[j]]=rotate(row[i],row[j])
      for(let k=0;k<l;k++){
        [A[i][k],A[j][k]]=rotate(A[i][k],A[j][k])
        ;[V[i][k],V[j][k]]=rotate(V[i][k],V[j][k])
      }
    }
    if(done)return V.map((v,i)=>({v,w:A[i][i]})).sort((a,b)=>b.w-a.w)
  }
  throw Error('模态投影未收敛。')
}
function modes(M,m){
  const {n,b,stiff,mass,lift,inverse}=factor(M,m,m.interfaces.keys())
  const k=Math.min(4,n),q=Math.min(11,n)
  const massOf=x=>product(mass,x,n,b)
  let seed=4271
  const random=()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)-.5
  let vectors=Array.from({length:q},()=>vec(n).map(random))
  for(let it=1;it<=70;it++){
    const Q=[],MQ=[]
    for(const x of vectors){
      let y=massOf(x)
      for(let pass=0;pass<2;pass++)for(let j=0;j<Q.length;j++){
        const s=inner(x,MQ[j])
        axpy(x,-s,Q[j]);axpy(y,-s,MQ[j])
      }
      const f=Math.sqrt(inner(x,y))
      check(f>0&&Number.isFinite(f),'质量矩阵奇异。')
      Q.push(x.map(a=>a/f));MQ.push(massOf(Q.at(-1)))
    }
    const solved=MQ.map(inverse),eig=diagonalize(MQ.map(x=>solved.map(y=>inner(x,y))))
    vectors=eig.map(({v})=>{
      const x=vec(n)
      solved.forEach((u,i)=>axpy(x,v[i],u))
      return x
    })
    if(it%2)continue
    const result=[],mx=[]
    for(const x of vectors.slice(0,k)){
      const y=massOf(x),z=product(stiff,x,n,b),lambda=inner(z,x)/inner(y,x)
      check(lambda>0&&Number.isFinite(lambda),'发现零频或负特征值，请检查支承。')
      axpy(z,-lambda,y)
      const residual=mag(z)/(lambda*mag(y))
      if(!(residual<1e-6))break
      const mode=lift(x),peak=Math.max(...mode.map(norm))
      const U=mode.map(a=>mul(a,1/peak))
      mx.push([x,y,Math.sqrt(inner(x,y))])
      result.push({hz:Math.sqrt(lambda)/(2*Math.PI),U,residual})
    }
    if(result.length===k){
      const orth=Math.max(...mx.flatMap(([x,_,u],i)=>mx.map(([,y,v],j)=>i===j?0:Math.abs(inner(x,y)/(u*v)))))
      check(orth<1e-6,'振型质量正交复核失败。')
      const kg=m.cells.reduce((v,c)=>v+c.V*c.rho*1e-9,0)
      return {...base(m),modes:result,iterations:it,orth,kg}
    }
  }
  throw Error('模态残差未达标，停止显示。')
}
function solve(M,p,level,meshes){
  const m=prepare(p,level,meshes)
  return p.analysis==='modal'?modes(M,m):statics(M,m)
}
// Restore checks also reconstruct the equations from the actual saved fields.
// Validation runs on receipt / reopen, not on every animated frame or mode click.
function verifyFields(p,r){
  const err='场数据、工况或数值复核不一致，已停止显示。'
  const close=(a,b)=>Math.abs(a-b)<1e-8*Math.max(1,Math.abs(a),Math.abs(b))
  const same=(a,b)=>a?.length===b.length&&b.every((v,i)=>close(a[i],v))
  const high=quadratic.options(p)
  const grids=r.ranges.map(({from,to,first,count,shift})=>({
    X:r.X.slice(from,high?r.corners:to).map(x=>sub(x,shift)),T:r.T.slice(first,first+count).map(t=>t.slice(0,4).map(i=>i-from))
  }))
  const m=prepare(p,r.level,grids),{X,T,interfaces,supports}=m
  check(X.length===r.X.length&&T.length===r.T.length&&X.every((x,i)=>same(x,r.X[i]))&&
    T.every((t,i)=>same(t,r.T[i]))&&close(m.quality,r.quality),err)
  if(high)check(r.resources.free===3*m.X.length-m.supports.size&&m.corners===r.corners&&same(m.origin,r.momentOrigin)&&
    same(sum(X.map((x,i)=>cross(sub(x,m.origin),r.R[i]))),r.reactionMoment),err)
  function constraints(U){
    for(const [d,u] of supports)check(close(U[Math.floor(d/3)][d%3],u),err)
    for(const [k,{i,map,axis,sign,weight}] of interfaces.entries()){
      const v=sub(U[i],sum(map.map(([j,w])=>mul(U[j],w))))
      if(p.joint.kind==='bond')check(norm(v)<1e-9,err)
      if(r.joint){
        const q=r.joint.contact[k]
        check(q.i===i&&close(q.gap,p.joint.gap+sign*v[axis])&&close(q.area,weight)&&close(sign*q.force[axis],q.normal),err)
        if(p.joint.kind==='contact')check(close(norm(q.force),Math.abs(q.normal)),err)
      }
    }
  }
  if(p.analysis==='modal'){
    function reduced(full){
      for(const {i,map} of interfaces){
        for(const [j,w] of map)full[j]=sum([full[j],mul(full[i],w)])
        full[i]=[0,0,0]
      }
      for(const d of supports.keys())full[Math.floor(d/3)][d%3]=0
      return full.flat()
    }
    const previous=[]
    for(const {U,hz} of r.modes){
      constraints(U)
      const mass=X.map(()=>[0,0,0])
      T.forEach((t,e)=>{
        const {rho,V}=m.cells[e],total=sum(t.map(i=>U[i]))
        for(const i of t)mass[i]=sum([mass[i],mul(sum([U[i],total]),rho*1e-12*V/20)])
      })
      const u=U.flat(),v=mass.flat(),n=Math.sqrt(inner(u,v))
      for(const [old,l] of previous)check(Math.abs(inner(old,v))<1e-6*l*n,err)
      previous.push([u,n])
      const y=reduced(mass),z=reduced(stress(m,U).internal),w=(2*Math.PI*hz)**2
      axpy(z,-w,y)
      check(mag(z)<1e-6*w*mag(y),err)
    }
    return
  }
  constraints(r.U)
  const {S,energy,strain,internal}=stress(m,r.U)
  check(close(r.strain,strain)&&close(r.energy,energy)&&S.every((v,i)=>same(r.S[i],v)),err)
  const rhs=X.map((_,i)=>sum([at(m.F,i),r.R[i]]))
  if(p.joint){
    const j=r.joint
    check(j.contact.length===interfaces.length&&j.tri.length===m.interfaceTriangles.length&&
      m.interfaceTriangles.every((t,i)=>same(t,j.tri[i]))&&j.closed===j.contact.filter(q=>q.closed).length,err)
    j.contact.forEach(({i,force},k)=>{
      rhs[i]=sum([rhs[i],force])
      for(const [l,w] of interfaces[k].map)rhs[l]=sub(rhs[l],mul(force,w))
    })
  }
  const scale=Math.max(r.zeroWork?1:1e-8,...internal.map(norm),...X.map((_,i)=>norm(at(m.F,i))))
  check(same(sum(r.R),r.reaction)&&same(sum(m.forces),r.forces)&&
    r.R.every((v,i)=>v.every((x,j)=>supports.has(3*i+j)||x===0))&&
    rhs.every((v,i)=>norm(sub(v,internal[i]))<1e-7*scale),err)
  check(r.probes.length===m.targets.length&&m.targets.every(({weights,area},i)=>
    same(r.probes[i],mul(sum([...weights].map(([k,w])=>mul(r.U[k],w))),1/area))),err)
}
function assessment(p,a,verify=true){
  const high=quadratic.options(p),width=high?10:4
  const modal=p.analysis==='modal',vol=p.bodies.reduce((s,b)=>s+b.volume,0)
  check(a?.length===3,'网格级数不完整。')
  const valid=(U,n)=>U?.length===n&&U.every(x=>finite(x,3))
  const expectedMass=p.bodies.reduce((s,b)=>s+b.rho*b.volume*1e-9,0)
  for(const [i,r] of a.entries()){
    if(high){
      const c=r.resources
      check(Number.isInteger(c?.free)&&c.free>0&&c.free<=3*r.X.length&&Number.isInteger(c.bandwidth)&&
        c.bandwidth>0&&c.bandwidth<=1200&&c.bandBytes===8*c.free*c.bandwidth&&c.bandBytes<=32000000&&
        Number.isInteger(c.wasmBytes)&&c.wasmBytes>=c.bandBytes,'求解资源记录不完整。')
    }
    check(high?r.element==='TET10'&&Number.isInteger(r.corners)&&r.corners>=4&&r.corners<r.X.length&&finite(r.reactionMoment,3)&&finite(r.momentOrigin,3):!r.element||r.element==='TET4','单元类型或中边节点不一致。')
    check(r.level===[5,8,12][i]&&r.X.length>=4&&r.X.length<=2500&&valid(r.X,r.X.length)&&
      r.T.length>0&&r.T.length<=30000&&r.T.every(t=>finite(t,width)&&new Set(t).size===width&&t.every(k=>Number.isInteger(k)&&k>=0&&k<r.X.length))&&
      r.quality>.002&&Math.abs(r.volume/vol-1)<2e-5&&r.ranges.length===p.bodies.length,'体网格校验失败。')
    if(modal){
      check(r.modes?.length===4&&r.orth>=0&&r.orth<1e-6&&Math.abs(r.kg/expectedMass-1)<2e-5&&r.modes.every((v,j)=>Number.isFinite(v.hz)&&v.hz>0&&
        (!j||v.hz>=r.modes[j-1].hz-1e-6)&&v.residual>=0&&v.residual<1e-6&&valid(v.U,r.X.length)&&Math.abs(Math.max(...v.U.map(norm))-1)<1e-8),'频率或振型复核失败。')
    }else{
      check(valid(r.U,r.X.length)&&r.S?.length===r.T.length*(high?4:1)&&r.S.every(s=>finite(s,6))&&valid(r.R,r.X.length)&&
        finite(r.reaction,3)&&finite(r.forces,3)&&(r.energy>0||r.zeroWork&&r.energy===0)&&Number.isFinite(r.energy)&&Number.isFinite(r.strain)&&
        r.probes?.length>0&&r.probes.every(x=>finite(x,3))&&['force','moment','energy','residual','fixed'].every(key=>r.errors?.[key]>=0&&r.errors[key]<1e-7),'场数据、工况或数值复核不一致，已停止显示。')
      if(p.joint){
        check(r.joint?.kind===p.joint.kind&&r.joint.contact?.length>0&&r.joint.contact.every(c=>c.area>0&&
        Number.isInteger(c.i)&&c.i>=r.ranges[1].from&&c.i<r.X.length&&
        finite([c.gap,c.normal,c.pressure],3)&&finite(c.force,3)&&Math.abs(c.pressure*c.area-c.normal)<1e-7&&
        (p.joint.kind==='bond'||c.gap>=-1e-7&&c.normal>=-1e-6*Math.max(1,Math.abs(r.joint.normal))&&(c.closed?Math.abs(c.gap)<1e-7:c.normal===0))),'接触状态复核失败。')
        const j=r.joint,ids=new Set(j.contact.map(c=>c.i))
        check(j.tri?.length&&j.tri.every(t=>finite(t,3)&&t.every(k=>ids.has(k)))&&ids.size===j.contact.length&&
          norm(sub(j.force,sum(j.contact.map(c=>c.force))))<1e-7&&Math.abs(j.normal-j.contact.reduce((s,c)=>s+c.normal,0))<1e-7,'接触状态复核失败。')
      }
    }
    if(verify)verifyFields(p,r)
  }
  const refined=a.slice(1).every((r,i)=>r.T.length>a[i].T.length)
  if(modal){
    // Only original surface vertices shared across levels enter the shape check.
    const keys=a.map(r=>r.ranges.flatMap((range,i)=>{
      const pts=p.bodies[i].v,ids=[]
      for(let j=0;j<pts.length;j+=3){
        const x=sum([pts.slice(j,j+3),range.shift])
        const k=r.X.findIndex((v,l)=>l>=range.from&&l<range.to&&Math.abs(x[0]-v[0])<1e-6&&norm(sub(v,x))<1e-6)
        ids.push(k)
      }
      return ids
    }))
    const results=a[2].modes.map((_,k)=>{
      const change=a.slice(1).map((r,i)=>{
        const u=r.modes[k],v=a[i].modes[k],x=[],y=[]
        keys[i].forEach((l,j)=>{
          const z=keys[i+1][j]
          if(l>=0&&z>=0){x.push(...v.U[l]);y.push(...u.U[z])}
        })
        const mac=inner(x,y)**2/(inner(x,x)*inner(y,y))||0
        return {df:Math.abs(v.hz/u.hz-1),mac}
      })
      return {change,ok:refined&&change.every(v=>v.df<=.02&&v.mac>=.9)}
    })
    return {modes:results,ok:results.every(r=>r.ok)}
  }
  const changes=a.slice(1).map((r,i)=>{
    const old=a[i],v=r.probes.flat(),u=old.probes.flat()
    return {displacement:mag(u.map((x,i)=>x-v[i]))/Math.max(1e-14,mag(v)),energy:Math.abs(old.energy-r.energy)/Math.max(1e-16,r.energy),
      interface:p.joint?norm(sub(old.joint.force,r.joint.force))/Math.max(1e-10,norm(r.joint.force)):0}
  })
  return {changes,ok:refined&&a.every(r=>!r.zeroWork&&r.strain<=.01)&&changes.every(c=>Object.values(c).every(x=>x<=.02))}
}
return {geometry,prepare,solve,assessment}
})()
if(typeof module!=='undefined')module.exports=PocketMechanics
