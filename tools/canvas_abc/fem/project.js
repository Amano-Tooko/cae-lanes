// Project data stays in origin storage. Reopening regenerates the field from inputs;
// a previous summary alone can never mark a restored model as verified.
const uid=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('')
let book,project,storeKey,tab='design',ready=false,selection='right',saving=true
const item=k=>$form.elements.namedItem(k)
const inputs=()=>Object.fromEntries(Object.entries(read()).map(([k,v])=>[k,Number.isFinite(v)?v:null]))
function loadSpec(){
  const p=read()
  return {kind:$('control').value,value:$('control').value==='force'?Number($('force').value):p.traction,
    unit:$('control').value==='force'?'N':'MPa',direction:'±X',edges:'left/right',symmetry:'Ux(0,y)=Uy(x,0)=0'}
}
let backupTimer
function persist(flush=false){
  if(!project||!saving)return
  project.view={f:$('field').selectedIndex,index,probe,zoom,wire,scale:$('scale').value,tab,selection}
  book.active=project.id
  const native=typeof window.Device?.checkpoint==='function'
  if(native)book.sequence=(book.sequence||0)+1
  const data=JSON.stringify(book)
  function storageError(message){$('storage').hidden=false;$('storage').textContent=message}
  if(window.PocketGuard&&!PocketGuard.allow(storeKey,data)){
    storageError('为避免覆盖已停止保存。请先导出备份。');return
  }
  let cached=false
  try{localStorage.setItem(storeKey,data);cached=true}catch{}
  if(native){
    clearTimeout(backupTimer)
    const sync=()=>{
      let saved=false
      try{saved=Device.checkpoint(data)}catch{}
      if(!saved)storageError(cached?'仅写入网页缓存，工程存档未更新，请导出复核记录。':'设备存储不足，最新改动尚未保存。')
      return saved||cached
    }
    if(flush===true||!cached||document.hidden)return sync()
    else backupTimer=setTimeout(sync,300)
  }else if(!cached)storageError('设备存储不足或受限，当前改动只保留在本页。')
  return cached
}
function create(name,initial){
  const rec={name,id:uid(),version:1,records:[],jobs:[],messages:[],undo:[],load:'traction',design:initial,force:null}
  book.projects.unshift(rec)
  return rec
}
function plateProjects(){
  const list=$('list')
  list.replaceChildren()
  $('plateCount').textContent=book.projects.length?' · '+book.projects.length+' 个已存工程':''
  $('renamePlate').hidden=!project
  $('rename').placeholder=project?'重命名「'+project.name+'」':'工程名称'
  for(const p of book.projects){
    const r=p.records[0],job=p.jobs.find(j=>j.version===p.version&&j.details)
    const box=add(list,'article','')
    box.className=p===project?'selected':''
    add(box,'b',p.name)
    const v=p.design
    add(box,'p','V'+p.version+'　'+(v.diameter&&v.width&&v.length?v.length+' × '+v.width+' × '+(v.thickness||'?')+' mm　Ø '+v.diameter:'参数待补充'))
    const state=add(box,'small',r?.version===p.version?verdictLine(p,r):
      job?job.state+' · '+job.details.s11.toFixed(3)+' MPa':r?'当前未计算 · 上次 V'+r.version+' '+verdict(p,r):'未计算')
    if(/诊断|未通过|失败|待复核/.test(state.textContent))state.className='warn'
    add(box,'button','打开',()=>{persist();switchProject(p);showTab('design')})
  }
}
function plateName(label){
  const number=String(book.projects.length+1).padStart(2,'0')
  return (window.pocketText||String)(label)+' '+number
}
$('sample').onclick=()=>{
    persist()
    switchProject(create(plateName('参考长板'),{...defaults,length:300,width:100,diameter:20,thickness:1}))
  }
$('nameIt').onclick=()=>{
    const name=$('rename').value.trim()
    if(name&&project){project.name=name;persist();$('rename').value='';plateProjects()}
  }
$('newPlate').onclick=()=>$('new').click()
$('homeButton').onclick=()=>showTab('projects')
function openProjects(){
  storeKey='cae/plate/v1/'+(binding?.revision||'offline')
  if(window.PocketGuard)book=PocketGuard.load(storeKey)
  else try{book=JSON.parse(localStorage.getItem(storeKey))}catch{}
  if(typeof window.Device?.readBook==='function'){
    try{
      const file=window.PocketGuard?PocketGuard.load('plate-v1.json'):JSON.parse(Device.readBook()||'null')
      if(Array.isArray(file?.projects)&&file.projects.length&&file.sequence>(book?.sequence||0))book=file
    }catch{}
  }
  if(!Array.isArray(book?.projects)||!book.projects.length){
    book={projects:[]}
    if(parent===window){showTab('projects');return}
    create(binding?.plate?'回传开孔板':'开孔板 01',{...defaults,...original})
  }
  const last=book.projects.find(r=>r.id===book.active)||book.projects[0]
  // Browsing the catalogue must not create a plate, run a solver or mutate a stored model.
  if(parent===window&&($('projects').dataset.landing||window.Device?.readDomain||last.view?.tab==='projects')){
    showTab('projects');return
  }
  switchProject(last)
}
function switchProject(next){
  saving=false;ready=false
  project=next
  project.refine??=0
  if(project.pending&&project.pending.schema!==2){
    project.pending=null
    project.ambiguity='旧版本的修改提议需重新核对，请重新输入完整要求。'
  }
  inflight=false
  $('project').replaceChildren(...book.projects.map(p=>new Option(p.name,p.id)))
  $('say').value=''
  $('project').value=project.id
  $('sketch').hidden=!project.picture
  if(project.picture)$('sketch').querySelector('img').src=project.picture
  const last=project.records[0],v=project.view||{}
  selection=v.selection||'right'
  write(project.design,project.load,project.force)
  cancel()
  ready=true
  $('progress').textContent='V'+project.version+' · 待计算'
  messages();jobs()
  $('computer').hidden=!binding||binding.options.ccx===false
  $('questFirst').hidden=!binding?.options.quest
  $('ask').hidden=!binding?.options.ai
  $('availability').textContent=binding?.options.ai?'仅发送文字、参数及结果摘要到已接收的本机 Codex 通道。':'当前未连接 Codex。可使用本地规则或在设计页手改。'
  $('field').selectedIndex=v.f??1
  wire=!!v.wire;$('wire').setAttribute('aria-pressed',wire)
  showTab(v.tab||'design')
  if(last&&last.version===project.version&&(last.refine??0)===project.refine&&same(last.p,read())&&same(last.load,loadSpec())){
    submit(null,true)
  }else{saving=true;persist();resumeJobs()}
}
$('new').onclick=()=>{
  persist()
  switchProject(create(plateName('开孔板'),{}))
  $('origin').textContent='请填写尺寸、材料及载荷，或在对话中描述。'
}
$('project').onchange=()=>{persist();switchProject(book.projects.find(p=>p.id===$('project').value))}
function showTab(next){
  $('projects').hidden=next!=='projects'
  if(next==='projects')plateProjects()
  tab=next
  document.body.dataset.tab=tab
  for(const el of document.querySelectorAll('[data-tab]'))el.setAttribute('aria-pressed',el.dataset.tab===tab)
  $('talk').hidden=tab!=='talk';$('history').hidden=tab!=='history'
  if(tab==='history'){jobs();resumeJobs()}
  if(tab==='talk')messages()
  document.scrollingElement.scrollTop=0
  if(next==='view')redraw()
  persist()
}
for(const b of document.querySelectorAll('[data-tab]'))b.onclick=()=>showTab(b.dataset.tab)
$('toChat').onclick=()=>{showTab('talk');$('say').focus()}
function convert(){
  const force=$('control').value==='force'
  const p=read(),area=p.width*p.thickness
  $('byforce').hidden=!force;$('bystress').hidden=force
  $('force').required=force
  item('traction').required=!force
  if(force)item('traction').value=area>0&&$('force').value?Number($('force').value)/area:''
  else $('force').value=area>0&&p.traction?Number((area*p.traction).toPrecision(14)):''
}
function write(p,mode,force){
  for(const el of $form.querySelectorAll('[name]'))el.value=p[el.name]??''
  $('control').value=mode
  $('force').value=force??''
  convert()
}
function editDesign(e,refine=project.refine){
  if(!ready)return
  if(!project.editing||project.editing!==e?.target?.id+'-'+e?.target?.name){
    project.undo.unshift({p:project.design,load:project.load,force:project.force,refine:project.refine})
    project.undo.length=Math.min(project.undo.length,16)
  }
  project.refine=refine
  project.editing=e?.target?.id+'-'+e?.target?.name
  convert()
  commitEdit()
}
function commitEdit(){
  inflight=false;project.version++
  project.design=inputs();project.force=$('force').value;project.load=$('control').value
  project.pending=null;project.ambiguity=null;project.partial=null
  project.touched=[]
  cancel();persist();jobs();messages()
}
function updateDesign(p,mode,force,refine=project.refine){
  project.editing=null
  write(p,mode,force)
  editDesign(undefined,refine)
  project.editing=null
}
$('undo').onclick=()=>{
  const prev=project.undo.shift()
  if(!prev)return
  project.refine=prev.refine??0
  write(prev.p,prev.load,prev.force)
  project.editing=null
  commitEdit()
}
function blocked(){
  if(project.sketchProposal){showTab('design');$('reviewDraft').scrollIntoView({block:'center'});return true}
  if(project.pending||project.ambiguity){showTab('talk');return true}
  return false
}
const names={length:'板长',width:'板宽',thickness:'板厚',diameter:'孔径',young:'弹性模量',poisson:'泊松比',traction:'拉应力',force:'单端合力'}
function diagram(){
  meshSummary()
  const p=read(),force=Number($('force').value)
  $('load').textContent=force>0?fmt(force)+' N':'—'
  $('half').textContent=force>0?fmt(force/2)+' N':'—'
  $('nominal').textContent=p.traction>0?fmt(p.traction)+' MPa':'—'
  $('rev').textContent='版本 '+project.version
  $('edge').textContent='选中'+(selection==='left'?'左端 · −X':'右端 · +X')+'。两端等大反向，中心轴对称约束。'
  $('dirty').textContent=project.records.length&&project.records[0].version!==project.version?'旧结果已归档。当前版本待确认计算。':''
  $('undo').disabled=!project.undo.length
  for(const el of $form.querySelectorAll('input'))el.classList.toggle('changed',!!project.touched?.includes(el.name||el.id))
  const svg=$('scheme')
  svg.replaceChildren()
  if(!(p.length>=p.width&&p.width>p.diameter&&p.diameter>0))return
  const a=Math.min(210/p.length,86/p.width),w=p.length*a,h=p.width*a
  const edge=(s,k)=>'<g data-edge="'+k+'"><path stroke="transparent" stroke-width="35" d="M'+(150+s*w/2)+' '+(72-h/2)+'v'+h+'"/><path stroke="'+(selection===k?'#dc721a':'#36828a')+'" stroke-width="4" d="M'+(150+s*w/2)+' '+(72-h/2)+'v'+h+'"/><path transform="translate('+(150+s*w/2)+',72) scale('+s+',1)" stroke="#08766e" fill="none" stroke-width="2" d="M4 0h23l-6 -4m6 4l-6 4"/></g>'
  svg.innerHTML='<rect fill="#daeaef" stroke="#367284" x="'+(150-w/2)+'" y="'+(72-h/2)+'" width="'+w+'" height="'+h+'"/><circle fill="white" stroke="#347b87" cx="150" cy="72" r="'+(p.diameter*a/2)+'"/><path stroke="#418da2" stroke-dasharray="5 4" d="M150 23v96M40 72h220"/>'+edge(-1,'left')+edge(1,'right')+
    '<g text-anchor="middle" font-size="13" fill="#2d5268"><text x="150" y="17">'+fmt(p.length)+' × '+fmt(p.width)+' × '+(p.thickness>0?fmt(p.thickness):'?')+' mm</text><text x="150" y="137">Ø '+fmt(p.diameter)+' mm</text></g>'
}
$('scheme').onclick=e=>{
  const k=e.target.closest('[data-edge]')?.dataset.edge
  if(k){selection=k;diagram();persist()}
}
function startRun(){
  project.editing=null;project.touched=[]
  $('progress').textContent='开始划分网格'
  diagram()
}
function finishRun(restoring){
  const last=project.records[0]
  if(restoring){
    if(!last||last.rows.length!==levels.length||rows().some((r,i)=>r.nn!==last.rows[i].nn||r.ne!==last.rows[i].ne||!Number.isFinite(last.rows[i].kt)||Math.abs(last.rows[i].kt-r.kt)>1e-8)){
      saving=true;cancel('重新计算与存档不一致，请重新确认。');showTab('design');return
    }
    const v=project.view||{}
    zoom=v.zoom||1
    $('scale').value=v.scale||0;multiplier()
    select(v.index??3)
    if(v.probe?.id<fields[index].row.nn)probe=v.probe
    saving=true
  }else if(!last||last.version!==project.version){
    project.records.unshift({version:project.version,p:params,refine:project.refine,load:loadSpec(),rows:rows(),audit,time:Date.now()})
    project.records.length=Math.min(project.records.length,20)
  }
  try{comparison=savedReport(project,project.records[0])}
  catch{comparison=null;$('remote').textContent='历史回执不匹配，请重新复核。'}
  $('progress').textContent='本机求解完成 · 四级网格'
  jobs();refresh();persist(true);resumeJobs()
}
function desc(r){return 'V'+r.version+' · '+r.p.length+'×'+r.p.width+'×'+r.p.thickness+' mm · Ø'+r.p.diameter+' · '+r.load.value+' '+r.load.unit+' · '+ringNames[r.refine??0]}
function showChange(){
  const r=fields[index].row
  $('quick').textContent='孔顶 S11　'+r.crownStress.toFixed(3)+' MPa　 ·　Kt '+r.kt.toFixed(4)
  const old=project.records.find(v=>v.version!==project.version)
  $('change').textContent=''
  if(!old||!audit.complete)return
  const before=old.rows[index].crownStress
  $('change').textContent='对比 '+desc(old)+'。同级孔顶 S11 从 '+before.toFixed(3)+' 到 '+r.crownStress.toFixed(3)+' MPa，变化 '+pct(r.crownStress/before-1)+'。'
}
function add(parent,tag,text,action){
  const el=document.createElement(tag);el.textContent=text
  if(action)el.onclick=action
  parent.append(el);return el
}
// Derive each saved verdict from that record and its matching response.
// The active screen, a coarse grid and another revision cannot certify it.
function checkedReport(data,r){
  const c=data.report
  const list=r.rows
  if((c.refine??0)!==(r.refine??0)||!same(r.p,c.plate)||c.levels.length!==levels.length||
      !c.levels.every(({arc,nodes,elements,ccx},i)=>arc===levels[i]&&nodes===list[i].nn&&elements===list[i].ne&&Number.isFinite(ccx.kt_gross)&&ccx.kt_gross>0))
    throw Error('复核参数或网格不一致。')
  const errors=list.map((row,i)=>Math.abs(row.kt/c.levels[i].ccx.kt_gross-1))
  const matched=errors.every(e=>e<=.005)
  const local=review(r.p,list)
  const gates=[...Object.values(c.checks),...Object.values(local.checks)]
  const failed=!matched||gates.includes(false)
  const required=['mesh','ccx_converged','ccx_equilibrium','ccx_edge_strain','ccx_finite_width']
  return {...data,errors,matched,failed,accepted:local.complete&&!failed&&c.passed===true&&required.every(k=>c.checks[k]===true)&&gates.every(v=>v===true)}
}
function savedReport(owner,r){
  const j=owner.jobs.find(x=>x.mode!=='codex'&&x.version===r.version&&x.verified)
  if(!j)return null
  const q=j.req
  if(q.project!==owner.id||q.version!==r.version||(q.refine??0)!==(r.refine??0)||!same(r.p,q.p)||!same(r.load,q.load))
    throw Error('历史回执与工况不符。')
  return checkedReport(j.verified,r)
}
function verdict(owner,r){
  try{
    const v=review(r.p,r.rows)
    if(!v.complete||!r.audit.complete)return '未完成复核'
    const report=savedReport(owner,r)
    if(report)return report.accepted?'双重复核通过':report.failed?'对照未通过':'仅诊断'
    if(owner.jobs.some(j=>j.version===r.version&&j.mode!=='codex'&&j.state==='失败'))return '工作站复核失败'
    const checks=[...Object.values(v.checks),...Object.values(r.audit.checks)]
    if(checks.includes(false))return '本机复核未通过'
    return checks.every(c=>c===true)?'本机复核通过':'仅诊断 · 理论不适用'
  }catch{return '记录不一致 · 待复核'}
}
function verdictLine(owner,r){
  const state=verdict(owner,r)
  return state+' · 孔顶 '+r.rows.at(-1).crownStress.toFixed(3)+' MPa'
}
function jobs(){
  $('records').replaceChildren();$('jobs').replaceChildren()
  for(const r of project.records){
    const box=add($('records'),'article','')
    add(box,'b',desc(r))
    const line=add(box,'p',verdictLine(project,r))
    line.className=verdict(project,r).endsWith('复核通过')?'good':'warn'
    add(box,'small',new Date(r.time).toLocaleString()+' · '+(r.audit.checks.mesh?'网格收敛':'网格未收敛'))
    add(box,'button',r.version===project.version?'查看结果':'恢复到新版本',()=>{
      if(project.version===r.version){showTab('view');return}
      updateDesign(r.p,r.load.kind,r.load.kind==='force'?r.load.value:null,r.refine??0);showTab('design')
    })
  }
  if(!project.records.length)add($('records'),'p','确认设计后，这里会保留最近 20 个计算版本。')
  for(const j of project.jobs){
    if(j.questV1&&window.pocketTasks){pocketTasks.card($('jobs'),project,j);continue}
    const box=add($('jobs'),'article','')
    add(box,'b','V'+j.version+' · '+j.title+' · '+j.state)
    add(box,'p',(j.info||'')+(j.version===project.version?'':' · 已归档'))
    if(j.details){
      const flags={ccx_equilibrium:'力或约束',ccx_finite_width:'有限板宽',ccx_edge_strain:'孔边应变',ccx_converged:'收敛',mesh:'网格',ccx_wide_kirsch:'宽板参考'}
      for(const [k,v] of Object.entries(j.details.checks))if(!v)add(box,'p',(flags[k]||k)+(v===null?'不适用':'未通过'))
    }
    if(j.version===project.version&&j.state==='失败'&&audit?.complete&&j.mode!=='codex'&&binding)
      add(box,'button','重新复核',()=>compare(j.mode))
  }
}
function messages(){
  $('messages').replaceChildren()
  const shown=project.messages.slice(-20)
  if(project.ambiguity&&shown.at(-1)?.[1]===project.ambiguity)shown.pop()
  for(const [sender,msg] of shown){
    const el=add($('messages'),'article','')
    add(el,'b',sender);const line=add(el,'p',msg)
    if(sender==='我'||sender==='Codex')line.dataset.original=''
  }
  $('suggest').hidden=!project.pending&&!project.ambiguity
  $('apply').hidden=!project.pending
  $('suggest').querySelector('p').textContent=project.pending?.text||project.ambiguity||''
  $('messages').scrollTop=$('messages').scrollHeight
}
function message(sender,text){
  project.messages.push([sender,text]);project.messages=project.messages.slice(-30)
  messages();persist()
}
function proposal(text,ai=false){
  const p=inputs(),patch={}
  const prior=project.partial
  let mode=prior?.kind||project.load,f=prior?.force??(Number($('force').value)||null)
  const fail=msg=>{project.pending=null;project.ambiguity=msg;message('待澄清',msg)}
  text=text.trim().replace(/(\d),(?=\d{3}(?:\D|$))/g,'$1').replace(/毫米/g,'mm').replace(/兆帕/g,'MPa').replace(/牛顿/g,'N')
  if(!text)return
  if(!ai)message('我',text)
  const limits='仅支持矩形板、一个中心贯穿孔和左右端拉伸。请用 mm、N 和 MPa 表达。'
  const issues=[]
  const facets=[
    [/材料|材质|铝|钢|铜|铁|塑料|树脂|合金|碳纤|钛|橡胶|陶瓷|木材|混凝土|玻璃|复材/i,'材料名称不能代入，请给弹性模量和泊松比'],
    [/固定|固支|夹紧|夹持|支座|支撑|约束|边界|简支|铰接|锁死|自由端|滚支|单边|单侧|上下端|拉力方向|改方向|竖直|剪切|压缩|弯曲|扭转|焊接/,'边界或受力方式不支持'],
    [/偏心|偏移|平移|挪|移孔|移到|移动|错位|孔位|孔心|孔中心|[左右上下].{0,4}[移偏]|[移偏].{0,4}[左右上下]|孔.{0,5}[向往朝靠][左右上下]/,'孔位只能居中'],
    [/双孔|多孔|多开|再开|另开|开两个|两个|三孔|[二两三四2-9]个?孔|盲孔|圆板|圆形|槽|切口/,'几何超出范围'],
    [/英寸|厘米|公尺|微米|丝|英尺|″|[+-]\s*\d|\d\s*(?:cm|m(?![mMpP])|μ|in|kN|GPa)/i,'单位或符号不支持']
  ]
  for(const part of text.split(/[，,；;。\n]+/)){
    const reasons=facets.filter(([re])=>re.test(part)).map(([,label])=>label)
    if(reasons.length)issues.push('「'+part.trim()+'」'+reasons.join('、'))
  }
  const thickness=prior?.values?.thickness??p.thickness
  const ambiguous=text.match(/加厚\s*(\d+(?:\.\d+)?)\s*(?:mm)?/i)
  if(ambiguous){
    const n=Number(ambiguous[1])
    issues.push('「'+ambiguous[0].trim()+'」请明确是“加厚到 '+n+' mm”还是“板厚增加 '+n+' mm”'+
      (thickness?'（现厚 '+fmt(thickness)+' mm，增加后为 '+fmt(thickness+n)+' mm）':''))
  }
  if(issues.length)return fail('未处理 '+issues.join('；')+'。整条修改未应用。'+limits)
  const factor=/加厚一倍|厚度翻倍|板厚翻倍|厚度加倍|板厚加倍/.test(text)
  const increment=text.match(/(?:板厚|厚度)\s*(增加|减少)\s*(\d+(?:\.\d+)?)\s*mm/i)
  if((factor||increment)&&!thickness)return fail('请先说明当前板厚，再指定增量。')
  if(factor&&increment)return fail('板厚变化有两种说法，请只给一个目标或增量。')
  const keepF=/保持(?:整板|单端|端面|原|的)*(?:力(?!密度)|拉力|合力)|总力|总拉力|\d\s*N\b/i.test(text)
  const keepS=/保持.{0,5}(?:应力|面力密度)|拉应力|应力不变|面力密度|保持\s*\d+(?:\.\d+)?\s*MPa/i.test(text)
  if((keepF&&keepS)||(!keepF&&!keepS&&/载荷不变|负载不变|力不变|荷载不变|保持载荷|保持荷载/.test(text))){
    return fail('请明确保持单端合力 N 还是拉应力 MPa，例如「加厚到 2 mm，保持总力」。旧工况仍保留。')
  }
  if(keepF)mode='force'
  if(keepS)mode='traction'
  let remainder=text.replace(/保持\s*(\d+(?:\.\d+)?)\s*MPa/ig,'拉应力$1MPa').replace(/保持\s*(\d+(?:\.\d+)?)\s*N\b/ig,'总力$1N').replace(/([\d.]+)\s*[×xX*]\s*([\d.]+)\s*[×xX*]\s*([\d.]+)\s*(?:mm)?/g,
    (_,l,w,t)=>'板长'+l+'mm，板宽'+w+'mm，板厚'+t+'mm')
  if(factor){
    patch.thickness=thickness*2
    remainder=remainder.replace(/加厚一倍|厚度翻倍|板厚翻倍|厚度加倍|板厚加倍/,'')
  }
  if(increment){
    patch.thickness=thickness+(increment[1]==='增加'?1:-1)*Number(increment[2])
    remainder=remainder.replace(increment[0],'')
  }
  const pattern=/(弹性模量|杨氏模量|泊松比|单端合力|单端总力|总拉力|总力|合力|拉应力|面应力|应力|板长|长度|长|板宽|宽度|宽|板厚|厚度|加厚|厚|孔直径|孔径|直径|[ΦφØ])\s*(?:(?:改|设|调|增加)?(?:为|成|到|至)|=|是)?\s*(\d+(?:\.\d+)?)\s*(mm|MPa|N)?/gi
  let invalid=false
  remainder=remainder.replace(pattern,(_,name,x,unit)=>{
    const k=/模量/.test(name)?'young':/泊松/.test(name)?'poisson':/应力/.test(name)?'traction':/力/.test(name)?'force':
      /长/.test(name)?'length':/宽/.test(name)?'width':/厚/.test(name)?'thickness':'diameter'
    const expected=({young:'mpa',poisson:'',traction:'mpa',force:'n'})[k]??'mm'
    if((unit&&unit.toLowerCase()!==expected)||(k in patch&&patch[k]!==Number(x)))invalid=true
    patch[k]=Number(x)
    if(k==='force')mode='force'
    if(k==='traction')mode='traction'
    return ''
  })
  // Consume only the closed vocabulary for the supported control choices.
  // Unknown free text must never be discarded along with punctuation.
  if(!Object.keys(patch).length&&audit?.complete&&/^(?:请|帮我)?(?:解释|说明|查看|为什么|复核|结果|应力|变化|一下|本次|计算|的|[？?，,。\s])+$/.test(text)){
    message('本地数值摘要',$('explain').textContent+$('change').textContent+$('remote').textContent)
    return
  }
  const unknown=remainder.split(/[，,；;。\n、]+/).map(chunk=>chunk.replace(/\s+/g,'')
    .replace(/(?:保持|维持)?(?:整板|单端|端面|原|的)*(?:总拉力|总力|拉力|合力|拉应力|面力密度|应力)(?:不变)?|保持力(?!密度)/g,'')
    .replace(/保持(?=$)|请|帮我|把|将|同时|并且|然后|并|和|与|做一块|新建一块|矩形板|中心通孔|中心孔|开孔板|开孔|尺寸为/g,'')
  ).filter(Boolean)
  if(unknown.length)return fail('未处理 '+unknown.map(v=>'「'+v+'」').join('、')+'。整条修改未应用。请分项说明参数、单位或载荷。')
  if(invalid||('force'in patch&&'traction'in patch)||('force'in patch&&keepS)||('traction'in patch&&keepF))return fail('发现冲突、单位不匹配或未归属的数字。请逐项说明板长、宽、厚、孔径或载荷。')
  if(!Object.keys(patch).length&&mode===project.load){
    return fail('请说明要改的量及数值，例如「孔径改为 15 mm」。')
  }
  if('force'in patch){f=patch.force;delete patch.force}
  const next={...p,...prior?.values,...patch}
  if(mode==='force')next.traction=f&&next.width&&next.thickness?f/(next.width*next.thickness):null
  const missing=Object.keys(next).filter(k=>next[k]===null)
  if(missing.length){
    project.partial={values:next,kind:mode,force:f}
    const needs=missing.flatMap(k=>k==='traction'&&mode==='force'?(f?[]:['单端合力 N']):[names[k]])
    return fail('请补充'+needs.join('、')+'。已知参数暂存在对话。'+(mode==='force'&&f?'保持单端合力 '+fmt(f)+' N。':''))
  }
  try{validate(next)}catch(e){return fail(e.message)}
  const keys=Object.keys(next).filter(k=>next[k]!==p[k])
  if(mode!==project.load&&!keys.includes(mode))keys.push(mode)
  if(!keys.length)return fail('参数没有改变，请明确修改值。')
  project.pending={schema:2,next,mode,f,keys,text:keys.map(k=>names[k]+' '+(k==='force'?f:fmt(next[k]))+(({force:' N',traction:' MPa',young:' MPa',poisson:''})[k]??' mm')).join('，')+
    '。单端 '+fmt(next.traction*next.width*next.thickness)+' N，'+fmt(next.traction)+' MPa。核对后点击确认设计并计算。'}
  project.ambiguity=null
  messages();persist()
}
$('local').onclick=()=>{proposal($('say').value);$('say').value=''}
$('discard').onclick=()=>{project.pending=project.ambiguity=project.partial=null;messages();persist()}
$('apply').onclick=()=>{
  const a=project.pending
  if(!a)return
  project.partial=null
  updateDesign(a.next,a.mode,a.f);project.touched=a.keys
  diagram();showTab('design')
}
$('resume').onclick=()=>resumeJobs(true)
for(const [key,mode] of [['directFirst','direct'],['questFirst','quest']]){
  $(key).onclick=()=>{
    if(blocked()||!$form.reportValidity())return
    try{validate(read())}catch(e){$('error').textContent=e.message;return}
    submitJob(mode);showTab('history')
  }
}
window.addEventListener('pagehide',persist)
document.addEventListener('visibilitychange',()=>{if(project){persist(document.hidden);if(!document.hidden)resumeJobs()}})
const checking=new Set()
let pollTimer
const pending=j=>(!j.questV1||j.scope===binding?.options.pocketQuest?.scope)&&['运行中','等候回复','连接中断'].includes(j.state)
function submitJob(mode,text=''){
  if(mode==='quest'&&binding?.phone&&binding.options.pocketQuest){window.pocketTasks?.send();return}
  if(mode!=='codex'&&blocked())return
  if(!binding||project.jobs.some(j=>j.version===project.version&&pending(j)&&(j.mode==='codex')===(mode==='codex')))return
  const previous=project.jobs.find(j=>j.version===project.version&&j.mode===mode)
  if(mode!=='codex'&&previous&&previous.state!=='失败'){contact(previous);return}
  let p=read()
  try{validate(p)}catch(e){$('error').textContent=e.message;message('本机',e.message);return}
  const remote=project.jobs.find(v=>v.version===project.version&&v.details)
  const summary=mode==='codex'?((audit?.complete?$('quick').textContent+' '+$('state').textContent+' '+$('change').textContent:'')+(remote?.info||'')):''
  const req={id:uid(),mode,p,refine:project.refine,load:loadSpec(),revision:binding.phone?project.id:binding.revision,editor:binding.editor,
    project:project.id,version:project.version,text,summary:summary.slice(0,350)}
  const j={req,version:project.version,mode,title:({codex:'Codex 对话',direct:'工作站 CalculiX',saved:'历史复核',quest:'Quest → CalculiX'})[mode],
    state:mode==='codex'?'等候回复':'运行中'}
  project.jobs.unshift(j)
  if(mode==='codex'){$('say').value='';message('我',text);$('availability').textContent='等候本机 Codex 处理，可切到其他页面。'}
  else{comparison=null;inflight=true;refresh();$('remote').textContent='正在提交，进度保存在任务页。'}
  jobs();persist()
  contact(j,true)
}
async function contact(j,send=false){
  if(j.questV1){if(pending(j))window.pocketTasks?.poll(project,j);return}
  const q=j.req
  if(!binding||checking.has(q.id))return
  checking.add(q.id)
  const owner=project
  try{
    const response=binding.phone?await nativeRequest(send?'/ccx':'/check',q):await fetch(send?'/ccx':'/check',{method:'POST',headers:{...binding.headers,'Content-Type':'application/json'},
      credentials:'omit',redirect:'error',body:JSON.stringify(q)})
    if(!response.ok){
      if(!response.status)throw Error('工作站离线')
      if(response.status===403||response.status>=500)throw Error('连接失效，请刷新原画布')
      j.state='失败';j.info='请求、模型版本或结果不一致，已拒绝。';return
    }
    const a=await response.json()
    if((a.refine??0)!==(q.refine??0)||a.id!==q.id||a.project!==q.project||a.version!==q.version||a.revision!==q.revision||!same(q.load,a.load))throw Error('回执身份不一致')
    const current=owner===project&&j.version===project.version&&(q.refine??0)===project.refine&&same(q.p,read())&&same(q.load,loadSpec())
    if(a.status==='unknown'){
      j.state='失败';j.info='工作站未收到此请求，检查连接后可重试。'
    }else if(a.status==='failed'){
      j.state='失败';j.info=a.reason
    }else if(a.status==='done'){
      if(q.mode==='codex'){
        j.state='已回复';j.info=a.answer.text
        if(current){
          message('Codex',a.answer.text)
          $('availability').textContent='已收到此版本的回复。'
          if(a.answer.change)proposal(a.answer.change,true)
        }
      }else{
        const raw=a.result.report
        if((raw.refine??0)!==(q.refine??0)||!same(q.p,raw.plate)||raw.levels.length!==levels.length||
          raw.levels.some(({arc,nodes,elements,ccx},i)=>{
            const expected=grid(q.p,levels[i],q.refine??0,true)
            return arc!==levels[i]||nodes!==expected.nn||elements!==expected.ne||!Number.isFinite(ccx?.kt_gross)||
              !Number.isFinite(ccx?.crown_s11_MPa)||ccx.kt_gross<=0
          })){
          j.state='失败';j.info='工作站返回的工况、网格或结果不匹配。';return
        }
        const v=raw.levels.at(-1).ccx
        j.info=(a.result.job||'CalculiX')+' · 最细 Kt '+v.kt_gross.toFixed(5)+' · 孔顶 '+v.crown_s11_MPa.toFixed(4)+' MPa · '+q.load.value+' '+q.load.unit
        j.state=raw.passed?'独立复核通过':Object.values(raw.checks).includes(false)?'独立复核未通过':'仅诊断'
        j.verified=a.result
        j.details={kt:v.kt_gross,s11:v.crown_s11_MPa,checks:raw.checks,job:a.result.job}
        const old=owner.records.find(r=>r.version===q.version)
        if(current&&audit?.complete&&project.jobs.find(k=>k.mode!=='codex'&&k.version===project.version)===j){
          comparison=checkedReport(a.result,old)
          j.info+=' · '+(comparison.accepted?'复核通过':comparison.failed?'未通过':'仅诊断')
          j.state=comparison.accepted?'通过':comparison.failed?'未通过':'仅诊断'

        }
      }
    }else{j.state=q.mode==='codex'?'等候回复':'运行中';j.info='已接收 · '+q.id.slice(0,8)}
  }catch(e){
    j.state='连接中断';j.info='保留原任务，恢复后只查询，不重复提交。'
  }finally{
    checking.delete(q.id)
    if(owner===project){
      inflight=project.jobs.some(t=>t.mode!=='codex'&&pending(t)&&t.version===project.version)
      jobs()
      if(q.version===project.version&&q.mode!=='codex'){
        $('remote').textContent=j.state+' · '+(j.info||'')
        $('remote').classList.toggle('bad',j.state==='失败')
        refresh()
      }
    }
    persist()
    if(owner===project&&pending(j)){
      clearTimeout(pollTimer);pollTimer=setTimeout(()=>resumeJobs(),j.state==='连接中断'?5000:1400)
    }
  }
}
function resumeJobs(){
  if(!binding||!ready||!project)return
  for(const j of project.jobs)if(pending(j))contact(j)
  const last=project.jobs.find(j=>j.version===project.version&&j.mode!=='codex')
  if(last&&audit?.complete&&!comparison&&!pending(last)&&last.state!=='失败')contact(last)
}
$('ask').onclick=()=>{if($('say').value.trim())submitJob('codex',$('say').value.trim())}
