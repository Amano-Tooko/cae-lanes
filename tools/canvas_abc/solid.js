// Loaded on demand only by the loopback desktop. No remote textures or loaders.
import * as T from './three.module.min.js'
import {OrbitControls} from './OrbitControls.js'

export function solid(canvas, data) {
  const renderer=new T.WebGLRenderer({canvas, alpha:true,antialias:true})
  renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,2))
  const scene=new T.Scene()
  const camera=new T.OrthographicCamera(-1,1,1,-1,.01,10000)
  camera.up.set(0,0,1)
  const controls=new OrbitControls(camera,canvas)
  controls.minZoom=.25
  controls.maxZoom=24
  controls.screenSpacePanning=true
  const span=Math.hypot(...data.mm)
  camera.near=span/1000
  camera.far=span*15
  const objects=[]
  const surface=new T.MeshStandardMaterial({color:0x85ade0,metalness:.21,roughness:.53,side:T.DoubleSide,
    polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1})
  const cap=new T.MeshStandardMaterial({color:0xffb251,metalness:.04,roughness:.62,side:T.DoubleSide,
    polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1})
  const ink=new T.LineBasicMaterial({color:0x264761,transparent:true,opacity:.84})
  const addLight=(color,power,x,y,z)=>{
    const light=new T.DirectionalLight(color,power)
    light.position.set(x,y,z)
    scene.add(light)
  }
  scene.add(new T.AmbientLight(0xe6f0ff,.76))
  addLight(0xfff8ed,2.04,1,-1,2.8)
  addLight(0xcde9ff,1.28,-2,2,.8)
  addLight(0xc4dcfc,.64,.2,-.6,-2)
  function geometry(src){
    const group=new T.Group()
    for(const key of ['surface','cut']){
      if(!src[key].length)continue
      const g=new T.BufferGeometry()
      g.setAttribute('position',new T.Float32BufferAttribute(src.vertices,3))
      g.setIndex(src[key])
      g.translate(...data.center.map(v=>-v))
      g.computeVertexNormals()
      const model=new T.Mesh(g,key==='surface'?surface:cap)
      const lines=new T.LineSegments(new T.EdgesGeometry(g,18),ink)
      group.add(model,lines)
    }
    objects.push(group)
    scene.add(group)
    return group
  }
  const full=geometry(data.whole)
  let half=null, raf=0, stopped=false, bounds
  function render(){
    if(raf||stopped)return
    raf=requestAnimationFrame(()=>{
      raf=0
      renderer.render(scene,camera)
      canvas.dataset.drawn='true'
    })
  }
  function fit(){
    const w=canvas.clientWidth, h=canvas.clientHeight
    if(!w || !h || stopped)return
    renderer.setSize(w,h,false)
    const a=w/h
    const height=Math.max(bounds.y,bounds.x/a,span*.25)*1.20
    camera.left=-height*a/2; camera.right=-camera.left
    camera.top=height/2; camera.bottom=-camera.top
    camera.updateProjectionMatrix()
    render()
  }
  function set(view){
    if(view==='cut' && !data.half)return
    if(view==='cut' && !half)half=geometry(data.half)
    if(half)half.visible=view==='cut'
    full.visible=view!=='cut'
    const direction={iso:[.52,-.91,.91],top:[0,-.0001,1],cut:[.05,-1,.43],focus:[.35,-.6,1.2]}[view]
    const box=new T.Box3().setFromObject(full,true)
    if(!full.visible)box.min.y=0
    const center=box.getCenter(new T.Vector3())
    controls.target.copy(center)
    camera.position.set(...direction).normalize().multiplyScalar(span*3).add(center)
    camera.zoom=view==='focus'?4:1
    controls.update()
    camera.updateMatrixWorld()
    bounds=box.applyMatrix4(camera.matrixWorldInverse).getSize(new T.Vector3())
    canvas.dataset.view=view
    fit()
  }
  controls.addEventListener('change',render)
  const observer=new ResizeObserver(fit)
  observer.observe(canvas)
  set('iso')
  const reset=()=>set('iso')
  canvas.addEventListener('dblclick',reset)
  return {
    set,
    dispose(){
      stopped=true
      cancelAnimationFrame(raf)
      observer.disconnect()
      canvas.removeEventListener('dblclick',reset)
      controls.removeEventListener('change',render)
      controls.dispose()
      for(const group of objects)group.traverse(m=>m.geometry?.dispose())
      surface.dispose(); cap.dispose(); ink.dispose()
      renderer.dispose()
      renderer.forceContextLoss()
    }
  }
}
