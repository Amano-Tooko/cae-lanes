
// Loaded only in the explicitly started, same-origin desktop edition.
;(() => {
  const headers={'X-Canvas-Session':'__SESSION__'}
  const submit=element('button','交给 Codex',$('#studio nav'),'accent')
  submit.id='toCodex'
  submit.setAttribute('aria-live','polite')
  $('#files').className='outline'
  $('.title p').textContent='画完点「交给 Codex」，确认后送到当前 CAE 对话。三块画布分别保存。'
  $('#privacy').textContent='确认前仅本机'
  const css=element('style','',document.head)
  css.textContent='#toCodex{white-space:nowrap}#content .receipt{color:#076657;font-weight:600}#content .preview{max-height:31vh}#content .warning{color:#95510f}#content button:disabled{opacity:.5;cursor:default}@media(max-width:1040px){#back span,.tabs button span{display:none}}@media(max-width:425px){#status{display:none}#files{margin-left:auto}#toCodex{padding:0 6px}}@media(max-width:359px){#studio nav{gap:1px}#studio nav button{min-width:36px;padding-inline:4px}}'
  const tips={
    waiting:'当前 CAE 对话正在等图。',
    saved:'已保存到本机，等待接收任务校验。',
    verified:'文件已校验，等待 Codex 读图。若没有回复，请在原对话说「看最新画布」。',
    read:'当前 Codex 对话已读图，回复会显示在原对话里。若要交新版本，请在原对话说「继续接收画布」。',
    offline:'当前没有接收任务。请在原 Codex 对话说「继续接收画布」，草稿会保留。'
  }
  const help=()=>{
    modal('交给当前 Codex 对话')
    element('p','进入 A、B 或 C，画完后点右上角「交给 Codex」。核对预览，写下问题，再点「确认提交」。')
    element('p','只提交这一块画布的快照和问题。后续修改不会自动同步。草稿含底图、标注和画布内的文字记录，请先检查隐私。')
    element('p','接收由本机任务通知当前 CAE 对话。回执可能延迟。每次确认只交一版。')
  }
  window.document.querySelector('[data-action=hand]').onclick=help
  hand=help
  function counts({mode,data}) {
    if(mode==='a') {
      const n=data.items.filter(o=>o.type==='dots').reduce((sum,o)=>sum+o.points.length,0)
      return data.items.length+' 笔与标注'+(n?' · 连点坐标 '+n+' 个':'')+' · 示意比例'
    }
    if(mode==='b') return data.items.length+' 个图元 · 毫米坐标'
    return [data.mechanism?'含机构草案':'',data.photo?'含底图':'',data.marks.length+' 条标记',data.messages.length+' 条对话'].filter(Boolean).join(' · ')
  }
  async function state(){
    const r=await fetch('/state',{headers,cache:'no-store',credentials:'omit',redirect:'error'})
    if(!r.ok) throw Error('本机连接已过期，请重新打开当前链接。')
    return r.json()
  }
  /* model-ui */
  // Closing the sheet must not hide a pending hand-off. Poll only the
  // receipt; never retry a submission, even if the POST response is lost.
  let generation=0, poll
  function monitor(row,info){
    clearTimeout(poll)
    const current=++generation
    const labels={waiting:'交给 Codex',offline:'交给 Codex',saved:'已提交',verified:'等待读图',read:'已读图'}
    if(info.models)results.update(info)
    const label=info.phase==='read' && results.ready(info.ticket)?'模型已返回':labels[info.phase]
    submit.textContent=label
    submit.title=label==='模型已返回'?'查看本次提交的返回模型':tips[info.phase]
    if(row?.isConnected && dialog.open && !row.querySelector('button'))
      row.textContent=tips[info.phase]+(info.ticket?'  编号 '+info.ticket.slice(0,8):'')
    if(info.phase==='read' && row?.isConnected)results.offer(row,info.ticket)
    if(!['saved','verified','read'].includes(info.phase))return
    poll=setTimeout(async()=>{
      try {
        const next=await state()
        if(generation!==current)return
        if(next.ticket!==info.ticket){
          if(row?.isConnected)row.textContent='接收任务已切换。请回到当前 Codex 对话核对上一版。'
          monitor(null,next)
        }else monitor(row,next)
      } catch {
        if(generation!==current)return
        submit.textContent='查回执'
        submit.title='暂时无法查询，请点击重查。'
        if(row?.isConnected)row.textContent='无法查询回执。请先在原对话核实，避免重复提交。'
      }
    },info.phase==='read' ? (results.ready(info.ticket)?12000:2400) : 1600)
  }
  async function restore(){
    const current=generation
    try{
      const info=await state()
      if(current===generation && !submitting)monitor(null,info)
    }catch{ /* The next explicit click will show the connection error. */ }
  }
  const initial='请看这张机械草图，解释我的设计意图，找出不合理和需要确认的地方。'
  let note=initial, submitting=false
  async function prepare(){
    if(busy||submitting||!active)return
    modal('交给 Codex · '+names[active])
    const hint=element('p','正在检查本机接收状态…',content,'receipt')
    const info=await state()
    if(!hint.isConnected || !dialog.open)return
    monitor(hint,info)
    if(info.phase!=='waiting'){
      if(info.ticket)$('#caption').textContent='提交进度'
      return
    }
    const s=states[active]
    if(!s.doc){hint.textContent='当前画布是空的。先画一笔或载入示例。';return}
    const draft=JSON.parse(jsonText())
    const image=await s.api.exportPNG()
    if(!hint.isConnected || !dialog.open)return
    hint.textContent=counts(draft)
    const img=element('img','',content,'preview')
    img.src=image
    img.alt='本次提交的画布预览'
    element('p','只提交当前画布的 PNG、可编辑草稿和下面的问题。草稿含底图及画布内记录，确认后当前 CAE 对话可读取。',content,'warning')
    const input=element('textarea')
    input.maxLength=1600
    input.setAttribute('aria-label','希望 Codex 帮你做什么')
    input.placeholder='希望我帮你看什么？例如检查四片挡板能否同步升降。'
    input.value=note
    input.oninput=()=>{note=input.value}
    const row=element('div','',content,'row')
    button('返回修改',()=>dialog.close(),row)
    button('确认提交',async()=>{
      const question=input.value.trim()
      if(!question){ input.focus(); throw Error('请写下你的问题。') }
      if(JSON.stringify(s.api.getDraft())!==JSON.stringify(draft.data))throw Error('内容已改变，请重新预览。')
      submitting=true
      submit.textContent='提交中…'
      hint.textContent='正在保存这一版，请勿重复提交。'
      issue.textContent=''
      try{
        const r=await fetch('/submit',{method:'POST',headers:{...headers,'Content-Type':'application/json'},
          body:JSON.stringify({ticket:info.ticket,draft,png:image,question}),credentials:'omit',redirect:'error'})
        if(r.status===409)throw Error('这个接收任务已经关闭或提交过了，请重新查看状态。')
        if(r.status===413)throw Error('草图过大，请缩小底图后重试。')
        if(!r.ok)throw Error('本机未能保存草图，请检查草稿。')
        const ack=await r.json()
        note=initial
        if(!row.isConnected || !dialog.open){monitor(null,ack);return}
        modal('已提交 · '+names[draft.mode])
        monitor(element('p','',content,'receipt'),ack)
        element('p','可以继续修改。刚提交的版本不会被后续编辑覆盖。')
        button('继续画图',()=>dialog.close(),content,'accent')
      }catch(e){
        submit.textContent='查回执'
        hint.textContent='请核实提交状态，当前草稿已保留。'
        if(!row.isConnected || !dialog.open)notice('请点「查回执」核实提交状态。')
        throw e
      }finally{submitting=false}
    },row,'accent')
  }
  submit.onclick=()=>prepare().catch(error)
  window.addEventListener('pageshow',restore)
  window.addEventListener('focus',()=>{if(!dialog.open)restore()})
})()
