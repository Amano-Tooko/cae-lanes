// Straight-sided C3D10. Only the analysis mesh is elevated. No projection onto CAD.
const Tet10=(()=>{
const edges=[[0,1],[1,2],[2,0],[0,3],[1,3],[2,3]]
const alpha=(1-1/Math.sqrt(5))/4
const quadrature=[0,1,2,3].map(i=>[0,1,2,3].map(j=>alpha+(i===j?1/Math.sqrt(5):0)))
function elevate(X,T){
  const mid=new Map()
  function edge(i,j){
    const key=Math.min(i,j)*2500+Math.max(i,j)
    if(!mid.has(key)){
      if(X.length>=2500)throw Error('TET10 超过 2500 节点。请简化模型或手动选择 TET4。')
      mid.set(key,X.length)
      X.push(X[i].map((x,d)=>(x+X[j][d])/2))
    }
    return mid.get(key)
  }
  for(const t of T)t.push(...edges.map(([a,b])=>edge(t[a],t[b])))
  return face=>face.map((a,i)=>edge(a,face[(i+1)%3]))
}
function gradients(g,b){
  const G=g.map((v,i)=>v.map(x=>(4*b[i]-1)*x))
  for(const [i,j] of edges)G.push(g[i].map((x,d)=>4*(b[j]*x+b[i]*g[j][d])))
  return G
}
function basis(b){
  return [...b.map(x=>x*(2*x-1)),...edges.map(([i,j])=>4*b[i]*b[j])]
}
function options(p){
  if(p.element===undefined||p.element==='TET4')return false
  if(p.element!=='TET10')throw Error('未知单元类型。')
  if(p.analysis!=='static'||p.joint||p.bodies.length!==1)throw Error('TET10 仅支持单件静力。装配、接触或模态请先选 TET4。')
  if((p.geometryOrder??1)!==1)throw Error('仅支持直边单元，暂不支持曲边。')
  return true
}
// Straight geometry: clip corner tetrahedra, then sample the true quadratic
// displacement and the linear stress polynomial separately on each side.
function surface(r,z,fe){
  const corners=r.T.map(t=>t.slice(0,4))
  const base=z===null?{X:r.X,tri:fe.faces(corners)}:fe.section({...r,T:corners},z)
  const X=r.X.slice(),U=r.U.slice(),tri=[],stress=[]
  for(const [i,j,k,e] of base.tri){
    const ids=r.T[e],{G}=fe.jac(r.X,ids.slice(0,4))
    const a=base.X[i],b=base.X[j],c=base.X[k]
    const half=(u,v)=>u.map((x,d)=>(x+v[d])/2)
    const start=X.length
    for(const x of [a,b,c,half(a,b),half(b,c),half(c,a)]){
      const d=fe.sub(x,r.X[ids[0]])
      const bary=G.map((g,h)=>fe.dot(g,d)+(h?0:1))
      const N=basis(bary)
      X.push(x)
      U.push(fe.sum(ids.map((id,h)=>fe.mul(r.U[id],N[h]))))
      const s=[0,0,0,0,0,0]
      for(let q=0;q<4;q++){
        const weight=(bary[q]-alpha)*Math.sqrt(5)
        for(let l=0;l<6;l++)s[l]+=weight*r.S[e*4+q][l]
      }
      stress.push(s)
    }
    for(const [u,v,w] of [[0,3,5],[3,1,4],[4,2,5],[3,4,5]])
      tri.push([start+u,start+v,start+w,e])
  }
  return {X,U,tri,stress}
}
return {edges,quadrature,elevate,gradients,basis,options,surface}
})()
if(typeof module!=='undefined')module.exports=Tet10
