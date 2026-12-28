// Registered STEP solids share the original CAD viewport, archive and authenticated transport.
const coupling=(()=>{
const el=k=>document.getElementById('cp-'+k),sv=k=>document.getElementById('sv-'+k)
const panel=el('panel'),modelPanel=dialog.querySelector('.sl-panel'),foot=dialog.querySelector('.sl-foot')
const fmt=n=>String(+n.toPrecision(6)),id=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')
const flag=['nonlinear','holes','grip'],inputs=['E','nu','delta','axis','size']
const hint=(text,warn=false)=>{el('state').textContent=text;el('state').classList.toggle('warn',warn)}
const paint=['#163c92','#1484cc','#12b5ae','#9cd668','#fcc549','#e05d19','#a41d3c']
let active=false,serial=0,model,p,data,record,group,pointer,busy=false,showing=false,wire=false
let skin,grid,marker,connectors,arrow
sv('example').insertAdjacentHTML('afterend','<div id="cp-launch"><button id="cp-open">工作站 · 多面耦合</button><button id="cp-load">三维工况 / 回放</button></div><input id="cp-file" type="file" accept=".json" hidden><div id="cp-message" role="status"></div>')
function dispose(){
  for(const item of [skin,grid,marker,connectors])remove(item)
  if(arrow){scene.remove(arrow);arrow.dispose()}
  skin=grid=marker=connectors=arrow=null
  sv('legend').hidden=el('probe').hidden=true
  $('note').hidden=false
}
function hide(){
  if(!active)return
  serial++;active=busy=showing=false
  dispose()
  panel.hidden=el('foot').hidden=true
  foot.hidden=modelPanel.hidden=$('lines').hidden=$('undo').hidden=$('redo').hidden=false
  record=model=p=data=pointer=null
}
function controlsState(){
  el('edit').hidden=showing
  el('results').hidden=!showing
  el('back').textContent=showing?'改工况':'看结果'
  el('back').disabled=!data
  el('save').disabled=!data
  el('input').disabled=busy||!!record.job
  el('run').disabled=busy||!!data
  el('run').textContent=busy?'求解中…':record.job?'取回任务':data?'已有结果':'工作站求解'
}
function drawGroups(){
  dispose()
  solid.visible=true
  if(lines)lines.visible=true
  const g=solid.geometry
  if(g.index){solid.geometry=g.toNonIndexed();g.dispose()}
  const colors=new Float32Array(model.t.length*3)
  const faceColors=[0x96bdc9,0x2776d3,0xe97826].map(c=>new T.Color(c))
  model.owner.forEach((f,i)=>{
    const c=faceColors[p.fix.includes(f)?1:p.move.includes(f)?2:0]
    for(let k=0;k<3;k++)c.toArray(colors,9*i+3*k)
  })
  solid.geometry.setAttribute('color',new T.BufferAttribute(colors,3))
  solid.material.color.set(0xffffff);solid.material.vertexColors=true;solid.material.needsUpdate=true
  const span=Math.max(...model.mm)
  if(p.rp.every(Number.isFinite)&&Math.hypot(...p.rp.map((x,j)=>x-model.center[j]))<4*span){
    const xyz=a=>new T.Vector3(...a.map((v,i)=>v-model.center[i]))
    const origin=xyz(p.rp)
    marker=new T.Mesh(new T.SphereGeometry(.017*span,18,12),new T.MeshBasicMaterial({color:0x9b3213,depthTest:false}))
    marker.position.copy(origin);marker.renderOrder=3;scene.add(marker)
    const points=p.move.flatMap(i=>[origin,xyz(model.faces[i].center)])
    if(points.length){
      connectors=new T.LineSegments(new T.BufferGeometry().setFromPoints(points),
        new T.LineDashedMaterial({color:0xbc400c,dashSize:.018*span,gapSize:.009*span,depthTest:false}))
      connectors.computeLineDistances();connectors.renderOrder=2;scene.add(connectors)
    }
    if(p.delta){
      const v=new T.Vector3().setComponent(p.axis,Math.sign(p.delta))
      arrow=new T.ArrowHelper(v,origin,.079*span,0xd34010,.035*span,.027*span);scene.add(arrow)
    }
  }
  for(const k of ['fix','move'])el(k).setAttribute('aria-pressed',String(k===group))
  el('groups').textContent=['fix','move'].map((k,i)=>(i?'耦合':'固定')+' · '+(p[k].map(n=>'F'+n).join(' + ')||'未选')+'   '+fmt(p[k].reduce((v,n)=>v+model.faces[n].area,0))+' mm²').join('\n')
  $('note').textContent='点选'+(group==='fix'?'固定':'耦合')+'面 · RP '+['U1','U2','U3'][p.axis]+' = '+(p.delta??'—')+' mm'
  render()
}
function options(){
  for(const k of inputs)el(k).value=p[k]??''
  for(const k of flag)el(k).checked=p[k]
  ;['x','y','z'].forEach((k,i)=>el(k).value=p.rp[i]??'')
  el('local').textContent='孔边目标 '+model.fine+' mm · 夹持过渡目标 '+model.local+' mm'
}
function persist(){
  const s=data?.stats
  record.info=(p.nonlinear?'几何非线性':'小变形')+' · U'+(p.axis+1)+' '+(p.delta??'—')+' mm · '+
    (s?fmt(s.R)+' N · '+(record.replay?'回放':'单网格诊断'):record.job?'待取回':record.problem?'未完成':'待求解')
  record.date=Date.now()
  record.params=structuredClone(p)
  const rev=serial
  return store(structuredClone(record)).then(catalogue).catch(()=>{if(rev===serial)hint('本机存档失败，结果请及时导出。',true)})
}
function changed(){
  const previous=record.job||data
  serial++;busy=showing=false
  if(previous)record={...record,id:id(),project:id(),job:null,packed:null,replay:false}
  data=null;record.problem=null
  controlsState();drawGroups()
  hint(previous?'工况已变，旧计算保留在原档，当前需重算。':'待求解 · 请核对面组、参考点与位移。')
  persist()
}
function toggle(f){
  if(p[group==='fix'?'move':'fix'].includes(f))return hint('F'+f+' 已在另一面组，请先移除。',true)
  if(p[group].includes(f))p[group]=p[group].filter(n=>n!==f)
  else if(p[group].length<16)p[group].push(f)
  else return hint('每组最多 16 个面。',true)
  el('face').value=f
  changed()
}
for(const k of ['fix','move'])el(k).onclick=()=>{group=k;drawGroups()}
el('toggle').onclick=()=>toggle(+el('face').value)
el('clear').onclick=()=>{p[group]=[];changed()}
el('reset').onclick=()=>{p=structuredClone(model.preset);options();changed()}
el('edit').oninput=e=>{
  if(e.target===el('face'))return
  const value=k=>el(k).value!==''?Number(el(k).value):null
  for(const k of inputs)p[k]=value(k)
  for(const k of flag)p[k]=el(k).checked
  p.rp=['x','y','z'].map(value)
  changed()
}
function drawResult(){
  dispose()
  solid.visible=false;if(lines)lines.visible=false
  const {X,U,T:tri,owner,S}=data
  const amp=+el('amp').value,f=+el('field').value
  const count=f===3?X.length/3:S.length/3
  const values=new Float64Array(count)
  let lo=Infinity,hi=-Infinity
  for(let i=0;i<count;i++){
    const v=f===3?Math.hypot(U[3*i],U[3*i+1],U[3*i+2]):S[3*i+f]
    values[i]=v;lo=Math.min(lo,v);hi=Math.max(hi,v)
  }
  const palette=paint.map(s=>new T.Color(s)),c=new T.Color()
  const xyz=new Float32Array(tri.length*3),rgb=new Float32Array(xyz.length)
  for(let i=0;i<tri.length;i++){
    const n=tri[i]
    const x=hi===lo?3:6*(values[f===3?n:owner[Math.floor(i/3)]]-lo)/(hi-lo)
    const j=Math.min(5,Math.floor(x))
    c.copy(palette[j]).lerp(palette[j+1],x-j).toArray(rgb,3*i)
    for(let k=0;k<3;k++)xyz[3*i+k]=X[3*n+k]+amp*U[3*n+k]-model.center[k]
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(xyz,3));g.setAttribute('color',new T.BufferAttribute(rgb,3))
  skin=new T.Mesh(g,new T.MeshBasicMaterial({vertexColors:true,side:T.DoubleSide,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
  scene.add(skin)
  if(wire){
    grid=new T.Mesh(g.clone(),new T.MeshBasicMaterial({wireframe:true,transparent:true,opacity:.25,color:0x133544}))
    scene.add(grid)
  }
  el('wire').setAttribute('aria-pressed',String(wire))
  el('scale').textContent='静力 ×'+amp
  $('note').hidden=true;sv('legend').hidden=false
  sv('min').textContent=fmt(lo);sv('max').textContent=fmt(hi)+(f===3?' mm':' MPa')
  render()
}
function summary(){
  const a=data.stats
  const d=p.axis+1
  el('field').options[1].textContent='S'+String(d).repeat(2)+' · 单元均值'
  hint((record.replay?'文件回放 · 未独立复核':'工作站 · 平衡与耦合复核通过')+'\n单网格诊断 · 未验证峰值收敛',true)
  el('summary').textContent=[
    (p.nonlinear?'NLGEOM':'小变形')+' · U'+d+' = '+fmt(a.refU[p.axis])+' mm',
    '参考点 RF'+d+' = '+fmt(a.R)+' N · 固定端 '+fmt(a.fixed)+' N',
    '全域 Mises 峰值 '+fmt(a.peak)+' MPa · E'+a.peakEl+' / IP'+a.peakIP,
    a.nodes+' 节点 · '+a.elements+' 个 C3D10',
    '面组节点 '+a.grips.join(' / ')+' · 最低 SICN '+fmt(a.quality),
    '相对不平衡 '+a.balance.toExponential(2)+' · 耦合残差 '+a.rigiderr.toExponential(2)+' mm',
    ...(a.quality<.05?['局部单元质量偏低，请检查加密区，勿用峰值作强度结论。']:[])
  ].join('\n')
  showing=true;controlsState();drawResult();panel.scrollTop=0
}
el('amp').oninput=el('field').onchange=drawResult
el('wire').onclick=()=>{wire=!wire;drawResult()}
el('back').onclick=()=>{
  if(!showing)return summary()
  showing=false;controlsState();drawGroups();hint('修改工况将创建新版本。');panel.scrollTop=0
}
canvas.addEventListener('pointerdown',e=>{if(active)pointer=e.isPrimary?[e.clientX,e.clientY]:null})
canvas.addEventListener('pointercancel',()=>{pointer=null})
canvas.addEventListener('pointerup',e=>{
  if(!active||!pointer||Math.hypot(e.clientX-pointer[0],e.clientY-pointer[1])>6)return
  pointer=null
  const b=canvas.getBoundingClientRect(),ray=new T.Raycaster()
  ray.setFromCamera({x:2*(e.clientX-b.left)/b.width-1,y:1-2*(e.clientY-b.top)/b.height},camera)
  const hit=ray.intersectObject(showing?skin:solid,false)[0]
  if(!hit)return
  if(!showing)return toggle(model.owner[hit.faceIndex])
  const i=hit.faceIndex,a=data.owner[i]
  const local=new T.Vector3()
  const n=data.T.slice(3*i,3*i+3).map((n,j)=>[n,local.fromBufferAttribute(skin.geometry.attributes.position,3*i+j).distanceTo(hit.point)]).sort((u,v)=>u[1]-v[1])[0][0]
  el('probe').hidden=false
  el('probe').textContent='E'+data.element[a]+' · Mises 均 / 最大 '+fmt(data.S[a*3])+' / '+fmt(data.S[a*3+2])+' MPa · S'+(p.axis+1).toString().repeat(2)+' 均 '+fmt(data.S[a*3+1])+' MPa · N'+data.node[n]+' U'+(p.axis+1)+' '+fmt(data.U[3*n+p.axis])+' mm'
})
function verify(ok){if(!ok)fail('回放文件损坏或结果与工况不匹配。')}
const finite=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(x=>Number.isFinite(x)&&Math.abs(x)<1e12)
const indices=(a,n,limit)=>finite(a,n)&&a.every(i=>Number.isInteger(i)&&i>=0&&i<limit)
function valid(m,params){
  verify(m&&/^[a-f0-9]{64}$/.test(m.key)&&finite(m.mm,3)&&m.mm.every(v=>v>0)&&finite(m.center,3)&&Number.isFinite(m.volume)&&
    m.v.length<=540000&&finite(m.v,m.v.length)&&m.v.length%3===0&&m.t.length<=180000&&indices(m.t,m.t.length,m.v.length/3)&&
    m.owner.length===m.t.length/3&&m.owner.every(i=>Number.isInteger(i)&&Object.hasOwn(m.faces,i))&&
    Object.entries(m.faces).every(([i,f])=>/^\d+$/.test(i)&&finite(f.center,3)&&Number.isFinite(f.area))&&finite(m.sizes,m.sizes.length))
  const x=params
  verify(x.type==='coupled-v1'&&x.key===m.key&&['fix','move'].every(k=>Array.isArray(x[k])&&x[k].length<=16&&x[k].every(i=>Number.isInteger(i)&&Object.hasOwn(m.faces,i)))&&
    Array.isArray(x.rp)&&x.rp.length===3&&[0,1,2].includes(x.axis)&&flag.every(k=>typeof x[k]==='boolean'))
}
function same(a,b){
  return Object.keys(a).length===Object.keys(b).length&&Object.entries(a).every(([k,v])=>JSON.stringify(b[k])===JSON.stringify(v))
}
async function decode(encoded,params){
  verify(typeof encoded==='string'&&encoded.length<8000000)
  const raw=atob(encoded),b=new Uint8Array(raw.length)
  for(let i=0;i<b.length;i++)b[i]=raw.charCodeAt(i)
  const stream=new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip')).getReader()
  let total=0,blocks=[]
  for(;;){
    const chunk=await stream.read()
    if(chunk.done)break
    total+=chunk.value.length
    if(total>24000000){await stream.cancel();fail('场数据超过容量限制。')}
    blocks.push(chunk.value)
  }
  const a=JSON.parse(await new Blob(blocks).text())
  const n=a.node.length,e=a.element.length,s=a.stats
  verify(same(a.params,params)&&n>0&&n<=150000&&e>0&&e<=85000&&finite(a.X,n*3)&&finite(a.U,n*3)&&
    finite(a.S,e*3)&&finite(a.node,n)&&finite(a.element,e)&&a.T.length<=1200000&&
    indices(a.T,a.T.length,n)&&indices(a.owner,a.T.length/3,e)&&finite(s.refU,3)&&finite(s.grips,2)&&
    ['peak','peakEl','peakIP','R','fixed','balance','rigiderr','nodes','elements','quality'].every(k=>Number.isFinite(s[k])))
  return a
}
async function exchange(route,body){
  let res
  if(window.volumeSession)res=await fetch(route,{method:body?'POST':'GET',headers:{'X-Canvas-Session':window.volumeSession,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined})
  else if(window.Device&&typeof nativeRequest==='function')res=await nativeRequest(route,body)
  if(res?.status===422)throw Object.assign(Error('工作站登记或参数已变化，请重新匹配模型。'),{terminal:true})
  if(!res?.ok)fail('需在首页配对已登记 STEP 的工作站。离线可打开三维回放。')
  return res.json()
}
async function solve(){
  if(!active||busy||data)return
  panel.scrollTop=0
  if(!p.fix.length||!p.move.length)return hint('请分别选择固定和耦合面组。',true)
  if(!finite(p.rp,3)||!(p.E>=1&&p.E<=1e6)||!Number.isFinite(p.nu)||p.nu<0||p.nu>.45||
    !(Math.abs(p.delta)>=1e-6&&Math.abs(p.delta)<=Math.max(...model.mm)*.05))return hint('检查材料、坐标与非零位移，位移上限为最大尺寸的 5%。',true)
  if(!window.volumeSession&&!(window.Device&&window.solidReady))return hint('请在首页配对已登记 STEP 的工作站。离线可打开三维回放。',true)
  const rev=++serial,params=structuredClone(p)
  busy=true;record.problem=null
  let action=record.job?'poll':'start'
  record.job??=id()
  const request={id:record.job,project:record.project,params,index:0}
  let submitted=action==='poll'
  controlsState();hint('正在联系工作站…')
  await persist()
  try{
    if(action==='start'){
      const registered=await exchange('/solid-fixture')
      if(serial!==rev)return
      if(!same(registered,model))throw Object.assign(Error('预览与工作站登记不一致，请重新载入模型。'),{terminal:true})
    }
    while(serial===rev){
      submitted=true
      const a=await exchange('/solid-job',{...request,action})
      if(serial!==rev)return
      verify(a.id===request.id&&a.project===request.project)
      if(['busy','failed','missing'].includes(a.status)){
        throw Object.assign(Error(a.reason||(a.status==='busy'?'工作站忙，请稍后重试。':'未找到原任务，请核对配对和存档。')),{terminal:true})
      }
      if(a.status==='done'){action='field';continue}
      if(a.status==='field'){
        hint('解压并核对三维结果…')
        const result=await decode(a.data,params)
        if(serial!==rev)return
        data=result;record.packed=a.data;record.job=null;record.replay=false;record.receipt=request.id
        busy=false;summary();persist();return
      }
      verify(a.status==='running')
      hint('工作站 · '+a.stage+'\n可返回工程，重开后点「取回任务」。')
      await new Promise(resolve=>setTimeout(resolve,1800))
      action='poll'
    }
  }catch(e){
    if(serial!==rev)return
    if(!submitted||e.terminal){record.job=null;record.problem=e.message;persist()}
    busy=false;controlsState();hint(e.message+(!submitted||e.terminal?'':' 请重新配对后取回任务。'),true)
  }
}
function make(m,params,packed=null){
  valid(m,m.preset);valid(m,params)
  return {coupled:true,id:id(),name:'多面耦合 · '+m.key.slice(0,6),project:id(),model:m,params,packed,replay:!!packed}
}
async function open(d){
  const m=d.model
  try{
    valid(m,d.params);valid(m,m.preset)
    start()
    const ticket=seq
    loadView??=loadThree();await loadView
    const result=d.packed?await decode(d.packed,d.params):null
    if(seq!==ticket||!dialog.open)return
    display({...m,v:new Float32Array(m.v),t:new Uint32Array(m.t)})
    active=true;serial++;model=m;record=structuredClone(d);p=structuredClone(d.params);data=result
    group='fix';busy=wire=showing=false
    $('title').textContent=d.name
    foot.hidden=modelPanel.hidden=$('undo').hidden=$('redo').hidden=$('lines').hidden=true
    panel.hidden=el('foot').hidden=false
    el('size').replaceChildren(...m.sizes.map(h=>new Option(h+' mm',h)))
    el('face').replaceChildren(...Object.entries(m.faces).map(([k,f])=>new Option('F'+k+' · '+fmt(f.area)+' mm²',k)))
    el('field').value='0';el('amp').value='1'
    options();controlsState();cameraView()
    if(data)summary()
    else{
      drawGroups()
      hint(d.job?'已提交，可取回原任务。':d.problem||'工作站分面 · 请核对登记工况。',!!d.problem)
    }
    panel.scrollTop=0
    persist()
  }catch(e){if(dialog.open)leave();el('message').textContent=e.message}
}
async function fetchModel(sha){
  el('message').textContent=''
  const ticket=seq
  try{
    const m=await exchange('/solid-fixture')
    if(ticket!==seq)return
    if(sha&&m.sha256!==sha)fail('导入的 STEP 与登记模型不同。')
    await open(make(m,m.preset))
  }catch(e){
    if(ticket!==seq)return
    if(dialog.open)msg(e.message,true)
    else el('message').textContent=e.message
  }
}
el('open').onclick=()=>fetchModel()
cue('registered',()=>{if(!job&&part.sha&&!part.ops.length&&!pendingFeature)fetchModel(part.sha);else msg('请先完成或放弃编辑。',true)})
el('run').onclick=solve
el('load').onclick=()=>el('file').click()
el('file').onchange=async()=>{
  const f=el('file').files[0];el('file').value=''
  if(!f)return
  const ticket=seq
  try{
    verify(f.size<=16000000)
    const a=JSON.parse(await f.text())
    if(a.schema==='cae-coupled-input-1'){
      const m=await exchange('/solid-fixture')
      if(ticket!==seq)return
      if(a.params?.key!==m.key)fail('工况与工作站分面不匹配。')
      return open(make(m,a.params))
    }
    verify(a.schema==='cae-coupled-1'&&typeof a.packed==='string'&&a.packed.length)
    if(ticket===seq)await open(make(a.model,a.params,a.packed))
  }catch(e){el('message').textContent=e.name==='Error'?e.message:'请选择有效的多面耦合工况或回放 JSON。'}
}
el('save').onclick=()=>{if(data)savePacket(false)}
el('input').onclick=()=>savePacket(true)
function savePacket(inputOnly){
  const text=JSON.stringify(inputOnly?{schema:'cae-coupled-input-1',units:'mm N MPa',params:p}:
    {schema:'cae-coupled-1',units:'mm N MPa',model,params:p,packed:record.packed})
  if(text.length>16000000)return hint('请从工作站导出结果。',true)
  if(window.Device){Device.save(inputOnly?'conditions':'volume',text);return}
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([text],{type:'application/json'}))
  a.download=inputOnly?'cae-input.json':'cae-coupled.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
return {hide,open,get active(){return active}}
})()
