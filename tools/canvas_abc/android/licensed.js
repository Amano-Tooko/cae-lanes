// Android v2 only. The station owns the catalog and the journal; no deck in this UI.
const licensed=(()=>{
  const L=(zh,en)=>document.documentElement.lang==='en'?en:zh
  const state={
    approval:['等待电脑批准','PC approval pending'],running:['正在执行','Running'],
    completed:['执行结束','Finished'],failed:['任务失败','Failed'],passed:['通过','Passed'],
    complete:['完整','Complete'],unchecked:['未核验','Unchecked'],invalid:['无效','Invalid'],
    license:['授权不可用','License unavailable'],truncated:['日志截断','Incomplete solver log'],
    stale:['旧产物','Stale output'],round:['结果批次不符','Wrong run'],missing:['缺少输出','Missing output'],
    interrupted:['工作站中断，未重提','Interrupted, no resubmit'],numerical:['仅诊断','Diagnostic only'],
    expired:['审批过期','Approval expired'],denied:['电脑拒绝','Rejected'],timeout:['超时','Timeout'],
    fatal:['致命日志','Fatal solver log'],status:['原生结束状态未通过','Native completion unconfirmed'],
    process:['求解器异常退出','Solver exit failure'],shape:['数据不完整','Malformed field'],
    compile:['接口编译失败','Adapter compile failed'],prepare:['模型生成失败','Study creation failed'],
    extract:['结果读取失败','Extraction failed'],changed:['结果已变化','Output changed']
  }
  let desk,epoch=0,timer,connection
  const native=()=>connection?.options.sol101==='native-axial'
  const heading=()=>native()?L('授权静力 · 工作站','Licensed statics · PC'):'MSC Nastran · SOL 101'
  const step=j=>j.settings?.steps?L('静力 × ','Static × ')+j.settings.steps:j.engine==='comsol'?'Stationary':j.engine==='abaqus'?'Static · 1':'SUBCASE 1'
  const samples=j=>j.engine==='comsol'?L(' 采样点',' probes'):j.engine==='abaqus'?L(' 节点',' nodes'):' GRID'
  // A single live binding only. The station revalidates the original job on every hit.
  let cacheKey='',parts=new Map()
  function invalidate(){cacheKey='';parts.clear()}
  function sync(link,busy){
    if(link!==connection||busy){
      invalidate();connection=link
      if(desk?.open)desk.close()
      epoch++
    }
    $('mscOpen').textContent=heading()
    $('mscOpen').hidden=busy||!link?.options.sol101
  }
  function install(){
    desk=document.createElement('dialog')
    desk.id='mscDesk'
    desk.translate=false
    desk.style.cssText='width:min(94vw,480px);max-height:88dvh;overflow:auto;box-sizing:border-box;border:1px solid #679994;border-radius:20px;padding:16px;color:#123d42;background:#f5faf9'
    document.body.append(desk)
    $('mscOpen').onclick=()=>{
      if(!connection?.options.sol101)return
      desk.showModal()
      call('list')
    }
    desk.onclose=()=>{clearTimeout(timer);epoch++;desk.replaceChildren()}
  }
  const text=v=>state[v]?L(...state[v]):v
  const ref=j=>({requestId:j.requestId,caseId:j.caseId,projectId:j.projectId,revision:j.revision,digest:j.digest})
  function line(value,tag='p'){
    const el=document.createElement(tag)
    el.textContent=value
    el.style.cssText='display:block;overflow-wrap:anywhere;margin:8px 0;font-size:15px;line-height:1.45'
    desk.append(el)
    return el
  }
  function button(name,act,primary=false){
    const b=line(name,'button')
    b.style.cssText='width:100%;min-height:46px;margin:6px 0;white-space:normal;overflow-wrap:anywhere;font-size:15px'
    if(primary)b.className='primary'
    b.onclick=act
    return b
  }
  function header(){
    desk.replaceChildren()
    desk.scrollTop=0
    button(L('返回工作站','Back to station'),()=>desk.close())
    line(heading(),'strong')
    const tag=line(native()?L('仅限登记工况 · 每次由电脑批准','Registered studies · PC approval per run'):
      L('授权环境待核验 · 电脑批准后运行','Installation unverified · PC approval required'),'strong')
    tag.style.color='#984000'
  }
  const four=c=>c.projectId==='four-blocks'
  const partLabels=c=>four(c)?['AL','AT','BL','BT']:['LOW','UP']
  const title=c=>c.caseId==='mixed'?L('梁壳诊断','Mixed diagnostic'):c.caseId==='shell'?L('离散壳静力','Discrete shell'):c.caseId==='study'?L('新建研究','New study'):c.caseId==='registered'?L('装配诊断','Assembly study'):c.projectId==='rib-panel'?(c.revision===5?'FEM · ':c.revision===4?'CAE · ':c.revision===3?'FRAME · ':c.revision===2?'A+B · ':'RIB · ')+c.caseId:c.projectId==='review-only'?L('只读工程','Review only'):four(c)?'Abaqus · '+c.caseId:c.joint?'Abaqus · '+c.joint+' · '+c.um+' μm':(c.engine==='comsol'?'COMSOL · Solid':c.engine==='abaqus'?'Abaqus/Standard':c.projectId)+' v'+c.revision+' · '+c.force+' N'
  function editor(cases){
    const state={faces:new Set(),joint:'contact',um:-2}
    function render(){
      header()
      line(L('双件连接 · Abaqus 2022','Joint · Abaqus 2022'),'strong')
      line(L('选择上下两接触面 · 底部固定，顶部仅沿 Z 滑动','Pick both interface faces · fixed base, head guided along Z'))
      const info=document.createElement('details')
      const heading=document.createElement('summary')
      heading.textContent=L('实例与版本 · v1','Instances · v1')
      info.append(heading)
      for(const [id,item] of Object.entries(cases[0].instances)){
        const p=document.createElement('p')
        p.textContent=id+' · '+item.part+' · XYZ '+item.transform[0].join(', ')+' mm'
        info.append(p)
      }
      desk.append(info)
      for(const name of ['UP.LOW','LOW.HIGH']){
        const upper=name==='UP.LOW',active=state.faces.has(name)
        const b=line((active?'✓ ':'')+name+(upper?'  ↓':'  ↑'),'button')
        b.style.cssText='width:100%;height:54px;margin:2px 0;background:#e2edef;border:1px solid #90b2ba;border-'+(upper?'bottom':'top')+':6px solid '+(active?'#ec812c':'#718e9a')
        b.setAttribute('aria-pressed',String(active))
        b.onclick=()=>{active?state.faces.delete(name):state.faces.add(name);render()}
      }
      function choose(key,values){
        const row=line('')
        row.style.display='flex'
        for(const [value,label] of values){
          const b=document.createElement('button')
          b.textContent=label;b.className=state[key]===value?'primary':''
          b.style.cssText='flex:1;min-height:44px;padding:4px'
          b.onclick=()=>{state[key]=value;render()}
          row.appendChild(b)
        }
      }
      choose('joint',[['contact',L('无摩擦 · 可分离','Frictionless')],['tie',L('绑定','Tie')]])
      choose('um',[-2,-4,2].map(x=>[x,x+' μm']))
      const selected=cases.find(c=>c.joint===state.joint&&c.um===state.um)
      line(L('变更预览 · 无连接 → ','Preview · none → ')+state.joint+' · Uz 0 → '+state.um/1000+' mm')
      if(state.faces.size===2&&selected){
        button(L('请求电脑批准','Request approval'),()=>call('submit',{...selected,requestId:uid()}),true)
      }else line(L('还需选面','Select both faces'))
      button(L('取消','Cancel'),()=>call('list'))
    }
    render()
  }
  function catalog(d){
    if(d.mode!==connection.options.sol101)throw Error()
    line(L('电脑预登记 · 单位 mm、N、MPa','Registered on PC · mm, N, MPa'),'strong')
    const active=d.jobs.some(v=>['approval','running'].includes(v.state))
    const joints=d.cases.filter(c=>c.joint&&!four(c))
    if(!active&&d.geometry&&d.draft.library)button(L('零件与装配','Parts and assembly'),()=>generalPane(desk,L,d,()=>call('list'),
      (...args)=>generalTransfer(nativeRequest,d.geometry,...args),
      (s,h)=>prepare(d.geometry,s,h)),true)
    const source=d.cases.find(c=>c.projectId==='review-only')
    if(!active&&source)button(title(source)+' · '+source.digest.slice(0,10),()=>call('submit',{...source,requestId:uid()}))
    if(!active&&d.model)button(L('多实例装配','Assembly'),()=>assemblyPane({root:desk,L,model:d.model,back:()=>call('list'),
      send:(side,joint,um,faces)=>{
        const c=d.cases.find(x=>four(x)&&x.side===side&&x.joint===joint&&x.um===um)
        if(c)call('submit',{...c,faces,mesh:d.model.revision,requestId:uid()})
      }}),true)
    if(!active&&joints.length){
      button(L('Abaqus · 编辑连接','Abaqus · Edit joint'),()=>editor(joints),true)
      line(L('COMSOL / Nastran 不支持此连接编辑','Joint editor unavailable for COMSOL / Nastran'))
    }
    if(!active)for(const c of d.cases.filter(c=>!c.joint&&c!==source))button(title(c),()=>{
      header()
      line(title(c),'strong')
      line('60 × 20 × 10 mm · E 200000 MPa · ν 0')
      line(L('左端固定，右端 X 向均布合力','Left fixed, total X load on right'))
      line(c.nodes+samples(c)+' · '+(c.engine==='comsol'?'3D':c.engine==='abaqus'?'C3D8':'CHEXA')+' · SHA256 '+c.digest.slice(0,12))
      button(L('请求电脑批准','Request approval'),()=>call('submit',{...c,requestId:uid()}),true)
      button(L('取消','Cancel'),()=>call('list'))
    })
    line(L('本设备任务 · 断线后点原单查询','Device jobs · reopen after disconnect'),'strong')
    for(const j of d.jobs){
      const info=runLabels(j,L)
      const label=['mixed','shell'].includes(j.caseId)?shellStatus({...j,fromHistory:true}):info.ready?[info.done,info.complete,info.warnings,info.diagnosis].join(' · '):text(j.state)
      const open=button(title(j)+' · '+label+' · '+new Date(j.created*1000).toLocaleString(),()=>call('get',{...j,fromHistory:true}))
      if(info.ready){
        open.style.cssText+=';height:auto;text-align:left;display:block;padding:10px 12px'
        open.replaceChildren()
        const head=document.createElement('strong')
        head.textContent=info.done+' · '+info.complete
        const sub=document.createElement('div')
        sub.textContent=info.warnings+'   /   '+info.diagnosis
        sub.style.cssText='margin:5px 0;color:'+(info.blocked?'#9e3721':'#245761')
        const meta=document.createElement('small')
        meta.textContent=title(j)+' · '+new Date(j.created*1000).toLocaleString()
        open.append(head,sub,meta)
      }
    }
    if(!d.jobs.length)line(L('未找到本设备任务','No jobs for this device'))
    button(L('刷新列表','Refresh list'),()=>call('list'))
  }
  async function review(j){
    const n=++epoch
    header()
    const label=line(L('正在核对本轮网格…','Checking this mesh…'),'strong')
    const progress=document.createElement('progress')
    progress.style.cssText='width:100%;accent-color:#00756b'
    desk.append(progress)
    button(L('任务列表','Job list'),()=>call('list'))
    const snapshot=j.snapshotV1
    const id=JSON.stringify([j.jobId,j.requestId,j.digest,j.proof,j.revision,snapshot])
    if(cacheKey!==id){invalidate();cacheKey=id}
    const codec=typeof DecompressionStream==='function'?'gzip':'raw'
    const current=()=>n===epoch&&desk.open&&id===cacheKey
    const sha=async data=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),x=>x.toString(16).padStart(2,'0')).join('')
    let model
    async function fetchField(part,onProgress){
      const pieces=[]
      const expected=snapshot&&(part?model.hashes[part-1]:snapshot)
      const cached=snapshot&&parts.get(part)
      let total=1
      try{
        for(let chunk=0;chunk<total;chunk++){
          if(!current())throw Error()
          const res=await nativeRequest('/sol101',{...ref(j),op:'field',part,chunk,
            ...(snapshot?{snapshot,codec,probe:!!cached}:{})})
          const f=await res.json()
          if(!res.ok||!current()||f.jobId!==j.jobId||f.digest!==j.digest||f.part!==part||f.chunk!==chunk||
            !Number.isInteger(f.total)||f.total<1||f.total>250||chunk&&total!==f.total)throw Error()
          if(snapshot&&(f.snapshot!==snapshot||f.requestId!==j.requestId||f.inp!==j.proof||f.checksum!==expected||
            f.probe!==!!cached||f.codec!==(part?'raw':codec)))throw Error()
          if(cached)break
          total=f.total
          if(onProgress)onProgress(chunk+1,total)
          else{
            progress.max=total;progress.value=chunk+1
            label.textContent=L('载入网格 ','Loading mesh ')+(chunk+1)+' / '+total
          }
          const raw=atob(f.payload),bytes=new Uint8Array(raw.length)
          for(let i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)
          pieces.push(bytes)
        }
        let data=cached
        if(!data){
          const blob=new Blob(pieces)
          data=await (snapshot&&!part&&codec==='gzip'?new Response(blob.stream().pipeThrough(new DecompressionStream('gzip'))):blob).arrayBuffer()
        }
        if(snapshot){
          if(data.byteLength>12*1024*1024||await sha(data)!==expected||!current())throw Error()
          if(!cached){
            // Keep the mesh and up to three recently requested fields, never a full history.
            if(parts.size>=4)parts.delete([...parts.keys()].find(k=>k!==0))
            parts.set(part,data)
          }
        }
        return data
      }catch(e){if(current())parts.delete(part);throw e}
    }
    const back=()=>call('list')
    try{
      const bytes=await fetchField(0)
      if(!current())return
      model=JSON.parse(new TextDecoder().decode(bytes))
      if(model.registered){
        if(!runLabels(j,L).ready||model.sourceJob!==j.jobId||model.inp!==j.summary.inp)throw Error()
        if(epoch===n&&desk.open)reviewStudio({initial:model,root:desk,L,fetchField,back,run:j})
        return
      }
      if(epoch===n&&desk.open)assemblyPane({model,root:desk,L,fetchField,back,rebuilt:j.revision===4})
    }catch{if(current()){invalidate();header();line(L('读取失败 · 未显示旧结果','Read failed · previous view cleared'));button(L('重试','Retry'),()=>call('get',j),true);button(L('任务列表','Job list'),back)}}
  }
  async function prepare(geometry,settings,parent){
    const n=++epoch,requestId=uid()
    header()
    line(L('等待工作站','Waiting for PC'))
    try{
      const r=await nativeRequest('/sol101',{op:'prepare',requestId,geometry,settings,parent})
      if(n!==epoch||!desk.open)return
      if(r.status===422){
        header()
        line(L('属性或范围无效，检查材料、种子和选择后重新划分。','Invalid parameters. Check materials, seeds and selections.'))
        button(L('任务列表','Job list'),()=>call('list'));return
      }
      const j=await r.json()
      if(n!==epoch||!desk.open)return
      if(!r.ok||j.requestId!==requestId||j.projectId!=='rib-panel'||j.geometry!==geometry)throw Error()
      header();detail(j)
    }catch{
      if(n===epoch){line(L('状态未知，未重提','Unknown, not resubmitted'));button(L('查找原任务','Look up jobs'),()=>call('list'))}
    }
  }
  const fmt29=v=>Number(v.toPrecision(6))
  const tuple29=v=>v.map(fmt29).join(', ')
  function shellStatus(j){
    if(j.state==='failed')return j.exitCode===0&&j.phase==='read'?L('结果读取失败','Readback failed'):L('任务失败','Job failed')
    if(j.state!=='completed')return text(j.state)
    const r=j.summary
    if(j.exitCode!==0||j.artifacts!=='complete'||!r||r.inp!==j.proof)return L('结果未核实','Unverified results')
    if(j.phase==='recovered'&&j.originalState==='failed'&&r.recovered===true)
      return L('原单恢复 · 首次读取失败','Recovered · first read failed')
    if(j.phase==='done'&&!r.recovered&&!j.originalState)return j.fromHistory?L('已完成 · 原单查回','Completed · reopened'):L('结果读取成功','Results available')
    return L('来源未核实','Origin unverified')
  }
  function shellDetail(j){
    line(title(j)+' · '+shellStatus(j),'strong')
    line(j.jobId.slice(0,10)+' · INP '+j.proof.slice(0,14))
    const r=j.summary
    if(j.state==='completed'&&j.exitCode===0&&j.artifacts==='complete'&&r&&r.inp===j.proof&&
       ((j.phase==='done'&&!r.recovered&&!j.originalState)||(j.phase==='recovered'&&j.originalState==='failed'&&r.recovered===true))){
      if(!Array.isArray(r.sections)||!r.sections.length)throw Error()
      line(L('已输出截面点','Recorded section points')+' · '+r.sections.map(([n,t])=>'SP'+n+' '+t).join(' / '))
      line(L('仅外表面 · 无层间数据','Outer surfaces only · no interlaminar data'))
      line(r.step+' · '+r.instance+' · '+r.cells+' S3 · '+r.warnings+L(' 条警告',' warnings'))
      line(L('加载点 ','Tip ')+r.tip+' · U (mm) '+tuple29(r.u))
      for(const k of ['S','E']){
        const [v,e,ip,n,layer]=r.peaks[k]
        line(k+'11 '+L('绝对峰值处 ','at |peak| ')+fmt29(v)+(k==='S'?' MPa':' mm/mm')+' · E'+e+' IP'+ip+' SP'+n+' · '+layer)
      }
      line('ΣRF (N) '+tuple29(r.rf)+' · ΣM₀ (N mm) '+tuple29(r.moment))
      line((r.balanced?L('平衡通过','Balanced'):L('平衡未通过','Unbalanced'))+' · ΔF '+fmt29(r.forceError)+' N · ΔM '+fmt29(r.momentError)+' N mm')
      line(L('单档网格 · 收敛未验证 · 仅诊断','One mesh · convergence unverified · diagnostic only'))
      button(L('查看节点与截面点','Nodes & section points'),()=>call('field',j),true)
    }else if(j.reason)line(text(j.reason))
    button(L('查询原单','Refresh job'),()=>call('get',j))
    button(L('任务列表','Job list'),()=>call('list'))
  }
  function shellFields(j,f){
    if(f.sourceJob!==j.jobId||f.inp!==j.proof||f.step!==j.summary.step||f.instance!==j.summary.instance)throw Error()
    line(shellStatus(j)+' · '+f.step+' · '+f.instance+' · '+j.jobId.slice(0,10),'strong')
    button(L('返回摘要','Summary'),()=>call('get',j))
    for(const [k,unit] of [['U','mm'],['RF','N'],['RM','N mm'],['S','MPa'],['E','mm/mm']]){
      const entries=f.fields[k],element=!!f.components[k]
      line((element?f.components[k].join(' / '):k+' XYZ')+' · '+unit)
      const pick=line('','select'),value=line('')
      pick.style.cssText='width:100%;min-height:44px'
      for(const r of entries)pick.add(new Option(element?'E'+r[0]+' IP'+r[1]+' SP'+r[2]+' '+r[3]:'N'+r[0]))
      pick.onchange=()=>value.textContent=tuple29(entries[pick.selectedIndex].at(-1))
      pick.selectedIndex=entries.findIndex(r=>element?r[0]===j.summary.peaks[k][1]&&r[2]===j.summary.peaks[k][3]:r[0]===j.summary.tip)
      if(pick.selectedIndex<0)pick.selectedIndex=0
      pick.onchange()
    }
  }
  function mixedDetail(j){
    line(title(j)+' · '+shellStatus(j),'strong')
    line(j.jobId.slice(0,10)+' · INP '+j.proof.slice(0,14))
    button(L('查询原单','Refresh job'),()=>call('get',j))
    button(L('任务列表','Job list'),()=>call('list'))
    const r=j.summary
    if(j.state!=='completed'||j.phase!=='done'||j.artifacts!=='complete'||j.exitCode!==0||!r||r.inp!==j.proof){
      if(j.reason)line(text(j.reason))
      return
    }
    line(L('质量 kg ','Mass kg ')+fmt29(r.mass)+' · '+r.warnings+L(' 条警告',' warnings'))
    line(L('单档网格 · 收敛未验证 · 仅诊断','One mesh · unverified convergence · diagnostic'))
    line(r.massOK?L('质量核对通过','Mass checked'):L('质量核对失败','Mass mismatch'))
    line(r.balanced?L('平衡通过','Balanced'):L('平衡未通过','Unbalanced'))
    button(j.mixedAtlas===1?L('云图与数值表','Contours and table'):L('节点、截面与振型','Nodes, sections and modes'),()=>call('field',j),true)
    if(r.four26)line(L('普通壳上下表面 · 复材层中 · 圆梁四点 · 箱梁 SP1 · 峰值仅计壳','Shell faces · ply midpoints · round beam 4 points · box SP1 · shell peak'))
    if(r.laminate23)line(L('壳各层中点 · 箱梁 SP1 · 峰值仅计壳','Ply midpoints · Box SP1 · Shell peak only'))
    line('Hz · '+tuple29(r.freq))
    for(const t of r.steps){
      line(t.name+' · |U|max '+fmt29(t.umax)+' mm','strong')
      line('S11 · '+fmt29(t.peak[0])+' MPa · '+t.peak[1]+' E'+t.peak[2]+' SP'+t.peak[3])
      line('ΣRF '+tuple29(t.rf)+' N · ΣM₀ '+tuple29(t.moment)+' N mm')
      line('ΔF '+fmt29(t.forceError)+' N · ΔM '+fmt29(t.momentError)+' N mm')
    }
  }
  async function verifyMixedPage(f,j,selector,index,previous){
    const hash=async text=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text))),v=>v.toString(16).padStart(2,'0')).join('')
    const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)
    if(f.pageIndex!==index||typeof f.manifest!=='string'||f.manifest.length>12000||
       typeof f.rows!=='string'||f.rows.length>26000||!hex(j.mixedHash)||
       await hash(f.manifest)!==f.manifestHash||(index===0?previous!=='':previous!==f.manifestHash))throw Error()
    const m=JSON.parse(f.manifest),[, , , , , ,total,desc,hashes]=m
    if(!Array.isArray(m)||m.length!==9||![j.jobId,j.requestId,j.digest,j.proof,j.mixedHash,selector].every((v,i)=>v===m[i])||
       !Number.isInteger(total)||total<1||total>32768||typeof desc!=='string'||desc.length>96||
       !Array.isArray(hashes)||hashes.length!==Math.ceil(total/256)||!hashes.every(hex)||
       !Number.isInteger(index)||index<0||index>=hashes.length||await hash(f.rows)!==hashes[index])throw Error()
    const rows=JSON.parse(f.rows)
    if(!Array.isArray(rows)||rows.length!==Math.min(256,total-index*256)||
       rows.some(v=>!Array.isArray(v)||v.length!==3||!/^I[1-9][0-9]*$/.test(v[0])||
          !Number.isSafeInteger(v[1])||v[1]<1||!Number.isFinite(v[2])))throw Error()
    return {rows,total,desc,stamp:f.manifestHash}
  }
  async function atlasData(j,k,active,progress){
    const hash=async bytes=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),v=>v.toString(16).padStart(2,'0')).join('')
    const parts=[]
    let previous='',size,desc,count
    for(let i=0;i<(count||1);i++){
      if(!active())throw Error()
      progress(k==='mesh'?L('网格','Mesh'):L('结果','Field'),i,count)
      const res=await nativeRequest('/sol101',{...ref(j),op:'field',jobId:j.jobId,proof:j.proof,
        mixedHash:j.mixedHash,view:k,pageIndex:i,previous})
      if(!res.ok||!active())throw Error()
      const f=await res.json()
      if(f.pageIndex!==i||typeof f.manifest!=='string'||f.manifest.length>5000||
         typeof f.payload!=='string'||f.payload.length>112000||
         (i&&f.manifestHash!==previous)||await hash(new TextEncoder().encode(f.manifest))!==f.manifestHash)throw Error()
      const m=JSON.parse(f.manifest)
      if(!Array.isArray(m)||m.length!==9||![j.jobId,j.requestId,j.digest,j.proof,j.mixedHash,k].every((v,t)=>v===m[t])||
         !Number.isInteger(m[6])||m[6]<1||m[6]>8000000||typeof m[7]!=='string'||m[7].length>96||
         !Array.isArray(m[8])||!m[8].length||m[8].length>48)throw Error()
      previous=f.manifestHash
      size=m[6];desc=m[7];count=m[8].length
      const raw=Uint8Array.from(atob(f.payload),v=>v.charCodeAt(0))
      if(await hash(raw)!==m[8][i])throw Error()
      parts.push(raw)
    }
    const stream=new Blob(parts).stream().pipeThrough(new DecompressionStream('gzip')).getReader()
    const bytes=new Uint8Array(size)
    let pos=0
    for(;;){
      const r=await stream.read()
      if(r.done)break
      if(pos+r.value.length>size){await stream.cancel();throw Error()}
      bytes.set(r.value,pos);pos+=r.value.length
    }
    if(pos!==size||!active())throw Error()
    return {data:JSON.parse(new TextDecoder().decode(bytes)),desc}
  }
  function atlasMesh(data){
    const nodes=[],cells=[],groups={node:nodes,S3:[],S4R:[],B31:[]}
    for(const [part,m] of Object.entries(data)){
      if(!/^I[1-9][0-9]*$/.test(part))throw Error()
      const ids=new Map(),els=new Set()
      for(const [id,x,y,z] of m.nodes){
        if(!Number.isSafeInteger(id)||id<1||ids.has(id)||![x,y,z].every(Number.isFinite)||nodes.length>=32768)throw Error()
        ids.set(id,nodes.length)
        nodes.push({part,id,x,y,z})
      }
      for(const [id,...labels] of m.cells){
        const kind=labels.length===4?'S4R':labels.length===3?'S3':'B31',g=groups[kind]
        if(!Number.isSafeInteger(id)||id<1||els.has(id)||![2,3,4].includes(labels.length)||g.length>=32768||
           new Set(labels).size!==labels.length||labels.some(n=>!ids.has(n)))throw Error()
        els.add(id)
        const points=labels.map(n=>ids.get(n))
        const cell={part,id,points,kind}
        for(const k of ['x','y','z'])cell[k]=points.reduce((s,i)=>s+nodes[i][k],0)/points.length
        g.push(cell);cells.push(cell)
      }
      if(m.zones){
        const owned=new Set(),byId=new Map(cells.filter(p=>p.part===part).map(p=>[p.id,p]))
        for(const [zone,labels] of Object.entries(m.zones)){
          if(!/^R[0-9]+$/.test(zone)||!Array.isArray(labels)||!labels.length)throw Error()
          for(const label of labels){
            if(!byId.has(label)||owned.has(label))throw Error()
            owned.add(label)
            byId.get(label).zone=zone
          }
        }
        if(owned.size!==els.size)throw Error()
        for(const cell of byId.values()){
          const tag=cell.kind+'@'+part+'.'+cell.zone
          if(!groups[tag])groups[tag]=[]
          groups[tag].push(cell)
        }
      }
    }
    if(!nodes.length||!cells.length)throw Error()
    return {nodes,cells,groups}
  }
  function sectionLabel(j,kind,sp,points){
    const zone=kind.replace('@',' · ').replace('.R',' / R')
    let detail=''
    if(j.summary.four26){
      if(kind.startsWith('B31'))detail=points.length===1?L('箱梁','Box'):L('圆梁','Round')
      else if(points.length===2)detail=sp===1?L('下表面','SNEG'):L('上表面','SPOS')
      else detail=L('层中 ','Ply mid ')+(sp+1)/3
    }else if(j.summary.laminate23&&!kind.startsWith('B31'))detail=L('层中 ','Ply mid ')+(sp+1)/3
    return zone+' SP'+sp+(detail?' · '+detail:'')
  }
  function sectionMenu(j){
    if(j.summary.zones25)return j.summary.zones25
    if(!j.summary.laminate23)return {S3:[1,3,4,6],B31:[3,7,11,15]}
    const mid=Array.from({length:9},(_,i)=>2+3*i)
    return {S3:mid,S4R:mid,B31:[1]}
  }
  // Preserve the original channel selector on the wire. Never infer a layer from its list index.
  function fieldPicker(j,group,field,refresh,norm=false){
    const filters=document.createElement('div')
    filters.style.cssText='display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px'
    field.before(filters)
    const select=title=>{
      const el=document.createElement('select')
      el.setAttribute('aria-label',title)
      filters.append(el)
      return el
    }
    const variable=select(L('场量','Variable')),instance=select(L('实例','Instance')),region=select(L('分区','Region'))
    filters.append(field)
    filters.resetNode=()=>{variable.value=norm?'mag':'U/0';choose()}
    for(const el of filters.children)el.style.cssText='width:100%;min-width:0;min-height:40px;margin:0;padding:5px;font-size:14px'
    field.setAttribute('aria-label',L('截面点','Section point'))
    group.setAttribute('aria-label',L('工况或振型','Step or mode'))
    // Keep native values for request construction, but bound the option list on small screens.
    const controls=[group,variable,instance,region,field].map(el=>{
      const b=document.createElement('button')
      b.type='button'
      b.style.cssText='width:100%;min-width:0;min-height:42px;margin:0;padding:6px 9px;text-align:left;font-size:14px;border:1px solid #bfced3;border-radius:9px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;background:white;color:#143b48'
      if(el===group){b.style.background='#103e46';b.style.color='white'}
      el.after(b)
      b.onclick=()=>{
        if(!desk.open||!b.isConnected||desk.querySelector('.atlas-options'))return
        const popup=document.createElement('dialog'),bar=document.createElement('div'),list=document.createElement('div')
        popup.className='atlas-options'
        popup.style.cssText='position:fixed;inset:auto 0 0;margin:0 auto;width:min(100vw,660px);max-width:100vw;max-height:48dvh;overflow:auto;border:none;border-radius:18px 18px 0 0;padding:0 12px 14px;background:#f1f7f7;color:#103e46;box-sizing:border-box'
        const label=el.getAttribute('aria-label')
        popup.setAttribute('aria-label',label)
        bar.style.cssText='position:sticky;top:0;background:#f1f7f7;display:flex;align-items:center;justify-content:space-between;padding:8px 0;font-weight:600;z-index:1'
        bar.textContent=label
        const cancel=document.createElement('button')
        cancel.type='button';cancel.textContent=L('取消','Cancel')
        cancel.style.cssText='min-height:38px;width:auto;padding:4px 12px;margin:0'
        cancel.onclick=()=>popup.close()
        bar.append(cancel)
        list.style.cssText='display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,138px),1fr));gap:6px'
        let current
        for(const opt of el.options){
          const item=document.createElement('button')
          item.type='button';item.textContent=opt.text
          item.style.cssText='min-height:42px;white-space:normal;overflow-wrap:anywhere;font-size:14px;margin:0;padding:5px 6px;border:1px solid #bcd1d5;border-radius:8px;background:white;color:#153d48'
          item.setAttribute('aria-pressed',String(opt.selected))
          if(opt.selected){current=item;item.style.background='#126a69';item.style.color='white'}
          item.onclick=()=>{
            if(!popup.open||!desk.open||!el.isConnected||opt.parentNode!==el)return
            popup.close()
            if(opt.selected)return
            el.value=opt.value
            el.dispatchEvent(new Event('change'))
          }
          list.append(item)
        }
        popup.append(bar,list)
        popup.onclose=()=>popup.remove()
        filters.append(popup);popup.showModal()
        if(current)popup.scrollTop=Math.max(0,current.offsetTop-popup.clientHeight/2)
      }
      return [el,b]
    })
    function dispatch(key){
      for(const [el,b] of controls){
        el.style.display='none'
        const visible=el===group||el===variable||/^[SE]\//.test(key)
        b.style.display=visible?'block':'none'
        if(el===variable)b.style.gridColumn=el.style.gridColumn
        const text=el.selectedOptions[0]?.text||''
        b.textContent=text+'  ▾'
        b.title=text
        b.setAttribute('aria-label',el.getAttribute('aria-label')+' · '+text)
      }
      refresh(key)
    }
    const zones=sectionMenu(j),keys=Object.keys(zones)
    const part=k=>k.includes('@')?k.split('@')[1].split('.')[0]:L('全局','Global')
    const fill=(el,list)=>{
      const last=el.value
      el.replaceChildren(...list.map(([k,label])=>new Option(label,k)))
      if(list.some(([k])=>last===k))el.value=last
    }
    function layers(){
      const kind=region.value,points=zones[kind]
      fill(field,points.map(sp=>[variable.value+'/'+kind+'/'+sp,'SP'+sp+sectionLabel(j,kind,sp,points).split(' SP'+sp).pop()]))
      dispatch(field.value)
    }
    function regions(){
      fill(region,keys.filter(k=>part(k)===instance.value).map(k=>[k,k.replace('@'+instance.value+'.',' · ')]))
      layers()
    }
    function choose(){
      const sectional=['S','E'].includes(variable.value)
      for(const el of [instance,region,field])el.style.display=sectional?'block':'none'
      variable.style.gridColumn=sectional?'auto':'1/-1'
      if(!sectional)return dispatch(variable.value)
      fill(instance,[...new Set(keys.map(part))].map(k=>[k,k]))
      regions()
    }
    function options(){
      const modal=group.value.startsWith('M/'),list=[]
      if(norm)list.push(['mag',modal?L('|U| · 相对振幅 0–1','|U| · Relative amplitude 0–1'):'|U| · mm'])
      for(const k of modal?['U']:['U','RF','RM'])
        for(let i=0;i<3;i++)list.push([modal?String(i):k+'/'+i,k+(i+1)+(modal?'':' · '+({U:'mm',RF:'N',RM:'N mm'})[k])])
      if(!modal&&keys.length){
        list.push(['S','S11 · MPa'])
        if(j.summary.strain27!==false)list.push(['E','E11 · mm/mm'])
      }
      fill(variable,list)
      choose()
    }
    group.onchange=options;variable.onchange=choose;instance.onchange=regions;region.onchange=layers
    field.onchange=()=>dispatch(field.value)
    options()
    return filters
  }
  // Scalar interpolation in screen space (orthographic camera). Constant per
  // integration/section sample for stress. Beams use depth-tested ribbons.
  function contourRenderer(canvas,ctx){
    const stops=[[0,24,158],[0,216,255],[0,204,80],[255,232,0],[237,18,0]]
    const surface=document.createElement('canvas')
    let gl,program,buffer
    function init(){
      gl=surface.getContext('webgl',{alpha:true,depth:true,antialias:false})
      if(!gl||!gl.getContextAttributes().depth)return false
      program=gl.createProgram()
      function shader(type,source){
        const s=gl.createShader(type)
        gl.shaderSource(s,source);gl.compileShader(s)
        if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error()
        gl.attachShader(program,s);gl.deleteShader(s)
      }
      shader(gl.VERTEX_SHADER,'attribute vec4 p; varying highp float v; void main(){gl_Position=vec4(p.xyz,1.);v=p.w;}')
      shader(gl.FRAGMENT_SHADER,`precision highp float;
        varying highp float v;
        uniform bool bands;
        void main(){
          float t=clamp(v,0.,1.);
          if(bands)t=min(11.,floor(t*12.))/11.;
          vec3 c=vec3(${stops[0].join(',')});
          ${stops.slice(1).map((rgb,i)=>'c=mix(c,vec3('+rgb.join(',')+'),clamp(t*4.-'+i+'.,0.,1.));').join('\n')}
          gl_FragColor=vec4(c/255.,1.);
        }`)
      gl.bindAttribLocation(program,0,'p');gl.linkProgram(program)
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))return false
      gl.useProgram(program);buffer=gl.createBuffer()
      gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.enableVertexAttribArray(0)
      gl.vertexAttribPointer(0,4,gl.FLOAT,false,0,0)
      gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL)
      return true
    }
    let gpu=false
    try{gpu=init()}catch{}
    function rgb(t,bands){
      t=Math.max(0,Math.min(1,t))
      if(bands)t=Math.min(11,Math.floor(t*12))/11
      const i=Math.min(3,Math.floor(t*4)),a=t*4-i
      return stops[i].map((x,k)=>Math.round(x*(1-a)+a*stops[i+1][k]))
    }
    function gradient(bands){
      const colors=bands?Array.from({length:12},(_,i)=>'rgb('+rgb(i/11,false)+') '+100*i/12+'% '+100*(i+1)/12+'%'):stops.map(c=>'rgb('+c+')')
      return 'linear-gradient(90deg,'+colors.join(',')+') 1'
    }
    const lut=[false,true].map(b=>Array.from({length:3072},(_,i)=>rgb(i/3072,b)))
    // Keep the same z test and interpolation on WebViews without WebGL.
    function software(v,w,h,bands){
      const pixels=ctx.createImageData(w,h),z=new Float32Array(w*h).fill(Infinity)
      const table=lut[+bands]
      for(let i=0;i<v.length;i+=12){
        const x=(v[i]+1)*w/2-.5,y=(1-v[i+1])*h/2-.5
        const b=(v[i+4]+1)*w/2-.5,c=(1-v[i+5])*h/2-.5
        const d=(v[i+8]+1)*w/2-.5,e=(1-v[i+9])*h/2-.5
        const det=(b-x)*(e-y)-(d-x)*(c-y)
        if(!det)continue
        const maxX=Math.min(w-1,Math.max(x,b,d)),maxY=Math.min(h-1,Math.max(y,c,e))
        for(let py=Math.max(0,Math.ceil(Math.min(y,c,e)));py<=maxY;py++)
          for(let px=Math.max(0,Math.ceil(Math.min(x,b,d)));px<=maxX;px++){
            const u=((px-x)*(e-y)-(py-y)*(d-x))/det
            const t=((py-y)*(b-x)-(px-x)*(c-y))/det,a=1-u-t
            if(Math.min(a,u,t)<-1e-8)continue
            const k=py*w+px,depth=Math.fround(a*v[i+2]+u*v[i+6]+t*v[i+10])
            if(depth>z[k])continue
            z[k]=depth
            const f=a*v[i+3]+u*v[i+7]+t*v[i+11]
            pixels.data.set(table[Math.min(3071,Math.max(0,Math.floor(f*3072)))],4*k)
            pixels.data[4*k+3]=255
          }
      }
      ctx.putImageData(pixels,0,0)
    }
    function render(faces,unit,bands){
      const w=canvas.width,h=canvas.height
      let range=1
      for(const f of faces)for(const p of f.vertices)range=Math.max(range,Math.abs(p.d))
      const array=new Float32Array(faces.length*24)
      let i=0
      function point(p,v,dx=0,dy=0){
        array[i++]=(p.a-360+dx)*unit*2/w
        array[i++]=(276-p.b-dy)*unit*2/h
        array[i++]=-p.d/range*.99
        array[i++]=v
      }
      for(const {vertices:[a,b,c],scalars:[x,y,z]} of faces){
        if(c){point(a,x);point(b,y);point(c,z);continue}
        const dx=b.a-a.a,dy=b.b-a.b,k=1.5/(Math.hypot(dx,dy)||1)
        const l=-dy*k,m=dx*k
        point(a,x,l,m);point(b,y,l,m);point(b,y,-l,-m)
        point(a,x,l,m);point(b,y,-l,-m);point(a,x,-l,-m)
      }
      const v=array.subarray(0,i)
      ctx.save();ctx.resetTransform()
      if(gpu&&!gl.isContextLost()){
        if(surface.width!==w||surface.height!==h){surface.width=w;surface.height=h}
        gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
        gl.uniform1i(gl.getUniformLocation(program,'bands'),+bands)
        gl.bufferData(gl.ARRAY_BUFFER,v,gl.STREAM_DRAW)
        gl.drawArrays(gl.TRIANGLES,0,i/4)
        gpu=!gl.isContextLost()&&gl.getError()===gl.NO_ERROR
        if(gpu)ctx.drawImage(surface,0,0)
      }else gpu=false
      if(!gpu)software(v,w,h,bands)
      canvas.dataset.renderer=gpu?'webgl':'cpu'
      ctx.restore()
    }
    return {render,gradient,dispose(){if(gl)gl.getExtension('WEBGL_lose_context')?.loseContext()}}
  }

  function cloudView(j,n){
    desk.replaceChildren()
    desk.scrollTop=0
    const css=line('', 'style')
    css.style.display='none'
    css.textContent=`
      #mscDesk[open]:has(>.atlas-view){position:fixed!important;inset:0!important;width:100vw!important;height:100dvh!important;max-width:none!important;max-height:none!important;padding:0!important;border:0!important;border-radius:0!important;margin:0!important}
      .atlas-view{height:100%;display:flex;flex-direction:column;gap:8px;padding:10px;box-sizing:border-box;overflow:auto}
      .atlas-view>*{margin:0!important;flex-shrink:0}
      .atlas-view canvas{flex:1;min-height:152px;min-width:0}
      .atlas-view button,.atlas-view select{margin:0!important;min-width:0}
      .atlas-view select{max-width:none;flex:none;height:42px;box-sizing:border-box}
      .atlas-view>select{background:#103e46;color:white;border-radius:9px;padding:8px}
      @media(min-aspect-ratio: 6/5){
        .atlas-view{display:grid;grid-template-columns:minmax(0,1fr) min(44vw,350px);grid-template-rows:auto auto auto auto 1fr auto}
        .atlas-view>*{grid-column:2}
        .atlas-view canvas{grid-column:1;grid-row:1/8;height:100%}
      }`
    const view=line('','div')
    view.className='atlas-view';view.removeAttribute('style')
    const top=line('','div')
    top.style.cssText='display:flex;gap:5px'
    const control=(title,action)=>{
      const b=button(title,action)
      b.style.cssText='flex:1;min-height:38px;padding:3px;font-size:14px'
      top.append(b);return b
    }
    control(L('‹ 摘要','‹ Summary'),()=>call('get',j)).dataset.returnSummary=''
    control(L('数值表','Table'),()=>mixedPages(j,n))
    const whole=control(L('整模 |U|','Model |U|'),()=>picker.resetNode())
    const group=line('','select'),field=line('','select')
    for(const el of [group,field])el.style.cssText='width:100%;min-height:40px'
    j.summary.steps.forEach((s,i)=>group.add(new Option(s.name,String(i))))
    j.summary.freq.forEach((hz,i)=>group.add(new Option((i+1)+' · '+fmt29(hz)+' Hz · '+L('归一化','Normalized'),'M/'+(i+1))))
    const canvas=line('','canvas'),c=canvas.getContext('2d')
    canvas.width=720;canvas.height=552
    canvas.style.cssText='width:100%;display:block;touch-action:none;background:#edf6f7;border-radius:10px'
    const legend=line('','div'),status=line('')
    legend.style.cssText='display:flex;justify-content:space-between;border-top:7px solid transparent'
    const tools=line('','div')
    tools.style.cssText='display:flex;gap:4px'
    const retry=button(L('重试','Retry'),load)
    let model,rows,values,faces,lo,hi,peak,origin,radius,focus,local,serial=0,yaw=-.25,pitch=.44,zoom=1,drag
    const painter=contourRenderer(canvas,c)
    let bands=false
    const palette=control(L('连续','Smooth'),()=>{
      bands=!bands
      palette.textContent=bands?L('12 阶','12 bands'):L('连续','Smooth')
      draw()
    })
    palette.title=L('切换连续与离散色阶','Toggle continuous or banded colors')
    const tool=(title,fn)=>{
      const b=button(title,()=>{if(values){fn();draw()}})
      b.style.cssText='flex:1;min-height:40px;font-size:14px;padding:2px'
      tools.append(b)
    }
    tool('−',()=>zoom=Math.max(.4,zoom/1.5))
    tool('+',()=>zoom=Math.min(50*(local?.factor||1),zoom*1.5))
    tool(L('绝对峰值','Peak'),()=>{focus=rows[peak];zoom=local?Math.max(3,local.factor):3})
    tool(L('全貌','Fit'),()=>{focus=local?.center;zoom=local?.factor||1})
    function draw(){
      const w=Math.max(1,canvas.clientWidth),h=Math.max(1,canvas.clientHeight)
      const ratio=Math.min(2,1440/Math.max(w,h))
      canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio)
      const unit=Math.min(canvas.width,canvas.height)/552
      c.setTransform(unit,0,0,unit,canvas.width/2-360*unit,canvas.height/2-276*unit)
      legend.style.borderImage=values?painter.gradient(bands):'none'
      if(!values)return
      const center=focus||origin,scale=250*zoom/radius,ca=Math.cos(yaw),sa=Math.sin(yaw),cb=Math.cos(pitch),sb=Math.sin(pitch)
      for(const p of model.nodes){
        const x=(p.x-center.x)*scale,y=(p.y-center.y)*scale,z=(p.z-center.z)*scale,v=x*sa+y*ca
        p.a=360+x*ca-y*sa;p.b=276-v*cb+z*sb;p.d=v*sb+z*cb
      }
      painter.render(faces,unit,bands)
      if(focus&&focus!==local?.center){
        c.beginPath();c.arc(360,276,13,0,Math.PI*2)
        c.strokeStyle='white';c.lineWidth=8;c.stroke()
        c.strokeStyle='#141825';c.lineWidth=4;c.stroke()
      }
    }
    canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,yaw,pitch]}
    canvas.onlostpointercapture=()=>drag=null
    let queued=false
    canvas.onpointermove=e=>{
      if(!drag||!values)return
      yaw=drag[2]+(e.clientX-drag[0])*.012;pitch=drag[3]+(e.clientY-drag[1])*.012
      if(!queued){queued=true;requestAnimationFrame(()=>{queued=false;draw()})}
    }
    let channel=''
    async function load(){
      const id=++serial,selector=group.value+'/'+channel
      const active=()=>id===serial&&epoch===n&&desk.open&&canvas.isConnected
      const progress=(name,i,num)=>{status.textContent=name+' · '+(i+1)+' / '+(num||'…')}
      retry.style.display='none';values=null;local=null;focus=null;zoom=1;legend.replaceChildren();status.textContent='';draw()
      try{
        if(!model){
          const r=await atlasData(j,'mesh',active,progress)
          if(!active())return
          const candidate=atlasMesh(r.data)
          if(j.summary.zones25){
            const zones=Object.keys(j.summary.zones25)
            if(zones.length!==Object.keys(candidate.groups).filter(k=>k.includes('@')).length||
              zones.some(k=>!candidate.groups[k]))throw Error()
          }
          model=candidate
          origin={}
          for(const k of ['x','y','z']){
            const a=model.nodes.map(p=>p[k])
            origin[k]=(Math.min(...a)+Math.max(...a))/2
          }
          radius=Math.max(1e-9,...model.nodes.map(p=>Math.hypot(p.x-origin.x,p.y-origin.y,p.z-origin.z)))
        }
        const modal=selector.startsWith('M/'),magnitude=channel==='mag'
        let data,desc
        if(magnitude){
          const prefix=selector.slice(0,-3)+(modal?'':'U/'),parts=[]
          for(let i=0;i<3;i++){
            const r=await atlasData(j,prefix+i,active,(_,b,num)=>progress('U'+(i+1)+' / 3',b,num))
            if(!active())return
            if(!Array.isArray(r.data)||r.data.length!==model.nodes.length||!r.data.every(Number.isFinite))throw Error()
            parts.push(r.data)
          }
          data=parts[0].map((x,i)=>Math.hypot(x,parts[1][i],parts[2][i]))
          if(modal){
            const max=Math.max(...data)
            if(!(max>0&&Number.isFinite(max)))throw Error()
            data=data.map(x=>x/max)
          }
          desc=modal?L('相对振幅','Relative amplitude'):'mm'
        }else ({data,desc}=await atlasData(j,selector,active,progress))
        if(!active())return
        const kind=/^[SE]\//.test(channel)?channel.split('/')[1]:'node'
        rows=model.groups[kind]
        if(!Array.isArray(data)||!data.length||data.length!==rows.length||!data.every(Number.isFinite))throw Error()
        lo=Math.min(...data);hi=Math.max(...data)
        peak=data.indexOf(Math.abs(lo)>Math.abs(hi)?lo:hi)
        if(modal&&magnitude){lo=0;hi=1}
        const list=kind==='node'?model.cells:rows
        faces=list.flatMap((cell,i)=>{
          const face=points=>({
            vertices:points.map(t=>model.nodes[t]),
            scalars:points.map(t=>hi===lo ? .5:(data[kind==='node'?t:i]-lo)/(hi-lo))
          })
          const p=cell.points
          return p.length===4?[face(p.slice(0,3)),face([p[0],p[2],p[3]])]:[face(p)]
        })
        // Frame the chosen region, including all vertices, even for a single small shell.
        if(kind!=='node'){
          const nodes=[...new Set(list.flatMap(cell=>cell.points))].map(i=>model.nodes[i])
          const center={}
          for(const k of ['x','y','z']){
            const coords=nodes.map(p=>p[k])
            center[k]=(Math.min(...coords)+Math.max(...coords))/2
          }
          const extent=Math.max(1e-9,...nodes.map(p=>Math.hypot(p.x-center.x,p.y-center.y,p.z-center.z)))
          local={center,factor:Math.min(1e5,radius/extent)}
          focus=center;zoom=local.factor
        }
        values=data
        draw()
        for(const val of [lo,hi]){const span=document.createElement('span');span.textContent=fmt29(val);legend.append(span)}
        status.textContent=rows[peak].part+(kind==='node'?' N':' E')+rows[peak].id+' · '+fmt29(data[peak])+' · '+
          (desc||L('原始点值','Point value'))+' · '+L('拖动旋转','Drag to rotate')
      }catch{
        if(!active())return
        values=null;draw();legend.replaceChildren()
        status.textContent=L('取回或校验失败 · 已清空','Unavailable or invalid · cleared')
        retry.style.display='block'
      }
    }
    view.append(top,group,field,canvas,legend,status,tools,retry)
    const resize=new ResizeObserver(()=>draw())
    resize.observe(canvas)
    const watch=new MutationObserver(()=>{
      if(!view.isConnected){resize.disconnect();watch.disconnect();painter.dispose()}
    })
    watch.observe(desk,{childList:true})
    const picker=fieldPicker(j,group,field,k=>{
      whole.style.display=/^[SE]\//.test(k)?'block':'none'
      channel=k;load()
    },true)
  }
  function mixedPages(j,n){
    header()
    button(L('返回摘要','Summary'),()=>call('get',j))
    const group=line('','select'),field=line('','select'),status=line(''),pages=line('','select')
    const points=line('','select'),value=line('','strong')
    for(const el of [group,field,pages,points])el.style.cssText='width:100%;min-height:42px'
    for(const [i,s] of j.summary.steps.entries())group.add(new Option(s.name,String(i)))
    j.summary.freq.forEach((hz,i)=>group.add(new Option((i+1)+' · '+fmt29(hz)+' Hz · '+L('归一化振型','Normalized mode'),'M/'+(i+1))))
    let serial=0,stamp=''
    const retry=button(L('重试当前场','Retry field'),()=>load(0))
    let channel=''
    async function load(index){
      const id=++serial,selector=group.value+'/'+channel,previous=index?stamp:''
      const active=()=>id===serial&&epoch===n&&desk.open&&group.isConnected
      value.textContent=''
      points.replaceChildren()
      points.onchange=null
      pages.replaceChildren()
      points.style.display=pages.style.display=retry.style.display='none'
      status.textContent=L('正在校验所选场…','Checking selected field…')
      try{
        const res=await nativeRequest('/sol101',{...ref(j),op:'field',jobId:j.jobId,proof:j.proof,
          mixedHash:j.mixedHash,selector,pageIndex:index,previous})
        if(!active())return
        if(!res.ok)throw Error()
        const data=await verifyMixedPage(await res.json(),j,selector,index,previous)
        if(!active())return
        stamp=data.stamp
        const {rows,total,desc}=data
        status.textContent=(desc?desc+' · ':'')+total+L(' 个值',' values')
        for(let i=0;i<Math.ceil(total/256);i++)pages.add(new Option((i*256+1)+'–'+Math.min(total,(i+1)*256),String(i)))
        pages.value=String(index)
        pages.style.display=total>256?'block':'none'
        for(const [name,label] of rows)points.add(new Option(name+(/^[SE]\//.test(channel)?' E':' N')+label))
        points.style.display='block'
        points.onchange=()=>value.textContent=String(fmt29(rows[points.selectedIndex][2]))
        points.onchange()
      }catch{
        if(!active())return
        status.textContent=L('取回或校验失败 · 已清空','Unavailable or invalid · cleared')
        retry.style.display='block'
      }
    }
    pages.onchange=()=>load(Number(pages.value))
    fieldPicker(j,group,field,k=>{channel=k;load(0)})
  }
  async function mixedRead(j,n){
    if(j.mixedAtlas===1&&typeof DecompressionStream==='function')return cloudView(j,n)
    if(j.mixedPages===1)return mixedPages(j,n)
    const hash=j.mixedHash
    if(!/^[a-f0-9]{64}$/.test(hash))throw Error()
    const label=line(L('加载场数据','Loading fields'))
    let count=1,raw=''
    for(let i=0;i<count;i++){
      if(n!==epoch||!desk.open)return
      const res=await nativeRequest('/sol101',{...ref(j),op:'field',mixedHash:hash,mixedChunk:i})
      const f=await res.json()
      if(!res.ok||f.jobId!==j.jobId||f.requestId!==j.requestId||f.digest!==j.digest||
         f.proof!==j.proof||f.mixedHash!==hash||f.mixedChunk!==i||!Number.isInteger(f.count)||
         f.count<1||f.count>96||(i&&count!==f.count))throw Error()
      count=f.count
      const chunk=atob(f.payload)
      if(!chunk.length||chunk.length>90000||(i+1<count&&chunk.length!==90000))throw Error()
      raw+=chunk
      label.textContent=(i+1)+' / '+count
    }
    const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0))
    const check=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('')
    if(check!==hash)throw Error()
    if(n!==epoch||!desk.open)return
    header()
    mixedFields(j,JSON.parse(new TextDecoder().decode(bytes)))
  }
  function mixedFields(j,f){
    if(f.sourceJob!==j.jobId||f.inp!==j.proof||f.modes.length!==j.summary.freq.length)throw Error()
    button(L('返回摘要','Summary'),()=>call('get',j))
    const menu=line('','select'),pick=line('','select'),value=line('')
    const add=(name,rows)=>{menu.add(new Option(name));groups.push(rows)}
    const groups=[]
    for(const s of f.steps){
      for(const k of ['U','RF','RM'])add(s.step+' · '+k+' '+({U:'mm',RF:'N',RM:'N mm'})[k],s.fields[k])
      for(const k of ['S','E'])add(s.step+' · '+k+'11 '+(k==='S'?'MPa':'mm/mm'),s[k].map(r=>[...r.slice(0,-1),[r.at(-1)[0]]]))
    }
    for(const [n,hz,rows] of f.modes)add(n+' · '+fmt29(hz)+' Hz · '+L('归一化振型','Normalized mode'),rows)
    menu.style.cssText=pick.style.cssText='width:100%;min-height:44px'
    menu.onchange=()=>{
      pick.replaceChildren()
      const rows=groups[menu.selectedIndex]
      for(const r of rows)pick.add(new Option(r[0]+(r.length===3?' N'+r[1]:' E'+r[1]+' IP'+r[2]+' SP'+r[3]+' '+r[4])))
      pick.onchange=()=>value.textContent=tuple29(rows[pick.selectedIndex].at(-1))
      pick.onchange()
    }
    menu.onchange()
  }
  function detail(j){
    if(j.mode!==connection.options.sol101)throw Error()
    if(j.caseId==='mixed')return mixedDetail(j)
    if(j.caseId==='shell')return shellDetail(j)
    const study=['study','registered'].includes(j.caseId)
    line(title(j),'strong')
    if(study){
      const info=runLabels(j,L)
      const details=(label,items,ink='#255058')=>{
        const d=document.createElement('details'),h=document.createElement('summary')
        h.textContent=label;h.style.cssText='cursor:pointer;font-weight:650;line-height:1.4;padding:12px 2px;color:'+ink
        d.append(h);d.style.cssText='border-bottom:1px solid #d4e4e4;font-size:14px;overflow-wrap:anywhere'
        for(const t of items){const p=document.createElement('p');p.textContent=t;d.append(p)}
        desk.append(d)
      }
      const ids=()=>details(L('任务详情','Run details'),['ID · '+j.jobId,'INP · '+(j.proof||'—'),
        L('退出码 ','Exit ')+(j.exitCode??'—')+' / '+text(j.artifacts),new Date(j.created*1000).toLocaleString()])
      if(info.ready){
        const r=j.summary
        line(info.done+' · '+info.complete,'strong').style.cssText='display:block;font-size:17px;color:#036358;background:#dcf5ef;padding:13px;border-radius:12px'
        line(r.results.length+L(' 个静力步 · ',' static steps · ')+r.modes.length+L(' 阶振型',' modes'))
        for(const [i,x] of r.results.entries())line((x.name||'S'+(i+1))+' · |U|max '+x.peak.toPrecision(6)+' mm')
        button(L('查看本轮结果','View this run'),()=>review(j),true)
        details(info.warnings,runNotes(j,L,false).concat([L('Abaqus 畸变 ','Abaqus distorted ')+r.angles]),'#91480a')
        details(info.diagnosis,runNotes(j,L,true),info.blocked?'#ad361f':'#23565d')
        line(L('工程未验收','Not validated'))
        ids();button(L('任务列表','Job list'),()=>call('list'));return
      }
      ids()
      if(j.state==='completed'){
        line(L('结果未核实 · 请检查原单','Unverified results · inspect original job'),'strong')
        button(L('任务列表','Job list'),()=>call('list'));return
      }
    }
    if(j.state==='running'&&j.revision===4)line(j.phase==='mesh'?L('副本建模与划网格','Meshing copy'):j.phase==='solve'?L('两静力与模态求解','Statics and modes'):L('核验中','Checking'))
    if(j.state==='running'&&j.phase==='read')line(L('正在核验原始结果','Validating native results'))
    line(text(j.state)+(j.reason?' · '+text(j.reason):''))
    line(L('退出码','Exit')+' '+(j.exitCode??'—')+'   /   '+L('结果','Output')+' '+text(j.artifacts))
    line(L('数值复核','Numerical check')+' · '+(j.verdict==='failed'?L('未通过','Rejected'):text(j.verdict)),'strong')
    if(j.state==='completed'){
      if(j.projectId==='rib-panel'){
        const r=j.summary
        if(j.revision===5){
          if(r.original)line(L('原件 · ','Original · ')+r.original.slice(0,16))
          line('INP · '+r.inp.slice(0,16))
          for(const [i,x] of r.results.entries())if(x.reference!=null){
            line('SG'+(i+1)+' · '+L('一维参考 ','1D reference ')+x.reference.toPrecision(6)+' mm · Δ '+(100*x.relativeError).toPrecision(5)+'%')
            if(!x.balance)line(L('仅诊断 · 请核对接口变形与参考适用性','Diagnostic only · check interface deformation and reference assumptions'))
          }
          if(r.massTonnes)line(L('总质量 ','Mass ')+(r.massTonnes*1000).toPrecision(7)+' kg · M1 '+r.modes[0].toPrecision(6)+' Hz · M20 '+r.modes[19].toPrecision(6)+' Hz')
          for(const [i,x] of r.results.entries())line((x.label||L('静力步 ','Static ')+(i+1))+' · |U|max '+x.peak.toPrecision(6)+' mm · RF '+x.rf.map(v=>v.toPrecision(5)).join(', ')+' N · ΔF '+x.err.toPrecision(4)+' N')
          for(const x of r.results)if(x.originMoment)line('ΣM₀ · N mm '+x.originMoment.map(n=>n.toPrecision(5)).join(', ')+' · |UR|max rad '+x.rotationMax.map(n=>n.toPrecision(4)).join(', '))
          line(L('仅诊断 · 未验证收敛 · 警告 ','Diagnostic · mesh convergence unverified · warnings ')+r.warnings)
          button(L('浏览位移','Displacements'),()=>review(j),true)
          button(L('任务列表','Job list'),()=>call('list'));return
        }
        if(j.revision===4){
          line(L('仅诊断 · 核查固定与连接、液量','Diagnostic · check support, connections and fill'),'strong')
          line(j.settings.region+' · '+j.settings.seed+' mm · Simpson '+j.settings.points+' · '+r.nodes+L(' 节点',' nodes'))
          line('SG1 / SG2 |U|max '+r.peaks.map(x=>x.toPrecision(6)).join(' / ')+' mm')
          if(Number.isFinite(r.modelMass?.total))line(L('模型总质量 ','Total model mass ')+r.modelMass.total+' t · '+
            (r.modelMass.state==='consistent'?L('同网格积分一致','Same-mesh integral agrees'):r.modelMass.state==='mismatch'?L('同网格积分不符','Same-mesh mismatch'):L('独立未核验','Not independently verified')))
          line('DAT ΣF,M '+r.datBalance.map(x=>x?'✓':'×').join(' / ')+' · ⚠ '+r.warnNodes)
          line('M1 '+r.modes[0]+' Hz · M20 '+r.modes[19]+' Hz · '+L('未证实收敛','Convergence not established'))
          button(L('浏览新算结果','Open computed fields'),()=>review(j),true)
          button(L('任务列表','Job list'),()=>call('list'));return
        }
        if(j.revision===3){
          line('INP · '+r.inp.slice(0,16)+' · '+j.settings.main+' ↔ '+j.settings.secondary)
          if(j.caseId==='run'){
            for(const v of r.results)line('Ux / Uz '+[v.tip[0],v.tip[2]].map(x=>x.toPrecision(5)).join(' / ')+' mm · Rx '+v.rf[0].toPrecision(5)+' N · ΔF '+v.errN.toPrecision(3)+' N · ΔM '+v.errNmm.toPrecision(3)+' N·mm')
            line('Hz · '+r.modes.join(', '))
            for(const x of r.results)if(x.originMoment)line('ΣM₀ · N mm '+x.originMoment.map(n=>n.toPrecision(5)).join(', ')+' · |UR|max rad '+x.rotationMax.map(n=>n.toPrecision(4)).join(', '))
          line(L('仅诊断 · 未验证收敛','Diagnostic · convergence unverified')+' · DAT ⚠ '+r.warnings)
            button(L('查看位移和振型','Displacements and modes'),()=>review(j))
            button(L('任务列表','Job list'),()=>call('list'));return
          }
          const box=document.createElement('details')
          box.innerHTML='<summary>INP · '+L('预览','Preview')+'</summary><pre style="white-space:pre-wrap;overflow-wrap:anywhere"></pre>'
          box.lastChild.textContent=r.preview.join('\n')
          desk.append(box)
          if(r.reused.length)line(L('复用区域 ','Reused ')+r.reused.join(', '))
        }else if(r.regions){
          if(r.original)line(L('原件 · ','Original · ')+r.original.slice(0,16))
          line('INP · '+r.inp.slice(0,16))
          for(const [k,h] of Object.entries(r.regions)){
            const x=j.settings[k]
            line(k+' · '+x.shell+' / '+j.settings.links[k]+' · n='+x.n+' · '+h.slice(0,10))
          }
        }else line('INP · '+r.inp.slice(0,16)+' · '+j.settings.shell+' · '+j.settings.n)
        if(j.caseId==='mesh'){
          line(r.nodes+L(' 节点',' nodes'))
          for(const [t,v] of Object.entries(r.stats))line(t+' × '+v.count+' · min '+v.minimum.toPrecision(4)+' / '+v.threshold+' · '+v.bad.length+L(' 个异常',' flagged'))
          button(L('查看网格','View mesh'),()=>call('field',j))
          let current=true
          try{
            const stored=localStorage.getItem('panel-v1-'+j.geometry)
            current=JSON.stringify(JSON.parse(stored)||j.settings)===JSON.stringify(j.settings)
          }catch{current=false}
          if(!current)line(L('草稿已变，请重新划分','Draft changed. Remesh.'))
          if(current&&r.ready)button(L('申请计算此版','Request this revision'),()=>prepare(j.geometry,j.settings,j.jobId),true)
        }else{
          for(const v of r.results)line((v.region?v.region+' · ':'')+'Ux '+v.tip.toPrecision(6)+' mm · Rx '+v.rx.toPrecision(6)+' N · '+(v.balance?'ΣF ✓':'ΣF ×')+(v.patch?' · EA ✓':''))
          line('Hz · '+r.modes.map(x=>x[1]).join(', '))
          for(const x of r.results)if(x.originMoment)line('ΣM₀ · N mm '+x.originMoment.map(n=>n.toPrecision(5)).join(', ')+' · |UR|max rad '+x.rotationMax.map(n=>n.toPrecision(4)).join(', '))
          line(L('仅诊断 · 未验证收敛及振型 · DAT 警告 ','Diagnostic · mesh and modes unverified · DAT warnings ')+r.warnings)
        }
        button(L('任务列表','Job list'),()=>call('list'));return
      }
      if(j.projectId==='review-only'){
        button(L('浏览装配','Browse assembly'),()=>review(j))
        button(L('任务列表','Job list'),()=>call('list'))
        return
      }
      const r=j.summary
      if(j.version)line(j.version+' · '+j.elements+L(' 单元',' cells'))
      if(j.joint){
        line('Rz '+Number(r.base.toPrecision(6))+' N · '+Number(r.head.toPrecision(6))+' N')
        if(four(j))for(const [name,col] of Object.entries(r.columns))line(name+' · Rz '+Number(col.base.toPrecision(6))+' N')
        for(const [part,name] of partLabels(j).entries())button(name+' · Uz',()=>call('field',j,part))
        line(L('开口 ','Opening ')+Number(r.gap.toPrecision(6))+' mm · '+j.joint)
        line((four(j)?j.caseId:'LOW.HIGH / UP.LOW')+' · Uz '+Number(r.lower.toPrecision(6))+' / '+Number(r.upper.toPrecision(6))+' mm')
        line(L('均匀单元验证，未做网格收敛','Patch test only · convergence unchecked'))
      }else{
        line(step(j)+'   /   '+j.nodes+samples(j)+'   /   '+j.elapsedMs+' ms')
      line('Ux '+Number(r.tip.toPrecision(7))+' mm · Rx '+Number(r.rx.toPrecision(7))+' N')
      line(L('端均值参考','Mean Ux reference')+' '+r.reference+' mm')
      line(L('轴拉补丁验证，未检验网格收敛','Axial patch only · mesh convergence unchecked'))
      button(L('查看位移场','View displacement'),()=>call('field',j),true)
      }
    }
    button(L('任务列表','Job list'),()=>call('list'))
    if(['approval','running'].includes(j.state))timer=setTimeout(()=>call('get',j),2500)
  }
  function draw(f,j){
    const {x,y,ux}=f
    if(x.length*y.length!==ux.length||ux.length>169||![...x,...y,...ux].every(Number.isFinite))throw Error()
    const canvas=document.createElement('canvas')
    canvas.width=900;canvas.height=332
    canvas.style.width='100%'
    const g=canvas.getContext('2d'),lo=Math.min(...ux),hi=Math.max(...ux)
    const color=v=>'hsl('+(215-202*(v-lo)/(hi-lo||1))+' 78% 44%)'
    g.fillStyle='#e6edef';g.fillRect(0,0,900,332)
    y.forEach((b,j)=>x.forEach((a,i)=>{
      const v=ux[j*x.length+i]
      g.fillStyle=color(v);g.beginPath();g.arc(30+14*a,306-14*b,10,0,2*Math.PI);g.fill()
    }))
    desk.append(canvas)
    line('Ux · mm   '+lo+' → '+hi+'   /   Z = 0 mm','strong')
    line(ux.length+(j.engine==='comsol'?L(' 个位移采样点 · 显示至 10 位小数',' displacement probes · up to 10 decimals'):L(' 个实取节点 · 显示至 10 位小数',' sampled nodes · up to 10 decimals')))
    const read=line(L('轻点查看采样值','Tap a sample'))
    canvas.onclick=e=>{
      const r=canvas.getBoundingClientRect()
      const near=(a,t)=>a.reduce((k,v,i)=>Math.abs(v-t)<Math.abs(a[k]-t)?i:k,0)
      const i=near(x,((e.clientX-r.left)*900/r.width-30)/14),j=near(y,(306-(e.clientY-r.top)*332/r.height)/14)
      read.textContent='('+x[i]+', '+y[j]+', 0) mm · Ux '+ux[j*x.length+i]+' mm'
    }
  }
  async function call(op,j,part){
    const n=++epoch
    clearTimeout(timer)
    header()
    line(L('正在核对工作站…','Checking station…'))
    try{
      if(op==='field'&&j?.caseId==='mixed')return await mixedRead(j,n)
      const result=await nativeRequest('/sol101',{op,part,...(j?ref(j):{}),...(op==='submit'&&j.joint?{faces:j.faces,joint:j.joint,um:j.um,...(j.mesh?{mesh:j.mesh}:{})}:{})})
      const data=await result.json()
      if(n!==epoch||!desk.open)return
      if(!result.ok)throw Error()
      header()
      if(op==='list')return catalog(data)
      if(data.requestId!==j.requestId||data.digest!==j.digest||j.jobId&&j.jobId!==data.jobId)throw Error()
      if(op==='field'){
        if(j.caseId==='shell')return shellFields(j,data.field)
        if(j.projectId==='rib-panel')return assemblyPane({root:desk,model:data.field,L,back:()=>call('get',j)})
        line(title(j)+' · '+step(j)+' · '+text(j.verdict),'strong')
        if(j.joint){
          const f=data.field
          if(f.part!==part||f.instance!==partLabels(j)[part]||f.unit!=='mm'||
             f.uz.length!==8||!f.uz.every(Number.isFinite))throw Error()
          line(f.instance+' · Uz / mm','strong')
          f.uz.forEach((x,i)=>line((i+1)+'   '+Number(x.toPrecision(7))))
        }else draw(data.field,j)
        button(L('返回摘要','Summary'),()=>call('get',j))
      }else{
        if(Object.keys(ref(j)).some(k=>data[k]!==j[k]))throw Error()
        detail({...data,fromHistory:!!j.fromHistory})
      }
    }catch{
      if(n!==epoch||!desk.open)return
      header()
      line(L('无法确认，请重连原电脑查询。未自动重提。','Unconfirmed. Reconnect to the same PC. No resubmit.'))
      button(L('查找原任务','Look up jobs'),()=>call('list'))
    }
  }
  return {sync,install}
})()
