// Scoped to the solid editor. Study data are tied to an exact surface and loading revision.
/*solid-host*/
const sim=(()=>{
const s=k=>document.getElementById('sv-'+k)
const act=(k,fn)=>s(k).onclick=fn
const panel=$('study'),modelPanel=dialog.querySelector('.sl-panel')
const {norm,sub,dot,sum,mul}=SolidFE
const fmt=x=>Math.abs(x)<1e-11?'0':String(+x.toPrecision(6))
const vector=a=>'('+a.map(fmt).join(', ')+')'
const sourceName={advanced:'WASM · C3D4',wasm:'本机 WASM',ccx:'CalculiX'}
const specs=['rest','end','x','y','z','young','poisson','engine']
const press=(b,on)=>b.setAttribute('aria-pressed',String(on))
const uuid=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),x=>x.toString(16).padStart(2,'0')).join('')
let surface,params,active=false,placing='',record,view=false,running=false,serial=0,worker
let displayX,displayU,scaleNow=0
let skin,grid,arrows,which=2,wire=true,cut=false,anim=0,pointer=null,current,tris,indices
const status=(message,bad=false)=>{s('status').textContent=message;s('status').classList.toggle('warning',bad)}
/*advanced-controls*/
function subview(on){
  ax.showControls()
  view=on
  s('setup').hidden=on;s('results').hidden=!on;s('go').hidden=on
  s('view').disabled=!record?.fields
  s('export').disabled=!on||!record?.fields
  press(s('view'),on);press(s('edit'),!on)
  panel.scrollTop=0
}
function halt(){
  cancelAnimationFrame(anim);anim=0;s('play').textContent=ax.modal()?'振型演示':'静力演示'
}
function clear(){
  halt();ax.clearEdge()
  for(const o of [skin,grid])remove(o)
  if(arrows){
    for(const a of arrows.children)a.dispose()
    scene.remove(arrows)
  }
  displayX=displayU=null;arrows=skin=grid=null;indices=tris=current=null
  s('probe').hidden=s('legend').hidden=true;$('note').hidden=false
}
function hide(){
  if(!active)return
  serial++;worker?.terminate();worker=null;active=running=false
  placing='';clear();restoreCamera();ax.discard();controls.enabled=true;solid.visible=true
  if(lines)lines.visible=keepLines
  $('note').textContent='单位 mm · 单指旋转 · 双指缩放平移'
  panel.hidden=true;modelPanel.hidden=false;$('sim').textContent='三维仿真'
  for(const k of ['new','import','save','lines'])$(k).hidden=false
  for(const k of ['undo','redo'])$(k).hidden=false
  surface=params=record=null;render()
}
function direction(g){
  const i=g.normal.findIndex(x=>Math.abs(x)>.999999)
  return i<0?'斜面':(g.normal[i]>0?'+':'−')+'XYZ'[i]
}
function down(e){
  if(active)pointer=[e.clientX,e.clientY]
}
function select(e){
  if(!active||!pointer||Math.hypot(e.clientX-pointer[0],e.clientY-pointer[1])>6)return
  pointer=null
  const b=canvas.getBoundingClientRect(),ray=new T.Raycaster()
  ray.setFromCamera({x:2*(e.clientX-b.left)/b.width-1,y:1-2*(e.clientY-b.top)/b.height},camera)
  const target=view||ax.enabled()?skin:solid
  if(!target||running||ax.busy)return
  const hit=ray.intersectObject(target,false)[0]
  if(!hit)return
  if(!view){
    if(ax.enabled())return ax.pick(hit)
    if(!placing||running)return
    const i=surface.group[hit.faceIndex]
    if(!Number.isInteger(i))return
    s(placing).value=i;placing='';changed();return
  }
  const point=hit.point.clone()
  const i=tris[hit.faceIndex][3],stress=current.S?.[i]
  let best=Infinity,j
  for(const node of i===undefined?tris[hit.faceIndex]:current.T[i]){
    const x=sub(sum([current.X[node],mul(current.U[node],scaleNow)]),ax.viewCenter())
    const d=point.distanceToSquared(new T.Vector3(...x))
    if(d<best){best=d;j=node}
  }
  s('probe').hidden=false
  if(i===undefined){
    const q=current.joint.contact.find(c=>c.i===j)
    s('probe').textContent='B · '+(j+1)+' · '+fmt(q.pressure)+' MPa · '+fmt(q.normal)+' N'
    s('query').textContent=(q.closed?'闭合':'张开')+' · '+fmt(q.gap)+' mm · '+fmt(q.area)+' mm²'
    return
  }
  if(current.element==='TET10'){
    const ips=current.S.slice(4*i,4*i+4)
    s('probe').textContent='TET10 · '+(i+1)+' · '+(window.pocketText||String)('节点')+' '+(j+1)+' · |U| '+fmt(norm(current.U[j]))+' mm'
    s('query').textContent=['TET10 · '+(i+1)+' · MPa','S11 / 22 / 33 · S12 / 13 / 23 · Mises',
      ...ips.map((q,h)=>'IP'+(h+1)+' '+vector(q.slice(0,3))+' '+vector(q.slice(3))+' '+fmt(von(q))),
      '最近节点 '+(j+1)+' '+vector(current.X[j])+' mm','U '+vector(current.U[j])+' mm'].join('\n')
    return
  }
  if(ax.modal()){
    s('probe').textContent='φ · '+(j+1)+'  '+vector(current.U[j])
    s('query').textContent='φ · '+(j+1)+'  '+vector(current.U[j])+' · max |φ| = 1'
    return
  }
  s('probe').textContent='单元 '+(i+1)+' · Mises '+fmt(von(stress))+' MPa　节点 '+(j+1)+' · |U| '+fmt(norm(current.U[j]))+' mm'
  s('query').textContent='四面体 '+(i+1)+' · 积分点 1 · MPa\nS11 / 22 / 33　'+vector(stress.slice(0,3))+
    '\nS12 / 13 / 23　'+vector(stress.slice(3))+'\nMises '+fmt(von(stress))+' MPa\n最近节点 '+(j+1)+' '+vector(current.X[j])+' mm\nU '+vector(current.U[j])+' mm'
}
canvas.addEventListener('pointerdown',down);canvas.addEventListener('pointerup',select)
function group(k){return s(k).value===''?null:surface.groups[+s(k).value]}
function force(){return ['x','y','z'].map(k=>+s(k).value)}
function showFaces(){
  if(ax.enabled())return ax.preview()
  clear();restoreCamera();subview(false);solid.visible=true
  if(lines)lines.visible=keepLines
  const fixed=group('rest'),loaded=group('end')
  const pos=[],colors=[]
  const areas=[]
  for(const [g,col] of [[fixed,0x2169ce],[loaded,0xe85b11]]){
    if(!g)continue
    areas.push(direction(g)+' '+fmt(g.area)+' mm²')
    const c=new T.Color(col)
    for(const f of g.faces)for(const i of surface.T[f]){
      pos.push(...sub(surface.X[i],geom.center));colors.push(c.r,c.g,c.b)
    }
  }
  const geo=new T.BufferGeometry()
  geo.setAttribute('position',new T.Float32BufferAttribute(pos,3))
  geo.setAttribute('color',new T.Float32BufferAttribute(colors,3))
  skin=new T.Mesh(geo,new T.MeshBasicMaterial({side:T.DoubleSide,vertexColors:true,polygonOffset:true,polygonOffsetUnits:-2,polygonOffsetFactor:-2}))
  scene.add(skin)
  s('areas').textContent=areas.join('　')||'轻点按钮后点模型表面，或用右侧列表选择。'
  $('note').textContent=placing?(placing==='rest'?'轻点固定面':'轻点受力面'):'蓝色固定 · 橙色加载 · mm'
  const F=force()
  if(loaded&&Number.isFinite(norm(F))&&norm(F)>0){
    arrows=new T.Group()
    const big=loaded.faces.slice().sort((i,j)=>areaAt(j)-areaAt(i))
    function areaAt(i){const [a,b,c]=surface.T[i].map(v=>new T.Vector3(...surface.X[v]));return new T.Triangle(a,b,c).getArea()}
    const d=new T.Vector3(...F).normalize()
    for(const f of big.slice(0,2)){
      const a=mul(sum(surface.T[f].map(i=>surface.X[i])),1/3)
      const o=new T.Vector3(...sub(a,geom.center)),len=surface.span*.105
      if(dot(F,loaded.normal)<0)o.addScaledVector(d,-len)
      arrows.add(new T.ArrowHelper(d,o,len,0xc84408,len*.34,len*.17))
    }
    scene.add(arrows)
  }
  for(const [k,w] of [['fix','rest'],['load','end']])press(s(k),placing===w)
  render()
}
function values(){return {...(ax.enabled()?{advanced:ax.snapshot()}:{}),...Object.fromEntries(specs.map(k=>[k,s(k).value])),refine:s('refine').checked,dense:s('dense').checked}}
function same(){return record&&JSON.stringify(record.values)===JSON.stringify(values())}
async function save(){
  const target=part
  target.study=record;target.date=Date.now()
  try{await store(target);catalogue();return true}catch{if(active&&target===part)status('本机存储不足，请导出后再离开。',true);return false}
}
function route(){
  const remote=s('engine').value!=='wasm'
  s('more').hidden=!remote
  if(!remote)s('dense').checked=false
  if(!remote)s('refine').checked=false
  s('route').textContent=remote?'主动提交当前表面、材料和工况至配对电脑。'+
    (window.volumeSession?'本机回环已就绪。':window.Device?(window.solidReady?'已配对，停止等待后可找回原任务。':'需在首页连接支持三维的工作站。'):'此离线网页未连接工作站，请用工作站网页或 APK。'):
    '本机离线求解，无需电脑。固定面与受力面须已确认。'
}
function changed(){
  if(!active||running)return
  serial++;record=null;route();ax.update();ax.resetMode()
  s('view').disabled=s('export').disabled=s('resume').hidden=true
  status('工况已变化，原结果无效。重新求解后查看。')
  const scroll=panel.scrollTop
  showFaces();panel.scrollTop=scroll
  record={values:values(),geometry:signature()}
  save()
}
const signature=()=>JSON.stringify([params.v,params.t])
function enter(benchmark=false){
  if(!geom?.volume||job)return
  if(active){hide();return}
  if(pendingFeature||aim||editing>=0||picked){$('discard').hidden=false;modelPanel.scrollTop=0;msg('有未应用的三维编辑。请先应用，或点「放弃编辑」再求解。',true);return}
  try{
    if(geom.t.length>9000||geom.v.length>9000)fail('仿真入口最多接收 3000 个表面三角片、3000 个顶点，请简化。')
    params={v:Array.from(geom.v),t:Array.from(geom.t),volume:geom.volume}
    surface=SolidFE.surface(params)
    if(surface.groups.length>512)fail('当前面片超过 512 个，请简化曲面。')
  }catch(e){msg(e.message,true);return}
  aim=false;controls.enabled=true
  if(mark){remove(mark);mark=picked=null}
  active=true;serial++;which=2;cut=false;s('scale').value='0';s('field').selectedIndex=0
  panel.hidden=false;modelPanel.hidden=true;$('sim').textContent='返回建模'
  for(const k of ['new','import','save','lines','undo','redo'])$(k).hidden=true
  const options=surface.groups.map((g,i)=>[i,direction(g)+' · '+fmt(g.area)+' mm²'])
    .sort(([a],[b])=>surface.groups[b].area-surface.groups[a].area)
  for(const key of ['rest','end'])s(key).replaceChildren(new Option('选择平面',''),...options.map(([i,t])=>new Option('F'+(i+1)+' '+t,i)))
  record=part.study?.geometry===signature()?part.study:null
  if(record)record.values.dense??=false
  const seed=record?.values||{rest:'',end:'',x:'1000',y:'0',z:'0',young:'200000',poisson:'0.3',engine:'wasm'}
  for(const k of specs)s(k).value=seed[k]
  s('refine').checked=!!seed.refine
  s('dense').checked=!!seed.dense
  if(benchmark){
    if(window.Device&&window.solidReady&&window.pocketRemoteOnce)s('engine').value='ccx'
    window.pocketRemoteOnce=false
    s('poisson').value='0';s('x').value='2000'
    s('rest').value=surface.groups.findIndex(g=>direction(g)==='−X')
    s('end').value=surface.groups.findIndex(g=>direction(g)==='+X')
  }
  ax.reset(record?.values?.advanced);route();lock(false);showFaces()
  status(benchmark?'轴拉校验 · 60 × 20 × 10 mm · ν = 0，理论端均 Ux = 0.003 mm。':'单实体 · 线弹性静力 · N / mm / MPa')
  if(ax.enabled())status(ax.modal()?'模态 · 固有频率与振型':'三维静力 · 多面与装配')
  if(benchmark) {record={values:values(),geometry:signature()};save()}
  s('resume').hidden=!record?.pending
  if(record?.fields)showResults()
  else if(record?.problem)status(record.problem,true)
  else if(record?.pending)status('工作站任务 '+record.pending.id.slice(0,8)+' 待取回，请确认已配对原电脑。')
}
function lock(b){
  running=b;s('edit').disabled=b
  s('setup').inert=b
  s('analysis').disabled=b
  s('view').disabled=b||!record?.fields
  for(const k of [...specs,'dense','refine','fix','load','resume','run'])s(k).disabled=b
  s('stop').hidden=!b
  s('run').hidden=b
}
function request(){
  if(ax.enabled())return ax.request()
  const fix=group('rest'),load=group('end')
  if(!fix||!load||fix===load)fail('请明确选择不同的固定面和受力面。')
  const shared=new Set(fix.faces.flatMap(i=>surface.T[i]))
  if(load.faces.some(i=>surface.T[i].some(j=>shared.has(j))))fail('两面不能共用节点，请改选不相邻的面。')
  if(!['x','y','z','young','poisson'].every(k=>/^[+-]?(\d+\.?\d*|\.\d+)$/.test(s(k).value.trim())))fail('材料和三个力分量都要填写数字。')
  const E=+s('young').value,nu=+s('poisson').value,F=force()
  if(!(E>=1&&E<=1e6&&nu>=0&&nu<=.45&&norm(F)>1e-5&&norm(F)<=1e6))fail('核对材料和非零合力，ν 范围 0 至 0.45。')
  return {...params,fix:fix.faces[0],load:load.faces[0],force:F,E,nu,refine:s('refine').checked,...(s('dense').checked?{dense:true}:{})}
}
async function local(p,ticket,grids=null){
  const code=await unpack('local3'),wasm=await unpack('band3',true)
  if(ticket!==serial)return
  return new Promise((resolve,reject)=>{
    const url=blob(code);worker=new Worker(url);URL.revokeObjectURL(url)
    worker.onerror=()=>reject(Error('本机计算进程异常。'))
    worker.onmessage=e=>{
      if(ticket!==serial)return
      if(e.data.stage)status(e.data.stage)
      if(e.data.error)reject(Error(e.data.error))
      if(e.data.fields)resolve(e.data.fields)
    }
    worker.postMessage({params:p,wasm,grids})
  })
}
async function exchange(key,p,action,index=0){
  const data=key.digest?{...key,action,index,...(action==='start'?{source:JSON.stringify(p)}:{})}:{...key,params:p,action,index}
  let res
  if(window.volumeSession)res=await fetch('/solid-job',{method:'POST',headers:{'X-Canvas-Session':window.volumeSession,'Content-Type':'application/json'},body:JSON.stringify(data)})
  else if(window.Device&&typeof nativeRequest==='function')res=await nativeRequest('/solid-job',data)
  if(key.digest&&action!=='start'&&[400,413,422].includes(res?.status))fail('工作站回执与当前工程不符。')
  if([400,413,422].includes(res?.status))throw Object.assign(Error('三维参数无效或模型过大。'),{terminal:true})
  if(!res?.ok)fail('工作站不可用或请求被拒绝。请检查首页配对与三维服务。')
  const a=await res.json()
  if(a.id!==key.id||a.project!==key.project||key.digest&&(key.revision!==a.revision||key.digest!==a.digest))fail('工作站回执与当前工程不符。')
  if(a.status==='missing')fail('找不到原任务，请核对工作站和配对设备。保留任务号，不自动重算。')
  if(['failed','busy'].includes(a.status))throw Object.assign(Error(a.reason||(a.status==='busy'?'工作站忙，请稍后重试。':'原任务不存在，可重新发起。')),{terminal:true})
  return a
}
async function remote(p,ticket,resume){
  const key=record.pending
  let a=await exchange(key,p,resume?'poll':'start')
  for(let i=0;a.status==='running'&&i<300;i++){
    if(ticket!==serial)return
    status('电脑 · '+a.stage+'　'+a.level+'/3 · '+key.id.slice(0,8))
    await new Promise(r=>setTimeout(r,650))
    if(ticket!==serial)return
    a=await exchange(key,p,'poll')
  }
  if(a.status!=='done')fail(({missing:'原任务不存在，请核对配对工作站。',busy:'工作站忙，请稍后重试。'})[a.status]||'等待超时，可找回原任务。')
  const out=[]
  for(let i=0;i<3;i++){
    if(ticket!==serial)return
    status((p.type==='mesh-study-1'?'接收体网格 ':'接收已复核的三维场 ')+(i+1)+'/3')
    a=await exchange(key,p,'field',i)
    if(a.index!==i||a.status!=='field')fail('原始结果不完整。')
    const b=Uint8Array.from(atob(a.data),v=>v.charCodeAt(0))
    const stream=new Blob([b]).stream().pipeThrough(new DecompressionStream('gzip'))
    out.push(await new Response(stream).json())
  }
  return out
}
const von=([a,b,c,d,e,f])=>Math.sqrt(((a-b)**2+(a-c)**2+(b-c)**2)/2+3*(d*d+e*e+f*f))
const vectorOK=(a,n)=>Array.isArray(a)&&a.length===n&&a.every(Number.isFinite)
function check(data,k){
  if(ax.enabled()){
    if(k!=='advanced')fail('场数据、工况或数值复核不一致，已停止显示。')
    return PocketMechanics.assessment(request(),data)
  }
  if(k==='advanced')fail('工作站回执与当前工程不符。')
  const limits=k==='wasm'?{force:1e-7,moment:1e-7,fixed:1e-7,residual:1e-7,energy:1e-7}:
    {force:1e-6,moment:1e-6,fixed:1e-9,residual:1e-6,energy:2e-5,stress:5e-4}
  if(!Array.isArray(data)||data.length!==3)fail('网格级数不完整。')
  data.forEach((r,i)=>{
    if(!r||r.level!==(k==='ccx'&&s('dense').checked?[8,12,18]:[5,8,12])[i]||![r.X,r.T,r.U,r.S].every(Array.isArray)||
       r.X.length<4||r.X.length>12000||r.T.length<1||r.T.length>48000||
       r.X.length!==r.U.length||r.S.length!==r.T.length||
       !r.X.every(x=>vectorOK(x,3))||!r.U.every(x=>vectorOK(x,3))||!r.S.every(x=>vectorOK(x,6))||
       !r.T.every(t=>vectorOK(t,4)&&new Set(t).size===4&&t.every(j=>Number.isInteger(j)&&j>=0&&j<r.X.length))||
       !vectorOK(r.tip,3)||!vectorOK(r.reaction,3)||!vectorOK([r.energy,r.volume,r.area,r.strain,r.quality],5)||
       r.energy<=0||r.quality<=.002||Math.abs(r.volume/params.volume-1)>2e-5||
       Math.abs(r.area/group('end').area-1)>1e-5||norm(sum([r.reaction,force()]))>1e-6*norm(force())||
       Math.abs(dot(r.tip,force())/2/r.energy-1)>2.1e-5||
       !Object.entries(limits).every(([key,x])=>Number.isFinite(r.errors?.[key])&&r.errors[key]>=0&&r.errors[key]<x))
       fail('场数据、工况或数值复核不一致，已停止显示。')
  })
}
function delta(a,b){return [norm(sub(a.tip,b.tip))/norm(b.tip),Math.abs(a.energy/b.energy-1)]}
const percent=x=>fmt(x<1e-10?0:x*100)+'%'
function assessment(arr){
  const changes=[delta(arr[0],arr[1]),delta(arr[1],arr[2])]
  const small=arr.every(r=>r.strain<=.01)
  const refined=arr.slice(1).every((r,i)=>r.T.length>arr[i].T.length)
  const ok=small&&refined&&changes.flat().every(x=>x<=.02)
  return {ok,changes,result:!small?'应变分量超过 1% · 仅诊断':!refined?'网格未逐级加密 · 仅诊断':
    ok?'端均位移与能量收敛':'网格未收敛 · 仅诊断'}
}
function report(){
  const k=s('source').value,r=current,both=record.fields
  const rows=Object.entries(both).map(([name,a])=>[sourceName[name],assessment(a)])
  const messages=rows.map(([n,a])=>n+' · '+a.result)
  if(both.wasm&&both.ccx){
    const [u,e]=delta(both.wasm[2],both.ccx[2])
    messages.push('最细级相对 CCX · 位移向量 '+percent(u)+' · 能量 '+percent(e))
  }else messages.push(record.pending?'工作站结果尚未取回':'跨求解器对照未执行')
  if(record.problem)messages.push(record.problem)
  status(messages.join('\n'),rows.some(([,a])=>!a.ok)||!!record.problem||!!record.pending)
  const desc=assessment(both[k]).changes.map(pair=>pair.map(percent).join(' / '))
  s('summary').textContent=[
    sourceName[k]+' · '+r.X.length+' 节点 / '+r.T.length+' 四面体',
    '体积 '+fmt(r.volume)+' mm³ · 最低质量 '+fmt(r.quality),
    '受力面 '+fmt(r.area)+' mm² · 合力 '+vector(force())+' N',
    '端均 U '+vector(r.tip)+' mm',
    '应变能 '+fmt(r.energy)+' N·mm',
    '反力 '+vector(r.reaction)+' N',
    '平衡与能量检查通过 · 相对残差 '+fmt(r.errors.residual),
    '相邻变化 · 位移 / 能量','粗 → 中　'+desc[0],'中 → 细　'+desc[1],
    '积分点 Mises 最大 '+fmt(Math.max(...r.S.map(von)))+' MPa · 未检验局部峰值收敛'
  ].join('\n')
}
function move(scale){
  scaleNow=scale
  const a=skin.geometry.attributes.position,X=displayX,U=displayU,center=ax.viewCenter()
  for(let j=0;j<indices.length;j++){
    const i=indices[j]
    for(let d=0;d<3;d++)a.array[j*3+d]=X[i][d]+scale*U[i][d]-center[d]
  }
  a.needsUpdate=true
  skin.geometry.computeBoundingSphere()
  s('amp').textContent=ax.modal()?'φ · max |φ| = 1 · '+Number(scale.toFixed(3))+' mm · '+(window.pocketText||String)('示意振幅'):'静力缩放 ×'+Number(scale.toFixed(1))+' · 非瞬态'
  render()
}
let zoomedInterface=false
function restoreCamera(){
  if(zoomedInterface){zoomedInterface=false;cameraView()}
}
function plot(){
  clear();solid.visible=false
  if(lines)lines.visible=false
  current=ax.result(record.fields[s('source').value][which])
  const {T:cells,U,S}=current
  const iface=s('field').selectedIndex===11
  if(iface)cut=false
  const high=current.element==='TET10'
  const visible=high?Tet10.surface(current,cut?ax.viewCenter()[2]:null,SolidFE):iface?{X:current.X,U,tri:current.joint.tri}:cut?SolidFE.section(current,ax.viewCenter()[2]):{X:current.X,U,tri:SolidFE.faces(cells)}
  tris=visible.tri;displayX=visible.X;displayU=visible.U
  indices=tris.flatMap(t=>t.slice(0,3))
  const k=s('field').selectedIndex,unit=ax.modal()?'φ':k<4?'mm':'MPa'
  const pressure=iface?new Map(current.joint.contact.map(q=>[q.i,q.pressure])):null
  const a=iface?[...pressure.values()]:k<4?U.map(u=>k===0?norm(u):u[k-1]):(high?visible.stress:S).map(v=>k===4?von(v):v[k-5])
  let lo=Math.min(...a),hi=Math.max(...a)
  if(hi-lo<Math.max(1e-10,Math.abs(hi)*1e-6))lo=hi=(lo+hi)/2
  const ramp=[0x163c92,0x1484cc,0x12b5ae,0x9cd668,0xfcc549,0xe05d19,0xa41d3c].map(c=>new T.Color(c))
  const colors=new Float32Array(indices.length*3),c=new T.Color()
  for(let j=0;j<indices.length;j++){
    const v=iface?pressure.get(indices[j]):k<4?(a[indices[j]]??(k?displayU[indices[j]][k-1]:norm(displayU[indices[j]]))):a[high?indices[j]-current.X.length:tris[Math.floor(j/3)][3]]
    const x=hi===lo?3:Math.min(6,Math.max(0,6*(v-lo)/(hi-lo))),b=Math.min(5,Math.floor(x))
    c.copy(ramp[b]).lerp(ramp[b+1],x-b).toArray(colors,3*j)
  }
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.BufferAttribute(new Float32Array(indices.length*3),3))
  g.setAttribute('color',new T.BufferAttribute(colors,3))
  skin=new T.Mesh(g,new T.MeshBasicMaterial({side:T.DoubleSide,vertexColors:true,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
  grid=new T.Mesh(g,new T.MeshBasicMaterial({color:0x072838,wireframe:true,transparent:true,opacity:.28}))
  grid.visible=wire;scene.add(skin,grid)
  $('note').hidden=true;s('legend').hidden=false
  s('min').textContent=hi===lo?'近均匀':fmt(lo)
  s('max').textContent=fmt(hi)+' '+unit
  s('legend').querySelector('i').style.background=hi===lo?'#9cd668':''
  s('query').textContent='点表面查单元与节点 · 色标取全体'+(k<4?'节点':'积分点')
  press(s('wire'),wire);press(s('cut'),cut)
  Array.from(s('levels').children).forEach((b,i)=>{
    b.textContent=['粗','中','细'][i]+' · '+record.fields[s('source').value][i].level
    press(b,i===which)
  })
  if(ax.enabled())ax.report(current,record.fields.advanced)
  else report()
  if(high)s('query').textContent=k<4?'TET10 · 节点位移，网格线含显示细分。轻点查看四个积分点。':'TET10 · 单元内应力外推至显示面，未做节点平均。色标取显示面，点选查四个原始积分点。'
  if(ax.modal())s('query').textContent='φ · max |φ| = 1'
  if(iface){
    s('query').textContent='仅显示 B 接口 · 节点法向力除以分摊面积 · 压为正'
    const points=current.joint.contact.map(c=>sub(current.X[c.i],ax.viewCenter()))
    const center=mul(sum(points),1/points.length)
    const n=surface.groups[request().joint.a].normal
    const radius=Math.max(...points.map(x=>norm(sub(x,center))))
    const target=new T.Vector3(...center)
    controls.target.copy(target)
    camera.position.copy(target).add(new T.Vector3(...n).multiplyScalar(-surface.span*2))
    if(Math.abs(n[2])>.99)camera.position.y-=.0001
    camera.zoom=Math.min(camera.right,camera.top)/(radius*1.18)
    camera.updateProjectionMatrix();controls.update()
    zoomedInterface=true
  }else restoreCamera()
  move(amplitude())
}
function showResults(){
  if(!same()||!record.fields||running)return
  try{
    for(const [k,data] of Object.entries(record.fields))check(data,k)
    s('source').replaceChildren(...Object.keys(record.fields).map(k=>new Option(k==='advanced'&&ax.high()?'WASM · TET10':sourceName[k],k)))
    subview(true);plot()
  }catch(e){
    delete record.fields;showFaces();status(e.message,true)
  }
}
function terminate(){
  serial++;worker?.terminate();worker=null
  lock(false)
  s('resume').hidden=!record?.pending
  status(record?.pending?'已停止等待，电脑可能仍在计算，可找回原任务。':'已停止本机求解。',true)
}
async function run(){
  if(running||ax.busy||!active)return
  let p,study
  const engine=ax.enabled()?s('backend').value:s('engine').value,needsPC=engine!=='wasm'
  panel.scrollTop=0
  if(needsPC&&!window.volumeSession&&!(window.Device&&window.solidReady)){
    status('未连接三维工作站。请从首页配对，或切换本机离线求解。',true);return
  }
  try{p=request()}catch(e){status(e.message,true);panel.scrollTop=0;return}
  if(ax.enabled()){
    study=p
    if(needsPC)p={type:'mesh-study-1',parts:p.bodies.map(({v,t,volume})=>({v,t,volume}))}
  }
  const resume=!!(same()&&record.pending)
  const ticket=++serial
  part.simId??=uuid()
  if(!resume)record={values:values(),geometry:signature()}
  delete record.problem
  lock(true);placing='';showFaces()
  s('view').disabled=s('export').disabled=true
  s('resume').hidden=true
  status(resume?'找回工作站原任务…':'准备体网格…')
  const own=()=>ticket===serial&&active&&same()
  try{
    if(!study&&engine!=='ccx'&&!resume){
      const fields=await local(p,ticket)
      if(!own())return
      check(fields,'wasm');record.fields={wasm:fields}
    }
    if(needsPC){
      if(!resume||record.pending?.digest){
        let digest
        if(record.pending?.digest||window.pocketCompact){
          const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(p)))
          if(!own())return
          digest=Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')
        }
        if(resume){
          if(digest!==record.pending.digest||record.pending.revision!==part.remoteRev||
             record.pending.project!==part.simId)fail('工作站回执与当前工程不符。')
        }else{
          const key={id:uuid(),project:part.simId}
          if(digest){
            part.remoteRev=(part.remoteRev||0)+1
            Object.assign(key,{digest,revision:part.remoteRev})
          }
          record.pending=key
        }
      }
      if(!await save())fail('本机存储不足，请导出后再离开。')
      if(!own())return
      const fields=await remote(p,ticket,resume)
      if(!own())return
      delete record.pending
      if(study){
        const solved=await local(study,ticket,fields)
        if(!own())return
        check(solved,'advanced');record.fields={advanced:solved}
      }else{check(fields,'ccx');record.fields={...record.fields,ccx:fields}}
    }else if(study){
      const fields=await local(study,ticket)
      if(!own())return
      check(fields,'advanced');record.fields={advanced:fields}
    }
  }catch(e){
    if(!own())return
    if(e.terminal)delete record.pending
    record.problem=e.message
  }finally{
    if(own()){
      worker?.terminate();worker=null;lock(false)
      s('resume').hidden=!record.pending
      which=2;cut=false;s('scale').value='0';s('field').selectedIndex=0
      if(record.fields)showResults()
      else status(record.problem||'未取得计算结果。',true)
      save()
    }
  }
}
act('edit',()=>{if(!running&&view){placing='';showFaces();status(record?.pending?'可找回原任务。':'修改工况会撤下已有结果。')}})
act('view',showResults)
act('run',()=>run());act('resume',()=>run());act('stop',terminate)
for(const k of ['rest','end','engine','dense','refine'])s(k).onchange=()=>{placing='';changed()}
for(const k of ['x','y','z','young','poisson'])s(k).oninput=changed
for(const [k,w] of [['fix','rest'],['load','end']])act(k,()=>{placing=placing===w?'':w;showFaces()})
for(const k of ['field','source'])s(k).onchange=plot
Array.from(s('levels').children).forEach((b,i)=>b.onclick=()=>{which=i;plot()})
act('cut',()=>{if(s('field').selectedIndex===11)s('field').selectedIndex=0;cut=!cut;plot()})
act('wire',()=>{grid.visible=wire=!wire;press(s('wire'),wire);render()})
function amplitude(){return ax.modal()?+s('scale').value*surface.span*.001:+s('scale').value}
s('scale').oninput=()=>{halt();move(amplitude())}
act('play',()=>{
  if(anim){halt();move(amplitude());return}
  if(!+s('scale').value)s('scale').value=ax.modal()?45:Math.min(500,Math.max(1,Math.round(surface.span*.12/Math.max(...current.U.map(norm)))))
  const t=performance.now()
  const tick=now=>{move(ax.modal()?amplitude()*Math.sin((now-t)*.004):amplitude()*(1-Math.cos((now-t)*.0025))/2);anim=requestAnimationFrame(tick)}
  s('play').textContent='暂停';anim=requestAnimationFrame(tick)
})
act('export',()=>{
  if(running||!same()||!record?.fields)return
  const a=record.fields[s('source').value]||Object.values(record.fields)[0]
  const data=JSON.stringify(ax.enabled()?{schema:ax.high()?'cae-mechanics-2':'cae-mechanics-1',element:s('element').value,
    ...(ax.high()?{method:'straight TET10 / 4-point Gauss / WASM band Cholesky',edgeOrder:Tet10.edges,gaussBarycentric:Tet10.quadrature,
      stressIndex:'S[4*elementIndex+ipIndex]',momentOrigin:'area centroid of fixed faces, or global origin without fixed faces'}:{}),units:'mm N MPa kg/m3 Hz',source:s('backend').value==='grid'?'Gmsh + WASM':'WASM',connectivity:'zero-based',field:ax.modal()?'dimensionless max |phi|=1':ax.high()?'IP1..4 xx yy zz xy xz yz':'IP1 xx yy zz xy xz yz',params:request(),settings:values(),assessment:PocketMechanics.assessment(request(),a),levels:a}:{schema:'cae-volume-1',units:'mm N MPa',stress:'IP1: xx yy zz xy xz yz',connectivity:'zero-based',
    params:request(),settings:values(),source:Object.keys(record.fields).find(k=>record.fields[k]===a),assessment:assessment(a),
    levels:a,otherSolver:record.problem||null})
  if(window.Device){
    if(data.length>16000000)return status('导出超过 16 MB，请从工作站获取。',true)
    Device.save('volume',data);return
  }
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([data],{type:'application/json'}))
  link.download='cae-volume.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)
})
act('example',()=>{
  const name=(window.pocketText||String)('三维轴拉校验')
  start();commit({...part,name,ops:[{kind:'box',mode:'join',l:60,w:20,h:10,x:0,y:0,z:0}]},'benchmark')
})
cue('sim',()=>enter())
return {hide,enter}
})()
