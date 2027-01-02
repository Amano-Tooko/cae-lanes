// Android only. Use the existing native loopback bridge. No Quest URL or token in JS.
window.pocketTasks=(()=>{
  const id=x=>typeof x==='string'&&/^[0-9a-f]{32}$/.test(x)
  const language=(zh,en)=>document.documentElement.lang==='en'?en:zh
  const labels={
    queued:['排队中','Queued'], running:['运行中','Running'], completed:['已完成','Completed'],
    failed:['未通过','Failed'], unknown:['状态待核实','Unknown'], unverified:['无法核验','Unverified'],
    pending:['待处理','Pending'], passed:['通过','Passed'], submit:['提交','Submit'],
    solve:['求解','Solve'],verify:['复核','Verify'],
    'not-converged':['网格未收敛，仅供诊断','Mesh unconverged · diagnostic only'],
    'check-failed':['数值检查未通过','Numerical checks failed'],
    'insufficient-evidence':['参考不适用或证据不足','Reference unavailable or evidence insufficient'],
    'solver-failed':['求解失败，请检查工作站日志','Solver failed. Check workstation logs.'],
    'approval-required':['需要电脑端审批','Approval required on the workstation'],
    'request-conflict':['提交编号冲突','Request conflict'],
    'invalid-request':['工况不符合接口要求','Unsupported inputs'],
    'not-found':['未找到原任务','Original job not found'],
    'integrity-error':['回执或原始数据不一致','Receipt or field mismatch'],
    'unavailable':['工作站不可用，已保留原任务','Station unavailable. Original job retained.'],
    'forbidden':['原配对失效或版本已变更','Pairing or revision has changed'],
    'dispatch-unknown':['派发待核实，仅查询原任务','Dispatch uncertain. Check the original job.'],
    'not-ready':['尚未生成报告','Report pending'],
    'request-uncertain':['未确认是否提交，请只查询原任务','Submission uncertain. Check the original job.'],
    'timeout':['工作站超时','Workstation timeout'], 'job-changed':['任务已变更','Job changed'],
    'cancelled':['已取消','Cancelled'], 'interrupted':['任务中断','Job interrupted'],
    'missing-result':['缺少结果','Missing results'], 'dispatch-failed':['派发失败','Dispatch failed'],
    'invalid-result':['结果格式不符','Invalid result'], 'job-failed':['任务失败','Job failed'],
    'verification-failed':['复核失败','Verification failed'], 'service-unavailable':['服务不可用','Service unavailable']
  }
  const label=code=>language(...(labels[code]||labels.unverified))
  const tr=(node,zh,en)=>{node.textContent=language(zh,en)}
  const cap=()=>binding?.options.pocketQuest
  const scope=()=>cap()?.available&&id(cap().scope)?cap().scope:null
  const projectKey=q=>({projectId:q.project,revision:q.version})
  const timers=new Map()
  const active=()=>book?.projects?.flatMap(p=>p.jobs.filter(j=>j.questV1&&j.scope===scope()).map(j=>[p,j]))||[]
  function valid(p,j){
    const q=j.req
    return j.scope===scope()&&q.project===p.id&&j.version===p.version&&q.version===p.version&&
      q.refine===(p.refine||0)&&same(q.p,p.design)&&q.load.kind===p.load&&
      (p!==project||same(q.p,read())&&same(q.load,loadSpec()))
  }
  function send(){
    if(!scope()||!project||!ready||worker||!saving||blocked()||!$form.reportValidity())return
    const p=read()
    try{validate(p)}catch(e){$('error').textContent=e.message;return}
    const previous=project.jobs.find(j=>j.questV1&&j.version===project.version)
    if(previous){
      showTab('history')
      if(previous.scope===scope()&&!previous.verified)poll(project,previous)
      return
    }
    if(project.jobs.some(j=>pending(j)&&j.version===project.version&&j.mode!=='codex'))return
    const req={id:uid(),mode:'quest',project:project.id,version:project.version,refine:project.refine,p,load:loadSpec()}
    const j={questV1:true,scope:scope(),mode:'quest',version:req.version,req,title:'Quest · CalculiX',state:'运行中'}
    project.jobs.unshift(j)
    // Do not dispatch until the request ID and version are durable.
    if(!persist(true)){
      project.jobs.shift()
      $('storage').hidden=false
      tr($('storage'),'无法保存任务编号，未提交。','Unable to save the request ID. Nothing was sent.')
      return
    }
    inflight=true;comparison=null
    poll(project,j,true)
    showTab('history')
  }
  async function rpc(op,payload){
    const r=await nativeRequest('/quest',{op,payload})
    if(!r.ok)throw Error(r.status===403?'revoked':'unavailable')
    const data=await r.json()
    if(data.v!==1||data.ok!==true)throw Error(data.error||'integrity-error')
    return data
  }
  function verifyReceipt(q,j,d){
    if(!id(d.jobId)||d.caseId!=='plate-hole'||d.projectId!==q.project||d.revision!==q.version||
       d.requestId!==q.id||j.jobId&&j.jobId!==d.jobId||!Array.isArray(d.steps)||
       d.steps.map(x=>x.id).join(',')!=='submit,solve,verify'||(j.resultRef&&j.resultRef!==d.resultRef))
      throw Error('integrity-error')
  }
  function attach(p,j,d){
    const q=j.req,c=d.report
    if(!c||!same(q.p,c.plate)||(c.refine??0)!==q.refine||c.tolerance!==.003||
       c.passed!==(d.verdict==='passed')||!c.checks||c.levels.length!==4||
       !c.levels.every(({arc,nodes,elements,ccx},i)=>{
         const expected=grid(q.p,levels[i],q.refine,true)
         return arc===levels[i]&&nodes===expected.nn&&elements===expected.ne&&
            Number.isFinite(ccx.kt_gross)&&ccx.kt_gross>0&&Number.isFinite(ccx.crown_s11_MPa)
       }))throw Error('integrity-error')
    const required=['mesh','ccx_equilibrium','ccx_converged','ccx_finite_width','ccx_edge_strain']
    if(!required.every(k=>Object.hasOwn(c.checks,k))||c.passed&&
      (!Object.values(c.checks).every(v=>v===true)||d.steps.some(s=>s.state!=='completed')))throw Error('integrity-error')
    const receipt={job:d.jobId,source:'quest',report:c}
    const r=p.records.find(r=>r.version===q.version)
    const compared=r?checkedReport(receipt,r):null
    const last=c.levels.at(-1).ccx
    j.info='CalculiX · S11 '+last.crown_s11_MPa.toFixed(4)+' MPa · Kt '+last.kt_gross.toFixed(5)
    j.verified=receipt
    j.details={kt:last.kt_gross,s11:last.crown_s11_MPa,checks:c.checks,job:d.jobId}
    j.state=compared?(compared.accepted?'通过':compared.failed?'未通过':'仅诊断'):
      c.passed?'独立复核通过':Object.values(c.checks).includes(false)?'独立复核未通过':'仅诊断'
    if(project===p&&audit?.complete&&p.jobs.find(k=>k.mode!=='codex'&&k.version===q.version)===j)comparison=compared
  }
  async function poll(p,j,send=false){
    const q=j.req
    if(!valid(p,j)||j.verified||checking.has(q.id)||document.hidden&&!send)return
    // A connection check refreshes the options object, but preserves a live scope.
    const current=()=>valid(p,j)
    clearTimeout(timers.get(q.id));timers.delete(q.id)
    checking.add(q.id)
    let delay=2600
    try{
      const key=projectKey(q)
      let d
      if(send){
        d=await rpc('submit',{...key,requestId:q.id,caseId:'plate-hole',params:{
          p:q.p,refine:q.refine,load:{kind:q.load.kind,value:q.load.value}}})
      }else{
        let jobId=j.jobId
        if(!jobId){
          const list=await rpc('list',key)
          if(!current())return
          const known=list.jobs.find(t=>t.requestId===q.id)
          if(!known)throw Error('request-uncertain')
          verifyReceipt(q,j,known)
          jobId=known.jobId
        }
        d=await rpc('get',{...key,jobId})
        if(d.jobId!==jobId)throw Error('integrity-error')
      }
      if(!current())return
      verifyReceipt(q,j,d)
      j.jobId=d.jobId;j.steps=d.steps;j.execution=d.state;j.verdict=d.verdict;j.reason=d.reason
      j.resultRef=d.resultRef;j.problem=null
      j.state='运行中'
      if(d.state==='completed'){
        if(!id(d.resultRef))throw Error('integrity-error')
        const returned=await rpc('result',{...key,jobId:d.jobId,resultRef:d.resultRef})
        if(!current())return
        verifyReceipt(q,j,returned)
        if(returned.state!=='completed'||returned.verdict!==d.verdict||returned.reason!==d.reason)
          throw Error('integrity-error')
        attach(p,j,returned)
      }else if(d.state==='failed')j.state='失败'
      else if(d.state==='unknown')j.state='待核实'
    }catch(e){
      if(!current())return
      if(e.message==='revoked'){
        j.problem='forbidden';j.state='待核实'
        persist(true)
        window.dispatchEvent(new Event('pocket-pair-ended'))
        return
      }
      j.problem=Object.hasOwn(labels,e.message)?e.message:'unavailable'
      j.state=['unavailable','not-ready'].includes(j.problem)?'连接中断':'待核实'
      delay=8000
    }finally{
      checking.delete(q.id)
      if(current()){
        if(project===p){
          inflight=p.jobs.some(x=>pending(x)&&x.version===p.version&&x.mode!=='codex')
          jobs();refresh()
          if(j.verified&&!fields.length)mobileSummary()
        }
        persist(true);render()
        if(pending(j)&&!document.hidden)timers.set(q.id,setTimeout(()=>poll(p,j),delay))
      }
    }
  }
  function card(container,p,j){
    const box=add(container,'article','')
    box.className='questCard';box.setAttribute('translate','no')
    const q=j.req,here=valid(p,j)
    add(box,'small','Quest   /   '+p.name+'   ·   V'+q.version)
    const title=add(box,'div','')
    add(title,'b',language('中心开孔板','Central hole')+' · '+q.load.value+' '+q.load.unit)
    const tag=add(title,'strong',here?label(j.execution||(j.problem?'unknown':'queued')):language('已归档','Archived'))
    tag.className=j.execution==='failed'?'warn':''
    if(j.jobId)add(box,'code',j.jobId)
    const list=add(box,'ol','')
    for(const name of ['submit','solve','verify']){
      const state=j.steps?.find(s=>s.id===name)?.state||'pending'
      const step=add(list,'li',label(name))
      step.dataset.state=state
      add(step,'span',label(state))
    }
    const verdict=j.verified?j.verdict:j.problem||j.execution==='failed'||j.execution==='unknown'?'unverified':'pending'
    const line=add(box,'p',language('数值验收 · ','Numerical checks · ')+label(verdict))
    line.className=verdict==='passed'?'good':verdict==='pending'?'':'warn'
    if(j.problem||j.reason)add(box,'p',label(j.problem||j.reason)).className='warn'
    if(j.verified){
      const local=p.records.find(r=>r.version===q.version)
      if(local){
        let state='unverified'
        try{
          const check=checkedReport(j.verified,local)
          state=check.accepted?'passed':check.failed?'failed':'unverified'
        }catch{}
        add(box,'p',language('与本机对照 · ','Local comparison · ')+label(state)).className=state==='passed'?'good':'warn'
      }
      add(box,'b',j.info)
      const failures={ccx_equilibrium:['反力或约束','Balance or constraints'],ccx_edge_strain:['孔边应变','Edge strain'],
        ccx_converged:['收敛','Convergence'],ccx_wide_kirsch:['宽板参考','Wide plate'],ccx_finite_width:['有限板宽','Finite width'],mesh:['网格','Mesh']}
      for(const [k,value] of Object.entries(j.details.checks))if(value!==true&&failures[k])
        add(box,'small',language(...failures[k])+' · '+(value===null?language('不适用','Not applicable'):label('failed'))).className='warn'
      if(here){
        const hasLocal=p.records.some(r=>r.version===q.version)
        add(box,'button',hasLocal?language('回到工程结果','Open project results'):language('回到工程并算本机云图','Solve locally & compare'),()=>{
          $('questDesk').close()
          if(!valid(p,j))return
          if(project!==p){persist();switchProject(p)}
          if(!valid(p,j)||blocked())return
          if(!hasLocal&&!worker)submit(null)
          else showTab('view')
        })
      }
    }else if(here&&j.execution!=='failed'){
      const b=add(box,'button',language('找回原任务','Retrieve original job'),()=>poll(p,j))
      b.disabled=checking.has(q.id)
    }
    if(!here)add(box,'p',language('配对或工程版本已变更，不能回填。新配对请使用新版本或新工程。','Pairing or revision changed. Use a new revision or project to submit again.'))
    else if(j.state==='连接中断'||j.problem==='request-uncertain')
      add(box,'small',language('请重连原电脑，只查询，不重提。','Reconnect to the original computer. Retrieval never resubmits.'))
  }
  function render(){
    const desk=$('questDesk')
    if(!desk?.open)return
    const cards=$('questList')
    cards.replaceChildren()
    const rows=active()
    if(!rows.length)add(cards,'p',language('暂无任务。可从中心开孔板设计页提交。','No jobs yet. Submit from a plate design.'))
    for(const [p,j] of rows)card(cards,p,j)
  }
  function recover(){
    for(const [p,j] of active())if(!j.verified&&j.execution!=='failed'&&valid(p,j))poll(p,j)
    render()
  }
  function connection(busy){
    $('questHub').hidden=$('questHistory').hidden=!scope()
    $('questOpen').disabled=busy
    if(!scope()){
      for(const timer of timers.values())clearTimeout(timer)
      timers.clear()
      $('questDesk').close()
      $('questList').replaceChildren()
    }
    if(project){
      inflight=project.jobs.some(j=>pending(j)&&j.version===project.version&&j.mode!=='codex'&&(!j.questV1||valid(project,j)))
      jobs()
    }
  }
  function install(){
    $('station').insertAdjacentHTML('afterend',`
      <section id="questHub" hidden>
        <small>QUEST　/　CALCULIX</small>
        <h3>工作站任务</h3>
        <p>中心开孔板 · 断线后重连原电脑。解除配对将失去取回权限。</p>
        <div class="run"><button id="questOpen">任务中心</button><button id="questPlate">新建开孔板</button></div>
      </section>`)
    $('progress').insertAdjacentHTML('afterend','<button id="questHistory" hidden>Quest 任务中心</button>')
    document.body.insertAdjacentHTML('beforeend',`
      <dialog id="questDesk" aria-labelledby="questTitle">
        <div class="head"><h2 id="questTitle">Quest 任务中心</h2><button id="questClose">返回</button></div>
        <p>仅显示本次配对的任务。求解完成后单独检查数值与收敛。</p>
        <div id="questList"></div>
        <button id="questQuery">刷新进度</button>
      </dialog>`)
    $('questHistory').onclick=$('questOpen').onclick=()=>{
      if(!scope())return
      $('questDesk').showModal()
      recover()
    }
    $('questQuery').onclick=recover
    $('questClose').onclick=()=>$('questDesk').close()
    $('questPlate').onclick=()=>{$('sample').click();showTab('design')}
    window.addEventListener('pocket-language',()=>{
      if(project&&tab==='history')jobs()
      render()
    })
    document.addEventListener('visibilitychange',()=>{if(!document.hidden&&scope())recover()})
  }
  return {install,card,poll,send,connection,recover}
})()
