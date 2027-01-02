// Independent project journal. Dense fields are regenerated and checked against the saved summary.
const F=FEA,$=k=>document.getElementById('fx-'+k),root=document.getElementById('free2')
const all=q=>[...root.querySelectorAll(q)],copy=x=>JSON.parse(JSON.stringify(x))
const board=$('board'),ctx=board.getContext('2d'),native=typeof window.Device?.readDomain==='function'
let book,p,m,page,tool,selected=[],editIndex=-1,vertex=false,snap=true,spot=false
let result,preview,busy,level=12,wire=false,anim=0,probe=null,changes=[],future=[]
const set=(id,t)=>$(id).textContent=t,press=(el,on)=>el.setAttribute('aria-pressed',!!on)
const num=(x,n=6)=>Math.abs(x)<1e-11?'0':String(+x.toPrecision(n))
const pair=a=>a.map(x=>num(x)).join(', '),pct=x=>num(x*100,4)+'%'
const bad=t=>{throw Error(t)}
const tip=(t,b=false)=>{set('tips',t);$('tips').classList.toggle('bad',b)}
const safely=fn=>e=>{try{fn(e)}catch(err){tip(err.message,true)}}
const click=(id,fn)=>$(id).onclick=safely(fn)
function button(box,name,action){
  const b=document.createElement('button');b.textContent=name;b.onclick=safely(action);box.append(b);return b
}
function fields(id,defs){
  $(id).replaceChildren()
  for(const [k,label,n] of defs){
    const wrap=document.createElement('label'),i=document.createElement('input')
    wrap.textContent=label;i.id='fx-'+k;i.inputMode='decimal';i.value=n
    i.autocomplete='off';wrap.append(i)
    if(['x','y','s','a','b','nu'].includes(k)){
      wrap.className='fx-signed'
      const sign=button(wrap,'±',()=>{
        const n=i.value.trim()
        i.value=n.startsWith('-')?n.slice(1):'-'+n.replace(/^\+/,'')
        i.dispatchEvent(new Event('input'))
      })
      sign.setAttribute('aria-label',label+' 切换正负')
    }
    $(id).append(wrap)
  }
}
function val(k){
  const s=$(k).value.trim()
  if(!/^[+-]?(\d+\.?\d*|\.\d+)$/.test(s)||!Number.isFinite(+s))bad($(k).parentElement.textContent+' 请填纯数字，单位见标签。')
  if(['x','y','w','h','s','r'].includes(k)&&Math.abs(+s)>5000)bad('坐标与尺寸限 ±5000 mm。')
  return +s
}
function saveBook(){
  const raw=JSON.stringify(book)
  if(window.PocketGuard&&!PocketGuard.allow(native?'domain-v1.json':'cae.domain.v1',raw))throw Error('protected')
  if(native){if(!Device.storeDomain(raw))throw Error()}
  else localStorage.setItem('cae.domain.v1',raw)
}
function persist(){
  if(!p)return
  p.page=page;p.view=view;p.level=level;p.field=$('field').selectedIndex
  book.open=root.open
  try{
    saveBook()
    $('rev').classList.remove('pk-unsaved')
    $('rev').textContent='V'+p.rev
  }catch(e){$('rev').classList.add('pk-unsaved');$('rev').textContent='未保存';tip(e.message==='protected'?'为避免覆盖已停止保存。请先导出备份。':'本机存储不足，请先导出。',true)}
}
function cancel(){
  if(busy)busy.terminate()
  busy=null;$('stop').hidden=true;$('run').disabled=false
}
function invalidate(){
  cancel();halt();result=preview=probe=null
  if($('gate'))$('gate').hidden=true
  $('patches').replaceChildren();$('output').hidden=true;$('empty').hidden=false
  set('counts','当前无网格。请选择等级生成，也可以直接做四级计算。')
}
function alter(fn,message,keep=false,record=true){
  const v=copy(m)
  fn(v)
  if(record){changes.push(m);if(changes.length>50)changes.shift();future=[]}
  invalidate();m=p.m=v;p.rev++
  if(!keep)selected=[]
  editIndex=-1;spot=false;draft=null
  refresh();tip(message||'已修改。请重新划分网格并求解。');persist()
}
function activate(i){
  setPan(false)
  pts.clear();gesture=null
  invalidate();book.active=i;p=book.items[i];m=p.m;page=p.page||'sketch'
  view=p.view||null;level=p.level||12;tool=m.closed?'pick':'chain'
  selected=[];editIndex=-1;vertex=spot=false;changes=[];future=[];draft=null
  $('projects').replaceChildren(...book.items.map((a,j)=>new Option(a.name,j)))
  $('projects').value=i;$('field').selectedIndex=p.field??3
  $('examples').open=$('chat').open=false;$('request').value=''
  if(!view)fit()
  tab(page)
  if(p.history[0]?.rev===p.rev)run(true)
}
// Localize a fresh title once. A saved name can match an old default exactly.
function create(name=document.documentElement.lang==='en'?'2D project':'二维工程',model=F.base()){
  const i=book.items.length
  book.items.push({name:String(i+1).padStart(2,'0')+' · '+name,m:model,rev:1,history:[]})
  activate(i)
}
function enter(){
  root.showModal()
  if(!book.items.length)create()
  else activate(book.active)
}
function tab(next){
  setPan(false)
  if(page!==next){selected=[];editIndex=-1;spot=false;draft=null;probe=null;halt()}
  page=next
  root.dataset.step=page
  for(const b of all('[data-page]')){
    const on=b.dataset.page===page
    press(b,on);$(b.dataset.page).hidden=!on
  }
  root.querySelector('.fx-inspector').scrollTop=0
  tip(({sketch:'点画折线，首尾可双向拖接。双指缩放平移。',bound:'在画布多选边，或先切到选顶点。边段从标记起点沿箭头计。',grid:'全域网格 · 选等级预览，也可圈选局部加密。',result:result?status(result.review):'请到网格页启动四级计算。'})[page])
  refresh();persist()
}
function refresh(){
  $('undo').disabled=!changes.length;$('redo').disabled=!future.length
  if(page==='sketch')dimensions()
  if(page==='bound')conditions()
  if(page==='grid'){
    material()
    const g=preview?.level===level?preview:current()
    if(g)set('counts',counts(g))
  }
  if($('gate'))$('gate').hidden=true
  if(page==='result')report()
  draw()
}
const index=k=>Number(k.slice(1))
function dimensions(){
  for(const b of all('[data-tool]'))press(b,b.dataset.tool===tool)
  press($('snap'),snap)
  const k=selected[0],idx=k?index(k):0
  let label='单位 mm · '+m.pts.length+' 顶点 / '+m.holes.length+' 孔',defs=[]
  if(tool==='box')defs=[['x','左下 X',0],['y','左下 Y',0],['w','长 mm',120],['h','宽 mm',40]]
  else if(tool==='chain')defs=[['x','下一个 X',0],['y','下一个 Y',0]]
  else if(tool==='circle'||tool==='hole')defs=[['x','圆心 X',60],['y','圆心 Y',20],['r','半径 mm',tool==='circle'?20:5]]
  else if(tool==='ink')label='手绘参考 · 不参与网格和计算'
  else if(k){
    label=k+' · 输入尺寸或拖动顶点、圆心'
    if(k[0]==='E'){
      const v=m.pts[idx]
      defs=[['s','弓高 mm · 直线为 0',v[2]||0]]
      label=k+' · 正值向行进方向右侧鼓出，负值向左'
    }else{
      const c=k==='O'?m.round:k[0]==='H'?m.holes[idx]:m.pts[idx]
      defs=[['x','X mm',c[0]],['y','Y mm',c[1]]]
      if(k[0]!=='V')defs.push(['r','半径 mm',c[2]])
    }
  }
  set('selection',label);fields('dim',defs);$('apply').hidden=!defs.length
}
function addShape(a,b,r){
  if(tool==='chain'&&m.pts.length>=80||tool==='hole'&&m.holes.length>=12)bad('上限为 80 个顶点和 12 个孔。')
  if(m.closed&&['chain','box','circle'].includes(tool))bad('已有外轮廓。可选顶点改图、新增圆孔或新建空白。')
  if(tool==='chain'){
    const hit=m.pts.findIndex(v=>F.dist(a,v)<1e-7)
    if(hit===0&&m.pts.length>=3){$('close').click();return}
    if(hit!==-1)bad('已有 V'+hit+'，请继续添加新点或连接首尾。')
    alter(v=>v.pts.push(a),'已添加 V'+m.pts.length+' ('+pair(a)+') mm。可继续画或闭合。')
    return
  }
  if(tool==='hole'&&!m.closed)bad('请先闭合外轮廓。')
  if(tool!=='hole'&&m.pts.length)bad('请先完成折线，或新建空白。')
  if(tool==='box'&&(a[0]===b[0]||a[1]===b[1]))bad('矩形两角应有不同的 X 和 Y。')
  if(tool!=='box'&&!(r>.05))bad('半径应大于 0.05 mm。')
  const type=tool
  tool='pick'
  alter(v=>{
    if(type==='box'){
      const x=Math.min(a[0],b[0]),y=Math.min(a[1],b[1]),u=Math.max(a[0],b[0]),w=Math.max(a[1],b[1])
      v.pts=[[x,y],[u,y],[u,w],[x,w]]
    }else if(type==='circle')v.round=[...a,r]
    else v.holes.push([...a,r])
    v.closed=true
  })
  root.querySelector('.fx-inspector').scrollTop=0
  fit();inspect()
}
function move(k,a,r){
  alter(v=>{
    const i=index(k)
    if(k[0]==='V')v.pts[i].splice(0,2,...a)
    else{
      const c=k==='O'?v.round:v.holes[i]
      if(!(r??c[2])|| (r??c[2])<=.05)bad('半径须大于 0.05 mm。')
      c.splice(0,3,...a,r??c[2])
    }
  },'位置已修改，请核对已附条件。',true)
  if(m.closed)inspect()
}
function inspect(){
  const g=F.geometry(m)
  m.bc.forEach((b,i)=>F.validateBC(m,g,b,i))
  tip('轮廓有效 · '+g.list.length+' 条边界 · '+m.holes.length+' 孔。可进入边界页。')
}
function shapeEvents(){
  for(const b of all('[data-tool]'))b.onclick=()=>{
    tool=b.dataset.tool;selected=[];draft=null;dimensions();draw()
    tip(({box:'拖出对角，或输入尺寸。',chain:'点画或拖出首条边，首尾可双向拖接。',circle:'从圆心拖出半径，或输入尺寸。',hole:'从孔中心拖出半径，点一下默认 R5。',pick:'点边改弓高，拖动顶点或孔。',ink:'随手画参考线。'})[tool])
  }
  click('check',inspect)
  // The standalone 2D page does not bundle the optional geometry kernels.
  if($('lift'))click('lift',()=>{
    const g=F.geometry(m)
    const outline=g.area<0?g.poly.slice().reverse():g.poly
    const holes=g.list.filter(e=>e.key.startsWith('H')).map(e=>F.sample(e).reverse())
    if(!Number.isFinite(m.t)||m.t<=0)bad('请先在网格页输入有效板厚。')
    window.cadFromSketch({outline:[outline,...holes],height:m.t,name:p.name,revision:p.rev})
  })
  click('snap',()=>{snap=!snap;press($('snap'),snap);draw()})
  click('close',()=>{
    if(m.closed||m.pts.length<3)bad('请从至少三个未闭合的顶点开始。')
    tool='pick';alter(v=>v.closed=true);inspect()
  })
  click('delete',()=>{
    const k=selected[0]
    if(!k)bad('请在选择模式下点中顶点、边或圆。')
    alter(v=>{
      if(k==='O'){v.round=null;v.closed=false}
      else if(k[0]==='H')v.holes.splice(index(k),1)
      else if(k[0]==='V'){v.pts.splice(index(k),1);v.closed=v.closed&&v.pts.length>=3}
      else{
        if(!v.closed)bad('开放折线请直接删除顶点。')
        const i=index(k)+1;v.pts=v.pts.slice(i).concat(v.pts.slice(0,i))
        v.pts.at(-1).length=2;v.closed=false
      }
      for(const c of v.bc)if(c.keys.some(x=>(x[0]==='H')===(k[0]==='H')))c.stamp=''
    },'对象已删除。请闭合轮廓，重选受影响的边界。')
  })
  click('apply',()=>{
    if(tool==='pick'&&selected[0][0]==='E'){
      const s=val('s')
      alter(v=>{v.pts[index(selected[0])][2]=s;F.edges(v)},'弓高已应用。',true)
      if(m.closed)inspect()
      return
    }
    const a=[val('x'),val('y')],r=$('r')?val('r'):null
    if(tool==='pick')move(selected[0],a,r)
    else if(tool==='box'){
      const w=val('w'),h=val('h')
      if(w<=0||h<=0)bad('长和宽均需大于零。')
      addShape(a,[a[0]+w,a[1]+h])
    }else addShape(a,null,r)
  })
}
function selection(){
  press($('edges'),!vertex);press($('points'),vertex)
  root.dataset.hasTarget=String(selected.length>0)
  set('targets',selected.length?'已选 '+selected.join('、')+' · 再点取消':vertex?'请点选顶点 V':'请点选一条或多条边、圆或孔壁')
  $('put').textContent=editIndex<0?'添加条件':'更新条件 '+(editIndex+1)
  $('range').hidden=vertex
  relatedConditions()
  draw()
}
// Route a picked edge back to its existing editor, keeping the original
// handling of groups, partial intervals and stale boundary references.
function relatedConditions(){
  const links=$('related')
  if(!links)return
  links.replaceChildren()
  for(const [i,row] of Array.from($('bcs').children).entries()){
    const bc=m.bc[i]
    const hit=!!bc&&!stale(bc)&&bc.keys.some(k=>selected.includes(k))
    row.classList.toggle('pk-match',hit)
    if(!hit||editIndex===i)continue
    button(links,'修改条件 #'+(i+1)+' · '+F.kinds[bc.type],()=>row.querySelector('button').click())
  }
}
function bcInputs(c){
  const k=$('kind').value,unit=F.units[k]
  $('basis').hidden=!['line','traction'].includes(k)
  if($('basis').hidden)$('basis').value='xy'
  const nt=$('basis').value==='nt',defs=[]
  if(['dx','dy','pressure'].includes(k))defs.push(['a',F.kinds[k]+' '+unit,c?.a??(k==='pressure'?2:.006)])
  else if(!F.support(k))defs.push(['a',(nt?'外法向':'X')+' '+unit,c?.a??({traction:10,point:10,total:800,line:20})[k]],['b',(nt?'切向':'Y')+' '+unit,c?.b??0])
  fields('values',defs)
  fields('range',[['lo','边段起点 %',num(100*(c?.lo??0),10)],['hi','边段终点 %',num(100*(c?.hi??1),10)]])
  set('units',({line:'线载荷乘边长，厚度不参与换算。',traction:'面力乘边长和厚度。',pressure:'正压力压向材料，乘弧长和厚度。',total:'按各段长度比例分摊整组总力。',roller:'锁定各节点法向位移，切向自由。',point:'集中力只选一个顶点，峰值可能奇异。'})[k]||'位移按全局坐标，以 mm 计。')
  selection()
}
const stale=c=>c.stamp!==F.stamp(m,c.keys)
function description(c){
  const scalar=['dx','dy','pressure'].includes(c.type)
  return F.kinds[c.type]+' '+(scalar?c.a:!F.support(c.type)?(c.local?'n,t ':'X,Y ')+pair([c.a,c.b]):'0')+' '+c.unit
}
function conditions(){
  bcInputs()
  $('bcs').replaceChildren()
  m.bc.forEach((c,i)=>{
    const a=document.createElement('article'),line=document.createElement('div')
    a.textContent=(i+1)+' · '+c.keys.join('、')+' '+(c.keys[0][0]==='V'?'':pct(c.lo)+'–'+pct(c.hi)+' ')+description(c)
    if(stale(c)){a.className='bad';a.prepend('须重选 · ')}
    line.className='fx-group'
    button(line,'编辑',()=>{
      editIndex=i;vertex=c.keys[0][0]==='V';selected=stale(c)?[]:c.keys.slice()
      $('kind').value=c.type;$('basis').value=c.local?'nt':'xy';bcInputs(c)
      root.querySelector('.fx-inspector').scrollTop=0
      tip(selected.length?'编辑完成后点更新条件。':'边界已变化，请重选条件位置。')
    })
    button(line,'删除',()=>alter(v=>v.bc.splice(i,1),'已删除条件 '+(i+1)))
    a.append(line);$('bcs').append(a)
  })
  relatedConditions()
}
function boundaryEvents(){
  for(const [k,v] of Object.entries(F.kinds))$('kind').add(new Option(v,k))
  $('kind').value='ux'
  $('kind').onchange=()=>{
    const k=$('kind').value
    if(k==='point'&&!vertex||vertex&&(k==='roller'||!F.support(k)&&k!=='point')){
      vertex=!vertex;selected=[]
    }
    bcInputs()
  }
  $('basis').onchange=()=>{
    const t=['a','b','lo','hi'].map(k=>$(k).value)
    bcInputs();['a','b','lo','hi'].forEach((k,i)=>$(k).value=t[i])
  }
  for(const id of ['points','edges','clear'])click(id,()=>{
    if(id!=='clear')vertex=id==='points'
    else editIndex=-1
    selected=[];selection()
  })
  click('put',()=>{
    const c=F.boundary(m,$('kind').value,selected.slice(),$('a')?val('a'):0,$('b')?val('b'):0,
      vertex?0:val('lo')/100,vertex?1:val('hi')/100,$('basis').value==='nt')
    F.validateBC(m,F.geometry(m),c,editIndex<0?m.bc.length:editIndex)
    alter(v=>{if(editIndex<0)v.bc.push(c);else v.bc[editIndex]=c},c.keys.join('、')+' · '+description(c)+' 已应用。')
    bcInputs(c)
  })
  click('audit',()=>{
    const r=F.mapBC(m,F.mesh(m,level));tip('支撑与映射有效 · '+loadText(r.applied))
  })
}
function loadText(a){return 'ΣF ('+pair(a.slice(0,2))+') N · M₀ '+num(a[2])+' N·mm'}
function material(){
  fields('material',[['t','厚度 mm',m.t],['E','弹性模量 MPa',m.E],['nu','泊松比',m.nu]])
  for(const i of $('material').querySelectorAll('input')){
    i.oninput=()=>{
      if(!i.dataset.started){i.dataset.started='1';changes.push(copy(m));if(changes.length>50)changes.shift();p.rev++;future=[]}
      invalidate()
      const k=i.id.slice(3)
      try{m[k]=val(k);tip('材料已修改，请重新计算。')}
      catch{m[k]=null;tip('请填写有效的 '+i.parentElement.textContent,true)}
      $('undo').disabled=false;$('redo').disabled=true
      persist();draw()
    }
    i.onblur=()=>delete i.dataset.started
  }
  press($('spot'),spot)
  if(m.zone)set('spot','加密 R'+num(m.zone[2],4))
  else set('spot','圈选加密')
  levels('levels',v=>{level=v;generate()})
}
function levels(id,cb){
  $(id).replaceChildren()
  for(const v of F.levels)press(button($(id),v,()=>cb(v)),level===v)
}
function counts(g){
  return g.X.length+' 节点 · '+g.tri.length+' 三角形 · 最低质量 '+num(g.quality,3)+'\n面积 '+num(g.area)+' mm² · 最小单元 '+num(g.minArea,4)+' mm²'+
    (m.zone?'\n圈选加密 · 新增内部布点 '+g.added+' · 半径 '+num(m.zone[2])+' mm':'')
}
function generate(){
  preview=null;draw()
  preview=F.mesh(m,level);draw();persist()
  levels('levels',v=>{level=v;generate()})
  set('counts',counts(preview))
  tip('网格已生成。求解前将校核加载区及支撑。')
}
function status(r){
  return (r.checks?'本机检查通过':'本机检查失败')+' · '+(r.mesh?'网格收敛':'网格未收敛')+
    (r.unobserved?' · 测点静止，请重算':'')+(r.diagnostic||!r.checks||!r.mesh?' · 仅诊断':'')+' · 独立对照未执行'
}
function run(resume=false){
  if(busy)return
  const target=p
  const grid=F.mesh(m,12),map=F.mapBC(m,grid)
  if(!resume&&!m.round){
    const free=grid.vertices.map(i=>map.basis[i].d.filter(d=>d===null).length)
    if(!free[m.watch]&&free.some(Boolean)){
      const next=free.indexOf(Math.max(...free))
      if(p.history[0]?.rev===p.rev)p.rev++
      m.watch=next;persist()
    }
  }
  const rev=p.rev
  invalidate()
  const url=URL.createObjectURL(new Blob([JOB],{type:'text/javascript'}))
  const w=busy=new Worker(url);URL.revokeObjectURL(url)
  $('stop').hidden=false;$('run').disabled=true
  tip(resume?'恢复计算记录，重新校验网格与场…':'本机求解中…')
  const valid=()=>busy===w&&p===target&&p.rev===rev
  const error=t=>{if(valid()){cancel();tip('计算停止 · '+t,true)}}
  w.postMessage(m)
  w.onerror=e=>error(e.message||'工作线程不可用')
  w.onmessage=({data:{error:err,step,data}})=>{
    if(!valid())return
    if(err)return error(err)
    if(step){tip('全域计算 '+(1+F.levels.indexOf(step.level))+'/4 · '+step.nn+' 节点');return}
    const summaries=data.results.map(F.summary)
    if(resume&&JSON.stringify(summaries)!==JSON.stringify(p.history[0].summaries))return error('与上次记录不同，请主动重算。')
    cancel();result=data
    if(!resume){
      level=48;p.history.unshift({rev,model:copy(m),summaries,review:data.review})
      p.history.length=Math.min(p.history.length,15)
    }
    set('counts',counts(current()))
    $('scale').value=0
    if(!resume||page==='result'){
      tab('result')
      if(!data.review.mesh||!data.review.checks||data.review.diagnostic)tip(status(data.review),true)
    }
    else{refresh();tip(status(data.review));persist()}
  }
}
function current(){return result?.results[F.levels.indexOf(level)]}
function report(){
  const r=current()
  $('output').hidden=!r;$('empty').hidden=!!r
  if(r){
    levels('steps',v=>{level=v;probe=null;report();draw();persist()})
    const check=result.review,delta=check.changes[F.levels.indexOf(level)]
    if($('gate')){
      $('gate').hidden=!(check.diagnostic||!check.checks||!check.mesh)
      set('gate',status(check))
    }
    const support=r.reactions.reduce((s,a,i)=>s+(Math.abs(r.X[i][0])<1e-7?a[0]:0),0)
    set('probe',probe?.info||'点图查询单元应力和最近节点位移。')
    set('report',status(check)+'\n'+counts(r)+'\n'+loadText(r.applied)+'\nΣR ('+pair(r.reaction.slice(0,2))+') N · M₀ '+num(r.reaction[2])+' N·mm'+
      (r.X.some(x=>Math.abs(x[0])<1e-7)?'\nx = 0 上的 Rx 合计 '+num(support)+' N':'')+
      '\n'+(m.round?'圆起点':'V'+m.watch)+' 位移 ('+pair(r.probe)+') mm · 应变能 '+num(r.energy)+' N·mm'+
      '\n相邻位移 / 能量变化 '+(delta?(check.unobserved?'测点静止，请重算':pct(delta.u))+' / '+pct(delta.energy):'首级')+' · 末两次均 ≤ 2%'+
      '\n四级变化率（位移 / 能量）'+check.changes.slice(1).map((c,i)=>
        '\n'+F.levels[i]+' → '+F.levels[i+1]+'　'+(check.unobserved?'测点静止':pct(c.u))+' / '+pct(c.energy)+
        (c.energy>.02||c.u>.02?' · 超限':'')).join('')+
      '\n归一化力 / 力矩残差 '+num(r.checks.force,3)+' / '+num(r.checks.moment,3)+
      (check.diagnostic?'\n应变超出 1% 或能量过低。':'')+'\n'+r.records.map(c=>(c.idx+1)+' · '+num(c.length,4)+' mm · '+c.nodes.length+' 节点 · '+loadText(c.total)).join('\n'))
    $('report').classList.toggle('bad',check.diagnostic||!check.checks||!check.mesh)
    press($('wire'),wire)
  }
  $('history').replaceChildren()
  for(const h of p.history){
    const a=document.createElement('article')
    a.textContent='V'+h.rev+(h.rev===p.rev?' 当前':' 历史')+' · '+status(h.review)+'\n末级 U ('+pair(h.summaries.at(-1).probe)+') mm'
    a.className=h.review.mesh&&h.review.checks&&!h.review.diagnostic?'':'bad'
    if(h.rev!==p.rev)button(a,'副本重算',()=>{create('V'+h.rev+' 副本',copy(h.model));run()})
    $('history').append(a)
  }
}
function halt(){cancelAnimationFrame(anim);anim=0;set('motion','静力演示')}
function resultsEvents(){
  click('spot',()=>{spot=!spot;press($('spot'),spot);tip('从中心拖出加密半径，轻点默认 R12。')})
  click('unspot',()=>alter(v=>v.zone=null))
  click('generate',generate);click('run',()=>run());click('stop',()=>{cancel();tip('已停止。')})
  $('field').onchange=()=>{draw();persist()}
  click('wire',()=>{wire=!wire;press($('wire'),wire);draw()})
  $('scale').oninput=()=>{halt();draw()}
  click('motion',()=>{
    if(anim){halt();return}
    const start=performance.now()
    const tick=t=>{
      $('scale').value=Math.round(150*(1-Math.cos((t-start)/600)))
      draw();anim=requestAnimationFrame(tick)
    }
    set('motion','暂停');anim=requestAnimationFrame(tick)
  })
  click('export',()=>{
    if(!result)bad('无有效版本。')
    const raw=JSON.stringify({...result,revision:p.rev,name:p.name,units:'mm N MPa',independent:'not-run'})
    if(native){
      if(raw.length>16000000)bad('文件超出本机导出上限，请减小加密区域。')
      Device.save('free',raw)
    }else{
      const a=document.createElement('a');a.download='cae-domain.json'
      a.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}));a.click()
      setTimeout(()=>URL.revokeObjectURL(a.href),5000)
    }
  })
}
function propose(){
  const target=$('patches'),ops=[],labels=new Set(),errors=[]
  target.replaceChildren()
  for(const clause of $('request').value.split(/[，,；;。\n]/).map(t=>t.trim()).filter(Boolean)){
    const match=clause.match(/^(板厚|厚度|弹性模量|泊松比|H\d+\s*孔径)\s*(?:改为|改成|设为|=|为)\s*([+-]?\d+\.?\d*)\s*(mm|毫米|MPa|兆帕)?$/i)
    if(!match){errors.push(clause);continue}
    const [,tag,n,unit]=match,k=tag==='弹性模量'?'E':tag==='泊松比'?'nu':tag.includes('孔径')?'hole':'t'
    const h=parseInt(tag.slice(1)),id=k==='hole'?'H'+h:k
    if(labels.has(id)||!Number.isFinite(+n)||(k==='nu'?(unit||+n<=-.99||+n>=.5):
      (+n<=0||unit&&!(k==='E'?/^(MPa|兆帕)$/i:/^(mm|毫米)$/i).test(unit)))||
      k==='hole'&&!m.holes[h]||k==='t'&&+n>100||k==='E'&&+n>1e8){errors.push(clause);continue}
    labels.add(id)
    const label=document.createElement('label'),check=document.createElement('input')
    check.type='checkbox';label.append(check,tag+' '+(k==='hole'?2*m.holes[h][2]:m[k])+' → '+n+(k==='nu'?'':k==='E'?' MPa':' mm'))
    target.append(label)
    ops.push(v=>{if(!check.checked)bad('请逐项确认。');if(k==='hole')v.holes[h][2]=+n/2;else v[k]=+n})
  }
  if(errors.length||!ops.length){
    target.textContent='整句未应用。未识别、重复或单位不符：'+errors.join('、');return
  }
  button(target,'确认全部修改',()=>{alter(v=>{ops.forEach(f=>f(v));F.geometry(v)});inspect()})
}
// The main project action always creates an independent empty domain. Opening a
// saved project, resuming the active one and choosing a template are separate paths.
function domainHome(){
  const list=document.getElementById('domainList')
  list.replaceChildren()
  document.getElementById('domainCount').textContent=book.items.length+' 个 · 本机保存'
  if(!book.items.length){
    const empty=document.createElement('div')
    empty.className='emptyDomain'
    empty.textContent='还没有二维工程。点「＋ 新工程」开始绘制。'
    list.append(empty);return
  }
  const order=book.items.map((_,i)=>i).reverse()
  if(order.includes(book.active))order.unshift(...order.splice(order.indexOf(book.active),1))
  for(const i of order){
    const item=book.items[i],v=item.m,h=item.history[0]
    const card=document.createElement('article'),label=document.createElement('b')
    const desc=document.createElement('p'),info=document.createElement('small')
    label.textContent=item.name
    desc.textContent='V'+item.rev+'　'+(v.round?'圆板':v.pts.length?v.pts.length+' 顶点'+(v.closed?'':' · 未闭合'):(v.ink?.length?'手绘底稿':'空白画布'))+
      (v.closed?' · '+v.holes.length+' 孔':'')+' · '+v.bc.length+' 个条件'
    const current=h?.rev===item.rev
    info.textContent=current?status(h.review):h?'待重算 · 上次 V'+h.rev:'未计算'
    if(current&&(!h.review.mesh||!h.review.checks||h.review.diagnostic))info.className='warn'
    const open=button(card,'打开',()=>{root.showModal();activate(i)})
    open.className='openDomain'
    const controls=document.createElement('details'),title=document.createElement('summary')
    title.textContent='重命名'
    const input=document.createElement('input')
    input.maxLength=28;input.setAttribute('aria-label','二维工程名称');input.value=item.name
    controls.append(title,input)
    button(controls,'保存',()=>{
      const name=input.value.trim()
      if(!name)return input.focus()
      const previous=item.name
      item.name=name
      try{saveBook()}catch{
        item.name=previous;title.textContent='保存失败，请检查设备空间';return
      }
      domainHome()
    })
    card.append(label,desc,info,controls)
    // Miniature of the saved profile, including arcs. It has no result field.
    if(v.pts.length||v.round){
      try{
        const paths=F.edges(v).map(e=>[...F.sample(e),e.at(1)])
        const points=paths.flat()
        const extent=k=>[Math.min(...points.map(a=>a[k])),Math.max(...points.map(a=>a[k]))]
        const [x,X]=extent(0),[y,Y]=extent(1)
        const cv=document.createElement('canvas'),ctx=cv.getContext('2d')
        cv.width=128;cv.height=112;cv.className='profile-thumb';cv.setAttribute('aria-hidden','true')
        const z=Math.min(102/Math.max(.001,X-x),86/Math.max(.001,Y-y))
        ctx.translate(64,56);ctx.scale(z,-z);ctx.translate(-(x+X)/2,-(y+Y)/2)
        for(const [j,points] of paths.entries()){
          if(!j||j>=v.pts.length)ctx.moveTo(...points[0])
          for(const xy of points)ctx.lineTo(...xy)
        }
        if(v.closed){ctx.fillStyle='#54bbaa55';ctx.fill('evenodd')}
        ctx.strokeStyle='#158b80';ctx.lineWidth=3/z;ctx.stroke()
        card.prepend(cv)
      }catch{} // An unfinished sketch must still open.
    }
    list.append(card)
  }
}
function startFree(){
  let raw=''
  if(window.PocketGuard)book=PocketGuard.load(native?'domain-v1.json':'cae.domain.v1')||{items:[],active:0}
  else try{raw=native?Device.readDomain():localStorage.getItem('cae.domain.v1')
    book=raw?JSON.parse(raw):{items:[],active:0}
  }catch{book={items:[],active:0}}
  // Reevaluate the convergence label of older snapshots with a stationary probe.
  for(const item of book.items)for(const h of item.history){
    if(h.summaries?.length===4&&h.summaries.every(s=>s.probe?.length===2&&F.mag(s.probe)<1e-12))
      h.review={...h.review,mesh:false,unobserved:true}
  }
  const entry=document.createElement('button');entry.id='freeEntry'
  entry.innerHTML='<b>自由二维建模</b><small>任意轮廓 · 边界 · 仿真　›</small>'
  document.querySelector('.design').prepend(entry);entry.onclick=enter
  document.getElementById('create').onclick=()=>{
    root.showModal()
    snap=true;wire=false
    create()
  }
  document.addEventListener('pocket-example',e=>{
    const option=Array.from($('sample').options).find(o=>o.value===e.detail)
    if(root.open||!option)return
    root.showModal();$('sample').value=option.value;$('load').click()
  })
  domainHome()
  // close events are queued. Commit the navigation before a reload or next open.
  function leave(){
    if(!root.open)return
    root.close()
    invalidate();persist();domainHome()
  }
  root.oncancel=e=>{e.preventDefault();leave()}
  click('exit',leave)
  click('new',()=>create())
  $('projects').onchange=safely(()=>activate(+$('projects').value))
  click('load',()=>create($('sample').selectedOptions[0].text,F.example($('sample').value)))
  click('parse',propose)
  $('request').oninput=()=>$('patches').replaceChildren()
  click('fit',()=>{fit();draw();persist()})
  for(const [key,src,dest] of [['undo',()=>changes,()=>future],['redo',()=>future,()=>changes]]){
    click(key,()=>{
      if(!src().length)return
      dest().push(m);m=src().pop();tool=m.closed?'pick':'chain'
      alter(()=>{},key==='undo'?'已撤回，需重新计算。':'已重做，需重新计算。',false,false)
    })
  }
  for(const b of all('[data-page]'))b.onclick=safely(()=>tab(b.dataset.page))
  shapeEvents();boundaryEvents();resultsEvents();touch()
  document.addEventListener('pocket-theme',()=>{if(root.open&&p)draw()})
  new ResizeObserver(()=>{if(root.open&&p)draw()}).observe(board)
  // A direct link or an explicit home action wins over an interrupted draft.
  if(book.open&&parent===window&&!document.getElementById('projects')?.dataset.landing)enter()
}
