// Remote preprocessor. Only structured values and authorized content identifiers leave the device.
function generalPane(root,L,host,back,rpc,send){
  const store='assembly-v1-'+host.geometry, catalog=host.draft.library
  const copy=o=>JSON.parse(JSON.stringify(o))
  const fresh=()=>({items:[],rows:[],steps:1})
  const defaults=()=>({E:200000,nu:0,t:1,b:2,h:2,direction:[0,0,1]})
  let s=fresh(),model,tab=0,seq=0,index=0,mark,notice='',editing=-1,busy=false
  let show=false,A='',B='',role='A',angle=90,axis='Z',draft=null,region='ALL'
  const el=(p,t,x='')=>{const a=document.createElement(t);a.textContent=x;p.append(a);return a}
  const btn=(p,t,f,on=false)=>{
    const b=el(p,'button',t)
    b.style.cssText='padding:6px 9px;min-height:42px;flex:auto;font-size:14px;white-space:normal;overflow-wrap:anywhere'
    if(on)b.className='primary'
    b.onclick=()=>{if(!busy)f()};return b
  }
  const row=(p=root)=>{const d=el(p,'div');d.style.cssText='display:flex;gap:5px;flex-wrap:wrap;margin:5px 0';return d}
  function menu(p,options,v,fn,label){
    const a=el(p,'select');a.setAttribute('aria-label',label)
    a.style.cssText='width:100%;min-height:41px;margin:3px 0'
    for(const [k,t] of options)a.add(new Option(t,k))
    a.value=v;a.onchange=()=>fn(a.value);return a
  }
  function input(p,label,x){
    const l=el(p,'label',label);l.style.cssText='flex:1;min-width:25%;font-size:13px'
    const a=el(l,'input');a.type='number';a.step='any';a.value=x;a.style.cssText='width:100%;height:42px'
    return ()=>a.value===''?null:Number(a.value)
  }
  const text=t=>{const e=el(root,'div',t);e.style.cssText='margin:6px 0;font-size:14px;overflow-wrap:anywhere';return e}
  const src=x=>catalog.flatMap(f=>f.items).find(v=>v.source===x.source)
  const obj=k=>model.objects.find(x=>x.name===k.split(':')[0])
  function pick(q,part){
    const k='E'+part
    if(tab===3&&draft?.type?.startsWith('rp'))return
    const val=q.name+':'+(q.links[k]||k)
    if(role==='A')A=val;else B=val
    if(tab===1||tab===2){index=s.items.findIndex(x=>x.id===q.name);region='ALL'}
    draw()
  }
  async function refresh(next=s,alignment=null){
    busy=true
    root.replaceChildren()
    text(L('工作站校验与网格处理中…','Checking geometry…'))
    try{
      let m=next.items.length?await rpc(next,alignment):null
      if(m?.error)throw Error(m.error)
      if(alignment){
        next.items.find(x=>x.id===B.split(':')[0]).pose=m.pose
        m=await rpc(next)
        if(m.error)throw Error(m.error)
      }
      model=m;s=next;mark=null
      index=Math.max(0,Math.min(index,s.items.length-1))
      if(model){
        if(!obj(A))A=s.items[0].id+':ALL'
        if(!obj(B))B=s.items.at(-1).id+':ALL'
      }
      notice=''
      try{localStorage.setItem(store,JSON.stringify({s,seq}))}catch{notice=L('保存失败','Save failed')}
    }catch(e){notice=L('操作未应用 · ','Not applied · ')+e.message}
    busy=false
    if(root.open!==false)draw()
  }
  function change(fn){const next=copy(s);fn(next);return refresh(next)}
  function add(items,mm,size){
    change(next=>{
      for(const item of items){
        index=next.items.length
        next.items.push({id:'I'+(++seq),source:item.source,pose:[...item.pose.slice(0,3).map(x=>x*mm),...item.pose.slice(3)],scale:mm,seed:item.solid?size:0,props:defaults(),overrides:{}})
      }
    })
  }
  function library(){
    if(host.draft.assembly28){
      const request=q=>rpc(null,null,{assembly28:q})
      btn(row(),L('纯几何 · 多件装配','Geometry · Assembly'),async()=>{
        busy=true
        try{
          const {files}=await request({files:true})
          if(!files?.length)throw Error()
          if(root.isConnected)geo28Pane(root,L,files,request,draw,openConditions,send)
        }catch{notice=L('请核对几何来源及连接','Verify geometry and connection');draw()}
        finally{busy=false}
      },true)
      if(!catalog.length&&!host.draft.decks?.length&&!host.draft.errors.length)return
    }
    if(host.draft.pure){
      text(L('纯几何 · 零网格起步 · mm','Pure geometry · unmeshed · mm'))
      for(const file of host.draft.pure||[])btn(row(),L('纯几何 · ','Geometry · ')+file.name,
        ()=>geometryPane(root,L,file,x=>rpc(null,null,{pure:x}),draw),true)
      if(!catalog.length&&!host.draft.decks?.length&&!host.draft.errors.length)return
    }
    text(L('电脑授权目录 · STEP 自动转换至 mm，INP 请选择单位','PC library · STEP in mm, choose INP units'))
    const r=row(),seed=input(r,L('STEP 种子 mm','STEP seed mm'),5)
    let mm=1
    menu(r,[[1,'INP · mm'],[25.4,'INP · inch'],[1000,'INP · m']],1,x=>mm=Number(x),'Units')
    if(host.draft.native)text(L('装配副本保存后，可另建静力条件副本。','After saving the assembly, start a separate static study.'))
    if(host.draft.native)btn(row(),host.draft.native.bare?L('原生几何 · 从零网格开始','Native CAE · start unmeshed'):L('原生几何 · 工作副本','Native CAE · copy'),()=>nativeReview(host.draft.native),true)
    for(const file of host.draft.decks||[]){
      if(file.orbit){btn(row(),L('导入几何 · ','Geometry · ')+file.name,()=>orbit(file),true);continue}
      btn(row(),L('新建条件 · ','New study · ')+file.name,()=>openConditions({deck:file.id}))
      btn(row(),L('审查 · ','Inspect · ')+file.name,async()=>{
        busy=true;root.replaceChildren();text(L('分块读取装配…','Loading assembly…'))
        try{const data=await rpc(null,null,file.id);busy=false;survey(data,file.id)}
        catch(e){busy=false;notice=String(e);draw()}
      },true)
    }
    for(const file of catalog){
      const solid=file.items[0].solid
      btn(row(),'+ '+file.name,()=>add(file.items,solid?1:mm,seed()),true)
      text((solid?L('可重划','Remesh'):L('孤立网格','Mesh only'))+' · '+file.items.map(x=>x.name).join(' / '))
    }
    for(const e of host.draft.errors)text(e).style.color='#983600'
    if(!catalog.length&&!host.draft.decks?.length)text(L('没有可用文件','No compatible sources'))
  }
  function orbit(file){
    const d=file.orbit,key='orbit1-'+host.geometry+'-'+file.id
    let x={skin:d.skin,brace:d.brace,root:'joint',seed:1},idx=0
    try{x=JSON.parse(localStorage.getItem(key))||x}catch{}
    async function show(next,tab='tree'){
      busy=true
      try{
        const q={source:file.id,edits:copy(next)},m=await rpc(null,null,q)
        const info=m.info,r=info.orbit,objects=m.objects
        if(!root.isConnected)return
        x=next
        root.replaceChildren();root.scrollTop=0
        try{localStorage.setItem(key,JSON.stringify(x))}catch{text(L('草稿未保存','Draft not saved'))}
        const b=row()
        btn(b,L('返回任务','Jobs'),back)
        btn(b,L('实例树','Tree'),()=>show(x))
        btn(b,L('截面','Section'),()=>show(x,'section'))
        btn(b,L('网格','Mesh'),()=>show(x,'mesh'))
        btn(b,L('约束','BC'),()=>show(x,'bc'))
        btn(b,L('差异','Diff'),()=>show(x,'diff'))
        text(L('空间桁架 · 参数几何','Space frame · geometry')+' / '+file.name+' · mm')
        const a=row(),bad=objects.reduce((s,o)=>s+o.bad.length,0)
        let mark
        if(tab==='tree'){
          for(const [i,o] of objects.entries())btn(a,o.name,()=>{idx=i;show(x)},i===idx)
          mark={instance:objects[idx].name}
          text(objects[idx].part+' · Tie × '+info.ties.length+' · RP × '+info.couplings.length)
        }else if(tab==='section'){
          btn(a,L('壳层 +10%','Ply +10%'),()=>show({...x,skin:+(x.skin*1.1).toFixed(6)},tab))
          btn(a,L('斜杆 +10%','Brace +10%'),()=>show({...x,brace:+(x.brace*1.1).toFixed(6)},tab))
          const v=row(),t=input(v,L('外层厚度','Outer ply'),x.skin),rad=input(v,L('斜杆半径','Radius'),x.brace)
          btn(v,L('保存','Save'),()=>show({...x,skin:t(),brace:rad()},tab))
          text(L('两端共用壳层 · 斜杆圆截面','Shared end skins · circular braces'))
        }else if(tab==='mesh'){
          for(const n of [1,2,3])btn(a,L('轴向 ','Axial ')+2*n+L(' 段',' segments'),()=>show({...x,seed:n},tab),x.seed===n)
          text(L('重划筒壳 · 桁架保持 · 异常 ','Remesh drums · retain frame · flags ')+bad)
          text(objects.map(o=>o.name+' '+Object.entries(o.quality).map(([k,v])=>({2:'B31 mm',4:'S4R sin'}[k])+' ≥ '+v.minimum.toPrecision(3)).join(' ')).join(' / '))
        }else if(tab==='bc'){
          btn(a,L('固定下缘','Fix joint'),()=>show({...x,root:'joint'},tab))
          btn(a,L('固定安装点','Fix mount RP'),()=>show({...x,root:'support'},tab),true)
          const hits=info.overlap
          if(hits.length){
            mark={instance:hits[0][0],nodes:new Set(hits.map(z=>z[1]))}
            text(L('阻止提交 · 固定与 Tie 重叠 ','Blocked · Tie / fix overlap ')+hits.length+' · DOF 1–6').style.color='#9d3414'
          }else text(L('安装参考点固定 · 无重叠','Mount RP fixed · no overlap'))
        }else{
          text('S4R '+d.skin+' → '+x.skin+' mm · B31 R '+d.brace+' → '+x.brace+' mm')
          text('Tie × '+info.ties.length+' · RP × '+info.couplings.length+' · '+x.root+' · '+2*x.seed+L(' 段',' segments'))
          text('SHA256 '+r.generatedFrom.slice(0,10)+' → '+r.copy.slice(0,10))
          if(r.eligible)btn(a,L('申请副本求解','Request solve'),()=>send(q,r.copy),true)
          else text(L('禁止提交 · ','Blocked · ')+r.reason)
        }
        text(info.counts[0]+L(' 节点 · ',' nodes · ')+info.counts[1]+L(' 单元',' elements'))
        const canvas=el(root,'div')
        assemblyPane({root:canvas,model:m,L,mark,pick:o=>{idx=objects.indexOf(o);show(x)}})
      }catch{ text(L('未应用 · 检查范围或连接后重试','Not applied · check range or connection')) }
      finally{busy=false}
    }
    show(x)
  }
  function nativeParts(id,data){
    const {parts,instances,progress,pending,cursor,counts}=data
    if(!Array.isArray(counts)||counts.length!==parts.length||!counts.length||
       counts.some(row=>!Array.isArray(row)||row.length!==2||row.some(n=>n!==0)))
      throw Error(L('无法确认几何副本为空网格','Unverified mesh inventory'))
    const [added,placed,assigned]=progress
    const phase=added<parts.length?0:placed<instances.length?1:assigned<parts.length?2:3
    const focus=phase===0?added:phase===1?instances[placed].part:phase===2?assigned:-1
    root.replaceChildren()
    root.scrollTop=0
    const wrap=el(root,'div')
    wrap.className='bare-view'
    el(wrap,'style',`
      dialog[open]:has(>.bare-view){inset:0!important;position:fixed!important;width:100vw!important;height:100dvh!important;max-width:none!important;max-height:none!important;margin:0!important;border:none!important;border-radius:0!important;padding:0!important}
      .bare-view{height:100%;background:#f1f7f7;color:#123c42;display:grid;grid-template-rows:auto 1fr auto;text-align:left}
      .bare-view *{box-sizing:border-box;min-width:0}
      .bare-view header{background:#103941;justify-content:flex-start;color:white;display:flex;align-items:center;gap:10px;padding:6px 10px}
      .bare-view header small{display:block!important;margin:0 0 0 auto!important;color:#dcefea!important;font-size:12px;line-height:1.15}
      .bare-view header b{font-size:15px}
      .bare-view header button{background:#22535b;color:white;border:0;flex:0 0 auto!important}
      .bare-view article{background:white;padding:10px 14px;max-height:34dvh;overflow:auto}
      .bare-view canvas{width:100%;height:100%;display:block;touch-action:none}
      .bare-view figure{margin:0;min-height:0;position:relative;background:radial-gradient(#fff,#e5eff2)}
      .bare-view figure span{position:absolute;left:12px;top:10px;font-size:13px}
      .bare-view footer{font-size:13px;color:#456672;margin:6px 0}
      @media(min-aspect-ratio:6/5){.bare-view{grid-template-columns:minmax(0,1fr) min(42%,370px);grid-template-rows:auto 1fr}.bare-view header{grid-column:span 2}.bare-view article{max-height:none}}
    `)
    const head=el(wrap,'header')
    btn(head,L('返回','Back'),back)
    el(head,'b',L('原生零件','Native parts'))
    const [nodes,elements]=counts.reduce(([a,b],[x,y])=>[a+x,b+y],[0,0])
    el(head,'small',nodes+L(' 节点 / ',' nodes / ')+elements+L(' 单元',' elements'))
    const figure=el(wrap,'figure')
    el(figure,'span',L('几何轮廓 · mm · 拖动旋转','Geometry · mm · drag to rotate'))
    const canvas=el(figure,'canvas'),panel=el(wrap,'article')
    const shown=instances.filter((o,i)=>phase===0?o.part===focus&&instances.findIndex(x=>x.part===focus)===i:phase===1?i<=placed:true)
    let yaw=.66,tilt=.42
    function draw(){
      const w=canvas.width=Math.max(1,2*canvas.clientWidth),h=canvas.height=Math.max(1,2*canvas.clientHeight)
      const g=canvas.getContext('2d'),x=Math.sin(yaw),y=Math.cos(yaw),c=Math.cos(tilt),s=Math.sin(tilt)
      let l=Infinity,t=Infinity,r=-Infinity,b=-Infinity
      const curves=shown.map(o=>o.curves.map(line=>line.map(([a,d,z])=>{
        const u=a*y-d*x,v=(a*x+d*y)*s-z*c
        l=Math.min(l,u);r=Math.max(r,u);t=Math.min(t,v);b=Math.max(b,v)
        return [u,v]
      })))
      const scale=.78*Math.min(w/Math.max(.001,r-l),h/Math.max(.001,b-t))
      curves.forEach((lines,i)=>{
        const hot=phase===1?i===placed:shown[i].part===focus
        g.strokeStyle=hot?'#c45212':'#076760'
        g.lineWidth=hot?3.5:2
        for(const line of lines){
          g.beginPath()
          for(const [a,b1] of line)g.lineTo(w/2+scale*(a-(r+l)/2),h*.54+scale*(b1-(b+t)/2))
          g.stroke()
        }
      })
    }
    let pointer=null
    canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);pointer=e}
    canvas.onpointermove=e=>{if(pointer?.pointerId===e.pointerId){yaw+=(e.clientX-pointer.clientX)*.01;tilt+=(e.clientY-pointer.clientY)*.01;pointer=e;draw()}}
    canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=()=>{pointer=null}
    const resize=new ResizeObserver(()=>{if(canvas.isConnected)draw();else resize.disconnect()})
    resize.observe(figure);requestAnimationFrame(draw)
    const titles=[L('导入','Import'),L('装配','Place'),L('赋属性','Assign'),L('整体划分','Mesh')]
    el(panel,'b',titles.map((v,i)=>i<phase?'✓ '+v:i===phase?'● '+v:v).join('  /  '))
    const p=parts[focus]
    if(p){
      el(panel,'footer','P'+(focus+1)+' · '+p.edges+L(' 条边 · ',' edges · ')+p.faces+L(' 个面',' faces'))
      if(phase===1)el(panel,'footer',L('按登记基准恢复实例位置','Restore the registered placement'))
      if(phase===2)el(panel,'footer',p.sections+L(' 个截面 · ',' sections · ')+p.layups+L(' 组铺层 · ',' layups · ')+instances.filter(o=>o.part===focus).length+L(' 个共享实例',' linked instances'))
    }else el(panel,'footer',parts.map((v,i)=>'P'+(i+1)+' '+(v.seed?v.seed+' mm':L('边种子','edge seeds'))).join(' · '))
    const hint=el(panel,'footer',pending?L('等待电脑核对 · 仅划分，不求解','Pending PC review · meshing only'):phase===3?L('按保留种子划分全部零件','Generate all parts with retained seeds'):'')
    const action=[L('导入零件 ','Import part ')+(added+1),L('恢复实例 ','Restore instance ')+(placed+1),L('恢复分区属性 P','Restore sections P')+(assigned+1),L('申请整体划分','Request global mesh')]
    btn(row(panel),pending?L('取回整体网格','Load global mesh'):action[phase],async()=>{
      if(pending)return nativeReview({id})
      busy=true
      try{
        const next=await rpc(null,null,{native:id,step:['parts','instances','assign','generate'][phase],cursor})
        if(!next?.bare)throw Error()
        if(wrap.isConnected)nativeParts(id,next)
      }catch{hint.textContent=L('进度有变，请返回重新打开。','Reopen to check the saved state.')}
      finally{busy=false}
    },true)
  }
  async function openConditions(source){
    if(busy)return
    busy=true
    root.replaceChildren()
    text(L('核对工作站副本…','Checking the PC copy…'))
    const route=data=>rpc(null,null,{conditions:{source,...data}})
    try{
      const model=await route({action:'open'})
      if(model?.error||!model?.refs)throw Error(model?.error||'scope')
      if(root.isConnected)conditions19(root,L,model,route,()=>{draw();root.scrollTop=0},
        (state,proof)=>send({study:{source,revision:model.revision,state,proof}},proof))
    }catch(e){
      notice=L('无法打开条件副本，请检查登记、网格或输入范围 · ','Check enrollment, mesh or input scope · ')+e.message
      draw()
    }finally{busy=false}
  }
  async function nativeReview({id}){
    if(busy)return
    busy=true
    root.replaceChildren();text(L('读取工作副本…','Reading copy…'))
    try{
      const data=await rpc(null,null,{native:id,edits:{},queue:false})
      if(data?.bare)return nativeParts(id,data)
      if(!data?.editor)throw Error()
      id=data.registration||id
      if(root.isConnected)reviewStudio({root,L,id,initial:data,back,rpc,send,openConditions})
    }catch{
      root.replaceChildren();text(L('登记或版本无效，请在电脑复核','Check enrollment and revision on PC'))
      btn(root,L('返回','Back'),back)
    }finally{busy=false}
  }
  function survey(m,source){
    const info=m.info,key='review-'+info.revision
    let i=0,j=0,mode='tree',edits={}
    try{edits=JSON.parse(localStorage.getItem(key))||{}}catch{}
    const lines=info.sectionsPreview
    function refresh(){
      root.replaceChildren();root.scrollTop=0
      const bar=row()
      btn(bar,L('返回任务','Jobs'),back)
      btn(bar,L('实例树','Tree'),()=>{mode='tree';refresh()})
      if(source)btn(bar,L('厚度草稿','Thickness'),()=>{mode='edit';j=0;refresh()})
      btn(bar,L('冲突','Conflicts'),()=>{mode='clash';j=0;refresh()})
      text((source?L('分析 INP · 孤立网格，须预检','Analysis INP · mesh only, preflight required'):L('工作副本 · 禁止求解','CAE copy · blocked'))+' · '+info.counts.join(' / ')).style.color='#a63213'
      text('Tie × '+info.ties.length+' · RP × '+info.couplings.length+' · '+L('固定重叠 ','Overlap ')+info.overlap.length)
      const o=m.objects[i]
      let mark={instance:o.name}
      if(mode==='edit'){
        if(!lines.length){text(L('没有可预览厚度','No shell thickness'));return}
        const u=lines[j],k=u.line
        menu(root,lines.map((p,n)=>[n,'L'+p.line+' '+p.section]),j,v=>{j=Number(v);refresh()},'Shell')
        const r=row(),v=edits[k]??u.thickness,get=input(r,'mm',v)
        function save(x){
          if(!(x>0&&x<=10000))return text(L('厚度无效','Invalid'))
          if(x===u.thickness)delete edits[k];else edits[k]=x
          try{localStorage.setItem(key,JSON.stringify(edits));refresh()}catch{text('Storage error')}
        }
        btn(r,'+10%',()=>save(Number((v*1.1).toPrecision(9))))
        btn(r,L('保存差异','Save diff'),()=>save(get()))
        btn(r,L('还原','Reset'),()=>save(u.thickness))
        const panel=row()
        btn(panel,L('副本预检','Check copy'),async()=>{
          if(get()!==v)return text(L('请先保存差异','Save changes first'))
          const settings={source,edits:copy(edits)}
          busy=true
          try{
            const receipt=await rpc(null,null,null,settings)
            if(receipt.original!==info.revision||!receipt.copy)throw Error()
            if(!panel.isConnected)return
            panel.replaceChildren()
            if(receipt.eligible)btn(panel,L('申请副本求解','Request solve'),()=>{
              if(get()!==v)return text(L('请重新保存并预检','Save and check again'))
              send(settings,receipt.copy)
            },true)
            else el(panel,'strong',L('禁止提交 · ','Blocked · ')+receipt.reason)
            text('SHA256 · '+receipt.original.slice(0,16)+' → '+receipt.copy.slice(0,16)+' · '+receipt.codec)
            if(receipt.eligible)text(receipt.step+' · ΣF N '+JSON.stringify(receipt.net))
          }catch{text(L('预检失败 · 不支持或源已变化','Unsupported or source changed'))}
          finally{busy=false}
        },true)
        text(L('仅改副本 · 原件不动','Copy only · original unchanged'))
        for(const p of lines)if(edits[p.line]!=null)text('INP Δ L'+p.line+' · '+p.before+' → '+[edits[p.line],...p.before.split(',').slice(1)].join(','))
        return
      }
      if(mode==='clash'){
        for(const msg of info.issues)text(msg)
        const x=info.overlap
        if(x.length){
          menu(root,x.map(([n,t],p)=>[p,n+' · N'+t]),j,v=>{j=Number(v);refresh()},'Conflict')
          const target=x[j]||x[0]
          mark={instance:target[0],node:target[1]}
          text('ENCASTRE ∩ Tie · N'+target[1]+' · '+L('须裁决','Review required'))
        }
      }else{
        menu(root,m.objects.map((x,n)=>[n,x.name+' / '+x.part]),i,v=>{i=Number(v);refresh()},'Instance')
        btn(row(),L('下一实例','Next instance'),()=>{i=(i+1)%m.objects.length;refresh()})
        text(o.name+' · '+o.xyz.length+' nodes · '+o.faces.length+' elements · '+L('质量标记 ','Quality flags ')+o.bad.length)
        if(o.bad.length)btn(row(),L('首个异常','First flagged'),()=>{const f=o.faces.find(x=>x[0]===o.bad[0]);mark.nodes=new Set(f[2].map(n=>o.labels[n]));plot()})
        const groups=info.nodeSets.filter(g=>g.scope===o.part)
        if(groups.length)btn(row(),L('定位首组','First set'),()=>{mark.nodes=new Set(o.sets[groups[0].name]);plot();host.prepend(document.createTextNode('NSET × '+mark.nodes.size))})
        if(groups.length)menu(root,[['',L('选节点集','Node set')],...groups.map(g=>[g.name,g.name+' × '+g.size])],'',v=>{
          mark.nodes=new Set(o.sets[v]||[]);plot()
        },'Region')
      }
      const host=el(root,'div')
      function plot(){
        host.replaceChildren()
        assemblyPane({root:host,model:m,L,mark,pick:(body,k)=>{
          if(mode==='tree'){
            const eid=Number(k.split('.')[0])
            const face=body.faces.find(f=>f[0]===eid)
            if(face){
              if(body!==o){i=m.objects.indexOf(body);refresh();return}
              mark={instance:body.name,nodes:new Set(face[2].map(n=>body.labels[n]))}
              plot()
              host.prepend(document.createTextNode(body.name+' · E'+eid+' · '+[...mark.nodes].join(', ')))
            }
          }
        }})
      }
      plot()
      const section=el(root,'details')
      el(section,'summary',L('截面、铺层、质量与分析步','Sections, mass and steps'))
      section.ontoggle=()=>{if(section.open&&!section.querySelector('pre'))el(section,'pre',JSON.stringify({...info,orientations:info.orientationRows},null,1)).style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'}
    }
    refresh()
  }
  function instances(){
    const bar=row()
    for(const [i,x] of s.items.entries())btn(bar,x.id+' · '+src(x).name,()=>{index=i;region='ALL';mark={instance:x.id};draw()},i===index)
  }
  function refs(){
    const r=row()
    for(const key of (tab===3&&!paired(draft?.type)?['A']:['A','B']))btn(r,key+' · '+(key==='A'?A:B),()=>{role=key;draw()},role===key)
    const value=role==='A'?A:B
    function set(t){if(role==='A')A=t;else B=t;draw()}
    menu(root,model.objects.flatMap(o=>o.regions.map(k=>[o.name+':'+k,o.name+' · '+k+(o.axes.includes(k)?' ◉':'')])),value,set,'Region '+role)
    const target=row()
    for(const o of model.objects)btn(target,role+' → '+o.name,()=>set(o.name+':ALL'),o===obj(value))
    const q=obj(value)
    const fast=row()
    for(const k of q.regions.filter(k=>/^[XYZ][-+]$/.test(k)).concat(q.regions.filter(k=>k.startsWith('SET_')).slice(0,6)))btn(fast,role+' '+q.name+':'+k,()=>set(q.name+':'+k),value===q.name+':'+k)
    const detail=el(root,'details');el(detail,'summary',L('单元面、单节点','Facet / node'))
    detail.ontoggle=()=>{
      if(!detail.open||detail.querySelector('input'))return
      const filter=el(detail,'input')
      filter.placeholder='E… / N…'
      const page=el(detail,'div')
      const keys=Object.keys(q.links).concat(q.labels.map(n=>'N'+n))
      let offset=0
      function render(){
        page.replaceChildren()
        const list=keys.filter(v=>v.startsWith(filter.value.toUpperCase()))
        menu(page,list.slice(offset,offset+120).map(k=>[q.name+':'+k,k]),value,set,'Facet')
        const r=row(page)
        if(offset)btn(r,'←',()=>{offset-=120;render()})
        if(list.length>offset+120)btn(r,'→',()=>{offset+=120;render()})
      }
      filter.oninput=()=>{offset=0;render()}
      render()
    }
  }
  function assembly(){
    instances()
    const x=s.items[index]
    const bar=row()
    btn(bar,L('复制实例','Duplicate'),()=>change(n=>{n.items.push({...copy(x),id:'I'+(++seq)});index=n.items.length-1}))
    btn(bar,L('删除实例','Delete'),()=>{tab=s.items.length===1?0:1;change(n=>n.items.splice(index,1))})
    const tr=row()
    const xyz=['X','Y','Z'].map((k,i)=>input(tr,k+' mm',x.pose[i]))
    btn(row(),L('应用位置','Set position'),()=>change(n=>{n.items[index].pose.splice(0,3,...xyz.map(v=>v()))}))
    const rt=row()
    menu(rt,['X','Y','Z'].map(k=>[k,k]),axis,v=>axis=v,'Axis')
    const ang=input(rt,'°',angle)
    btn(rt,L('绕零件原点旋转','Rotate at origin'),()=>change(n=>{
      angle=ang()
      const t=angle*Math.PI/180,c=Math.cos(t),v=Math.sin(t),r=n.items[index].pose,k='XYZ'.indexOf(axis)
      for(let j=0;j<3;j++){
        const a=3+3*((k+1)%3)+j,b=3+3*((k+2)%3)+j
        ;[r[a],r[b]]=[c*r[a]-v*r[b],v*r[a]+c*r[b]]
      }
    }))
    text(L('A 基准 · 移动 B · 仅定位，不建立连接','A fixed, move B · positioning only'))
    refs()
    const off=input(row(),L('偏距 mm','Offset mm'),0)
    const bar2=row()
    for(const ax of [false,true])btn(bar2,ax?L('圆柱同轴','Coaxial'):L('平面贴合','Mate'),()=>refresh(copy(s),[A,B,off(),ax]))
  }
  function assign(){
    instances()
    const x=s.items[index],o=model.objects[index],p=x.overrides[region]||x.props
    menu(root,o.sections.map(k=>[k,k+(x.overrides[k]?' ✓':'')]),region,v=>{region=v;draw()},'Section')
    const regionBar=row()
    if(o.sections.length>1&&o.sections.length<=8)for(const key of o.sections)
      btn(regionBar,key,()=>{region=key;draw()},region===key)
    const kinds=o.sectionTypes?.[region]||Object.keys(o.quality)
    const shell=kinds.some(k=>k.startsWith('S')),beam=kinds.includes('B31')
    if(region==='ALL')btn(row(),'E × 0.5',()=>change(n=>n.items[index].props.E/=2))
    const fields={}
    const r=row()
    for(const [k,t] of Object.entries({density:L('密度 kg/m³','Density kg/m³'),E:'E MPa',nu:'ν',...(shell?{t:L('壳厚 mm','Shell t'),offset:L('壳偏置比','Shell offset')}:{}),...(beam?{b:'B31 b · mm',h:'B31 h · mm'}:{})}))fields[k]=input(r,t,p[k]??(k==='density'?'':0))
    const materials=el(root,'details')
    el(materials,'summary',L('本机材料库 · 新建 / 复用','Materials · New / reuse'))
    const field=k=>r.querySelectorAll('input')[Object.keys(fields).indexOf(k)]
    const libKey='pocket-isotropic-v1'
    const saveBar=row(materials),name=el(saveBar,'input')
    name.placeholder=L('材料名','Material name');name.maxLength=32
    name.style.cssText='min-width:0;flex:1'
    const choices=el(materials,'div')
    function listMaterials(save){
      try{
        const lib=JSON.parse(localStorage.getItem(libKey)||'[]')
        if(save){
          const item={name:name.value.trim(),E:fields.E(),nu:fields.nu(),density:fields.density()}
          if(!item.name||lib.some(v=>v.name===item.name)||lib.length>=64||!(item.E>=.001&&item.E<=1e8)||
            item.nu===null||item.nu<-.95||item.nu>.499||item.density!==null&&!(item.density>=1e-6&&item.density<=1e6))
            throw Error(L('请检查新名称、E、ν 和密度','Check name, E, ν and density'))
          lib.push(item);localStorage.setItem(libKey,JSON.stringify(lib));name.value=''
        }
        choices.replaceChildren()
        for(const v of lib)btn(choices,v.name,()=>{
          for(const k of ['density','E','nu'])field(k).value=v[k]??''
        })
      }catch(e){choices.textContent=e.message}
    }
    btn(saveBar,L('存为材料','Save material'),()=>listMaterials(true))
    listMaterials(false)
    const d=row(),normal=beam&&p.direction.map((v,i)=>input(d,'n₁ '+'XYZ'[i],v))
    if(!src(x))return
    const solid=src(x).solid
    const seed=solid?input(row(),L('种子 mm','Seed mm'),x.seed):null
    text(L('单元 · ','Elements · ')+kinds.join(' / ')+(solid?L(' · 自动',' · automatic'):L(' · 继承',' · inherited')))
    if(!solid)text(L('孤立网格 · 不可重划','Mesh only · no remesh'))
    function apply(all){
      change(n=>{
        const props={t:p.t,b:p.b,h:p.h,direction:beam?normal.map(f=>f()):p.direction}
        for(const k in fields)if((k!=="offset"||fields[k]()!==0)&&(k!=="density"||fields[k]()!==null))props[k]=fields[k]()
        for(const z of all?n.items:[n.items[index]]){
          if(region==='ALL')z.props=props;else z.overrides[region]=props
          if(seed&&z.seed)z.seed=seed()
        }
      })
    }
    const buttons=row()
    btn(buttons,L('应用本区','Apply region'),()=>apply(false),true)
    if(region==='ALL')btn(buttons,L('全部实例赋值','Apply defaults to all'),()=>apply(true))
    if(x.overrides[region])btn(buttons,L('取消覆盖','Clear override'),()=>change(n=>delete n.items[index].overrides[region]))
    for(const [t,q] of Object.entries(o.quality))text(t+' × '+q.count+' · min '+q.minimum.toPrecision(4)+(q.minimum>=q.limit?' ≥ ':' < ')+q.limit)
    if(region==='ALL'&&Object.keys(x.overrides).length)text(L('默认赋值保留局部覆盖。','Defaults retain overrides.'))
    if(beam)text(L('梁方向用零件坐标。','Beam axes are local.'))
  }
  const types={fix:L('固定','Fix'),u:L('位移','Displacement'),ur:L('转角','Rotation'),force:L('总力','Total force'),moment:L('力矩','Moment'),pressure:L('面压','Pressure'),gravity:L('重力','Gravity'),rpU:'RP U',rpUR:'RP UR',rpForce:'RP F',rpMoment:'RP M',tie:'Tie',contact:L('无摩擦','Frictionless'),couple:L('运动耦合','Kinematic'),weld:L('刚接','Weld'),pin:L('铰接','Pin')}
  const paired=t=>['tie','contact','weld','pin'].includes(t)
  const link=t=>paired(t)||t==='couple'
  const units={moment:'N·mm',rpMoment:'N·mm',ur:'rad',rpUR:'rad',u:'mm',rpU:'mm',gravity:'mm/s²',pressure:'MPa'}
  const dof=i=>['U1','U2','U3','UR1','UR2','UR3'][i-1]
  const steps=()=>s.stepInfo||Array.from({length:s.steps},(_,i)=>({name:L('静力步 ','Static ')+(i+1),increments:4}))
  const title=i=>i?steps()[i-1]?.name||'?':L('所有步','All steps')
  let panel='bc',which=0,scope=0
  function reset(){draft=null;editing=-1;role='A'}
  function selection(ref){
    const o=obj(ref)
    if(!o)return []
    const k=ref.split(':')[1]
    if(k==='ALL')return o.labels
    if(/^N\d+$/.test(k))return [Number(k.slice(1))]
    if(o.groups?.[k])return o.groups[k]
    return o.faces.find(([e,j])=>'E'+e+'.S'+j===k)?.[2].map(i=>o.labels[i])||[]
  }
  function pins(){
    const points=new Map()
    const pair=tab===1||paired(draft?.type)||panel==='links'&&!draft
    for(const [ref,color] of [[A,1],[B,2]]){
      if(!obj(ref)||!pair&&color===2)continue
      const id=obj(ref).name, m=points.get(id)||new Map()
      for(const n of selection(ref))m.set(n,color)
      points.set(id,m)
    }
    return {pins:points}
  }
  function describe(c){
    const label=types[c.type]+' · '+(c.rpKey?c.rpKey+' / ':'')+c.a
    const where=' · '+title(c.step)
    if(c.type==='fix')return label+' · '+(c.dofs?.map(dof).join(', ')||L('全部有效自由度','All active DOFs'))+where
    if(c.type==='tie'||c.type==='contact')return types[c.type]+' · '+L('从面 ','Secondary ')+c.a+' → '+L('主面 ','Main ')+c.b+
      (c.type==='contact'?L(' · 硬接触、可分离、小滑移',' · Hard, separable, small sliding'):L(' · 绑定、不调整',' · Bonded, no adjustment'))
    if(c.type==='pin'||c.type==='weld')return label+' → '+c.b
    if(c.type==='couple')return label+' → ('+c.rp.join(', ')+') mm · '+(c.dofs||[1,2,3]).map(dof).join(', ')
    if(c.type==='pressure')return label+' · '+c.value+' MPa'+where
    return label+' · '+(c.frame==='global'?L('全局','Global '):L('零件','Part '))+(c.direction?'('+c.direction.join(',')+')':'XYZ'[c.axis-1])+' '+c.value+' '+(units[c.type]||'N')+where
  }
  function stepPanel(){
    const list=steps()
    which=Math.min(which,list.length-1)
    const current=list[which]
    const used=s.rows.filter(x=>x.step===which+1)
    const bar=row()
    for(const [i,item] of list.entries())btn(bar,(i+1)+' · '+item.name,()=>{which=i;draw()},which===i)
    const name=el(root,'input')
    name.style.cssText='width:100%;height:42px'
    name.maxLength=32;name.value=current.name;name.setAttribute('aria-label','Step name')
    const incr=input(row(),L('初始增量 1/n · n (1–20)','Initial increment 1/n · n (1–20)'),current.increments)
    function update(arr){
      // Track the step object through reorder. Never transfer a deleted step's loads.
      const positions=list.map(it=>arr.indexOf(it)+1)
      scope=scope?positions[scope-1]:0
      change(n=>{
        n.steps=arr.length;n.stepInfo=arr
        n.rows=n.rows.filter(c=>!c.step||positions[c.step-1]).map(c=>c.step?{...c,step:positions[c.step-1]}:c)
      })
    }
    const r=row()
    btn(r,L('应用','Apply'),()=>{
      const next=copy(list)
      next[which]={name:name.value.trim(),increments:incr()}
      change(n=>n.stepInfo=next)
    },true)
    btn(r,L('＋ 静力步','+ Static'),()=>{
      const names=list.map(it=>it.name);let i=1
      const prefix=L('静力步 ','Static ')
      while(names.includes(prefix+i))i++
      which=list.length;update([...list,{name:prefix+i,increments:4}])
    }).disabled=list.length>=8
    for(const d of [-1,1])btn(r,d<0?L('↑ 前移','↑ Earlier'):L('↓ 后移','↓ Later'),()=>{
      const next=list.slice();next.splice(which,1);which+=d;next.splice(which,0,current);update(next)
    }).disabled=!list[which+d]
    btn(r,L('删除步','Delete step'),()=>{
      if(!confirm(L('一并删除本步专属条件 ','Also remove step-specific rows: ')+used.length+'?'))return
      update(list.filter(it=>it!==current))
    }).disabled=list.length===1
    text(L('本步专属条件 ','Step-specific rows ')+used.length+' · '+L('静力 · 归一化时间 1','Static · normalized time 1'))
    for(const v of used)text(describe(v))
  }
  function conditions(){
    const nav=row()
    for(const [id,label] of [['bc',L('载荷 / 支承','Loads / BC')],['links',L('连接','Links')],['steps',L('分析步','Steps')]]){
      btn(nav,label,()=>{panel=id;reset();draw()},panel===id)
    }
    if(panel==='steps')return stepPanel()
    const links=panel==='links'
    const options=[[0,title(0)],...steps().map((v,i)=>[i+1,v.name])]
    if(!links)menu(root,options.map(([i,t])=>[i,L('查看 · ','Show · ')+t]),scope,v=>{scope=Number(v);reset();draw()},'Filter by step')
    const itemList=el(root,'div')
    const mode=row()
    btn(mode,L('＋ 新条件','New condition'),()=>{reset();draw()})
    if(!draft)draft={type:links?'tie':'fix',axis:3,frame:'global',value:0,step:links?0:scope,rp:[0,0,0]}
    const c=draft
    const points=s.rows.filter((v,i)=>i!==editing&&v.active&&v.type==='couple')
    const rps=points.filter(v=>v.rpKey)
    const rotational=new Set(obj(A)?.rotations)
    const ids=selection(A)
    const canRotate=ids.length>0&&ids.every(n=>rotational.has(n))
    const choices=row()
    for(const [k,t] of Object.entries(types)){
      if(link(k)!==links)continue
      const b=btn(choices,t,()=>{
        if(k===c.type)return
        delete c.dofs;delete c.rpKey;delete c.direction
        c.rp=[0,0,0];c.value=0;c.type=k;role='A'
        if(k==='gravity'&&!/:(ALL|EL_SET_.*)$/.test(A))A=obj(A).name+':ALL'
        if(k.startsWith('rp'))A=points[0].a
        draw()
      },k===c.type)
      b.disabled=k.startsWith('rp')&&!points.length
    }
    const pair=paired(c.type),isRP=c.type.startsWith('rp')
    if(!pair)role='A'
    if(isRP){
      const target=points.find(v=>v.a===A)
      menu(root,points.map(v=>[v.a,(v.rpKey||'RP')+' · '+v.a+' ('+v.rp.join(', ')+')']),A,v=>{A=v;draw()},'RP')
      if(target){c.rp=target.rp;if(target.rpKey)c.rpKey=target.rpKey;else delete c.rpKey}
    }else{
      if(pair)text(['pin','weld'].includes(c.type)?L('A 梁壳节点 → B 壳面、边或节点','A beam/shell nodes → B shell or nodes'):L('A 从面 → B 主面 · 相反重合平面','A secondary → B main · opposing solid faces'))
      if(c.type==='contact')text(L('硬接触 · 可分离 · 小滑移','Hard contact · separation allowed · small sliding'))
      refs()
    }
    if(c.type==='couple'){
      const used=new Set(s.rows.map(v=>v.rpKey))
      let id=1
      while(used.has('RP'+id))id++
      const old=s.rows[editing]
      if(!c.rpKey&&old?.type!=='couple')c.rpKey='RP'+id
      const own=old?.rpKey&&!rps.some(v=>v.rpKey===old.rpKey)?old.rpKey:'RP'+id
      const choices=[[own,L('独立参考点 ','Independent ')+own],...Array.from(new Set(rps.map(v=>v.rpKey))).map(k=>[k,L('复用 ','Reuse ')+k])]
      if(!c.rpKey)choices.unshift(['',L('已有区域参考点','Legacy RP')])
      menu(root,choices,c.rpKey||'',v=>{c.rpKey=v;c.rp=copy(rps.find(q=>q.rpKey===v)?.rp||c.rp);draw()},'Coupling RP')
      const shared=rps.some(v=>v.rpKey===c.rpKey)
      btn(row(),L('RP → 节点均心','RP → node mean'),()=>{
        const o=obj(A),chosen=new Set(ids),sum=[0,0,0]
        o.labels.forEach((v,i)=>{if(chosen.has(v))o.xyz[i].forEach((x,j)=>sum[j]+=x)})
        c.rp=sum.map(v=>Number((v/ids.length).toPrecision(10)));draw()
      }).disabled=shared||!ids.length
      const r=row()
      for(let i=0;i<3;i++){
        const f=input(r,'XYZ'[i]+' mm',c.rp[i]),a=r.lastChild.lastChild
        a.disabled=shared
        a.oninput=()=>c.rp[i]=f()
      }
    }
    if(['fix','couple'].includes(c.type)){
      const r=row(),values=c.dofs||(canRotate&&c.type==='fix'?[1,2,3,4,5,6]:[1,2,3])
      for(let i=1;i<=6;i++)btn(r,dof(i),()=>{
        c.dofs=values.includes(i)?values.filter(v=>v!==i):[...values,i].sort();draw()
      },values.includes(i)).disabled=i>3&&!canRotate&&!c.dofs?.includes(i)
    }
    if(!links){
      if(!['fix','pressure'].includes(c.type)){
        const axes=row()
        for(let k=1;k<=3;k++)btn(axes,'XYZ'[k-1],()=>{delete c.direction;c.axis=k;draw()},!c.direction&&k===c.axis)
        if(['force','moment','rpForce','rpMoment','gravity'].includes(c.type)){
          btn(axes,L('向量','Vector'),()=>{c.direction=[1,2,3].map(k=>Number(k===c.axis));draw()},!!c.direction)
          if(c.direction){
            const v=row()
            c.direction.forEach((x,i)=>{
              const value=input(v,'n'+'XYZ'[i],x)
              v.lastChild.lastChild.oninput=()=>c.direction[i]=value()
            })
          }
        }
        btn(axes,c.frame==='global'?L('全局','Global'):L('零件系','Part'),()=>{c.frame=c.frame==='global'?'part':'global';draw()})
      }
      if(c.type!=='fix'){
        const t={pressure:L('正值向内 · MPa','Inward · MPa'),force:L('总力 · 等分 N','Equal shares · N'),gravity:L('实例或单元集 · mm/s²','Instance or element set · mm/s²')}[c.type]||types[c.type]+' · '+(units[c.type]||'N')
        const r=row(),val=input(r,t,c.value)
        r.querySelector('input').oninput=()=>c.value=val()
        if(c.type==='u')btn(r,'1 mm',()=>{c.value=1;draw()})
        if(['force','rpForce'].includes(c.type))btn(r,'+1000 N',()=>{c.value=1000;draw()})
      }
      menu(root,options,c.step,v=>c.step=Number(v),'Step')
    }
    const save=()=>{
      const z=copy({...c,a:A,b:pair?B:'',active:editing<0||s.rows[editing].active,refs:[obj(A).ref,...(pair?[obj(B).ref]:[])]})
      if(!links&&scope&&z.step)scope=z.step
      change(n=>{if(editing===-1)n.rows.push(z);else n.rows[editing]=z})
      reset()
    }
    const unavailable=(!ids.length||pair&&!selection(B).length)?L('请重选区域','Select again'):
      pair&&obj(A)===obj(B)?L('请选择不同实例','Choose different instances'):
      c.type==='couple'&&ids.length<3?L('至少三个不共线节点','Select 3+ non-collinear nodes'):
      ['moment','ur'].includes(c.type)&&!canRotate?L('请选梁壳节点','Select beam or shell nodes'):
      !c.dofs?.length&&c.dofs?L('请选择自由度','Choose DOFs'):
      isRP&&!points.some(v=>v.a===A)?L('请选择有效参考点','Select a coupled RP'):
      c.type==='gravity'&&!/:(ALL|EL_SET_.*)$/.test(A)?L('请选择实例或单元集','Select instance or element set'):
      ['tie','contact','pressure'].includes(c.type)&&[A,...(pair?[B]:[])].some(k=>!obj(k).surfaceKeys?.includes(k.split(':')[1]))?L('请选择实体面','Select solid faces'):''
    btn(mode,editing<0?L('写入条件','Add'):L('更新并重选','Update references'),save,true).disabled=!!unavailable
    if(unavailable)text(unavailable)
    for(const [i,v] of s.rows.entries()){
      if(link(v.type)!==links||!links&&scope&&v.step&&scope!==v.step)continue
      const r=row(itemList)
      const summary=el(r,'small','#'+(i+1)+' '+describe(v)+(v.active?'':L(' · 已停用',' · Inactive')))
      summary.style.cssText='width:100%;overflow-wrap:anywhere'
      btn(r,L('编辑 #','Edit #')+(i+1),()=>{
        draft=copy(v);editing=i;role='A';A=obj(v.a)?v.a:s.items[0].id+':ALL';B=v.b&&obj(v.b)?v.b:B;draw();root.scrollTop=0})
      btn(r,v.active?L('停用','Disable'):L('启用','Enable'),()=>{reset();change(n=>n.rows[i].active=!v.active)})
      btn(r,L('删除 #','Remove #')+(i+1),()=>{reset();change(n=>n.rows.splice(i,1))})
    }
    root.append(itemList)
  }
  function check(){
    const errs=model.findings
    text('Σ nodes '+model.objects.reduce((n,o)=>n+o.xyz.length,0)+' · '+s.items.length+' / 48')
    const request=row()
    for(const o of model.objects){
      const group=el(root,'details')
      el(group,'summary',o.name+' · '+o.xyz.length+L(' 节点',' nodes')+' · '+Object.entries(o.quality).map(([k,v])=>k+' × '+v.count).join(' / '))
      for(const [k,v] of Object.entries(o.quality))el(group,'div',k+L(' 最低质量 ',' minimum ')+v.minimum.toPrecision(4)+(v.minimum>=v.limit?' ≥ ':' < ')+v.limit)
    }
    for(const [i,f] of errs.entries()){
      const b=btn(row(),(i+1)+' · '+f.level+' '+f.message+' '+[f.source,f.other].filter(x=>x!=null).map(x=>'#'+(x+1)).join('/')+
        ' '+[f.instance,f.node!=null?'N'+f.node:'',f.dof?'D'+f.dof:'',f.step?title(f.step):''].join(' '),()=>{
        show=true;mark=f;draw();root.scrollTop=0
      })
      b.style.color=f.level==='block'?'#aa3119':'#8a5500'
    }

    if(model.inp){
      const details=el(root,'details');el(details,'summary',L('输入关键字预览','Keyword preview'))
      el(details,'small','SHA256 · '+model.inp).style.overflowWrap='anywhere'
      const pre=el(details,'pre',model.preview.join('\n'));pre.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere'
      text('ΣF N · '+JSON.stringify(model.net))
      for(const [i,c] of s.rows.entries())if(c.active)text('#'+(i+1)+' '+describe(c))
      btn(request,L('核对后申请求解','Request reviewed solve'),()=>send(s,model.inp),true).disabled=!s.rows.some(c=>c.active&&['fix','u','rpU'].includes(c.type))
    }
  }
  function draw(){
    root.replaceChildren()
    const h=row()
    h.className='g13-head'
    btn(h,L('返回任务','Jobs'),back)
    el(h,'strong',L('装配 · 线性静力','Assembly · Statics')+' · mm')
    if(notice)text(notice).style.color='#9c3900'
    const tabs=row()
    tabs.className='g13-tabs'
    const names=L(['导入','定位','属性','条件','检查'],['Import','Place','Assign','BC','Check'])
    if(!s.items.length)tab=0
    names.forEach((name,i)=>btn(tabs,name,()=>{tab=i;reset();panel='bc';region='ALL';mark=null;draw();root.scrollTop=0},tab===i).disabled=i>0&&!model)
    if(model){
      const actions=row()
      actions.className='g13-tools'
      btn(actions,show?L('收起三维','Collapse'):L('显示三维','View 3D'),()=>{show=!show;draw()})
      if(mark?.source!=null)btn(actions,L('删除冲突条件 #','Remove condition #')+(mark.source+1),()=>{show=false;change(n=>n.rows.splice(mark.source,1))})
      if(show){
      if(tab===2){
        const o=model.objects[index],ids=o.sectionElements?.[region]
        mark=ids?{regions:new Map([[o.name,new Set(ids)]])}:{instance:o.name}
      }
      const host=el(root,'div')
      host.className='g13-stage'
      assemblyPane({root:host,model,L,pick,mark:tab===1||tab===3&&panel!=='steps'?pins():mark})}
      if(model.findings.length)btn(actions,L('检查提示 ','Findings ')+model.findings.length,()=>{tab=4;draw()})
    }
    const last=root.lastElementChild
    ;[library,assembly,assign,conditions,check][tab]()
    const content=el(root,'section')
    content.className='g13-sheet'
    while(last.nextSibling!==content)content.append(last.nextSibling)
    h.querySelector('button').classList.add('g13-back')
    document.dispatchEvent(new CustomEvent('pocket-tools',{detail:tabs}))
    if(show&&model){
      const b=btn(h,L('收起','Fold'),()=>{
        content.hidden=!content.hidden
        b.textContent=content.hidden?L('展开','Open'):L('收起','Fold')
        b.setAttribute('aria-expanded',String(!content.hidden))
        window.dispatchEvent(new Event('resize'))
      })
      b.setAttribute('aria-expanded','true')
    }
  }
  try{
    const prev=JSON.parse(localStorage.getItem(store))
    if(prev?.s){seq=prev.seq;refresh(prev.s)}else draw()
  }catch{notice=L('原草稿读取失败','Draft unavailable');draw()}
}

// Bounded paired responses. Retries read only; never repeat prepare or submit.
async function generalTransfer(request,geometry,state,align=null,source=null,settings=null){
  async function get(q){
    const payload={geometry,...q}
    if(new TextEncoder().encode(JSON.stringify(payload)).length>450000)throw Error('450 kB request limit')
    const r=await request('/sol101',payload)
    if(!r.ok)throw Error('RPC '+r.status+' · check size / version')
    return r.json()
  }
  if(settings)return get({op:'preflight',settings})
  const first=await get(source?{op:'survey',source}:{op:'layout',state,align})
  if(!first.token)return first
  const {token,total}=first,pieces=[]
  if(!Number.isInteger(total)||total<1||total>103)throw Error('size')
  for(let i=0;i<total;i++){
    let part=first
    if(i){
      try{part=await get({op:'page',token,index:i})}
      catch{part=await get({op:'page',token,index:i})}
    }
    if(part.token!==token||part.index!==i||part.total!==total)throw Error('version')
    pieces.push(Uint8Array.from(atob(part.blob),x=>x.charCodeAt(0)))
  }
  const blob=new Blob(pieces)
  const h=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())
  if([...new Uint8Array(h)].map(x=>x.toString(16).padStart(2,'0')).join('')!==token)throw Error('digest')
  return new Response(blob.stream().pipeThrough(new DecompressionStream('gzip'))).json()
}
