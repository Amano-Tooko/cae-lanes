self.onmessage=async e=>{
  try{
    const {params,wasm}=e.data
    const {instance}=await WebAssembly.instantiate(wasm,{})
    const fields=[]
    for(const level of [5,8,12]){
      postMessage({stage:'本机 · 体网格 '+level})
      const mesh=SolidFE.mesh(params,level)
      postMessage({stage:'本机 · 求解 '+mesh.T.length+' 个四面体'})
      fields.push(SolidFE.solve(instance.exports,params,mesh))
    }
    postMessage({fields})
  }catch(e){postMessage({error:e.message})}
}
