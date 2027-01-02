// C3D4 constant-strain tetrahedra. Units mm, N and MPa.
const SolidFE=(()=>{
const norm=a=>Math.hypot(...a)
const sub=(a,b)=>a.map((x,i)=>x-b[i])
const mul=(a,t)=>a.map(x=>x*t)
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
const cross=([x,y,z],[a,b,c])=>[y*c-z*b,z*a-x*c,x*b-y*a]
const sum=v=>v.reduce((a,b)=>a.map((x,i)=>x+b[i]),[0,0,0])
const requireOk=(ok,message)=>{if(!ok)throw Error(message)}
function surface(p){
  const X=[],T=[],ids=new Map(),map=[],owners=new Map()
  for(let i=0;i<p.v.length;i+=3){
    const a=p.v.slice(i,i+3),key=a.join(',')
    if(!ids.has(key)){ids.set(key,X.length);X.push(a)}
    map.push(ids.get(key))
  }
  const span=Math.max(...[0,1,2].map(i=>Math.max(...X.map(a=>a[i]))-Math.min(...X.map(a=>a[i]))))
  for(let i=0;i<p.t.length;i+=3){
    const t=p.t.slice(i,i+3).map(j=>map[j])
    t.forEach((j,k)=>{
      const edge=j+','+t[(k+1)%3]
      requireOk(!owners.has(edge),'重复面或非流形网格。');owners.set(edge,T.length)
    })
    T.push(t)
  }
  const n=T.map(([a,b,c])=>cross(sub(X[b],X[a]),sub(X[c],X[a])))
  const normals=n.map(a=>mul(a,1/norm(a)))
  const groups=[],group=[]
  T.forEach((t,i)=>{
    if(group[i]!==undefined)return
    const normal=normals[i],base=X[t[0]],stack=[i],faces=[]
    group[i]=groups.length
    while(stack.length){
      const f=stack.pop(),a=T[f]
      faces.push(f)
      for(let j=0;j<3;j++){
        const k=owners.get(a[(j+1)%3]+','+a[j])
        requireOk(k!==undefined,'实体未闭合。')
        if(group[k]===undefined&&dot(normals[k],normal)>1-1e-10&&
           T[k].every(v=>Math.abs(dot(sub(X[v],base),normal))<=1e-6*span)){
          group[k]=groups.length;stack.push(k)
        }
      }
    }
    groups.push({normal,base,faces,area:faces.reduce((s,k)=>s+norm(n[k])/2,0)})
  })
  return {X,T,group,groups,span}
}
function faces(T){
  const map=new Map()
  T.forEach(([a,b,c,d],i)=>{
    for(const t of [[a,c,b],[a,b,d],[a,d,c],[b,c,d]]){
      const key=t.slice().sort((a,b)=>a-b).join(',')
      if(map.has(key))map.delete(key)
      else map.set(key,[...t,i])
    }
  })
  return [...map.values()]
}
// Clip the undeformed mesh at Z = z. Auxiliary nodes exist only in the renderer.
// The last index of each visible triangle always refers to the original tetrahedron.
function section({X,U,T},z){
  const P=X.slice(),D=U.slice(),tri=[],links=new Map()
  const below=i=>X[i][2]<z
  function split(i,j){
    if(i>j)return split(j,i)
    if(X[i][2]===z)return i
    if(X[j][2]===z)return j
    const k=i+','+j
    if(links.has(k))return links.get(k)
    const f=(z-X[i][2])/(X[j][2]-X[i][2])
    const lerp=a=>sum([mul(a[i],1-f),mul(a[j],f)])
    const id=P.length
    P.push(lerp(X));D.push(lerp(U));links.set(k,id)
    return id
  }
  function fan(ids,owner){
    for(let i=1;i+1<ids.length;i++)tri.push([ids[0],ids[i],ids[i+1],owner])
  }
  for(const [a,b,c,k] of faces(T)){
    const t=[a,b,c],out=[]
    t.forEach((i,h)=>{
      const j=t[(h+1)%3]
      if(below(i))out.push(i)
      if(below(i)!==below(j))out.push(split(i,j))
    })
    fan(out,k)
  }
  T.forEach((t,k)=>{
    if(!t.some(below)||t.every(below))return
    const crossings=new Set()
    for(const i of t)if(below(i))for(const j of t)if(!below(j))crossings.add(split(i,j))
    if(crossings.size<3)return
    const ids=[...crossings],o=mul(sum(ids.map(i=>P[i])),1/ids.length)
    const angle=i=>Math.atan2(P[i][1]-o[1],P[i][0]-o[0])
    fan(ids.sort((a,b)=>angle(a)-angle(b)),k)
  })
  return {X:P,U:D,tri}
}
function jac(X,t){
  const [o,a,b,c]=t.map(i=>X[i]),u=sub(a,o),v=sub(b,o),w=sub(c,o)
  const d=dot(u,cross(v,w))
  requireOk(Number.isFinite(d)&&Math.abs(d)>1e-14,'退化四面体。')
  const G=[cross(v,w),cross(w,u),cross(u,v)].map(q=>mul(q,1/d))
  return {G:[mul(sum(G),-1),...G],V:d/6}
}
function mesh(p,level){
  const {X:V,T:B,group,groups,span}=surface(p)
  const ft=groups[group[p.fix]],lt=groups[group[p.load]]
  requireOk(p.advanced||ft&&lt&&ft!==lt,'请先选两个不同的面。')
  const lo=[0,1,2].map(i=>Math.min(...V.map(a=>a[i])))
  const hi=[0,1,2].map(i=>Math.max(...V.map(a=>a[i])))
  const sz=sub(hi,lo),tol=span*1e-6
  const X=[],T=[],ids=new Map()
  function node(v){
    const key=v.map(x=>Math.round(x/tol*100)).join()
    if(!ids.has(key)){
      requireOk(X.length<1750,'超过本机 1750 节点，请切换电脑端 Gmsh。')
      ids.set(key,X.length);X.push(v)
    }
    return ids.get(key)
  }
  function tet(...t){
    if(jac(X,t).V<0)[t[0],t[1]]=[t[1],t[0]]
    T.push(t)
  }
  const axis=groups.every(g=>Math.max(...g.normal.map(Math.abs))>1-1e-10)
  if(axis&&groups.length===6&&Math.abs(sz.reduce((a,b)=>a*b)-p.volume)<p.volume*1e-6){
    const N=sz.map(x=>Math.max(2,Math.ceil(x*level/span)))
    if(N.reduce((n,k)=>n*(k+1),1)>1750)N.forEach((n,i)=>N[i]=Math.min(11,n))
    const at=a=>node(a.map((x,i)=>lo[i]+x*sz[i]/N[i]))
    for(let i=0;i<N[0];i++)for(let j=0;j<N[1];j++)for(let k=0;k<N[2];k++){
      // Mirrored Kuhn splits agree on shared square faces.
      const dir=[i,j,k].map(q=>q%2?-1:1),origin=[i+i%2,j+j%2,k+k%2]
      for(let u=0;u<3;u++)for(let v=0;v<3;v++)if(u!==v){
        const b=origin.slice();b[u]+=dir[u]
        const c=b.slice();c[v]+=dir[v]
        tet(at(origin),at(b),at(c),at(origin.map((x,d)=>x+dir[d])))
      }
    }
  }else{
    // Split an existing planar cap and extrude conformingly. No voxel approximation.
    const top=groups.filter(g=>g.normal[2]>1-1e-10)
    requireOk(top.length===1&&groups.filter(g=>g.normal[2]<-1+1e-10).length===1&&
      V.every(a=>Math.min(hi[2]-a[2],a[2]-lo[2])<tol)&&groups.every(g=>Math.abs(g.normal[2])<1e-8||Math.abs(g.normal[2])>1-1e-10)&&
      Math.abs(p.volume-top[0].area*sz[2])<1e-6*p.volume,'本机限小型长方体和沿 Z 直拉伸件，请改用工作站。')
    const m=[5,8,12].indexOf(level)+1,L=Math.min(6,2*Math.ceil(Math.max(m,sz[2]*level/span)/2))
    const layer=(i,k)=>node([X[i][0],X[i][1],lo[2]+sz[2]*k/L])
    function prism(...t){
      t.sort((a,b)=>X[a][0]-X[b][0]||X[a][1]-X[b][1])
      for(let k=0;k<L;k++){
        // Alternate prism diagonals to mirror the thickness direction.
        if(k)t.reverse()
        const [a,b,c]=t.map(i=>layer(i,k)),[d,e,f]=t.map(i=>layer(i,k+1))
        tet(a,b,c,f);tet(a,b,e,f);tet(a,d,e,f)
      }
    }
    // Retain every boundary chord. Reuse the planar Delaunay kernel for the cap.
    const rim=new Map()
    for(const i of top[0].faces)B[i].forEach((a,j)=>{
      const b=B[i][(j+1)%3]
      if(!rim.delete(b+','+a))rim.set(a+','+b,[a,b])
    })
    const h=span/level,plane=[],walls=[]
    const point=a=>{plane.push(a);return plane.length-1}
    const base=new Map(),corner=i=>{
      if(!base.has(i))base.set(i,point(V[i].slice(0,2)))
      return base.get(i)
    }
    for(const [a,b] of rim.values()){
      let i=corner(a)
      const len=Math.ceil(norm(sub(V[b],V[a]))/h)
      for(let j=1;j<=len;j++){
        const y=j===len?corner(b):point([0,1].map(k=>V[a][k]+(V[b][k]-V[a][k])*j/len))
        walls.push([i,y]);i=y
      }
    }
    function inside([x,y]){
      let count=0
      for(const [a,b] of walls){
        const [u,v]=plane[a],[s,t]=plane[b]
        if((v>y)!==(t>y)&&x<u+(s-u)*(y-v)/(t-v))count++
      }
      return count%2
    }
    const nx=Math.ceil(sz[0]/h),ny=2*Math.ceil(sz[1]/(h*Math.sqrt(3)))
    for(let ix=0;ix<nx;ix++)for(let iy=1;iy<ny;iy++){
      if(iy%2===0&&ix===0)continue
      const x=lo[0]+(ix+(iy%2)*.5)*sz[0]/nx,y=lo[1]+iy*sz[1]/ny
      if(inside([x,y])&&walls.every(([i,j])=>FEA.segment([x,y],plane[i],plane[j])>.36*h))point([x,y])
    }
    const pair=(a,b)=>a<b?a+','+b:b+','+a
    for(let pass=0;pass<8;pass++){
      requireOk(plane.length*(L+1)<=1750,'超过本机节点上限，请切换工作站。')
      const triangles=FEA.triangulate(plane,[...lo.slice(0,2),...hi.slice(0,2)],span)
      const keys=new Set()
      for(const t of triangles)t.forEach((a,j)=>keys.add(pair(a,t[(j+1)%3])))
      const missing=walls.filter(([a,b])=>!keys.has(pair(a,b)))
      if(!missing.length){
        const cap=plane.map(a=>node([...a,lo[2]]))
        for(const t of triangles)if(inside([0,1].map(i=>t.reduce((v,j)=>v+plane[j][i]/3,0))))prism(...t.map(j=>cap[j]))
        break
      }
      for(const wall of missing){
        const [a,b]=wall,i=point(plane[a].map((x,j)=>(x+plane[b][j])/2))
        wall[1]=i;walls.push([i,b])
      }
    }
    requireOk(T.length,'局部间隙过小，无法恢复全部边界。')
  }
  if(p.advanced)return {X,T,level}
  let area=0,fixedArea=0
  const hold=new Set(),w=X.map(()=>0)
  for(const t of faces(T)){
    const a=t.slice(0,3),[o,b,c]=a.map(j=>X[j])
    const on=g=>a.every(j=>Math.abs(dot(g.normal,sub(X[j],g.base)))<tol)
    const size=norm(cross(sub(b,o),sub(c,o)))/2
    if(on(ft)){fixedArea+=size;a.forEach(j=>hold.add(j))}
    if(on(lt)){area+=size;a.forEach(j=>w[j]+=size/3)}
  }
  requireOk(Math.abs(area/lt.area-1)<1e-5&&Math.abs(fixedArea/ft.area-1)<1e-5,'选面无法唯一映射，请选完整端面或使用工作站。')
  requireOk([...hold].every(i=>!w[i]),'固定面与受力面不能相邻。')
  return {X,T,w:w.map(x=>x/area),area,hold,level}
}
function solve(M,p,{X,T,w,area,hold,level}){
  const adj=X.map(()=>new Set())
  for(const t of T)for(const a of t)for(const b of t)adj[a].add(b)
  const order=[adj.reduce((i,v,j)=>adj[i].size<=v.size?i:j,0)],used=new Set(order)
  for(const a of order){
    for(const b of [...adj[a]].sort((i,j)=>adj[i].size-adj[j].size)){
      if(!used.has(b)){used.add(b);order.push(b)}
    }
  }
  requireOk(used.size===X.length,'存在不连通的实体。')
  const rank=[]
  order.forEach((a,i)=>rank[a]=i)
  const n=X.length*3,id=(a,i)=>rank[a]*3+i
  let B=0
  for(const t of T)for(const a of t)for(const b of t)B=Math.max(B,id(a,2)-id(b,0)+1)
  requireOk(n*B<=3200000&&B<=1000,'本机矩阵带宽超限，请切换 Gmsh 工作站。')
  const start=M.buffer(),pages=Math.ceil((start+8*n*(1+B))/65536)
  if(M.memory.buffer.byteLength<pages*65536)M.memory.grow(pages-M.memory.buffer.byteLength/65536)
  const rhs=new Float64Array(M.memory.buffer,start,n),K=new Float64Array(M.memory.buffer,start+n*8,n*B)
  K.fill(0)
  const mu=p.E/(2*(1+p.nu)),la=2*mu*p.nu/(1-2*p.nu)
  let volume=0,quality=1
  const F=w.map(a=>mul(p.force,a))
  F.forEach((v,a)=>v.forEach((x,i)=>{rhs[id(a,i)]=x;if(hold.has(a))K[id(a,i)*B]=1}))
  const cells=T.map(t=>{
    const {G,V}=jac(X,t)
    requireOk(V>0,'负体积单元。')
    volume+=V
    let sq=0
    for(let a=0;a<4;a++)for(let b=0;b<a;b++)sq+=norm(sub(X[t[a]],X[t[b]]))**2
    quality=Math.min(quality,12*(3*V)**(2/3)/sq)
    t.forEach((a,u)=>{
      if(hold.has(a))return
      t.forEach((b,v)=>{
        if(hold.has(b)||rank[b]<rank[a])return
        const g=G[u],h=G[v],c=mu*dot(g,h)
        for(let i=0;i<3;i++)for(let j=0;j<3;j++){
          const I=id(a,i),J=id(b,j)
          if(J>=I)K[I*B+J-I]+=V*((i===j?c:0)+la*g[i]*h[j]+mu*g[j]*h[i])
        }
      })
    })
    return {G,V}
  })
  requireOk(quality>.002&&Math.abs(volume/p.volume-1)<2e-5,'网格质量过低或体积不符，请改用工作站。')
  requireOk(M.factor(n,B)===1,'矩阵奇异，检查固定面。')
  const U=X.map((_,i)=>[0,1,2].map(j=>rhs[id(i,j)])),internal=X.map(()=>[0,0,0])
  let strain=0,energy=0
  const S=T.map((t,k)=>{
    const {G,V}=cells[k]
    const d=[0,1,2].map(i=>sum(t.map((v,j)=>mul(G[j],U[v][i]))))
    const trace=d[0][0]+d[1][1]+d[2][2]
    const stress=d.map((g,i)=>g.map((x,j)=>{
      const e=(x+d[j][i])/2;strain=Math.max(strain,Math.abs(e))
      const s=(i===j?la*trace:0)+2*mu*e
      energy+=.5*s*e*V
      return s
    }))
    t.forEach((a,i)=>stress.forEach((s,j)=>internal[a][j]+=dot(s,G[i])*V))
    return [stress[0][0],stress[1][1],stress[2][2],stress[0][1],stress[0][2],stress[1][2]]
  })
  const reaction=sum([...hold].map(i=>internal[i]))
  const applied=F.map((a,i)=>hold.has(i)?internal[i]:a),scale=norm(p.force)
  const span=Math.max(...X.map(x=>norm(sub(x,X[0]))))
  const ext=F.reduce((s,f,i)=>s+dot(f,U[i])/2,0)
  const errors={force:norm(sum(applied))/scale,moment:norm(sum(applied.map((f,i)=>cross(sub(X[i],X[0]),f))))/(span*scale),
    residual:Math.max(...applied.map((a,i)=>norm(sub(a,internal[i]))))/scale,
    fixed:Math.max(...[...hold].map(i=>norm(U[i]))),energy:Math.abs(ext/energy-1)}
  requireOk(energy>0&&Object.values(errors).every(x=>x<1e-7),'本机平衡、残差或能量复核失败。')
  return {X,T,U,S,quality,area,volume,level,tip:sum(U.map((u,i)=>mul(u,w[i]))),energy,reaction,strain,errors}
}
return {mesh,faces,section,surface,solve,norm,sub,dot,sum,mul,jac,cross}
})()
if(typeof module!=='undefined')module.exports=SolidFE
