// The app runs the same kernel, draft editors and review logic as the browser.
const requests=new Map()
function receiveNative(id,status,value){
  const cb=requests.get(id)
  if(cb){requests.delete(id);cb({ok:status===200,status,json:async()=>JSON.parse(value)})}
}
function nativeRequest(path,data){
  return new Promise(resolve=>{
    const id=uid()
    requests.set(id,resolve)
    Device.request(id,path,data?JSON.stringify(data):'')
  })
}
const baseTab=showTab
showTab=function(next){
  if(next==='design'&&$('reviewDraft'))showPaper()
  baseTab(next)
  $('phoneTitle').textContent=next==='projects'?'CAE 工程台':project.name
  $('phoneHint').textContent=next==='projects'?'本地项目':({talk:'工程对话',history:'任务与版本',view:'计算结果',design:'开孔板拉伸'})[next]
  if(next==='view'&&!fields.length)mobileSummary()
}
function mobileSummary(){
  const j=project.jobs.find(j=>j.version===project.version&&j.details)
  if(j&&!fields.length){
    $('state').textContent=j.state
    $('quick').textContent=j.info
    $('note').textContent='工作站返回的是独立数值复核。点击设计页「确认设计并计算」生成本机云图。'
  }
}
const baseJobs=jobs
jobs=function(){
  baseJobs()
  if(tab==='projects'&&$('list'))plateProjects()
  const j=project.jobs.find(j=>j.version===project.version&&j.mode!=='codex')
  if(!worker&&j&&!audit){
    $('progress').textContent='V'+project.version+' · '+j.state
    status(j.state,/失败|未通过|中断/.test(j.state))
    mobileSummary()
  }
}
function phoneBack(){
  if($('fx-import')?.open){$('fx-cancelDXF').click();return true}
  if($('solidLab')?.open){$('sl-back').click();return true}
  if($('free2')?.open){$('fx-exit').click();return true}
  if($('mesher').open){$('mesher').close();return true}
  if(!$('editor').hidden){closeSketch();return true}
  if(!$('body3').hidden){close3();return true}
  if(tab!=='design'&&tab!=='projects'){showTab('design');return true}
  if(tab==='design'){showTab('projects');return true}
  return false
}
function phoneBoot(){
  const header=document.querySelector('header')
  header.insertAdjacentHTML('afterbegin','<button id="workspace" aria-label="切换工程"><svg viewBox="0 0 24 24"><path d="M12 2 2 7.5 12 13l10-5.5zM2 12l10 5.5L22 12M2 16.5 12 22l10-5.5"/></svg><span><b id="phoneTitle"></b><small id="phoneHint"></small></span></button>')
  $('plateFolder').insertAdjacentHTML('afterend','<details class="projectFolder" id="station"><summary>工作站连接 · 可选</summary><p id="localInfo"></p><input id="code" type="password" autocomplete="off" placeholder="端口-配对码"><div class="run"><button id="connect">连接</button><button id="disconnect">断开</button></div><p id="connected">仅本机 · 无需账号</p></details>')
  $('bar').insertAdjacentHTML('afterbegin','<button data-tab="projects">工程</button>')
  const icons=['M3 5h7l2 3h9v12H3Z','M4 17 16 5l3 3L7 20H4ZM14 7l3 3','M3 4h18v13H9l-5 4v-4H3ZM7 9h10M7 13h6','M6 6H4v15h16V6h-2M9 3h6v5H9ZM8 14l3 3 5-5','M4 4v16h17M9 16v-4M14 16V6M19 16V9']
  document.querySelectorAll('#bar button').forEach((b,i)=>{
    b.innerHTML='<svg viewBox="0 0 24 24"><path d="'+icons[i]+'"/></svg>'+b.textContent
    b.onclick=()=>showTab(b.dataset.tab)
  })
  $('workspace').onclick=()=>showTab('projects')
  $('localInfo').textContent=(Device.emulator()?'模拟器通过宿主回环连接。':'需先通过私有连接把工作站回环端口转发到本机。')+'多面耦合发送登记标识、选面与工况。普通三维另发三角片。二维专项提交参数、载荷和摘要。'
  $('connect').onclick=async()=>{
    if(!Device.pair($('code').value.trim())){disconnect('配对码格式有误。');return}
    $('code').value=''
    $('connected').textContent='连接中…'
    try{
      const r=await nativeRequest('/fem-options')
      if(!r.ok)throw Error()
      const options=await r.json()
      binding={phone:true,editor:'a',options}
      window.solidReady=!!options.solid
      $('connected').textContent='已连接 · CalculiX'+(options.solid?' / 三维':'')+(options.coupled?' / 多面耦合':'')+(options.quest?' / Quest':'')+(options.ai?' / Codex 收件':'')
      updateConnection()
      resumeJobs()
    }catch{disconnect('配对失败。请检查工作站、端口转发和配对码。')}
  }
  function updateConnection(){
    $('computer').hidden=!binding
    $('ask').hidden=!binding?.options.ai
    $('availability').textContent=binding?.options.ai?'向本次本机 Codex 通道提交文字、参数及结果摘要。':'仅使用本地规则。工作站连接需先在工程页配对。'
    $('questFirst').hidden=!binding?.options.quest
    refresh()
  }
  function disconnect(reason){
    Device.pair('');binding=null;window.solidReady=false;$('connected').textContent=reason;updateConnection()
  }
  $('disconnect').onclick=()=>disconnect('已断开 · 工作站上已发起的任务可继续运行。')
  $('offline').textContent='本机计算无需工作站。可在「工程」里连接电脑进行独立复算。'
  document.querySelector('.design').insertAdjacentHTML('afterbegin','<div id="tools"><button id="pen">手绘</button><button id="cad">二维制图</button><button id="model">三维预览</button></div>')
  document.body.insertAdjacentHTML('beforeend','<div id="editor" class="overlay" hidden><div><button id="leave">‹ 返回</button><b id="paperName"></b><button id="take">引用草图</button></div></div><div id="body3" class="overlay" hidden><div><button id="close3">‹ 返回</button><b>参数模型</b><button id="iso3">复位</button><button id="cut3">剖切</button></div><canvas id="canvas3"></canvas><p id="caption3"></p></div>')
  $('sketch').insertAdjacentHTML('afterend','<div id="reviewDraft" hidden><span></span><div class="run"><button id="confirmDraft">按中心孔建模</button><button id="rejectDraft">保留原设计</button></div></div>')
  $('confirmDraft').onclick=()=>{
    const p=project.sketchProposal
    if(!p)return
    project.sketchProposal=null
    updateDesign({...inputs(),...p.geo},project.load,project.force)
    project.picture=p.img
    project.touched=Object.keys(p.geo)
    showPaper()
    diagram();persist()
  }
  $('rejectDraft').onclick=()=>{project.sketchProposal=null;showPaper();persist()}
  $('pen').onclick=()=>sketch('a')
  $('cad').onclick=()=>sketch('b')
  $('leave').onclick=closeSketch
  $('take').onclick=takeSketch
  $('model').onclick=preview3
  $('close3').onclick=close3
  $('cut3').onclick=()=>viewer?.set('cut')
  $('iso3').onclick=()=>viewer?.set('iso')
  $('quick').insertAdjacentHTML('afterend','<button id="picture">保存云图 PNG</button>')
  $('picture').onclick=savePNG
  $('state').onclick=()=>showTab('history')
  openProjects()
  updateConnection()
  showTab(tab)
  if(project)showPaper()
  window.addEventListener('resize',()=>{if(document.activeElement=== $('say'))$('say').scrollIntoView({block:'center'})})
}
let editor,viewer,editKey
function saveSketch(){
  if(editor?.contentWindow.canvasABC){
    try{localStorage.setItem(editKey,JSON.stringify(editor.contentWindow.canvasABC.getDraft()))}
    catch{$('paperName').textContent='存储不足'}
  }
}
function sketch(mode){
  editKey='paper/'+project.id+'/'+mode
  const frame=document.createElement('iframe');editor=frame
  $('paperName').textContent=mode==='a'?'手绘草图':'二维制图'
  $('editor').hidden=false
  frame.onload=()=>{
    const w=frame.contentWindow
    const data=localStorage.getItem(editKey)
    if(data)w.canvasABC.loadDraft(w.JSON.parse(data))
    w.addEventListener('abc-change',saveSketch)
  }
  frame.src='/'+mode+'.html'
  $('editor').append(frame)
}
function closeSketch(){saveSketch();editor?.remove();editor=null;$('editor').hidden=true}
async function takeSketch(){
  const frame=editor
  if(!frame?.contentWindow.canvasABC)return
  const image=new Image()
  image.src=await frame.contentWindow.canvasABC.exportPNG()
  await image.decode()
  if(frame!==editor)return
  const c=document.createElement('canvas')
  c.width=590;c.height=Math.min(1300,c.width*image.height/image.width)
  c.getContext('2d').drawImage(image,0,0,c.width,c.height)
  const draft=frame.contentWindow.canvasABC.getDraft()
  const cad=editKey.endsWith('/b'),img=c.toDataURL()
  closeSketch()
  if(cad){
    const rect=draft.items.filter(o=>o.kind==='rect'),hole=draft.items.filter(o=>o.kind==='circle')
    if(rect.length!==1||hole.length!==1||draft.items.length!==2){
      $('error').textContent='二维建模需要一个矩形和一个圆。草稿已保存，未替换原模型。'
      $('error').scrollIntoView({block:'center'});return
    }
    const r=rect[0],h=hole[0],offset=Math.hypot(h.x-r.x,h.y-r.y)
    if(!(r.w>=r.h&&r.h>h.diameter&&h.diameter>0)){
      $('error').textContent='请让 X 边长不小于 Y 边长，且孔径小于板宽。未替换原模型。'
      $('error').scrollIntoView({block:'center'});return
    }
    project.sketchProposal={img,geo:{length:r.w,width:r.h,diameter:h.diameter},text:
      '从二维图读取 '+r.w+' × '+r.h+' mm，Ø'+h.diameter+' mm。'+
      (offset>1e-6?'原孔偏心 '+fmt(offset)+' mm，本例仅支持中心孔。确认将孔移至中心后再建模。':'孔位居中。核对后应用尺寸。')}
  }else{
    project.sketchProposal={img,geo:{},text:'手绘只作参考，不按像素推测尺寸。请确认是一块矩形板和一个中心通孔，并在设计页核对参数。'}
  }
  showPaper();persist()
  $('reviewDraft').scrollIntoView({block:'center'})
}
function showPaper(){
  const p=project.sketchProposal
  $('reviewDraft').hidden=!p
  $('reviewDraft').querySelector('span').textContent=p?.text||''
  $('sketch').hidden=!(p||project.picture);$('sketch').open=!!p
  if(p||project.picture)$('sketch').querySelector('img').src=p?.img||project.picture
}
function volume({length:l,width:w,diameter:d,thickness:t},cut){
  const vertices=[],surface=[],cap=[]
  function face(a,b,c,d,ids=surface){
    const n=vertices.length/3
    vertices.push(...a,...b,...c,...d);ids.push(n,n+1,n+2,n,n+2,n+3)
  }
  // A true circular bore and rectangle. Include corner rays exactly.
  const angles=[]
  for(let i=0;i<=(cut?96:192);i++)angles.push(i*Math.PI/96)
  const angle=Math.atan2(w,l)
  angles.push(angle,Math.PI-angle)
  if(!cut)angles.push(Math.PI+angle,2*Math.PI-angle)
  angles.sort((a,b)=>a-b)
  const pt=(a,r,z)=>[r*Math.cos(a),r*Math.sin(a),z]
  function ring(a){
    const r=.5*Math.min(l/Math.abs(Math.cos(a)),w/Math.abs(Math.sin(a)))
    return [pt(a,d/2,t/2),pt(a,r,t/2),pt(a,r,-t/2),pt(a,d/2,-t/2)]
  }
  for(let i=1;i<angles.length;i++){
    if(angles[i]-angles[i-1]<1e-9)continue
    const a=ring(angles[i-1]),b=ring(angles[i])
    for(let k=0;k<4;k++){const j=(k+1)%4;face(a[k],a[j],b[j],b[k])}
  }
  if(cut){face(...ring(0),cap);face(...ring(Math.PI),cap)}
  return {vertices,surface,cut:cap}
}
function close3(){viewer?.dispose();viewer=null;$('body3').hidden=true}
async function preview3(){
  const v=read()
  if(!(v.width>v.diameter&&v.length>v.diameter&&v.diameter>0&&v.thickness>0)){
    $('error').textContent='请先补齐有效的长、宽、厚和孔径。';return
  }
  $('body3').hidden=false
  $('caption3').textContent=v.length+' × '+v.width+' × '+v.thickness+' mm · Ø'+v.diameter+' mm。拖动旋转，双指放大。仅几何预览。'
  try{
    const {solid}=await import('/solid.js')
    if(!$('body3').hidden)viewer=solid($('canvas3'),{mm:[v.length,v.width,v.thickness],center:[0,0,0],whole:volume(v,false),half:volume(v,true)})
  }catch{$('caption3').textContent='此设备无法启动 WebGL 2，请使用二维视图。'}
}
function savePNG(){
  if(!fields[index]||!audit?.complete)return
  pause();paint()
  const canvas=document.createElement('canvas'),c=canvas.getContext('2d'),r=fields[index].row
  canvas.width=1200;canvas.height=Math.round(view.height*1200/view.width)+260
  c.fillStyle='#fff';c.fillRect(0,0,canvas.width,canvas.height)
  c.fillStyle='#173344';c.font='30px sans-serif'
  c.fillText('cae-lanes   /   '+$('field').selectedOptions[0].text+'   /   '+r.n+' 段 · '+ringNames[r.refine]+'   '+$('state').textContent,34,49)
  c.fillText(desc(project.records[0])+'   静力 ×'+$('scale').value,34,98)
  c.drawImage(view,0,120,1200,canvas.height-260)
  const y=canvas.height-92,grad=c.createLinearGradient(282,y,918,y)
  palette.forEach((color,i)=>grad.addColorStop(i/(palette.length-1),color))
  c.fillStyle=grad;c.fillRect(282,y,636,25);c.fillStyle='#173344'
  const labels=$('legend').querySelectorAll('b')
  c.fillText(labels[0].textContent,40,y+22);c.fillText(labels[1].textContent,930,y+22)
  c.fillText('平面应力 · 对称重建 · '+$('badge').textContent+' · 孔顶 Kt '+r.kt.toFixed(4),34,y+72)
  Device.save('png',canvas.toDataURL().split(',')[1])
}
