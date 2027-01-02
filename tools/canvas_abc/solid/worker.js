self.onmessage=async e=>{
  try{
    const {params,wasm,grids}=e.data
    const {instance}=await WebAssembly.instantiate(wasm,{})
    const fields=[]
    for(const level of [5,8,12]){
      postMessage({stage:'本机 · 体网格 '+level})
      if(params.analysis){
        const g=grids?.[fields.length]
        if(grids&&(g?.level!==level||!Array.isArray(g.meshes)||g.meshes.length!==params.bodies.length))throw Error('工作站体网格与工况不匹配。')
        const started=performance.now()
        const result=PocketMechanics.solve(instance.exports,params,level,g?.meshes)
        if(result.resources)result.resources.solveMs=performance.now()-started
        fields.push(result)
        continue
      }
      const mesh=SolidFE.mesh(params,level)
      postMessage({stage:'本机 · 求解 '+mesh.T.length+' 个四面体'})
      fields.push(SolidFE.solve(instance.exports,params,mesh))
    }
    postMessage({fields})
  }catch(err){
    const memory=err instanceof RangeError||err instanceof WebAssembly.RuntimeError
    postMessage({error:memory&&e.data?.params?.element==='TET10'?'TET10 内存不足，请简化模型或手动选择 TET4。':err.message})
  }
}
