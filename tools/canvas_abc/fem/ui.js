let binding=null,worker=null,epoch=0,params=null,fields=[],audit=null,index=0,comparison=null
let original={length:100,width:100,thickness:5,diameter:10}
const defaults={young:210000,poisson:.3,traction:10}
const $=id=>document.getElementById(id)
const $form=$('form')
const fmt=x=>x===0?'0':Number(x.toPrecision(5)).toString()
const pct=x=>x==null?'—':(Math.abs(x)<.000005?0:100*x).toFixed(3)+'%'
const read=()=>Object.fromEntries([...$form.querySelectorAll('[name]')].map(el=>[el.name,el.valueAsNumber]))
const same=(a,b)=>Object.keys(a).every(k=>a[k]===b[k])
const rows=()=>fields.map(d=>d.row)
function status(text,bad=false){$('state').textContent=text;$('state').classList.toggle('bad',bad)}
function fill(geo){updateDesign({...defaults,...geo},'traction',null,0)}
function cancel(reason=''){
  epoch++
  worker?.terminate()
  if(project&&ready){saving=true;$('progress').textContent=reason||'待计算'}
  worker=null;params=null;fields=[];comparison=audit=null
  index=0;hit=[];probe=null;zoom=1
  pause()
  $('scale').value=0;multiplier()
  $('error').textContent=reason
  $('stop').hidden=true;$('solve').disabled=false
  const v=read()
  $('origin').textContent=same(original,v)?
    (binding?.plate?'来自 STEP · 分析副本':'示例 · 中心贯穿孔'):'分析副本 · 自定义尺寸'
  diagram()
  status(reason?'未完成':'待求解',!!reason)
  $('remote').textContent=''
  refresh()
}
function submit(event,restoring=false,requested=48){
  event?.preventDefault()
  if(worker||(!restoring&&blocked()))return
  cancel()
  if(restoring)saving=false
  params=read()
  try{validate(params)}catch(e){cancel(e.message);return}
  if(!restoring)startRun()
  status('生成网格…')
  $('meshOpen').disabled=true
  $('solve').disabled=true;$('stop').hidden=false
  const run=epoch
  try{
    const url=URL.createObjectURL(new Blob([WORKER],{type:'text/javascript'}))
    worker=new Worker(url)
    URL.revokeObjectURL(url)
    worker.onerror=()=>{if(epoch===run)cancel('浏览器未能启动求解线程。请用新版 Chrome 或 Edge。')}
    worker.onmessage=e=>{
      if(epoch!==run)return
      const {field,review,error}=e.data
      if(error){cancel(error);return}
      fields.push(field);audit=review
      $('progress').textContent='已求解 '+fields.length+'/4 · '+field.row.nn+' 节点'
      if(review.complete){
        worker.terminate();worker=null
        $('solve').disabled=false;$('stop').hidden=true
      }
      select(review.complete&&!restoring?levels.indexOf(requested):fields.length-1)
      if(review.complete)finishRun(restoring)
    }
    worker.postMessage({p:params,refine:project.refine||0})
    if(!restoring)showTab('view')
  }catch(e){cancel('浏览器无法启动本机求解。')}
}
function select(i){
  if(!fields[i])return
  index=i;probe=null;hit=[];persist()
  refresh()
}
const check=(name,val,ok)=>'<div><span>'+name+'</span><b class="'+(ok===null?'':ok?'good':'warn')+'">'+val+'</b></div>'
function refresh(){
  const r=fields[index]?.row,done=!!audit?.complete
  const cc=comparison?.report
  $('meshOpen').disabled=!!worker
  for(const id of ['field','crown','play','wire','focus','level','scale'])$(id).disabled=!r
  for(const id of ['save','saved','quest','ccx'])$(id).disabled=!done||!!inflight
  $('compare').hidden=!binding&&!cc
  $('offline').hidden=!!binding
  $('ccx').hidden=!binding||binding.options.ccx===false
  $('saved').hidden=!binding?.options.library||!!project?.refine
  $('quest').hidden=!binding?.options.quest
  $('level').max=Math.max(fields.length-1,1);$('level').value=index
  $('steps').replaceChildren()
  levels.forEach((n,i)=>{
    const btn=document.createElement('button')
    btn.textContent=n;btn.disabled=!fields[i];btn.onclick=()=>select(i)
    btn.setAttribute('aria-pressed',fields[i]&&index===i?'true':'false')
    $('steps').append(btn)
  })
  $('stats').textContent=r?r.nn.toLocaleString()+' 节点 · '+r.ne.toLocaleString()+' 单元 · ¼':'6 → 12 → 24 → 48'
  $('kt').textContent=r?r.kt.toFixed(4):'—'
  $('stress').textContent=r?r.crownStress.toFixed(3):'—'
  $('diff').textContent=r?pct(audit.changes[index]):'—'
  $('note').textContent=r?'青色 · 本机'+(cc?'　橙色 · CalculiX':'')+'　选中 '+r.n+' 段':'求解后，点曲线或拖动滑块切换网格。'
  $('chart').replaceChildren()
  for(const id of ['gates','theory','explain','method'])$(id).textContent=''
  if(!r){$('quick').textContent='';$('change').textContent='';redraw();return}
  chart()
  const last=fields.at(-1).row, checks=audit.checks, current=review(params,rows().slice(0,index+1))
  const c=current.checks,eligible=c.theory!==null
  const bad=Object.values(checks).includes(false)
  let state=bad?'本机复核未通过':eligible?'本机复核通过':'收敛 · 仅诊断'
  if(cc)state=comparison.accepted?'双重复核通过':comparison.failed?'对照未通过':'仅诊断'
  if(done&&index<levels.length-1)state='四级 · '+state
  status(done?state:'求解 '+fields.length+'/4',done&&(bad||comparison?.failed))
  $('gates').innerHTML=
    check('¼ 板反力 / N',fmt(r.reaction),c.equilibrium)+
    check('平衡误差 < 0.1%',r.balance<1e-6?'< 0.0001%':pct(r.balance),r.balance<.001)+
    check('至本级连续两次 ≤ 0.3%',index<2?'级数不足':c.mesh?'满足':'未满足',index<2?null:c.mesh)+
    check('孔边应变偏差 ≤ 0.5%',pct(r.edgeError),c.edge)+
    check('有限宽偏差 ≤ 1.5%',eligible?pct(r.refError):'不适用',c.theory)
  $('theory').textContent=eligible?'有限宽经验 Kt '+r.ref.toFixed(4)+' · 无限板 Kirsch 3。':
    '长宽比小于 2，不套用长板经验式。无限板 Kirsch 3 仅供参考，不能作为本板验收值。'
  $('method').textContent=ringNames[r.refine]+' · 本级净截面 Kt '+r.net.toFixed(4)+'。四级累计用时 '+Math.round(rows().reduce((a,v)=>a+v.ms,0))+
    ' ms，求解器内存 '+(last.bytes/1048576).toFixed(1)+' MiB。'
  $('explain').textContent='本级孔顶拉应力是远端的 '+r.kt.toFixed(3)+' 倍。'+(done?
    ('最细网格'+(checks.mesh?'满足':'未满足')+'连续两级变化判据。'+(eligible?'':'短板端部与孔边可能相互影响。')):'')
  if(cc){
    const a=cc.levels[index].ccx,t=cc.levels.at(-1).ccx
    $('remote').classList.toggle('bad',!comparison.accepted)
    const fail=[]
    if(!cc.checks.ccx_converged)fail.push('网格未收敛')
    if(!cc.checks.ccx_equilibrium)fail.push('平衡或约束超限')
    if(!cc.checks.ccx_edge_strain)fail.push('孔边应变偏差 '+pct(t.edge_error))
    if(!comparison.matched)fail.push('跨求解器差异超过 0.5%')
    if(cc.checks.ccx_finite_width===false||cc.checks.ccx_wide_kirsch===false)fail.push('理论偏差超限')
    $('remote').textContent=(comparison.job?'Quest '+comparison.job:'本机工作站')+'\n'+r.n+' 段 · Kt '+a.kt_gross.toFixed(4)+' · 差 '+pct(comparison.errors[index])+
      '\n全序列 · '+(fail.join('，')||(cc.passed?'CalculiX 复核通过':'仅作诊断'))+'。'
    if(!comparison.matched)$('explain').textContent+=' CalculiX 会把 CPS6 展开为厚度方向的楔体，建议检查厚度影响并用三维模型复核。'
  }
  showChange()
  redraw()
}
function chart(){
  const a=rows().map(r=>r.kt),b=comparison?.report.levels.map(r=>r.ccx.kt_gross)||[]
  const hi=Math.max(...a,...b),lo=Math.min(...a,...b),span=Math.max(.001,hi-lo)
  const x=i=>58+i*76,y=t=>14+79*(hi-t)/span
  let markup=''
  for(const v of [hi,hi-span/2,hi-span]){
    markup+='<path stroke="#e1e9ee" d="M51 '+y(v)+'h246"/><text x="0" y="'+(y(v)+4)+'">'+v.toFixed(4)+'</text>'
  }
  markup+='<path stroke="#91afb9" stroke-dasharray="3 3" d="M'+x(index)+' 7v94"/>'
  levels.forEach((n,i)=>markup+='<text x="'+x(i)+'" y="115" text-anchor="middle">'+n+'</text>')
  for(const [arr,col] of [[a,'#08776e'],[b,'#c6641f']]){
    if(!arr.length)continue
    markup+='<polyline fill="none" stroke="'+col+'" stroke-width="2" points="'+arr.map((v,i)=>x(i)+','+y(v)).join(' ')+'"/>'
    arr.forEach((v,i)=>markup+='<circle stroke="white" stroke-width="1.5" fill="'+col+'" cx="'+x(i)+'" cy="'+y(v)+'" r="'+(index===i?6:4)+'"><title>'+levels[i]+' · '+v.toFixed(6)+'</title></circle>')
  }
  $('chart').innerHTML='<g fill="#536b7e" font-size="11">'+markup+'</g>'
}
$('chart').onclick=e=>{
  const pt=new DOMPoint(e.clientX,e.clientY).matrixTransform($('chart').getScreenCTM().inverse())
  select(Math.round((pt.x-58)/76))
}
let inflight=false
function compare(mode){
  if(!inflight&&binding&&audit?.complete)submitJob(mode)
}
$('ccx').onclick=()=>compare('direct')
$('saved').onclick=()=>compare('saved')
$('quest').onclick=()=>compare('quest')
$('save').onclick=()=>{
  if(!audit?.complete)return
  const data={units:'mm N MPa',model:'CPS6 plane stress; static; quarter',p:params,refine:project.refine,meshPlan:ringNames[project.refine],rows:rows(),audit,comparison,
    project:project.id,revision:project.version,load:loadSpec(),status:$('state').textContent,extraction:'crown S11 / gross traction; extrapolated and nodally averaged'}
  if(window.Device){Device.save('json',JSON.stringify(data,null,2));return}
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  link.download='cae-plate-review.json';link.click();setTimeout(()=>URL.revokeObjectURL(link.href),15000)
}
let anim=null
function multiplier(){$('mult').textContent=$('scale').value+'×';redraw()}
function pause(){cancelAnimationFrame(anim);anim=null;$('play').textContent='▷ 演示'}
$('play').onclick=()=>{
  if(anim!==null){pause();return}
  $('play').textContent='Ⅱ 暂停'
  const begin=performance.now(),limit=Number($('scale').value)||Math.min(500,Math.round(.04*params.length/fields[index].row.maxU))
  let last=-Infinity
  function tick(t){
    if(t-last>=40){$('scale').value=Math.round(limit*(1-Math.cos((t-begin)*.002))/2);multiplier();last=t}
    anim=requestAnimationFrame(tick)
  }
  anim=requestAnimationFrame(tick)
}
$('scale').oninput=()=>{pause();multiplier()}
$('level').oninput=e=>select(Number(e.target.value))
$('field').onchange=redraw
$form.oninput=editDesign
$form.onsubmit=submit
$('reset').onclick=()=>fill(original)
$('standard').onclick=()=>fill({length:300,width:100,thickness:1,diameter:20})
$('thin').onclick=()=>fill({...original,thickness:.5})
$('stop').onclick=()=>{cancel('已停止，未保留不完整结果。');showTab('design')}
function boot(){
  if(window.parent===window){openProjects();return}
  $('solve').disabled=true
  window.addEventListener('message',e=>{
    if(binding||e.source!==parent||e.origin!==location.origin||location.protocol!=='http:'||!['127.0.0.1','10.0.2.2'].includes(location.hostname)||e.data?.type!=='plate')return
    binding=e.data;original=binding.plate||original;openProjects()
  })
}
