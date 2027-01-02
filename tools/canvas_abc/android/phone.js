// The app runs the same kernel, draft editors and review logic as the browser.
const requests=new Map()
function receiveNative(id,status,value){
  const cb=requests.get(id)
  if(cb){requests.delete(id);cb({ok:status===200,status,json:async()=>JSON.parse(value)})}
  if(Device.computers)document.dispatchEvent(new Event('pc-route'))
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
  $('phoneTitle').textContent=next==='projects'?'CAE Pocket':project.name
  $('phoneHint').textContent=next==='projects'?'本地项目':({talk:'工程对话',history:'任务与版本',view:'计算结果',design:'开孔板拉伸'})[next]
  if(next==='view'&&!fields.length)mobileSummary()
  if(next==='design'&&binding)$('computer').hidden=!binding.options.ccx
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
  const j=project.jobs.find(j=>j.version===project.version&&j.mode!=='codex'&&(!j.questV1||j.verified||j.scope===binding?.options.pocketQuest?.scope))
  if(!worker&&j&&!audit){
    $('progress').textContent='V'+project.version+' · '+j.state
    status(j.state,/失败|未通过|中断/.test(j.state))
    mobileSummary()
  }
}
function phoneBack(){
  const pending=document.querySelector('dialog.geo-confirm[open]')
  if(pending){pending.querySelector("button").click();return true}
  const options=document.querySelector('dialog.atlas-options[open]')
  if(options){options.close();return true}
  const summary=document.querySelector('#mscDesk[open] [data-return-summary]')
  if(summary){summary.click();return true}
  if($('mscDesk')?.open){$('mscDesk').close();return true}
  if(window.pocketDrawerBack?.())return true
  const full=document.querySelector('dialog[open].pk-focus')
  if(full){full.querySelector('.pk-full').click();return true}
  if(!document.querySelector('dialog[open]')&&window.pocketHomeBack?.())return true
  if($('questDesk')?.open){$('questDesk').close();return true}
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
  // Expanding a saved project folder can put Open behind the fixed tabs.
  $('projects').addEventListener('toggle',event=>{
    const folder=event.target
    if(!folder.open||!['plateFolder','cadFolder'].includes(folder.id))return
    requestAnimationFrame(()=>{
      const nav=$('projects').querySelector('.pk-nav')
      const first=folder.querySelector('article button')
      if(!folder.open||!nav||!first?.getClientRects().length)return
      if(first.getBoundingClientRect().bottom+12>nav.getBoundingClientRect().top)
        first.scrollIntoView({block:'center',behavior:'instant'})
    })
  },true)
  const header=document.querySelector('header')
  header.insertAdjacentHTML('afterbegin','<button id="workspace" aria-label="切换工程"><svg viewBox="0 0 24 24"><path d="M12 2 2 7.5 12 13l10-5.5zM2 12l10 5.5L22 12M2 16.5 12 22l10-5.5"/></svg><span><b id="phoneTitle"></b><small id="phoneHint"></small></span></button>')
  $('projects').querySelector('.projectIntro').insertAdjacentHTML('afterend',`
    <details class="projectFolder" id="station"><summary>工作站连接 <span id="linkState">本机模式</span></summary>
    <button id="mscOpen" hidden>MSC Nastran · SOL 101</button>
    <details id="pcInfo"><summary>设备与配对详情</summary><p id="localInfo"></p><div id="knownPC" hidden><b>可信电脑</b><div id="remembered"></div></div>
    <div id="pathPC"><label><input type="checkbox" id="relayPC">仅用加密中继</label><small id="pathStatus"></small></div>
    <small id="pathAuto">自动选路 · 私网直连 → 点对点 → 加密中继</small>
    <button id="morePC" aria-controls="pairPC" aria-expanded="true" hidden>＋ 添加其他电脑</button>
    <div id="pairPC">
    <div class="run"><button id="scanPC">扫码配对</button><button id="imagePC">从图片识别</button></div>
    <div id="candidatePC" hidden><b></b><p>核对电脑名称和指纹后发起配对。</p></div>
    <div class="pk-codes">
      <label>端口号<input id="pairPort" type="text" maxlength="5" value="14828" inputmode="numeric" autocomplete="off"></label>
      <label>一次性配对码<input id="code" type="password" maxlength="20" inputmode="numeric" autocomplete="off" placeholder="12 位数字" spellcheck="false"></label>
    </div>
    <div class="run"><button id="connect" class="primary">确认配对</button></div></div>
    </details><div class="run"><button id="reconnect" hidden>检查连接</button><button id="disconnect" hidden>解除配对</button></div>
    <p id="connected" role="status">扫描电脑显示的二维码，或输入隧道端口和一次性码。</p>
    <details><summary>工作站能力</summary><p id="capabilities"></p></details>
    <button id="remoteBar" hidden>工作站试算 · 三维轴拉</button>
    <p>手动配对使用原有私有隧道，需 v0.9.0 工作站。旧版 v0.8.0 不支持扫码配对。</p>
    <small>二维码由 ZXing 3.5.3 在本机识别 · Apache 2.0</small>
    </details>`)
  $('bar').insertAdjacentHTML('afterbegin','<button data-tab="projects">工程</button>')
  const icons=['M3 5h7l2 3h9v12H3Z','M4 17 16 5l3 3L7 20H4ZM14 7l3 3','M3 4h18v13H9l-5 4v-4H3ZM7 9h10M7 13h6','M6 6H4v15h16V6h-2M9 3h6v5H9ZM8 14l3 3 5-5','M4 4v16h17M9 16v-4M14 16V6M19 16V9']
  document.querySelectorAll('#bar button').forEach((b,i)=>{
    b.innerHTML='<svg viewBox="0 0 24 24"><path d="'+icons[i]+'"/></svg>'+b.textContent
    b.onclick=()=>showTab(b.dataset.tab)
  })
  $('workspace').onclick=()=>showTab('projects')
  $('localInfo').textContent=Device.emulator()?'模拟器仅连宿主回环。':'扫描电脑配对码，电脑确认后记住设备。配对不发送模型。自动选路时，已启用点对点的电脑可看到手机网络地址。'
  pocketTasks.install()
  licensed.install()
  let busyLink=false,joining=false,adding=false
  $('relayPC').onchange=()=>{
    $('pathAuto').textContent=$('relayPC').checked?'仅中继 · 重新选择电脑后生效':'自动选路 · 私网直连 → 点对点 → 加密中继'
  }
  $('morePC').onclick=()=>{
    adding=!adding
    if(!adding){candidate('');$('code').value=''}
    showPCs()
  }
  const computers=()=>JSON.parse(Device.computers?.()||'{"items":[]}')
  function pathStatus(){
    const pc=computers()
    $('pathStatus').textContent=!pc.active?'':pc.via==='p2p'?'点对点 · P2P':pc.via==='relay'?'加密中继':'加密直连'
  }
  function showPCs(){
    const pc=computers()
    $('pathAuto').hidden=$('pathPC').hidden=!Device.computers
    $('knownPC').hidden=!pc.items.length
    $('morePC').hidden=!pc.items.length
    $('morePC').disabled=busyLink
    $('morePC').textContent=adding?'收起配对选项':'＋ 添加其他电脑'
    $('pairPC').hidden=!!pc.items.length&&!adding
    $('morePC').setAttribute('aria-expanded',String(!$('pairPC').hidden))
    $('remembered').replaceChildren()
    for(const row of pc.items){
      const b=document.createElement('button')
      b.textContent=(pc.active===row.name?'● ':'')+row.name
      b.disabled=busyLink
      b.onclick=()=>{adding=false;candidate('');connect(false,row.id)}
      $('remembered').append(b)
    }
    $('relayPC').disabled=busyLink
    pathStatus()
  }
  window.remoteCode=code=>{
    if(!busyLink)return
    $('connected').textContent='请在电脑上核对设备码并允许连接。'
    $('candidatePC').querySelector('b').textContent=code
    $('candidatePC').querySelector('p').textContent='请在电脑上核对设备码并允许连接。'
  }
  function candidate(label){
    joining=!!label
    $('candidatePC').hidden=!joining
    $('candidatePC').querySelector('b').textContent=label||''
    $('candidatePC').querySelector('p').textContent='核对电脑名称和指纹后发起配对。'
    $('station').querySelector('.pk-codes').hidden=joining
    if(!joining)Device.discardCode?.()
  }
  document.addEventListener('pc-drawer',e=>{if(!e.detail&&!busyLink){adding=false;candidate('')}showPCs()})
  document.addEventListener('pc-route',pathStatus)
  // Keep accepting the original port-code format when pasted or scanned.
  function splitCode(){
    const match=/^([0-9]{4,5})-([0-9]{12})$/.exec($('code').value.trim())
    if(match){$('pairPort').value=match[1];$('code').value=match[2]}
  }
  $('code').oninput=splitCode
  window.pairScanned=value=>{
    if(!$('pk-drawer')?.open||busyLink){Device.discardCode?.();return}
    if(value?.startsWith('CAE2:')){
      $('code').value=''
      candidate(value.slice(5))
      $('connected').textContent='配对不发送模型。'
      return
    }
    candidate('')
    $('code').value=value
    splitCode()
    $('connected').textContent=value?'识别到端口 '+value.split('-')[0]+'，核对后点确认配对。':'未找到有效配对码，请选清晰的小图或手动输入。'
  }
  $('scanPC').onclick=()=>Device.scan(false)
  $('imagePC').onclick=()=>Device.scan(true)
  $('remoteBar').onclick=()=>{
    window.pocketRemoteOnce=true
    $('sv-example').click()
  }
  function updateConnection(){
    showPCs()
    licensed.sync(binding,busyLink)
    window.pocketCompact=binding?.options.solidRef===1
    pocketTasks.connection(busyLink)
    $('computer').hidden=!binding?.options.ccx
    $('ask').hidden=!binding?.options.ai
    $('availability').textContent=binding?.options.ai?'向本次本机 Codex 通道提交文字、参数及结果摘要。':'仅使用本地规则。工作站连接需先在工程页配对。'
    $('questFirst').hidden=!binding?.options.quest
    $('directFirst').textContent=binding?.options.pocketQuest?.available?'直连工作站':'只在工作站复算'
    $('remoteBar').hidden=!window.solidReady
    $('pcInfo').open=!binding||busyLink
    $('linkState').textContent=binding?'已配对':'本机模式'
    $('disconnect').hidden=$('reconnect').hidden=!binding
    for(const id of ['connect','disconnect','reconnect','pairPort','code','scanPC','imagePC'])$(id).disabled=busyLink
    $('cp-open')&&($('cp-open').hidden=!binding?.options.coupled)
    for(const opt of $('sv-engine')?.options||[])if(opt.value!=='wasm')opt.disabled=!window.solidReady
    refresh()
  }
  function disconnect(reason){
    Device.forget()
    binding=null;window.solidReady=false;$('connected').textContent=reason;$('capabilities').textContent=''
    updateConnection()
  }
  window.addEventListener('pocket-pair-ended',()=>disconnect('配对已失效，请获取新码。'))
  async function connect(fresh,pc=''){
    if(busyLink)return
    const port=$('pairPort').value.trim(),digits=$('code').value.trim()
    const code=port+'-'+digits
    if(fresh&&(!/^[0-9]{4,5}$/.test(port)||+port<1024||+port>65535||!/^[0-9]{12}$/.test(digits))){
      $('connected').textContent='请检查端口号和十二位配对码。';return
    }
    busyLink=true;updateConnection()
    $('connected').textContent='正在核对工作站…'
    try{
      if(pc){
        disconnect('连接中…')
        const answer=await new Promise(resolve=>{
          const id=uid()
          requests.set(id,resolve)
          Device.connectPC(id,pc,$('relayPC').checked)
        })
        candidate('')
        if(!answer.ok)throw Error('连接未确认。请检查电脑、配对码和中继设置。')
        adding=false
      }else if(fresh){
        $('code').value=''
        if(binding&&!computers().active)await nativeRequest('/unpair',{})
        disconnect('连接中…')
        const status=await new Promise(resolve=>{
          const id=uid();requests.set(id,r=>resolve(r.status));Device.pair(id,code)
        })
        if(status!==200)throw Error(status===410?'配对码已使用、已过期或尝试次数过多，请在电脑上重新生成。':
          status===403?'配对码不匹配，请检查数字。':'连接失败，请核对端口和私有隧道。')
      }
      const r=await nativeRequest('/fem-options')
      if(!r.ok)throw Error(r.status===403?'配对已失效，请获取新码。':'连接中断，请重连原电脑。')
      const options=await r.json()
      if(options.pocketQuest?.v===1&&options.pocketQuest?.available&&options.pocketQuest.cases.includes('plate-hole'))options.quest=true
      adding=false
      binding={phone:true,editor:'a',options}
      window.solidReady=!!options.solid
      const labels={ready:'可用',detected:'已检测，未验证',missing:'未检测到',unverified:'未验证'}
      $('capabilities').textContent=Object.entries(options.engines).map(([name,state])=>name+' · '+labels[state]).join('\n')+(options.sol101==='native-axial'?'\n'+(document.documentElement.lang==='en'?'Licensed statics · PC approval':'授权静力 · 需电脑逐单批准'):options.sol101?'\nMSC SOL 101 · '+options.sol101:'\n商业软件仅检测，不派发。')
      $('connected').textContent='已连接 · '+(options.solid?'三维网格与求解':options.ccx?'二维复算':'无可用计算工具')+
        (options.coupled?' / 多面耦合':'')+(options.quest?' / Quest':'')+(options.ai?' / Codex 收件':'')+'。已有三维任务请重开原工程取回。'
      pocketTasks.recover()
      resumeJobs()
    }catch(e){
      if(!fresh&&e.message.startsWith('连接中断'))$('connected').textContent=e.message
      else disconnect(e.message)
    }finally{busyLink=false;updateConnection()}
  }
  $('connect').onclick=()=>joining?connect(false,'new'):connect(true)
  $('reconnect').onclick=()=>connect(false)
  $('disconnect').onclick=async()=>{
    if(busyLink)return
    busyLink=true;updateConnection()
    const r=await nativeRequest('/unpair',{})
    busyLink=false
    disconnect(r.ok?'已解除配对。已发起任务仍可能继续。':'已清除本机连接，未确认远端撤销，请在电脑解除全部配对。')
  }
  document.addEventListener('DOMContentLoaded',updateConnection)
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
  const label=window.pocketText||String
  c.fillText(label('cae-lanes   /   '+$('field').selectedOptions[0].text+'   /   '+r.n+' 段 · '+ringNames[r.refine]+'   '+$('state').textContent),34,49,1130)
  c.fillText(label(desc(project.records[0])+'   静力 ×'+$('scale').value),34,98,1130)
  c.drawImage(view,0,120,1200,canvas.height-260)
  const y=canvas.height-92,grad=c.createLinearGradient(282,y,918,y)
  palette.forEach((color,i)=>grad.addColorStop(i/(palette.length-1),color))
  c.fillStyle=grad;c.fillRect(282,y,636,25);c.fillStyle='#173344'
  const labels=$('legend').querySelectorAll('b')
  c.fillText(labels[0].textContent,40,y+22);c.fillText(labels[1].textContent,930,y+22)
  c.fillText(label('平面应力 · 对称重建 · '+$('badge').textContent+' · 孔顶 Kt '+r.kt.toFixed(4)),34,y+72,1130)
  Device.save('png',canvas.toDataURL().split(',')[1])
}
