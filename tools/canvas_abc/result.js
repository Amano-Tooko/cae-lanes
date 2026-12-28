// The sketch iframe stays mounted, preserving undo, zoom and local drafts.
// The comparison uses the exact submitted PNG, even after later sketch edits.
const results=(()=>{
  const recent=element('div','',home)
  recent.id='recentModels'
  $('.choices').before(recent)
  const bar=element('div','',studio)
  bar.id='returnBar'
  bar.hidden=true
  area.before(bar)
  bar.innerHTML=`<div class="partHeading"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 2 9 5v10l-9 5-9-5V7Zm0 20V12L3 7m9 5 9-5"/></svg><b></b><span></span></div>
    <div class="returnTabs"><button data-result="edit">草图</button><button data-result="pair">对照</button><button data-result="model">三维模型</button><button data-result="solve" hidden>有限元</button></div>
    <button id="getStep" class="outline">下载 STEP</button>`
  const pane=element('div','',area)
  pane.id='returned'
  pane.hidden=true
  pane.innerHTML=`<section class="submitted"><div class="panelTitle"><b>提交时的草图</b><button id="loadSubmitted">载入原稿</button></div>
    <div class="paper"><img alt="本次建模依据的原始手绘"></div><small>原始笔迹和标注 · 只读快照</small></section>
    <section class="modelPane"><div class="panelTitle"><b>STEP 实体</b><div class="views">
    <button data-camera="iso">复位</button><button data-camera="top">俯视</button><button data-camera="cut">剖切</button><button data-camera="focus">放大中心</button>
    </div></div><div id="sceneBox"><p role="status"></p></div>
    <div class="facts"><div id="measures"></div><p></p><small>拖动旋转 · 滚轮缩放 · 右键平移</small></div></section>`
  const caption=bar.querySelector('b'), stamp=bar.querySelector('span')
  const box=$('#sceneBox'), msg=box.querySelector('p'), img=pane.querySelector('img')
  const meas=$('#measures'), note=pane.querySelector('.facts p')
  const menu=[...bar.querySelectorAll('[data-result]')]
  const views=[...pane.querySelectorAll('[data-camera]')]
  let known={}, current=null, mode='edit', viewer=null, pending=0, url='', first=true
  let analysis=null
  function clear(){
    ++pending
    viewer?.dispose()
    viewer=null
    box.querySelector('canvas')?.remove()
    if(url)URL.revokeObjectURL(url)
    url=''
    img.removeAttribute('src')
    $('#loadSubmitted').hidden=true
    meas.textContent=note.textContent=''
    msg.textContent='正在读取模型…'
    msg.hidden=false
    for(const b of views)b.disabled=true
  }
  async function get(id,entry,kind){
    const r=await fetch('/result/'+id+'/'+kind,{headers:{...headers,'X-Model-Revision':entry.revision},
        cache:'no-store',credentials:'omit',redirect:'error'})
    if(!r.ok)throw Error('这版结果已变化或未通过校验，请重新查看。')
    return r
  }
  function tabs(next){
    mode=next
    studio.classList.toggle('showResult',next!=='edit')
    pane.hidden=next==='edit'||next==='solve'
    if(analysis)analysis.hidden=next!=='solve'
    if(next==='edit' && current)stamp.textContent='上次提交 · '+current.ticket.slice(0,8)
    pane.dataset.layout=next
    for(const b of menu)b.setAttribute('aria-pressed',String(b.dataset.result===next))
    for(const id of modes)if(states[id].frame)states[id].frame.inert=next!=='edit'
  }
  function sync(){
    const entry=known[active]||null
    if(entry?.revision===current?.revision)return
    clear()
    analysis?.remove()
    analysis=null
    bar.querySelector('[data-result=solve]').hidden=!entry?.plate
    current=entry
    tabs('edit')
    bar.hidden=!entry
    if(!entry)return
    caption.textContent=entry.title
    stamp.textContent='上次提交 · '+entry.ticket.slice(0,8)
    stamp.title='模型对应提交时的版本，后续编辑不会自动更新三维。'
  }
  new MutationObserver(sync).observe($('#studio .tabs'),{attributes:true,subtree:true,attributeFilter:['aria-pressed']})
  function choose(view){
    if(!viewer)return
    viewer.set(view)
    for(const b of views)b.setAttribute('aria-pressed',String(b.dataset.camera===view))
  }
  for(const b of views)b.onclick=()=>choose(b.dataset.camera)
  const fmt=x=>Number(x.toFixed(3)).toLocaleString('zh-CN')
  async function display(next){
    sync()
    if(!current)return
    const id=active, entry=current
    if(next==='solve'){
      if(!entry.plate)return
      clear()
      tabs(next)
      stamp.textContent='分析副本 · '+entry.ticket.slice(0,8)
      if(analysis)return
      const run=pending
      try{
        const data=await (await get(id,entry,'mesh')).json()
        const options=await (await fetch('/fem-options',{headers,credentials:'omit',redirect:'error'})).json()
        if(run!==pending || entry!==current || !data.plate)return
        const f=document.createElement('iframe')
        analysis=f
        f.id='analysis'
        f.title='开孔板平面应力'
        f.style.zIndex='3'
        f.onload=()=>{
          if(f===analysis && entry===current)f.contentWindow.postMessage({
            type:'plate',plate:data.plate,editor:id,revision:entry.revision,headers,options
          },location.origin)
        }
        f.src='/analysis'
        area.append(f)
      }catch(e){
        if(run===pending){tabs('edit');notice('不能验证原模型，请刷新。')}
      }
      return
    }
    if(next==='edit'){clear();tabs(next);return}
    if(viewer){tabs(next);return}
    clear()
    tabs(next)
    const run=pending
    const stale=()=>run!==pending || id!==active || entry.revision!==known[id]?.revision
    try{
      const [data,photo,original]=await Promise.all([
        get(id,entry,'mesh').then(r=>r.json()),get(id,entry,'sketch').then(r=>r.blob()),
        get(id,entry,'draft').then(r=>r.json())])
      if(stale())return
      url=URL.createObjectURL(photo)
      img.src=url
      const same=JSON.stringify(states[id].doc?.data)===JSON.stringify(original.data)
      $('#loadSubmitted').hidden=same
      stamp.textContent=(same?'与提交稿一致':states[id].doc?'草图已改 · 提交版':'提交版')+' · '+entry.ticket.slice(0,8)
      meas.textContent=data.mm.map(fmt).join(' × ')+' mm　 /　'+fmt(data.volume)+' mm³'
      note.textContent=data.note
      const {solid}=await import('/view/solid.js')
      if(stale())return
      const canvas=element('canvas','',box)
      canvas.setAttribute('aria-label',entry.title+' 三维视图')
      viewer=solid(canvas,data)
      msg.hidden=true
      for(const b of views)b.disabled=b.dataset.camera==='cut'&&!data.half
      choose('iso')
    }catch(e){
      if(!stale())msg.textContent=e?.message?.startsWith('这版')?e.message:
        '暂时无法显示三维。请检查本机 Three.js 资源和 WebGL 2 支持，或下载 STEP。'
    }
  }
  for(const b of menu)b.onclick=()=>display(b.dataset.result)
  $('#getStep').onclick=async()=>{
    const id=active, entry=current
    if(!entry)return
    try{
      const blob=await (await get(id,entry,'step')).blob()
      if(id!==active||entry!==current)return
      const link=URL.createObjectURL(blob)
      download('cae-'+id+'-'+entry.ticket.slice(0,8)+'.step',link)
      setTimeout(()=>URL.revokeObjectURL(link),60000)
    }catch(e){notice(e.message)}
  }
  $('#loadSubmitted').onclick=async()=>{
    const id=active, entry=current
    if(!entry)return
    try{
      const text=await (await get(id,entry,'draft')).text()
      if(id!==active||entry!==current)return
      await display('edit')
      await importText(text)
    }catch(e){error(e)}
  }
  async function open(id,view='pair'){
    if(!known[id]||busy)return
    if(dialog.open)dialog.close()
    try{
      if(active!==id)await openEditor(id)
      if(active===id)await display(view)
    }catch(e){error(e)}
  }
  function find(ticket){
    return modes.find(id=>known[id]?.ticket===ticket)
  }
  function update(info){
    const initial=first
    first=false
    if(JSON.stringify(info.models)===JSON.stringify(known))return
    known=info.models
    recent.replaceChildren()
    for(const id of modes)if(known[id]){
      const card=element('button','',recent)
      card.dataset.returned=id
      element('strong',id.toUpperCase()+' · 模型已返回',card)
      element('b',known[id].title,card)
      element('span','查看对照 →',card)
      card.onclick=()=>open(id)
    }
    sync()
    if(initial){
      const match=/^#(model|solve)-([abc])$/.exec(location.hash)
      if(match && known[match[2]])open(match[2],match[1]==='solve'?'solve':'pair')
    }else if(known[active] && !dialog.open)notice('三维模型已返回，点「对照」查看。')
  }
  window.addEventListener('hashchange',()=>{
    const match=/^#(model|solve)-([abc])$/.exec(location.hash)
    if(match)open(match[2],match[1]==='solve'?'solve':'pair')
  })
  return {
    update,ready:ticket=>!!find(ticket),
    offer(row,ticket){
      const id=find(ticket)
      if(!id || row.querySelector('button'))return
      row.textContent='三维模型已返回 · '+known[id].title
      const b=element('button','查看草图和三维对照',row,'accent')
      b.onclick=()=>open(id)
    }
  }
})()
