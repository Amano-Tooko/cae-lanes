;(()=>{
'use strict'
const $=k=>document.getElementById('sl-'+k),dialog=document.getElementById('solidLab'),canvas=$('view')
const cache={},significant=x=>String(+x.toPrecision(6))
const hasStep=!!document.getElementById('cad-occBin')
const names={box:'长方体',cyl:'圆柱',ball:'球体',lift:'拉伸',spin:'旋转体',hole:'通孔'}
const modes={cut:'切除',join:'并集',common:'交集'}
let pendingFeature=false
let part,geom,sketch,stack=[],future=[],editing=-1,picked,aim=false,seq=0,job,timer,prepared
let T,orbit,renderer,scene,camera,controls,solid,lines,mark,frame=0,observer,loadView,keepLines=true
const msg=(s,err=false)=>{$('msg').textContent=s;$('msg').classList.toggle('error',err)}
const fail=t=>{throw Error(t)}
const cue=(name,fn)=>$(name).onclick=fn
const empty=()=>({id:crypto.getRandomValues(new Uint32Array(4)).join('-'),name:'三维零件',ops:[],input:null})
// catalogue:start
function db(){
  return new Promise((resolve,reject)=>{
    const q=indexedDB.open('cae-solids-v1',1)
    q.onupgradeneeded=()=>q.result.createObjectStore('models',{keyPath:'id'})
    q.onsuccess=()=>resolve(q.result)
    q.onerror=()=>reject(q.error)
    q.onblocked=()=>reject(Error('3D storage is busy'))
  })
}
// On the guarded clients, compare and write in the same IndexedDB transaction.
const seenDates=new Map()
async function store(change){
  const b=await db()
  try{
    return await new Promise((resolve,reject)=>{
      const tx=b.transaction('models',change?'readwrite':'readonly'),s=tx.objectStore('models')
      const snapshot=change&&window.PocketGuard?structuredClone(change):null
      const q=snapshot?s.get(snapshot.id):change?s.put(change):s.getAll()
      if(snapshot)q.onsuccess=()=>{
        const old=q.result
        const known=seenDates.has(snapshot.id)
        if(known!==!!old||(old&&old.date!==seenDates.get(snapshot.id))){
          tx.abort()
          PocketGuard.warn('3D · 检测到其他页面的改动。为避免覆盖已停止保存。请先导出备份。')
          return
        }
        s.put(snapshot)
      }
      tx.oncomplete=()=>{
        if(snapshot)seenDates.set(snapshot.id,snapshot.date)
        resolve(q.result)
      }
      tx.onerror=tx.onabort=()=>reject(tx.error)
    })
  }finally{b.close()}
}
async function catalogue(){
  const list=document.getElementById('cadList')
  let all
  try{all=await store()}catch{window.PocketGuard?.warn('3D · 存储不可用。');document.getElementById('cadFolder').hidden=false;list.textContent='此页面不能保存三维项目，请及时导出。';return}
  if(window.PocketGuard)all=await PocketGuard.solids(all,()=>store())
  list.replaceChildren()
  document.getElementById('cadFolder').hidden=!all.length
  document.getElementById('cadCount').textContent='三维几何 · '+all.length+' 个项目'
  for(const d of all.sort((a,b)=>b.date-a.date)){
    const card=document.createElement('article'),label=document.createElement('b'),info=document.createElement('small'),open=document.createElement('button')
    label.textContent=d.name;info.textContent=d.info+(d.study?.pending?' · 待取回':d.study?.fields?' · 有三维结果':'');open.textContent='打开'
    label.append(info);card.append(label,open);list.append(card)
    open.onclick=()=>restoreSolid(d)
  }
}
// catalogue:end
function restoreSolid(d){
  seenDates.set(d.id,d.date)
  if(d.coupled)return coupling.open(d)
  start();commit(d,'restore')
}
async function unpack(name,binary=false){
  if(cache[name])return cache[name]
  const raw=atob(document.getElementById('cad-'+name).textContent)
  const packed=Uint8Array.from(raw,s=>s.charCodeAt(0))
  const stream=new Blob([packed]).stream().pipeThrough(new DecompressionStream('gzip'))
  const res=new Response(stream)
  return cache[name]=binary?new Uint8Array(await res.arrayBuffer()):await res.text()
}
const blob=s=>URL.createObjectURL(new Blob([s],{type:'text/javascript'}))
async function loadThree(){
  const core=blob(await unpack('core')),three=blob((await unpack('three')).replaceAll('./three.core.min.js',core))
  const orbitURL=blob((await unpack('orbit')).replaceAll('./three.module.min.js',three))
  try{T=await import(three);orbit=(await import(orbitURL)).OrbitControls}
  finally{[core,three,orbitURL].forEach(u=>URL.revokeObjectURL(u))}
}
// The world-axis compass follows the camera even when the model is magnified.
function compass(){
  const el=$('axes')
  el.style.display=geom?'block':'none'
  if(!geom)return
  const rotation=camera.quaternion.clone().invert()
  for(let i=0;i<3;i++){
    const d=new T.Vector3().setComponent(i,1).applyQuaternion(rotation)
    const group=el.children[i],end=group.firstElementChild,tag=group.lastElementChild
    end.setAttribute('x2',34+21*d.x);end.setAttribute('y2',34-21*d.y)
    tag.setAttribute('x',34+28*d.x);tag.setAttribute('y',37-28*d.y)
  }
}
function render(){
  if(!frame&&renderer)frame=requestAnimationFrame(()=>{frame=0;if(renderer){compass();renderer.render(scene,camera)}})
}
function cameraView(side='iso'){
  if(!renderer||!geom)return
  const w=canvas.clientWidth,h=canvas.clientHeight
  if(!w||!h)return
  const span=Math.hypot(...(geom.studyBox?.mm||geom.mm))
  const size=span*1.26*Math.max(1,h/w)/2
  renderer.setSize(w,h,false)
  camera.left=-size*w/h;camera.right=-camera.left;camera.top=size;camera.bottom=-size
  camera.near=span*.0001;camera.far=span*12
  if(side){
    const dir={top:[0,-.0001,1],front:[0,-1,0],iso:coupling.active?[1,-.28,.35]:[.67,-1,.86]}[side]
    camera.position.set(...dir).normalize().multiplyScalar(span*3)
    controls.target.set(0,0,0);camera.zoom=coupling.active&&side==='iso'&&w/h<1.65?1.23:1
  }
  camera.updateProjectionMatrix();controls.update();render()
}
function remove(mesh){
  if(!mesh)return
  scene.remove(mesh);mesh.geometry.dispose();mesh.material.dispose()
}
function clearView(){
  coupling.hide();sim.hide()
  for(const o of [mark,solid,lines])remove(o)
  solid=lines=mark=geom=picked=null;aim=false
  if(controls)controls.enabled=true
  $('details').textContent=''
  $('note').textContent='单位 mm · 单指旋转 · 双指缩放平移'
  render()
}
function display(data){
  if(!renderer){
    renderer=new T.WebGLRenderer({canvas,antialias:true,alpha:true,preserveDrawingBuffer:false})
    renderer.setPixelRatio(Math.min(2,devicePixelRatio))
    scene=new T.Scene();camera=new T.OrthographicCamera()
    camera.up.set(0,0,1)
    controls=new orbit(camera,canvas);controls.minZoom=.12;controls.maxZoom=70
    controls.addEventListener('change',render)
    scene.add(new T.AmbientLight(0xe5f4fc,1.25))
    for(const [v,i,c] of [[[.5,-.8,1.2],2,0xffffff],[[-.4,.8,.3],1.3,0xccedff],[[.4,.2,-1],.9,0xfff6dc]]){
      const d=new T.DirectionalLight(c,i);d.position.set(...v);scene.add(d)
    }
    observer=new ResizeObserver(()=>cameraView(null));observer.observe(canvas)
  }
  clearView()
  geom=data
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(data.v.slice(),3))
  g.setIndex(new T.BufferAttribute(data.t,1));g.translate(...data.center.map(n=>-n))
  solid=new T.Mesh(g,new T.MeshStandardMaterial({color:0x76aac4,side:T.DoubleSide,flatShading:true,roughness:.65,metalness:.13,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
  scene.add(solid)
  if(data.t.length<=270000){
    lines=new T.LineSegments(new T.EdgesGeometry(g,22),new T.LineBasicMaterial({color:0x1a4257,transparent:true,opacity:.8}))
    lines.visible=keepLines;scene.add(lines)
  }
  $('lines').disabled=!lines
  $('details').textContent=data.mm.map(significant).join(' × ')+' mm · '+(data.volume?significant(data.volume)+' mm³':'仅表面')+' · '+data.t.length/3+' 片'
  cameraView()
}
function stop(){
  seq++;clearTimeout(timer)
  if(job){job.terminate();job=null}
  $('apply').disabled=false
}
function enabled(){
  $('apply').disabled=!!geom&&!geom.volume
  $('sim').disabled=$('hole').disabled=!geom?.volume
  $('save').disabled=!geom
  $('undo').disabled=!stack.length
  $('redo').disabled=!future.length
  $('mode').hidden=!geom||editing===0&&!part.input||$('kind').value==='hole'
}
async function commit(next,reason='add',file=null,type=null){
  stop()
  const ticket=seq
  $('apply').disabled=true
  msg('在本机计算几何…')
  const report=problem=>{
    if(ticket!==seq)return
    stop();enabled();dialog.querySelector('.sl-panel').scrollTop=0;msg((problem||'无法建立模型')+(geom?' 原模型已保留。':''),true)
  }
  try{
    loadView??=loadThree()
    await loadView
    const occ=type==='step',src=(await unpack('man')).replaceAll('import.meta.url','self.location.href').replace('export default Module;','')
    const code=src+'\n'+(occ?await unpack('occ'):'')+'\n'+await unpack('worker')
    const args={ops:next.ops,input:next.input,wasm:await unpack('manBin',true),file,type,occ:occ?await unpack('occBin',true):null}
    if(ticket!==seq)return
    const url=blob(code)
    job=new Worker(url);URL.revokeObjectURL(url)
    timer=setTimeout(()=>report('建模超时，请简化模型。'),30000)
    job.onerror=e=>report(e.message)
    job.onmessage=async e=>{
      if(ticket!==seq)return
      if(e.data.error)return report(e.data.error)
      const data=e.data.ok
      try{display(data)}catch(err){return report('无法显示三维模型，请检查 WebGL 2。'+err.message)}
      if(reason==='add'){
        stack.push(part);if(stack.length>25)stack.shift()
        future=[]
      }else if(reason==='undo'){future.push(part);stack.pop()}
      else if(reason==='redo'){stack.push(part);future.pop()}
      else {stack=[];future=[]}
      if(file){next.input=data.input;sketch=null}
      part={...next,info:$('details').textContent,date:Date.now()}
      if(reason!=='restore')delete part.study
      $('registered').hidden=!part.sha||!!part.ops.length
      $('title').dataset.name='';$('title').textContent=part.name
      stop();const rev=seq
      editing=-1
      choose('box')
      dialog.querySelector('.sl-panel').scrollTop=0
      msg(data.volume?'已生成三维网格实体 · '+(part.study?.fields?'可进入三维仿真查看存档。':'可进入三维仿真选面。'):'未能验证闭合，仅供查看与导出。',!data.volume)
      if(reason==='restore')return
      if(reason==='benchmark'){sim.enter(true);return}
      if(reason==='restore')return
      try{await store(part);catalogue()}catch{if(seq===rev)msg('本机存档失败，请立即导出 STL。',true)}
    }
    job.postMessage(args)
  }catch(err){report(err.message)}
}
function start(source=null){
  stop();clearView()
  if(!dialog.open)dialog.showModal()
  stack=[];future=[];part=empty();sketch=source;$('registered').hidden=true
  editing=-1
  delete $('title').dataset.name;$('title').textContent=source?'草图转三维':'三维建模'
  dialog.querySelector('.sl-panel').scrollTop=0
  choose(source?'lift':'box')
  msg(source?'已读取 '+source.name+' V'+source.revision+' 的轮廓快照。设置拉伸高度或旋转角度。':(hasStep?'从基本体或本机 STEP、STL 开始。':'从基本体或本机 STL 开始。STEP 请使用工作站登记。')+'二维画布也可点「转三维」。')
}
function leave(){
  stop();clearView();dialog.close()
  observer?.disconnect();controls?.dispose();renderer?.dispose()
  observer=renderer=controls=scene=camera=null
  cancelAnimationFrame(frame);frame=0
  part=sketch=null;stack=[];future=[]
}
const title={x:'中心 X',y:'中心 Y',z:'底面 Z',l:'长 mm',w:'宽 mm',h:'高 mm',r:'半径 mm',axis:'轴 X 坐标',angle:'角度 °'}
const form={box:['l','w','h','x','y','z'],cyl:['r','h','x','y','z'],ball:['r','x','y','z'],lift:['h'],spin:['axis','angle'],hole:['r']}
function choose(k,op){
  pendingFeature=false;$('discard').hidden=true
  $('history').hidden=!geom?.volume
  $('edit').hidden=!part.ops.length||editing>=0||k==='hole'
  $('edit').textContent=part.ops.length?'修改上个特征 · '+names[part.ops.at(-1).kind]:'修改已有特征'
  $('caption').textContent=editing>=0?'编辑第 '+(editing+1)+' 项':k==='hole'?'沿法向切除':'下方添加新特征'
  if(aim){aim=false;controls.enabled=true}
  if(k!=='hole'&&mark){remove(mark);mark=picked=null;render()}
  const keys=Object.keys(form).filter(q=>q===k||(['lift','spin'].includes(q)?sketch&&!geom:q!=='hole'))
  $('kind').replaceChildren(...keys.map(q=>new Option(names[q],q)))
  $('kind').value=k;$('kind').disabled=editing>=0||k==='hole'
  $('mode').value=op?.mode||'join'
  $('fields').replaceChildren()
  const init={x:0,y:0,z:0,l:80,w:40,h:sketch?.height||12,r:k==='hole'?3:10,angle:360,axis:0}
  for(const id of form[k]){
    const label=document.createElement('label'),input=document.createElement('input')
    input.id='sl-'+id;input.type='text';input.value=op?.[id]??init[id]
    label.textContent=title[id];label.append(input);$('fields').append(label)
  }
  $('slider').hidden=!form[k].includes('h')
  if(!$('slider').hidden){
    $('height').value=$('h').value
    $('height').oninput=()=>{$('h').value=$('height').value;msg('高度预设 '+$('h').value+' mm · 点击应用更新实体。')}
    $('h').oninput=()=>$('height').value=$('h').value
  }
  $('apply').textContent=editing>=0?'应用修改':geom?'应用特征':'建立实体'
  $('hint').textContent=k==='hole'?'沿所选位置的表面法线切通。':k==='lift'?'沿 +Z 拉伸，保留偏心孔和实际轮廓。':k==='spin'?'绕竖直轴旋转，X 为半径方向，原 Y 变为 Z。轴需在轮廓左侧。':'输入底面中心坐标，单位为 mm。'
  $('tree').replaceChildren()
  $('edit').onclick=()=>{
    const buttons=$('tree').querySelectorAll('button')
    buttons[buttons.length-1]?.click()
  }
  if(part.ops.length)$('tree').textContent='特征顺序 · 点按编辑'
  for(const [i,x] of part.ops.entries()){
    const b=document.createElement('button')
    b.textContent=(i+1)+' · '+(i||part.input?modes[x.mode]+' · ':'')+names[x.kind]+'　'+form[x.kind].slice(0,3).map(f=>title[f].split(' ')[0]+' '+significant(x[f])).join('  ')
    b.onclick=()=>{if(job)return;editing=i;choose(x.kind,x);dialog.querySelector('.sl-panel').scrollTop=0;msg('编辑特征 '+(i+1)+'，后续操作将按原坐标重算。')}
    $('tree').append(b)
  }
  if(editing!==-1||k==='hole'){
    const b=document.createElement('button');b.textContent='取消编辑'
    b.onclick=()=>{editing=-1;choose('box')};$('tree').prepend(b)
  }
  enabled()
}
function submit(){
  if(aim){msg('先在模型表面轻点开孔位置。');return}
  try{
    if(geom&&!geom.volume)fail('开放曲面仅支持查看。')
    const k=$('kind').value
    const op=editing>=0?{...part.ops[editing]}:{kind:k}
    for(const f of form[k]){
      const raw=$(f).value.trim(),v=Number(raw)
      if(!/^[+-]?(\d+\.?\d*|\.\d+)$/.test(raw)||Math.abs(v)>10000||
        (['l','w','h','r','angle'].includes(f)&&v<=0)||f==='angle'&&v>360)fail(title[f]+' 超出范围。')
      op[f]=v
    }
    if((k==='lift'||k==='spin')&&editing<0)op.outline=sketch.outline
    if(k==='hole'&&editing<0){
      if(!picked)fail('请先选面。')
      Object.assign(op,picked)
    }
    op.mode=k==='hole'?'cut':$('mode').value
    const next={...part,ops:part.ops.slice()}
    if(editing<0)next.ops.push(op)
    else next.ops[editing]=op
    if(next.ops.length>40)fail('最多 40 项特征。')
    if(!part.ops.length&&!part.input)next.name=(sketch?sketch.name+' · ':'')+names[k]
    commit(next)
  }catch(e){dialog.querySelector('.sl-panel').scrollTop=0;msg(e.message,true)}
}
function travel(target,reason){
  if(!target.length||job)return
  const to=target.at(-1)
  if(!to.ops.length&&!to.input){
    future.push(part);stack.pop();part=to;editing=-1
    clearView();choose(sketch?'lift':'box');msg('已撤回到起点，可重做。上次保存的三维模型仍在工程列表。')
  }else commit(to,reason)
}
function exportSTL(){
  if(!geom)return
  const {v,t}=geom,buffer=new ArrayBuffer(84+t.length/3*50),data=new DataView(buffer)
  data.setUint32(80,t.length/3,true)
  let offset=84
  for(let i=0;i<t.length;i+=3){
    const [a,b,c]=[0,1,2].map(j=>new T.Vector3().fromArray(v,t[i+j]*3))
    const n=T.Triangle.getNormal(a,b,c,new T.Vector3())
    for(const vector of [n,a,b,c])for(const x of vector.toArray()){data.setFloat32(offset,x,true);offset+=4}
    offset+=2
  }
  if(window.Device?.save){
    const bytes=new Uint8Array(buffer),strings=[]
    for(let i=0;i<bytes.length;i+=16384)strings.push(String.fromCharCode(...bytes.subarray(i,i+16384)))
    Device.save('stl',btoa(strings.join('')))
  }else{
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([buffer],{type:'model/stl'}));link.download='cae-solid.stl';link.click()
    setTimeout(()=>URL.revokeObjectURL(link.href),5000)
  }
}
cue('hole',()=>{
  if(!geom?.volume||job)return
  dialog.querySelector('.sl-panel').scrollTop=0
  aim=!aim;controls.enabled=!aim
  msg(aim?'点选模型表面确定孔心。再次按选面开孔可取消。':'已取消选面。')
})
canvas.addEventListener('pointerup',e=>{
  if(!aim||!geom)return
  const b=canvas.getBoundingClientRect()
  const ray=new T.Raycaster()
  ray.setFromCamera({x:2*(e.clientX-b.left)/b.width-1,y:1-2*(e.clientY-b.top)/b.height},camera)
  const hit=ray.intersectObject(solid,false)[0]
  if(!hit)return msg('未点到实体，请点选表面。',true)
  const xyz=hit.point.toArray().map((x,i)=>x+geom.center[i])
  const depth=Math.hypot(...geom.mm)*2.1
  picked={x:xyz[0],y:xyz[1],z:xyz[2],depth,normal:hit.face.normal.toArray()}
  remove(mark)
  mark=new T.Mesh(new T.SphereGeometry(depth*.006,16,10),new T.MeshBasicMaterial({color:0xe56b22}))
  mark.position.copy(hit.point);scene.add(mark);render()
  aim=false;controls.enabled=true;editing=-1;choose('hole')
  msg('孔心 ('+xyz.map(significant).join(', ')+') mm · 设定半径后点应用。')
  dialog.querySelector('.sl-panel').scrollTop=0
})
$('kind').onchange=()=>choose($('kind').value)
dialog.querySelector('.sl-panel').addEventListener('input',e=>{
  if(geom&&e.target.matches('input:not([type=file]),#sl-mode')){pendingFeature=true;$('discard').hidden=false}
})
cue('discard',()=>{
  editing=-1;aim=false;controls.enabled=true
  if(mark)remove(mark)
  mark=picked=null;choose('box');msg('已保留上次确认的三维几何。');render()
})
cue('apply',submit);cue('save',exportSTL)
cue('back',leave);dialog.oncancel=e=>{e.preventDefault();leave()}
cue('new',()=>start())
cue('undo',()=>travel(stack,'undo'));cue('redo',()=>travel(future,'redo'))
for(const [id,view] of [['fit','iso'],['top','top'],['front','front']])cue(id,()=>cameraView(view))
cue('lines',()=>{if(lines){keepLines=lines.visible=!lines.visible;render()}})
cue('import',()=>$('file').click())
$('file').onchange=async()=>{
  const f=$('file').files[0];$('file').value=''
  if(!f)return
  // Android's system picker can put the copy index after the extension.
  const name=f.name.replace(/(?: \(\d+\))+$/,'')
  if(!hasStep&&!/\.stl$/i.test(name))return msg('此版本仅导入 STL，STEP 请在工作站登记。',true)
  if(!/\.(stl|stp|step)$/i.test(name)||f.size<10||f.size>12*1024*1024)return msg(hasStep?'请选择 12 MiB 以内的 STEP / STP / STL 文件。':'请选择 12 MiB 以内的 STL 文件。',true)
  const ticket=seq
  try{
    const raw=await f.arrayBuffer()
    if(seq!==ticket)return
    const type=/\.stl$/i.test(name)?'stl':'step'
    const sha=type==='step'&&crypto.subtle?Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)),x=>x.toString(16).padStart(2,'0')).join(''):null
    if(seq!==ticket)return
    commit({...empty(),sha,name:type.toUpperCase()+' 导入件'},'import',raw,type)
  }catch{msg('本机文件读取失败。',true)}
}
cue('about',async()=>{$('license').textContent=await unpack('licenses')})
// launcher:start
const area=document.createElement('div')
area.innerHTML='<div id="cadStart"><button id="cadCreate">＋ 三维建模</button><button id="cadImport">导入 STL</button></div><button id="sv-example">三维轴拉校验 · 试算三档网格</button><details class="projectFolder" id="cadFolder" hidden><summary id="cadCount">三维几何</summary><div id="cadList"></div></details>'
if(hasStep)area.querySelector('#cadImport').textContent='导入 STEP / STL'
document.getElementById('plateFolder').before(area)
// launcher:end
document.getElementById('cadCreate').onclick=()=>start()
document.getElementById('cadImport').onclick=()=>{start();$('file').click()}
/*embed-study*/
window.cadFromSketch=source=>start(source)
catalogue()
})()
