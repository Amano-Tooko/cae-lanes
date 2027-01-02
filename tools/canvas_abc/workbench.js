// Shared presentation layer for the standalone site and Android WebView.
// Existing project controls retain their original handlers and storage keys.
;(()=>{
  const el=id=>document.getElementById(id)
  const phone=!!el('workspace'), root=document.documentElement
  const icons={
    folder:'M3 6a2 2 0 0 1 2-2h5l2 3h7a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2ZM3 10h18',
    sketch:'M4 20h16M5 16l1-4L16 2l4 4-10 10-5 1ZM14 4l4 4',
    bound:'M4 4h16M7 6v6h10V6M12 21v-6m-3 3 3-3 3 3M5 4l2-2m4 2 2-2m4 2 2-2',
    grid:'M3 3h18v18H3Zm9 0v18M3 12h18M3 3l18 18M21 3 3 21',
    result:'M4 3v17h17M7 14l4-5 4 2 5-7M16 4h4v4',
    moon:'M20.5 14a9 9 0 0 1-11-11 9.25 9.25 0 1 0 11 11Z',
    sun:'M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.4 1.4M17.6 17.6 19 19M5 19l1.4-1.4M17.6 6.4 19 5',
    pc:'M3 4h18v12H3ZM12 16v4m-5 0h10M6 8l2 2-2 2m5 0h3',
    cube:'M3 7 12 2l9 5v10l-9 5-9-5ZM3 7l9 5 9-5M12 12v10',
    samples:'M3 3h7v7H3Zm11 0h7v7h-7zM3 14h7v7H3Zm11 0h7v7h-7z',
    tasks:'M9 4H5v17h14V4h-4M9 2h6v5H9ZM8.5 13l2.5 2.5 4.5-5',
    dxf:'M4 5h16v14H4ZM8 15l3-7 5 7ZM3 4h2v2H3ZM19 18h2v2h-2Z',
    file:'M7 13H2m2-3 3 3-3 3M6 7V3h8l6 6v12H6v-2M14 3v6h6',
    play:'M5 3v18l15-9Z',pick:'M4 3l16 9-8 1-3 8Z',
    chain:'M4 16 10 7l9 8M2 16h4v4H2ZM8 3h4v4H8ZM17 15h4v4h-4Z',
    box:'M3 5h18v14H3Z',circle:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 12l6-6',
    hole:'M20 12a8 8 0 1 1-16 0 8 8 0 1 1 16 0M12 2v6m0 8v6M2 12h6m8 0h6',
    ink:'M3 17Q12-6 8 11t4 3q3-6 4 0t5-3',
    edges:'M3 18 18 5M2 16h4v4H2ZM17 3h4v4h-4Z',points:'M3 18l6-7m4-3 8 6M14 9a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
    fit:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6M8 8h8v8H8Z',
    undo:'M9 5 3 11l6 6M4 11h10q6 0 6 7',redo:'M15 5l6 6-6 6M20 11H10q-6 0-6 7',
    down:'M6 9l6 6 6-6',back:'M15 5l-7 7 7 7',clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2',
    backup:'M12 3v12m-5-5 5 5 5-5M3 16v4h18v-4',
    menu:'M3 6h18M3 12h12M3 18h18',
    scan:'M3 9V4h5m8 0h5v5M3 15v5h5m8 0h5v-5M2 12h20M8 8h8m-8 8h8',
    minus:'M5 12h14',plus:'M5 12h14M12 5v14',
    expand:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5',shrink:'M4 9h5V4m6 0v5h5M4 15h5v5m6 0v-5h5',
    pan:'M3 12h18m-3-3 3 3-3 3M6 9l-3 3 3 3M12 3v18M9 6l3-3 3 3M9 18l3 3 3-3',
    tags:'M3 4h9l9 9-8 8L3 11ZM9 8a1 1 0 1 1-2 0 1 1 0 0 1 2 0',
    top:'M4 8h16v12H4ZM8 3h8m-4 0v5',front:'M4 4h16v14H4ZM5 21h14',
    check:'M4 13l5 5L20 6',inspect:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6M7 10l2 2 4-4',
    trash:'M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
    close:'M6 6l12 12M18 6 6 18'
  }
  const icon=name=>'<svg class="pk-icon" viewBox="0 0 24 24" aria-hidden="true"><path d="'+icons[name]+'"/></svg>'
  const add=(b,name)=>b?.insertAdjacentHTML('afterbegin',icon(name))
  const node=(tag,cls,html='')=>{
    const n=document.createElement(tag);n.className=cls;n.innerHTML=html
    return n
  }
  document.addEventListener('pocket-tools',event=>{
    const bar=event.detail
    if(bar instanceof HTMLElement&&bar.matches('.g13-tabs'))
      Array.from(bar.children).forEach((b,i)=>add(b,['file','cube','tags','bound','inspect'][i]))
  })
  const buttons=[]
  const key='cae.pocket.theme.v1'
  const prefers=matchMedia('(prefers-color-scheme: dark)')
  let pref
  try{pref=localStorage.getItem(key)}catch{}
  function palette(){
    const dark=pref==='dark'||(!pref&&prefers.matches)
    root.dataset.theme=dark?'dark':'light'
    buttons.forEach(b=>{
      b.innerHTML=icon(dark?'sun':'moon')
      b.setAttribute('aria-pressed',String(dark))
    })
    document.dispatchEvent(new Event('pocket-theme'))
  }
  for(const p of document.querySelectorAll('main>header,#trial .mast,.fx-title,.sl-head')){
    const b=node('button','pk-theme');b.type='button';b.setAttribute('aria-label','深色主题');b.title='深色主题'
    b.onclick=()=>{
      pref=root.dataset.theme==='dark'?'light':'dark'
      try{localStorage.setItem(key,pref)}catch{}
      palette()
    }
    buttons.push(b);p.insertBefore(b,p.querySelector('.locale-btn'))
  }
  prefers.addEventListener('change',palette)
  palette()

  // Keep commands outside the drawing surface. They stay available when the sheet is folded.
  function command(b,name,label){
    b.type='button'
    b.title=label
    b.setAttribute('aria-label',label)
    b.innerHTML=icon(name)
    return b
  }
  const portrait=matchMedia('(max-width:760px) and (orientation:portrait)')
  function inspector(dialog,space,board,panel,rail,title,solid=false){
    const head=node('button',solid?'pk-solid-grip':'pk-grip','<i></i><b></b>'+icon('down'))
    head.type='button';head.setAttribute('aria-label','调整参数面板')
    panel.before(head)
    const focus=node('button','pk-full')
    rail.append(focus)
    let drag
    function dock(size){
      dialog.dataset.dock=size
      space.style.removeProperty('--split')
      head.setAttribute('aria-expanded',String(size!=='mini'))
      head.querySelector('b').textContent=title()
    }
    function expand(on){
      dialog.classList.toggle('pk-focus',on)
      command(focus,on?'shrink':'expand',on?'恢复工具面板':'最大化画布')
      focus.setAttribute('aria-pressed',String(on))
      dock('normal')
    }
    focus.onclick=()=>expand(!dialog.classList.contains('pk-focus'))
    dialog.addEventListener('keydown',e=>{
      if(e.key==='Escape'&&dialog.classList.contains('pk-focus')){
        e.preventDefault();expand(false)
      }
    })
    // Avoid a delayed tap reaching a control that moved under the finger.
    head.addEventListener('touchend',e=>e.preventDefault(),{passive:false})
    head.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return
      head.setPointerCapture(e.pointerId)
      drag={id:e.pointerId,y:e.clientY,h:board.offsetHeight}
    }
    head.onpointermove=e=>{
      if(e.pointerId!==drag?.id)return
      const dy=e.clientY-drag.y
      if(Math.abs(dy)>5)drag.moved=true
      if(drag.moved)space.style.setProperty('--split',Math.max(135,Math.min(space.clientHeight-42,drag.h+dy))+'px')
    }
    const cycle=()=>dock(dialog.dataset.dock==='mini'?'normal':'mini')
    head.onpointerup=e=>{
      if(e.pointerId!==drag?.id)return
      if(drag.moved){
        const ratio=(drag.h+e.clientY-drag.y)/space.clientHeight
        dock(ratio>.77?'mini':ratio<.44?'large':'normal')
      }else cycle()
      drag=null
    }
    head.onpointercancel=head.onlostpointercapture=()=>{drag=null;space.style.removeProperty('--split')}
    head.onclick=e=>{if(!e.detail&&!e.pointerType)cycle()}
    portrait.addEventListener('change',()=>dock('normal'))
    space.addEventListener('focusin',e=>{
      if(!portrait.matches||!e.target.matches('input:not([type=range]):not([type=checkbox])'))return
      dock('large')
      requestAnimationFrame(()=>e.target.scrollIntoView({block:'nearest'}))
    })
    const changes=new MutationObserver(rows=>{
      if(!dialog.open)return
      if(rows.some(c=>c.attributeName!=='data-has-target'))expand(false)
      else if(dialog.dataset.hasTarget==='true'&&dialog.dataset.dock==='mini')dock('normal')
    })
    changes.observe(dialog,{attributes:true,attributeFilter:['open','data-step','data-has-target']})
    if(solid)for(const id of ['sl-study','sv-results','cp-panel']){
      if(el(id))changes.observe(el(id),{attributes:true,attributeFilter:['hidden']})
    }
    expand(false)
    return expand
  }

  const dialog=el('free2')
  if(dialog){
    const panel=dialog.querySelector('.fx-inspector')
    const space=dialog.querySelector('.fx-space')
    const stage=dialog.querySelector('.fx-stage')
    const visual=dialog.querySelector('.fx-visual')
    const title=dialog.querySelector('.fx-title')
    const nav=dialog.querySelector('.fx-nav')
    const field=node('div','pk-field')
    const rail=node('div','pk-views')
    const titles={sketch:'草图工具',bound:'边界条件',grid:'材料与网格',result:'计算结果'}
    for(const b of nav.children)add(b,b.dataset.page)
    for(const b of dialog.querySelectorAll('[data-tool]'))add(b,b.dataset.tool)
    for(const id of ['edges','points'])add(el('fx-'+id),id)
    for(const id of ['undo','redo','fit','exit','new']){
      const b=el('fx-'+id)
      command(b,({exit:'back',new:'plus'})[id]||id,id==='new'?'新建空白工程':b.textContent)
    }
    title.querySelector('b').after(dialog.querySelector('.fx-actions'))
    const wide=matchMedia('(min-width:1060px)')
    function stepBar(){
      if(wide.matches)el('fx-undo').before(nav)
      else dialog.querySelector('.fx-wrap').append(nav)
    }
    stepBar();wide.addEventListener('change',stepBar)
    stage.before(field)
    field.append(el('fx-tools'),stage)
    field.after(rail)
    const ruler=node('div','pk-ruler','<span></span><i></i>')
    ruler.id='fx-ruler'
    const coords=node('span','pk-coord')
    coords.id='fx-coord'
    rail.append(ruler,coords)
    const pan=command(node('button',''),'pan','平移画布')
    const ids=command(node('button',''),'tags','显示几何编号')
    pan.id='fx-pan';ids.id='fx-ids'
    ids.setAttribute('aria-pressed','true')
    pan.setAttribute('aria-pressed','false')
    rail.append(ids,pan)
    for(const [name,description] of [['minus','缩小视图'],['plus','放大视图']]){
      const b=command(node('button',''),name,description)
      b.id='fx-'+name;rail.append(b)
    }
    rail.append(el('fx-fit'))
    const expand=inspector(dialog,space,visual,panel,rail,()=>titles[dialog.dataset.step]||titles.sketch)
    el('fx-board').addEventListener('touchend',e=>e.preventDefault(),{passive:false})
    nav.addEventListener('click',()=>expand(false))
    const related=node('div','pk-related')
    related.id='fx-related'
    el('fx-targets').after(related)
    for(const [id,name] of [['apply','check'],['check','inspect'],['generate','grid'],['run','play'],['export','backup'],['audit','inspect'],['delete','trash']])add(el('fx-'+id),name)
    const gate=node('div','pk-gate')
    gate.id='fx-gate';gate.hidden=true
    visual.append(gate)
  }

  const solid=el('solidLab')
  if(solid){
    const frame=solid.querySelector('.sl-frame')
    const camera=solid.querySelector('.sl-camera')
    const group=node('div','pk-orbit')
    frame.before(group)
    group.append(frame,camera)
    const model=solid.querySelector('.sl-panel')
    const study=el('sl-study')
    for(const id of ['back','undo','redo']){
      const b=el('sl-'+id)
      command(b,id,b.textContent)
    }
    for(const [id,name] of [['sl-fit','fit'],['sl-top','top'],['sl-front','front'],['sl-lines','cube'],['sv-export','backup'],['sv-edit','grid'],['sv-view','result'],['sv-run','play'],['sv-load','pick'],['sl-apply','check']])add(el(id),name)
    const gate=node('div','pk-gate')
    gate.hidden=true
    group.append(gate)
    const status=el('sv-status')
    function sync(){
      const warning=!study.hidden&&status.classList.contains('warning')
      gate.hidden=!warning
      if(warning)gate.textContent=status.textContent
    }
    const observer=new MutationObserver(sync)
    observer.observe(status,{attributes:true,subtree:true,childList:true,characterData:true})
    observer.observe(study,{attributes:true,attributeFilter:['hidden']})
    inspector(solid,solid.querySelector('.sl-main'),group,model,camera,()=>
      !study.hidden?(el('sv-results').hidden?'载荷与网格':'计算结果'):'三维建模',true)
  }

  // A geometric illustration for the blank-project action. No field values or legend.
  function drawing(){
    const face='M-68 -45H68L81 -32V32L68 45H-68L-81 32V-32Z'
    const bores=[[0,0,27],[-56,-23,9],[56,-23,9],[-56,23,9],[56,23,9]]
    const rings=bores.map(([x,y,r])=>'M'+(x-r)+' '+y+'a'+r+' '+r+' 0 1 0 '+r*2+' 0a'+r+' '+r+' 0 1 0 -'+r*2+' 0').join('')
    const transform='matrix(.94 -.44 .79 .52 124 88)'
    return '<svg viewBox="0 0 248 180" class="pk-drawing" aria-hidden="true">'+
      '<defs><linearGradient id="pkTop" x2="1" y2="1"><stop stop-color="#f0fffd"/><stop offset=".57" stop-color="#89dfd5"/><stop offset="1" stop-color="#23ab9e"/></linearGradient>'+
      '<linearGradient id="pkSide"><stop stop-color="#199a98"/><stop offset=".42" stop-color="#087779"/><stop offset="1" stop-color="#16465a"/></linearGradient>'+
      '<pattern id="pkGrid" width="13" height="13" patternUnits="userSpaceOnUse"><path d="M0 13V0H13" stroke="#007367" stroke-width=".65" fill="none"/></pattern></defs>'+
      '<g transform="'+transform+'"><path d="M-120 -58H118M-124 63H115M-96 -102V90M98 -82V97M-96 -65v14M98 -65v14" stroke="#409b99" opacity=".5" fill="none"/>'+
      '<path transform="translate(-23 28)" d="'+face+rings+'" stroke="#00887a" opacity=".25" fill="#8ad6cb" fill-rule="evenodd" stroke-dasharray="4 3"/>'+
      '<path d="M-81 -32v64l13 13H68l13-13V-32l-14 17v64L54 62H-82l-13-13V-15Z" fill="url(#pkSide)" stroke="#065461"/>'+
      '<path d="M-68 45l-14 17M68 45 54 62M-81 32l-14 17" stroke="#59c6bc" opacity=".8"/>'+
      bores.map(([x,y,r])=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="url(#pkSide)"/><path transform="translate('+x+' '+y+')" d="M-'+r+' 0Q0 -3 0 '+r+'A'+r+' '+r+' 0 0 1 -'+r+' 0" fill="#d7f8f3"/>').join('')+
      '<path d="'+face+rings+'" fill="url(#pkTop)" fill-rule="evenodd" stroke="#0a837b" stroke-width="1.25"/>'+
      '<path d="'+face+rings+'" fill="url(#pkGrid)" opacity=".58" fill-rule="evenodd"/>'+
      '<path d="M-94 0h190M0 -68V65" stroke="#0d8078" stroke-dasharray="9 3 2 3" opacity=".75"/></g></svg>'
  }
  const home=el('projects')
  if(!home)return
  const station=el('station')
  // One modal owns the existing pairing controls. It can sit above an open
  // editor without destroying its camera, inputs or active calculation.
  const drawer=node('dialog','pk-drawer')
  drawer.id='pk-drawer'
  drawer.setAttribute('aria-label',phone?'连接侧栏':'连接指南')
  const closeDrawer=command(node('button','pk-close'),'close','关闭侧栏')
  closeDrawer.autofocus=true
  const marker=document.createComment('station')
  const triggers=[]
  drawer.append(closeDrawer)
  document.body.append(drawer)
  if(!phone){
    const guide=el('workstation')
    if(guide){
      drawer.append(node('h2','',icon('pc')+'连接指南'),node('p','pk-intro','网页仅在本机计算，工作站配对请使用安卓应用。'))
      // The guide may already have been translated. Use the original DOM so
      // switching languages keeps its translation history and code intact.
      const steps=guide.querySelector('ol')
      const place=document.createComment('guide')
      drawer.addEventListener('setup',()=>{steps.before(place);drawer.append(steps)})
      drawer.addEventListener('restore',()=>place.replaceWith(steps))
    }
  }
  function toggleDrawer(open){
    if(drawer.open===open)return
    if(open){
      if(phone){
        station.before(marker)
        drawer.append(station)
        station.open=true
        drawer.classList.toggle('pk-in-study',dialog.open||solid.open)
      }
      if(!phone)drawer.dispatchEvent(new Event('setup'))
      drawer.showModal()
      drawer.scrollTop=0
    }else{
      drawer.close()
      if(!phone)drawer.dispatchEvent(new Event('restore'))
      if(phone){
        station.open=false
        el('code').value=''
        marker.replaceWith(station)
      }
    }
    if(phone)document.dispatchEvent(new CustomEvent('pc-drawer',{detail:open}))
    for(const b of triggers)b.setAttribute('aria-expanded',String(open))
  }
  function trigger(parent,prepend=false){
    const b=command(node('button','pk-link'),prepend?'menu':'pc',phone?'打开连接侧栏':'连接指南')
    b.onclick=()=>toggleDrawer(true)
    b.setAttribute('aria-controls',drawer.id);b.setAttribute('aria-expanded','false')
    triggers.push(b)
    if(prepend)parent.prepend(b)
    else parent.querySelector('.pk-full').before(b)
  }
  if(phone||el('workstation')){
    if(phone)trigger(el('workspace').parentNode,true)
    trigger(dialog.querySelector('.pk-views'))
    trigger(solid.querySelector('.sl-camera'))
  }
  closeDrawer.onclick=()=>toggleDrawer(false)
  drawer.oncancel=e=>{e.preventDefault();toggleDrawer(false)}
  drawer.onclick=e=>{
    if(e.target===drawer&&e.clientX>=drawer.getBoundingClientRect().right)toggleDrawer(false)
  }
  // Only the project list and header margins open by swipe. The canvas keeps
  // pointer capture for drawing, OrbitControls and two-finger transforms.
  let swipe
  document.addEventListener('pointerdown',e=>{
    swipe=null
    if(!e.isPrimary||e.button!==0||e.target.closest('canvas,input,select,textarea'))return
    // Chrome can retarget a finger on the page margin to a nearby control.
    // A horizontal touch drag is distinct from a tap; never take mouse clicks.
    if(e.pointerType!=='touch'&&e.target.closest('button,a,summary'))return
    const valid=drawer.open?drawer.contains(e.target):
      (e.clientX<64&&e.target.closest('#projects'))||
      (e.clientX<34&&e.target.closest('.sl-head,.fx-title,main>header'))
    if(valid&&(phone||el('workstation')))swipe={x:e.clientX,y:e.clientY,id:e.pointerId,close:drawer.open}
  },true)
  document.addEventListener('pointercancel',()=>swipe=null,true)
  document.addEventListener('pointerup',e=>{
    if(!swipe||swipe.id!==e.pointerId)return
    const {x,y,close}=swipe
    swipe=null
    const dx=(e.clientX-x)*(close?-1:1)
    if(close===drawer.open&&dx>55&&dx>Math.abs(e.clientY-y)*1.6)toggleDrawer(!close)
  },true)
  if(phone){
    // Tell the native shell when the marked grip is actually available.
    // Never exclude the system Back gesture over a canvas or a modal.
    function edge(){
      const available=!home.hidden&&document.body.dataset.tab==='projects'&&!document.querySelector('dialog[open]')
      if(available===document.body.classList.contains('pk-edge'))return
      document.body.classList.toggle('pk-edge',available)
      if(typeof Device.projectEdge==='function')Device.projectEdge(available)
    }
    const gripObserver=new MutationObserver(edge)
    gripObserver.observe(home,{attributes:true,attributeFilter:['hidden']})
    gripObserver.observe(document.body,{subtree:true,attributes:true,attributeFilter:['open','data-tab']})
    edge()
    // Android back and the visible close button return to the caller.
    window.pocketDrawerBack=()=>{
      if(!drawer.open)return false
      toggleDrawer(false);return true
    }
    el('remoteBar').addEventListener('click',()=>toggleDrawer(false),true)
    add(el('scanPC'),'scan')
    add(el('imagePC'),'file')
    const pairing=new MutationObserver(()=>{
      for(const b of triggers)b.classList.toggle('pk-bound',!el('reconnect').hidden)
    })
    pairing.observe(el('reconnect'),{attributes:true,attributeFilter:['hidden']})
  }
  const journal=()=>document.querySelector('.journal-tools')
  if(phone){
    home.classList.add('pk-home')
    document.body.classList.add('pk-mobile')
    const head=home.querySelector('.head')
    const start=node('div','pk-start','<div><span>二维静力分析</span></div>'+drawing())
    start.firstChild.append(el('create'))
    const entries=node('div','pk-entries')
    for(const [id,name,title] of [['cadCreate','cube','三维建模'],['openDXF','dxf','导入 DXF'],['cadImport','file',null]]){
      const b=el(id)
      if(!b)continue
      if(title)b.textContent=title
      add(b,name)
      entries.append(b)
    }
    const device=node('section','pk-device')
    device.append(station,el('questHub'))
    add(station.querySelector('summary'),'pc')
    const work=node('div','pk-records')
    work.append(home.querySelector('.domainHead'),el('domainList'),el('cadFolder'),el('plateFolder'))
    const bar=el('sv-example')
    add(bar,'cube')
    const examples=node('section','pk-samples','<h2>教学算例</h2><p>选择算例会新建独立工程。</p>')
    const tasks=node('section','pk-tasks','<h2>任务中心</h2><div class="pk-local"></div>')
    const tool=node('nav','pk-nav')
    tool.setAttribute('aria-label','主导航')
    const items=[['home','folder','工程'],['samples','samples','算例'],['tasks','tasks','任务'],['station','pc','工作站']]
    function view(k){
      if(k==='station')return toggleDrawer(true)
      home.dataset.home=k
      for(const b of tool.children)b.setAttribute('aria-pressed',String(b.dataset.route===k))
      if(k==='tasks')listTasks()
      home.scrollTop=0;window.scrollTo(0,0)
    }
    for(const [id,name,label] of items){
      const b=node('button','',icon(name)+label)
      b.dataset.route=id
      b.onclick=()=>view(id)
      tool.append(b)
    }
    home.querySelector('.projectIntro').hidden=true
    head.after(start,entries,device,work,examples,tasks)
    work.append(bar)
    for(const id of ['cp-launch','cp-message'])if(el(id))work.append(el(id))
    home.append(tool)
    const launch=(label,caption,name,action)=>{
      const b=node('button','pk-entry',icon(name)+'<span><b></b><small></small></span>'+icon('down'))
      b.querySelector('b').textContent=label;b.querySelector('small').textContent=caption
      b.onclick=action
      return b
    }
    examples.append(
      launch('参考长板','300 × 100 × 1 mm · Ø20','hole',()=>el('sample').click()),
      launch('三维轴拉校验','2,000 N · 3D','cube',()=>bar.click()))
    for(const opt of el('fx-sample').options){
      examples.append(launch(opt.dataset.originalLabel||opt.text,'2D · mm / N / MPa','sketch',
        ()=>document.dispatchEvent(new CustomEvent('pocket-example',{detail:opt.value}))))
    }
    function listTasks(){
      const area=tasks.querySelector('.pk-local')
      area.replaceChildren()
      if(!el('questHub').hidden){
        area.append(launch('Quest 任务中心','计算进度与验收','pc',()=>el('questOpen').click()))
      }else area.append(launch('工作站连接','配对后查看可用服务','pc',()=>view('station')))
      const title=node('h3','','本机记录')
      area.append(title)
      for(const card of home.querySelectorAll('#domainList article,#list article,#cadList article')){
        const open=card.querySelector('button')
        const line=launch(card.querySelector('b').firstChild.textContent,
          card.querySelector('small')?.textContent||'打开','clock',()=>{view('home');open.click()})
        line.querySelector('b').translate=false
        if(card.querySelector('.warn'))line.querySelector('small').className='warn'
        area.append(line)
      }
      if(!title.nextElementSibling)area.append(node('p','','暂无本机记录。可以从算例开始。'))
    }
    new MutationObserver(()=>{if(home.dataset.home==='tasks')listTasks()})
      .observe(el('questHub'),{attributes:true,attributeFilter:['hidden']})
    el('workspace').addEventListener('click',()=>view('home'))
    window.pocketHomeBack=()=>{
      if(home.hidden||home.dataset.home==='home')return false
      view('home')
      return true
    }
    station.querySelector('summary').addEventListener('click',e=>{
      e.preventDefault()
      toggleDrawer(!drawer.open)
    })
    view('home')
    const move=()=>{if(journal())home.insertBefore(journal(),tool)}
    if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',move)
    else move()
  }
  // Keep the task ID copyable while the solver and numerical verdict stay in view.
  add(el('questOpen'),'tasks')
  add(el('questPlate'),'hole')
  add(el('questHistory'),'tasks')
  add(el('connect'),'pc')
})()
