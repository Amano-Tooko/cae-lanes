// Keep solver completion, delivery and the independent numerical checks separate.
function runLabels(j,L){
  const r=j.summary
  const ready=j.state==='completed'&&j.exitCode===0&&j.artifacts==='complete'&&r?.registered&&
    (!j.proof||j.proof===r.inp)&&Array.isArray(r.results)&&r.results.length>0&&Array.isArray(r.modes)
  const blocked=j.verdict==='failed'||r?.results?.some?.(x=>x.balance===false||x.gravityCheck?.disagreement)
  const warnings=Number.isInteger(r?.warnings)&&r.warnings>=0?r.warnings+L(' 条警告',' warnings'):L('警告未核实','Warnings unknown')
  return {ready,done:L('Abaqus 求解完成','Abaqus finished'),complete:L('结果完整','Results complete'),warnings,
    diagnosis:L('诊断 · ','Checks · ')+(blocked?L('未通过','Failed'):j.verdict==='passed'?L('通过','Passed'):L('未核验','Unchecked')),blocked}
}
function runNotes(j,L,diagnostics){
  const r=j.summary
  if(!diagnostics){
    const keys={nodal:L('节点型从面','Node-based secondary surfaces'),tie:L('Tie 配对','Tie pairs'),
      constraint:L('过约束检查','Overconstraint checks'),beam:L('梁曲率与扭转','Beam curvature / twist'),
      distortion:L('网格畸变','Distortion'),other:L('其他','Other')}
    const items=Object.entries(j.warningGroups||{})
    const lines=items.length&&items.reduce((a,[k,n])=>a+n,0)===r.warnings?
      items.map(([k,n])=>(keys[k]||keys.other)+' × '+n):[]
    if(r.warnings!==0)lines.push(L('完整警告见电脑端 DAT / MSG / STA','Full warnings in workstation DAT / MSG / STA'))
    for(const [set,n] of Object.entries(r.warningCounts||{}))
      lines.push(set+' · '+n+L(' 个单元',' elements'))
    return lines
  }
  const notes=[r.massTonnes==null?L('总质量未核验','Mass unverified'):L('总质量 ','Mass ')+r.massTonnes+' t · '+L('独立积分未随单返回','Separate integral unavailable')]
  for(const [i,s] of r.results.entries()){
    const g=s.gravityCheck
    notes.push((s.name||'S'+(i+1))+' · ΔF '+s.err.toPrecision(6)+' N'+(g?.thresholdN!=null?L(' · 门槛 ',' · Limit ')+g.thresholdN+' N':''))
    if(g)notes.push(L('单位方向对照 ','Unit direction ')+g.unitErr.toPrecision(5)+' N'+(g.disagreement?L(' · 判定分歧，未放行',' · Disagreement, not accepted'):''))
  }
  notes.push(L('支承与充液需按工况确认 · 收敛未验证','Check applicable support and fill assumptions · Convergence unverified'))
  return notes
}
function reviewStudio({root,L,rows,id,initial,back,rpc,send,fetchField,openConditions,run}){
  let view=initial,mesh=false,cut=0,part=-1,target=null,trim=false,loading=false,notice='',disconnect,field=null,fields=new Map(),seq=0
  const ui=document.createElement('section')
  ui.className='rv12'
  root.replaceChildren(ui)
  const add=(p,tag,txt='',cl='')=>{const n=document.createElement(tag);n.className=cl;n.textContent=txt;p.append(n);return n}
  add(ui,'style',`
    dialog[open]:has(>.rv12){position:fixed!important;inset:0!important;padding:0!important;border:none!important;border-radius:0!important;margin:0!important;max-width:none!important;max-height:none!important;width:100vw!important;height:100dvh!important;overflow:hidden!important;background:white}
    .rv12{--sea:#006c68;--ink:#143841;position:relative;height:100%;width:100%;display:grid;grid-template-rows:auto minmax(0,1fr) auto;color:var(--ink);background:#eef5f6;font:14px/1.35 system-ui,sans-serif;text-align:left;padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom);isolation:isolate}
    .rv12 *,.rv12{box-sizing:border-box;min-width:0;letter-spacing:normal}
    .rv12 button,.rv12 select,.rv12 input{position:static;cursor:pointer;margin:0;border:1px solid #c8d8dc;border-radius:10px;background:white;color:var(--ink);width:auto;max-width:100%;min-height:41px;height:auto;line-height:1.15;font:600 14px/1.2 system-ui;padding:7px 10px;white-space:normal;display:flex;align-items:center;justify-content:center;gap:5px;box-shadow:none}
    .rv12 button:active,.rv12 button.active{color:var(--sea);background:#dff3ee;border-color:#74b5af}
    .rv12 button.go{background:var(--sea);color:white;border-color:transparent}
    .rv12 button:disabled{opacity:.45;cursor:default}
    .rv12 .bar,.rv12 .line,.rv12 .rail,.rv12 .tabs{display:flex;gap:5px;align-items:center}
    .rv12 .bar{background:#103941;color:white;padding:6px 9px}
    .rv12 .bar button{color:white;background:#204a51;border:0;padding:6px 8px}
    .rv12 .bar span{font-size:12px;color:#ffd99a}
    .rv12 .bar b{flex:1;font-size:16px}
    .rv12 .body{display:grid;min-height:0;grid-template-rows:minmax(0,1fr) auto}
    .rv12 .scene{display:flex;flex-direction:column;min-height:0;background:radial-gradient(ellipse at 48% 38%,#fff,#e5eff2)}
    .rv12 .rail{padding:5px 8px;background:#fff;border-bottom:1px solid #dce6e8}
    .rv12 .rail button{flex:1 1 auto;padding:5px 2px;gap:3px;border:none;font-size:13px;white-space:nowrap}
    @media(max-width:395px){.rv12 .rail button svg{display:none}.rv12 .rail{gap:2px}}
    .rv12 .viz{position:relative;flex:1;min-height:0;overflow:hidden}
    .rv12 .canvas{position:absolute;inset:0}
    .rv12 .status,.rv12 .meter{font-size:13px;font-weight:600;padding:5px 11px;overflow-wrap:anywhere}
    .rv12 .status{display:flex;align-items:center;gap:6px;color:#194954}
    .rv12 .status span{flex:1;white-space:nowrap;text-overflow:ellipsis;overflow:hidden}
    .rv12 .status small{font-size:12px;font-weight:500;color:#455e66}
    .rv12 .zoom{position:absolute;right:6px;bottom:5px;display:grid;gap:4px}
    .rv12 .zoom button{width:40px;font-size:20px;background:#ffffffde}
    .rv12 .meter:empty{display:none}
    .rv12 .gradient{height:7px;border-radius:6px;margin:4px 0;background:linear-gradient(90deg,hsl(220 72% 47%),hsl(166 72% 47%),hsl(112 72% 47%),hsl(58 72% 47%),hsl(4 72% 47%))}
    .rv12 .panel{background:white;padding:7px 10px;max-height:min(36dvh,280px);overflow:auto;overscroll-behavior:contain;border-top:1px solid #c3d5d8}
    .rv12 .panel:empty{display:none}
    .rv12 .rv-cats{display:flex;flex-wrap:wrap;gap:2px}
    .rv12 .rv-cats button{padding:3px 6px;font-size:13px;flex:auto;min-height:37px}
    .rv12 .line{margin:4px 0;flex-wrap:wrap}
    .rv12 .line>*{flex:auto}
    .rv12 .line input,.rv12 .line select{width:70px;flex-grow:2;font-size:16px;display:block}
    .rv12 .line select{font-size:14px;white-space:nowrap;text-overflow:ellipsis;padding-inline:6px}
    .rv12 .line label{font-size:13px;flex:0 0 auto}
    .rv12 .line .title{font-size:14px;color:var(--sea);flex:1}
    .rv12 .line button{overflow-wrap:anywhere}
    .rv12 .line .short{flex:0 0 auto}
    .rv12 .line .wide{width:100%;text-align:left;justify-content:flex-start;overflow-wrap:anywhere}
    .rv12 .msg{font-size:13px;overflow-wrap:anywhere;padding:5px 2px}
    .rv12 .warn{color:#8a410b;background:#fff1d9;border-radius:7px;padding:6px}
    .rv12 .tabs{gap:0;background:white;border-top:1px solid #d2dfe2}
    .rv12 .tabs button{flex:1;flex-direction:column;border:0;border-radius:0;font-size:12px;padding:6px 1px;min-height:56px;gap:3px}
    .rv12 .tabs:has(>:nth-child(5)) button{font-size:12px;overflow-wrap:anywhere;text-align:center}
    .rv12 .tabs:has(>:nth-child(5)) button:nth-child(n+4){flex-grow:1.45}
    .rv12:has(.tabs>:nth-child(5)) .status span{white-space:normal;overflow-wrap:anywhere}
    html[lang=en] .rv12 .tabs:has(>:nth-child(5)) button:first-child{min-width:86px}
    .rv12 .bar b{overflow-wrap:anywhere}
    .rv12 svg{height:20px;width:20px;flex-shrink:0}
    .rv12 .tabs button.active{box-shadow:inset 0 3px var(--sea)}
    .rv12 .tabs button.ready{box-shadow:inset 0 3px #96b3b2}
    .rv12 .notice{font-size:13px;color:#8a410b;background:#fff1d9;padding:6px 10px;overflow-wrap:anywhere}
    .rv12 .notice:empty{display:none}
    @media(min-aspect-ratio:6/5),(min-width:780px){
      .rv12 .body{grid-template-rows:minmax(0,1fr);grid-template-columns:minmax(0,1fr) auto}
      .rv12 .panel{max-height:none;width:clamp(260px,35vw,360px);border:0;border-left:1px solid #cbdbdc}
      .rv12 .tabs button{flex-direction:row;min-height:45px;font-size:14px;gap:7px}
      .rv12 .bar{padding:3px 8px}
      .rv12 .rail{padding:2px 6px}
      .rv12 .scene{position:relative;padding-left:76px}
      .rv12 .rail{position:absolute;left:0;top:0;bottom:0;width:76px;display:flex;flex-direction:column;overflow:auto;gap:2px;border-right:1px solid #d3e4e6}
      .rv12 .rail button{width:100%;flex:1 0 40px}
      .rv12 .rail svg{display:none}
    }
    @media(max-width:575px) and (max-height:520px){
      .rv12 .body{grid-template-columns:1fr;grid-template-rows:minmax(0,1fr) auto}
      .rv12 .panel{width:auto;max-height:38dvh}
      .rv12 .scene{padding:0}
      .rv12 .rail{position:static;width:100%;display:flex;flex-direction:row;overflow:auto}
    }
  `)
  const bar=add(ui,'div','','bar'), body=add(ui,'div','','body'),tabs=add(ui,'div','','tabs')
  const scene=add(body,'div','','scene'),box=add(body,'div','','panel')
  const rail=add(scene,'div','','rail'), status=add(scene,'div','','status'),viz=add(scene,'div','','viz')
  const mount=add(viz,'div','','canvas'),meter=add(scene,'div','','meter'),note=add(scene,'div','','notice')
  const zoom=add(viz,'div','','zoom')
  const line=()=>add(box,'div','','line')
  const say=(s,w=false)=>add(box,'div',s,w?'msg warn':'msg')
  const icons={
    tree:'M4 3v15h6M4 7h6M10 4h10v6H10zM10 15h10v6H10z',
    prop:'M3 6h6m4 0h8M3 18h10m4 0h4M9 3v6m8 6v6M3 12h12m4 0h2M15 9v6',
    grid:'M4 4h16v16H4zM4 12h16M12 4v16M4 12l8-8m0 16 8-8',
    fix:'M12 3v6M4 15l8-6 8 6zM3 19h18M7 19l-2 3m8-3-2 3m8-3-2 3',
    data:'M3 19h18M5 16v-5m7 5V6m7 10V3',
    log:'M5 3h14v18H5zM9 8h6m-6 4h6m-6 4h3',
    undo:'M9 5 3 11l6 6M3 11h12a5 5 0 0 1 0 10',
    fit:'M3 9V3h6m6 0h6v6m0 6v6h-6M9 21H3v-6'
  }
  function button(p,s,fn,c='',icon=''){
    const b=add(p,'button',s,c)
    if(icon)b.insertAdjacentHTML('afterbegin','<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="'+icons[icon]+'"/></svg>')
    b.onclick=fn
    return b
  }
  function select(p,a,value,fn,name){
    const x=add(p,'select')
    x.setAttribute('aria-label',name)
    for(const [v,t] of a)x.add(new Option(t,v))
    x.value=String(value);x.onchange=()=>fn(x.value)
    return x
  }
  const iconsFor=['tree','prop','grid','fix','data']
  const label=(o,e)=>o.name+' · E'+e
  const cam={rx:.48,ry:-.65,zoom:.88,hidden:new Set(),max:0,u:null,mult:0,center:null}
  function fit(){cam.center=null;cam.zoom=.88;cam.rx=.48;cam.ry=-.65;target=null}
  let mixed=new Set(),regions=new Map(),pins=null
  const inPart=(o,e)=>part===view.objects.indexOf(o)||regions.get(o.part)?.has(e)
  cam.visible=(o,e,ids)=>{
    if(field?.stress&&!fields.get(o.name)?.has(e))return false
    return !cut||(cut===1?ids.length===2||!mixed.has(o.name):ids.length===2)
  }
  cam.paint=(g,o,e,q,stress,u)=>{
    const bar=q.length===2
    const chosen=(!field&&inPart(o,e))||(target&&target.o===o&&target.e===e)
    if(bar){
      g.lineWidth=chosen?9:cut===2?6:3.6
      g.lineCap='round'
      if(chosen||(!stress&&!u))g.strokeStyle=chosen?'#ed5611':'#154857'
    }else if(!stress&&!u){
      const [[x,y,z],[X,Y,Z],[a,b,c]]=q
      const i=(Y-y)*(c-z)-(Z-z)*(b-y),j=(Z-z)*(a-x)-(X-x)*(c-z),l=(X-x)*(b-y)-(Y-y)*(a-x)
      const light=Math.round(Math.abs((-.36*i-.68*j+.64*l)/(Math.hypot(i,j,l)||1))*100)/100
      g.fillStyle=chosen?'hsl(29 95% '+(52+22*light)+'%)':'hsl('+(mixed.has(o.name)?193:169)+' 50% '+(33+35*light)+'%)'
      g.strokeStyle=mesh?(chosen?'#944b12':'#234956'):g.fillStyle
      g.lineWidth=1.2
    }else if(mesh){g.strokeStyle='#143d575c';g.lineWidth=1}
  }
  cam.overlay=()=>{}
  const nodeKey=([o,k])=>o+'#'+k
  function support(){
    const s=view.support
    const slave=new Map()
    for(const tie of s.secondary)for(const node of tie.nodes){
      const k=nodeKey(node)
      if(!slave.has(k))slave.set(k,[])
      slave.get(k).push(tie)
    }
    const nodes=s.fixed.filter(n=>!trim||!slave.has(nodeKey(n)))
    return {nodes,hits:nodes.filter(n=>slave.has(nodeKey(n))),slave}
  }
  for(const n of [1,-1])button(zoom,n>0?'＋':'−',()=>{
    cam.zoom=Math.min(12,Math.max(.25,cam.zoom*(n>0?1.28:1/1.28)))
    cam.draw()
  }).setAttribute('aria-label',n>0?L('放大','Zoom in'):L('缩小','Zoom out'))

  let prep=initial.editor
  let reading=!prep?.saved, named=false, tieIndex=0,linkIndex=0,confirm=false
  const alias=(name,short)=>named?name:short
  const setFlag=(key,n,val)=>writeDraft({[key]:config[key].map((v,i)=>i===n?val:v)})
  let saved=prep?.saved, config=saved?.settings||prep?.default
  let nParts=saved?prep.parts.length:0, built=saved?initial.objects.length:0, locked=!!saved
  let stage=0,slot=prep?.movable[0],region=prep?.regions.findIndex(x=>x.kind==='SHELL')
  if(region<0)region=0
  let wire=0,loadStep=0,connectKind=0,refined=null,showLocal=false,paired=true
  const setMsg=(s)=>{notice=s;draw()}
  async function ask(task,value,done){
    if(loading)return
    loading=true
    note.textContent=L('正在核对副本…','Checking copy…')
    try{
      const a=await rpc(null,null,{native:id,editor:initial.guided,task,value})
      if(!a||a.error)throw Error()
      done(a)
    }catch(e){notice=L('未确认 · 请核对映射和输入','Not confirmed · Check selection')}
    finally{loading=false;draw()}
  }
  function writeDraft(changes){
    ask('draft',{...config,...changes},a=>{
      if(!a.settings)throw Error()
      saved=a;config=a.settings
      confirm=false
      notice=
        prep.local&&a.original?L('保留局部网格 · 属性已还原','Refined mesh · Edits reset'):a.original?L('已还原原网格副本','Source restored'):L('INP 已写入并回读 · 未求解','INP verified · Not solved')
    })
  }
  function switchMesh(to){
    confirm=false
    ask('mesh',{from:saved.proof,to},a=>{
      if(!a.editor?.saved||a.editor.saved.mesh!==to)throw Error()
      initial=view=a;prep=a.editor;config=(saved=prep.saved).settings
      region=wire=tieIndex=linkIndex=loadStep=connectKind=0
      slot=prep.movable[0];refined=null;showLocal=trim=false;part=-1
      fit()
      notice=L('已切换网格 · 请重查支承与连接','Mesh changed · Recheck support and links')
    })
  }
  const focus=(who,e)=>{
    const o=view.objects.find(x=>x.name===who),ids=o.faces.find(x=>x[0]===e)[2]
    target={o,e};cut=0
    cam.center=[0,1,2].map(j=>ids.reduce((s,n)=>s+o.xyz[n][j],0)/ids.length)
    cam.zoom=initial.registered?2.2:4;draw()
  }
  cam.overlay=(g,faces)=>{
    if(!target)return
    const f=faces.find(x=>x.obj===target.o&&x.id===target.e)
    if(!f)return
    g.beginPath();for(const pt of f.q)g.lineTo(pt[0],pt[1])
    g.closePath();g.strokeStyle='#112b38';g.lineWidth=10;g.stroke()
    g.strokeStyle='#ffdc42';g.lineWidth=5;g.stroke()
    if(initial.registered){
      const [x,y]=[0,1].map(i=>f.q.reduce((a,p)=>a+p[i],0)/f.q.length)
      g.beginPath();g.arc(x,y,33,0,2*Math.PI);g.strokeStyle='#16303e';g.lineWidth=8;g.stroke()
      g.strokeStyle='white';g.lineWidth=4;g.stroke()
      // Project the whole model at the same orientation so the isolated peak has context.
      const w=Math.min(188,Math.floor(g.canvas.width*.29),Math.floor(g.canvas.height*.38))
      if(w>95){
        g.save()
        g.fillStyle='#f6fbfbea';g.fillRect(16,16,w,w)
        const ratio=.66*w/(cam.zoom*Math.min(g.canvas.width/1.45,g.canvas.height/1.55))
        const a=Math.cos(cam.ry),b=Math.sin(cam.ry),d=Math.cos(cam.rx),e=Math.sin(cam.rx)
        const lo=[Infinity,Infinity,Infinity],hi=lo.map(v=>-v)
        for(const o of initial.objects)for(const p of o.xyz)for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i])}
        const [u,v,z]=cam.center.map((c,i)=>c-(lo[i]+hi[i])/2)
        const px=16+w/2+.66*w*(a*u+b*z)/cam.span,py=16+w/2-.66*w*(d*v-e*(a*z-b*u))/cam.span
        g.fillStyle='#225768';g.beginPath()
        for(const {q} of faces){
          const p=q[0]
          g.rect(px+(p[0]-x)*ratio,py+(p[1]-y)*ratio,2.4,2.4)
        }
        g.fill()
        g.beginPath();g.arc(px,py,10,0,2*Math.PI);g.fillStyle='#db4019';g.fill();g.stroke()
        g.restore()
      }
    }
  }
  function editorPanel(){
    const names=[L('装配','Build'),L('赋属性','Assign'),L('加密','Seed'),L('载荷','Loads'),L('连接','Links'),L('核对','Check')]
    const b=(p,t,fn,c='')=>button(p,t,()=>{if(!loading)fn()},c)
    const jump=(j)=>{confirm=false;stage=j;notice='';showLocal=false;mesh=j===2;cut=j===2?2:0;part=-1;fit();draw()}
    const choose=(j)=>{region=j;cut=prep.regions[j].kind==='BEAM'?2:0;notice='';draw()}
    const inp=(p,num)=>{const x=add(p,'input');x.type='number';x.step='any';x.value=num;return x}
    button(bar,L('返回','Back'),()=>{if(!loading){disconnect?.();back()}})
    add(bar,'b',L('装配副本','Copy'))
    add(bar,'span',L('未求解 · 未验收','Unsolved · Unverified'))
    b(bar,named?L('用代号','Aliases'):L('看名称','Names'),()=>{named=!named;draw()})
    for(const [i,name] of names.entries()){
      const el=button(tabs,name,()=>{if(!loading)jump(i)},stage===i?'active':'',iconsFor[i])
      el.disabled=i!==0&&!locked
    }
    mixed=new Set(initial.objects.filter(o=>o.faces.some(x=>x[2].length===2)&&o.faces.some(x=>x[2].length>2)).map(o=>o.name))
    for(const [i,s] of [L('全部','All'),L('内部','Inside'),L('梁系','Beam')].entries())
      b(rail,s,()=>{cut=i;draw()},i===cut?'active':'')
    b(rail,L('网格线','Mesh'),()=>{mesh=!mesh;draw()},mesh?'active':'')
    button(rail,L('适配','Fit'),()=>{fit();draw()},'','fit')
    if(openConditions&&saved&&!showLocal&&(stage===3||stage===4||stage===5))
      b(rail,L('新建条件','New study'),()=>{disconnect?.();openConditions({native:id})},'go')
    if(stage!==0)b(rail,L('还原','Reset'),()=>{showLocal=false;writeDraft(prep.default)})
    const full=initial.objects.length
    add(status,'span',names[stage]+' · '+(reading?full:built)+'/'+full+L(' 实例',' instances'))
    add(status,'small',prep.local?L('局部网格 · 已采用','Refined · Active'):showLocal?L('局部网格 · 预览','Refined · Preview'):initial.fromBare?L('整体划分 · mm','Global mesh · mm'):L('原网格 · mm','Source · mm'))
    note.textContent=notice
    cam.hidden=new Set(reading?[]:initial.objects.slice(built).map(o=>o.name))
    view=showLocal?{...initial,objects:refined.objects}:stage===0?view:initial
    pins=new Map(view.objects.map(o=>[o.name,new Map()]))
    regions=new Map()
    function markSets(patches,color){
      for(const [name,type,ids] of patches){
        const o=view.objects.find(o=>o.name===name)
        if(type==='NSET')for(const n of ids)pins.get(name).set(n,color)
        else{
          const words=new Set(ids)
          for(const [e,_,nodes] of o.faces)if(words.has(e))for(const j of nodes)pins.get(name).set(o.labels[j],color)
        }
      }
    }
    cam.select=(o,e)=>{
      if(stage===2&&!showLocal&&!refined&&!prep.local){
        const i=prep.wires.findIndex(x=>x.part===o.part&&x.ids.includes(e))
        if(i>=0){wire=i;draw()}else setMsg(L('请选择直梁边','Select a straight beam'))
      }else if(stage===1){
        const i=prep.regions.findIndex(x=>x.part===o.part&&x.ids.includes(e))
        if(i>=0)choose(i)
      }else if(stage===0){part=view.objects.indexOf(o);draw()}
    }
    if(!stage){
      if(prep.local){
        say(full+L(' 实例 · 局部网格定位已锁定',' instances · Refined placement locked'))
        say(initial.info.counts.join(' / ')+L(' 节点 / 单元',' nodes / elements'))
      }else if(reading){
        say(prep.parts.length+L(' 部件 · ',' parts · ')+full+L(' 实例 · ',' instances · ')+initial.info.counts.join(' / ')+L(' 节点 / 单元',' nodes / elements'))
        b(line(),L('拆分并装配','Rebuild assembly'),()=>{reading=false;cut=0;draw()},'go')
      }else if(nParts<prep.parts.length){
        say(L('从已登记装配拆分 · 含网格','From enrolled mesh assembly'))
        b(line(),L('导入部件 ','Import part ')+(nParts+1),()=>ask('add',nParts,a=>{
          if(a.added!==nParts)throw Error()
          nParts++;notice=L('已提取独立部件 ','Part ready ')+nParts
        }),'go')
      }else if(built<full){
        const o=initial.objects[built],p=prep.parts.indexOf(o.part)
        say('P'+(p+1)+' → I'+(built+1)+L(' · 使用装配基准',' · Source frame'))
        b(line(),(initial.objects.slice(0,built).some(x=>x.part===o.part)?L('复用实例 ','Reuse '):L('新建实例 ','Create '))+(built+1),
          ()=>ask('create',built,a=>{
            if(a.instance!==built||a.source!==p)throw Error()
            part=built++;notice=L('已写入实例变换','Placement saved')
            if(built===full)cut=1
          }),'go')
      }else{
        const r=line()
        select(r,prep.movable.map(i=>[i,'I'+(i+1)]),slot,x=>{part=slot=+x;draw()},L('实例','Instance'))
        add(r,'label','ΔX mm');const dx=inp(r,0)
        add(r,'label','Rx °');const angle=inp(r,0)
        function pose(v){
          ask('position',v,a=>{
            if(!a.moved)throw Error()
            locked=!Object.keys(a.moved).length
            view={...initial,objects:initial.objects.map(o=>({...o,xyz:a.moved[o.name]||o.xyz}))}
            part=slot
            notice=locked?L('基准对齐 · 节点复核一致','Aligned · All nodes checked'):L('已变换 · 连接待复核','Moved · Recheck links')
          })
        }
        const row=line()
        b(row,L('移动并旋转','Transform'),()=>pose({index:slot,dx:dx.valueAsNumber,angle:angle.valueAsNumber}))
        b(row,L('对齐原基准','Align'),()=>pose(Array(full).fill(0)),'go')
        say(saved?L('已载入分区赋值 ','Saved regions ')+Object.keys(saved.settings.sections).length:
          L('绕实例原点 X 轴 · 对齐后检查连接','Rotate about local X · Align to continue'))
      }
    }else if(stage===1){
      const r=prep.regions[region],row=line()
      const cats={SHELL:L('壳厚','Shell'),BEAM:L('梁截面','Beam'),PLY:L('铺层','Ply')}
      for(const [k,v] of Object.entries(cats))if(prep.regions.some(t=>t.kind===k))b(row,v,()=>choose(prep.regions.findIndex(t=>t.kind===k)),k===r.kind?'active':'')
      regions.set(r.part,new Set(r.ids))
      const a=line(),[size,mat]=config.sections[region]||[r.value,r.material]
      select(a,prep.regions.map((x,i)=>[i,x]).filter(([i,x])=>x.kind===r.kind).map(([i,x])=>[i,'R'+(i+1)+' · '+(x.profile||x.kind)]),region,x=>choose(+x),'Region')
      const materials=select(a,(r.options.length?r.options:[r.material]).map((m,i)=>[m,alias(m,L('材料 ','Material ')+(i+1))]),mat,()=>{},'Material')
      const f=line()
      add(f,'label',r.kind==='PLY'?L('角度 °','Angle °'):r.profile==='CIRC'?L('半径 mm','R mm'):L('厚度 mm','t mm'))
      const x=inp(f,size)
      b(f,r.kind==='PLY'?'+1°':'+1%',()=>{x.value=+(r.kind==='PLY'?+x.value+1:+x.value*1.01).toFixed(6)})
      if(r.options.length>1)b(f,L('换材料','Material'),()=>{materials.selectedIndex=(materials.selectedIndex+1)%materials.length})
      const h=line()
      add(h,'small',r.ids.length+L(' 单元 × ',' elements × ')+initial.objects.filter(o=>o.part===r.part).length)
      b(h,L('赋给选区','Assign'),()=>writeDraft({sections:{...config.sections,[region]:[x.valueAsNumber,materials.value]}}),'go')
    }else if(stage===2){
      const warning=(showLocal?refined:initial).shellScreen
      if(warning?.issues.length)say(L('壳角初筛 ','Shell flags ')+warning.issues.length+L(' · 采用后到核对页定位',' · Locate in Check after applying'),true)
      const r=line(),e=prep.wires[wire],d=showLocal&&refined.delta
      regions.set(e.part,new Set(d?d.ids:e.ids))
      const sel=select(r,prep.wires.map((w,i)=>[i,L('直边 ','Edge ')+(i+1)]),wire,x=>{wire=+x;draw()},'Edge')
      sel.disabled=!!refined
      add(r,'small',e.length.toFixed(2)+' mm · B31')
      const n=d?d.ids.length:e.ids.length
      say(n+L(' 段 · 平均 ',' segments · mean ')+(e.length/n).toFixed(2)+' mm')
      if(prep.local){
        const z=prep.local
        if(z.repair)say(L('已采用修复网格','Repair active')+' · '+z.proof.slice(0,12))
        say(z.before[1]+' → '+z.after[1]+L(' 单元 · 基础初筛 ',' elements · basic flags ')+z.flags)
        b(line(),L('切回原网格','Use source mesh'),()=>switchMesh(null)).disabled=!saved.original
        if(!saved.original)say(L('还原编辑后可切换','Reset edits before switching'))
      }else if(!refined){
        b(line(),L('申请局部加密 ×2','Request ×2'),()=>ask('edge',wire,a=>{
          notice=a.pending?L('待工作站核对 · 不求解','Pending · No solve'):L('局部重划完成','Remeshed')
          if(!a.pending){refined=a;showLocal=true}
        }),'go').disabled=!saved?.original
        if(!saved?.original)say(L('先还原属性 · 单独生成网格副本','Restore first · Separate mesh copy'))
      }else{
        const z=refined.delta
        if(z.repair)say(L('梁加密 + 壳重划','Beam refinement + shell remesh')+' · RP '+(z.referenceRemap||[]).length+' · '+z.proof.slice(0,12))
        b(line(),d?L('查看原网格','Before'):L('局部网格','After'),()=>{showLocal=!showLocal;draw()})
        if(d)b(line(),L('采用局部网格','Use refined mesh'),()=>switchMesh(z.proof),'go').disabled=!saved?.original
        say(z.before[1]+' → '+z.after[1]+L(' 单元 · 基础初筛 ',' elements · basic flags ')+z.flags+L(' · 实报未查',' · No solver check'),true)
      }
    }else if(stage===3){
      const r=line(),gs=config.gravity
      for(let i=0;i<gs.length;i++)b(r,alias(prep.study.steps[i].name,L('静力 ','Static ')+(i+1)),()=>{loadStep=i;draw()},i===loadStep?'active':'')
      b(r,L('支承','Support'),()=>{loadStep=-1;draw()},loadStep<0?'active':'')
      if(loadStep>=0){
        const f=line(),row=gs[loadStep]
        add(f,'label','g · mm/s²')
        const g=inp(f,row[0])
        b(f,'−5%',()=>{g.value=+(+g.value*.95).toFixed(4)})
        const v=line()
        const dir=row.slice(1).map((n,i)=>{add(v,'label','XYZ'[i]);return inp(v,n)})
        const a=line()
        b(a,L('反向','Reverse'),()=>dir.forEach(x=>{x.value=-x.value}))
        b(a,L('设置重力','Apply g'),()=>writeDraft({gravity:gs.map((v,i)=>i===loadStep?[g.valueAsNumber,...dir.map(x=>x.valueAsNumber)]:v)}),'go')
      }else{
        trim=config.trim
        const {nodes,hits,slave}=support()
        for(const [o,n] of nodes)pins.get(o).set(n,slave.has(nodeKey([o,n]))?2:1)
        say(alias(prep.study.support,L('支承','BC'))+' · '+nodes.length+L(' 固定节点 · 交集 ',' fixed · overlap ')+hits.length,!!hits.length)
        const s=line()
        b(s,L('平移 U','U only'),()=>writeDraft({clamp:false}),!config.clamp?'active':'')
        b(s,L('全固定 U+UR','U+UR'),()=>writeDraft({clamp:true}),config.clamp?'active':'')
        b(line(),trim?L('原固定集','Full set'):L('排除重叠从节点','Exclude secondary'),()=>writeDraft({trim:!trim}),'go')
      }
    }else if(stage===4){
      const a=initial.info, row=line()
      if(!a.ties.length)connectKind=1
      if(a.ties.length)b(row,'Tie',()=>{connectKind=0;draw()},!connectKind?'active':'')
      if(a.couplings.length)b(row,L('运动耦合','Kinematic'),()=>{connectKind=1;draw()},connectKind?'active':'')
      if(!a.ties.length&&!a.couplings.length)say(L('无连接','No connections'))
      else if(connectKind){
        const c=a.couplings[linkIndex],p=a.referencePoints[c.rp][0]
        select(line(),a.couplings.map((x,i)=>[i,alias(x.surface,L('区域 ','Region ')+(i+1))+' → '+alias(x.rp,'RP '+(Object.keys(a.referencePoints).indexOf(x.rp)+1))]),linkIndex,v=>{linkIndex=+v;draw()},'RP')
        markSets(prep.marks.links[linkIndex],2)
        if(p.instance)pins.get(p.instance).set(p.node,3)
        say('RP · '+(p.instance?'I'+(1+view.objects.findIndex(o=>o.name===p.instance))+' · N'+p.node:p.assemblyPosition.join(', ')+' mm'))
        const f=line()
        b(f,L('仅平移 1–3','U only'),()=>setFlag('kinematic',linkIndex,false),!config.kinematic[linkIndex]?'active':'')
        b(f,L('全自由度 1–6','All DOFs'),()=>setFlag('kinematic',linkIndex,true),config.kinematic[linkIndex]?'active':'')
      }else{
        const surfaces=[...new Set(a.ties.map(x=>x.main))]
        select(line(),a.ties.map((x,i)=>[i,alias(x.secondary,L('从面 ','Secondary ')+(i+1))+' → '+alias(x.main,L('主面 ','Main ')+(surfaces.indexOf(x.main)+1))]),tieIndex,v=>{tieIndex=+v;draw()},'Tie')
        const pair=prep.marks.ties[tieIndex]
        markSets(pair[0],1);markSets(pair[1],2)
        const f=line()
        b(f,L('关闭调整','Adjust off'),()=>setFlag('adjust',tieIndex,false),!config.adjust[tieIndex]?'active':'')
        b(f,L('启用调整','Adjust on'),()=>setFlag('adjust',tieIndex,true),config.adjust[tieIndex]?'active':'')
      }
      say(a.ties.length+' Tie · '+a.couplings.length+L(' 耦合 · 限原配对',' couplings · Source pairs'))
    }else{
      const {nodes,hits}=supportForReview()
      function supportForReview(){trim=config.trim;return support()}
      const screening=initial.shellScreen
      if(screening?.checked){
        const issues=screening.issues
        say(L('壳单元中心角初筛 ','Shell angle flags ')+issues.length+' / '+screening.checked+L(' · 非求解器报告',' · Precheck only'),!!issues.length)
        if(issues.length){
          const r=line()
          const item=issues.findIndex(x=>target?.o.name===x.instance&&target.e===x.element)
          const n=item<0?0:item
          const label=x=>'I'+(1+view.objects.findIndex(o=>o.name===x.instance))+' · E'+x.element+' · '+x.acuteDegrees.toFixed(4)+'°'
          const locate=x=>{mesh=true;focus(x.instance,x.element)}
          select(r,issues.map((x,i)=>[i,label(x)]),n,i=>locate(issues[+i]),L('中心角偏小','Small angle'))
          b(r,L('定位','Locate'),()=>locate(issues[n]))
        }
      }
      const steps=prep.study.steps
      say((steps.length-1)+L(' 静力步 · ',' static steps · ')+steps.at(-1).modes+L(' 阶模态',' modes'))
      say(nodes.length+L(' 固定节点 · 交集 ',' fixed · overlap ')+hits.length,!!hits.length)
      say(L('支承与充液待确认 · 未验证收敛','Check support and fill · Convergence unknown'),true)
      if(!saved)b(line(),L('保存并回读','Save and check'),()=>writeDraft({}))
      else if(saved.eligible){
        if(!confirm)b(line(),L('预览求解输入','Review solve input'),()=>{confirm=true;draw()},'go')
        else{
          say((prep.local?L('局部网格','Refined mesh'):L('原网格','Source mesh'))+' · '+initial.info.counts[1]+L(' 单元 · 已匹配电脑核对的输入',' elements · Matches reviewed input'))
          b(line(),L('申请电脑批准','Request PC approval'),()=>{loading=true;disconnect?.();send({native:id,proof:saved.proof},saved.proof)},'go')
        }
      }else say(L('仅预览 · 请核对冲突与电脑授权版本','Preview only · Check conflicts and PC authorization'))
      const more=add(box,'details')
      add(more,'summary',L('输入与分析步','Input and steps'))
      if(saved)add(more,'p',saved.proof)
      for(const x of steps)add(more,'p',x.name+' · '+(x.gravity?.join(', ')||x.modes))
    }
    cam.stress=fields
    disconnect=assemblyPane({root:mount,model:{info:view.info,objects:view.objects},L,pick:()=>{},mark:{pins},studio:cam})
  }
  const runInfo=run&&runLabels(run,L)
  let tab=0,idx=0
  const count=initial.staticCount
  async function retrieve(t,i){
    if(loading)return
    fit();field=null;cam.u=null;fields=new Map();part=-1;cut=0
    tab=t;idx=i;notice=''
    if(t>=3){draw();return}
    loading=true
    const k=i+(t===1?count+initial.modes.length:t===2?count:0)
    // Invalidate the old legend, peak, controls and canvas before yielding to transport.
    disconnect?.()
    meter.replaceChildren();mount.replaceChildren();box.replaceChildren()
    for(const b of ui.querySelectorAll('button,select'))b.disabled=true
    const wait=add(mount,'div','','waiting')
    wait.style.cssText='height:100%;display:grid;align-content:center;justify-items:center;gap:10px'
    const caption=add(wait,'b',L('正在读取本轮结果','Reading this run'))
    const progress=add(wait,'progress')
    progress.style.cssText='accent-color:#006c68;width:min(58%,220px)'
    button(wait,L('返回列表','Back'),()=>{if(ui.isConnected)back()})
    status.textContent=(t===2?'M'+(i+1):(initial.steps?.[i]||'S'+(i+1)))+' · '+L(['位移','应力','振型'],['Displacement','Stress','Modes'])[t]
    note.textContent=''
    try{
      const bytes=await fetchField(k+1,(n,total)=>{
        progress.max=total;progress.value=n
        caption.textContent=L('读取场数据 ','Reading field ')+n+' / '+total
      })
      const hash=await crypto.subtle.digest('SHA-256',bytes)
      if(Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('')!==initial.hashes[k])throw Error()
      const a=new Float32Array(bytes)
      let peak=0,at=0,n=0
      if(t===1){
        for(const o of initial.objects){
          const values=new Map()
          for(const [e] of o.faces){
            if(Number.isFinite(a[n]))values.set(e,[e,a[n]])
            n++
          }
          fields.set(o.name,values)
        }
        if(n!==a.length)throw Error()
        field={stress:initial.stress[i]}
      }else{
        for(const o of initial.objects)for(const label of o.labels){
          const val=Math.hypot(a[n],a[n+1],a[n+2]);n+=3
          if(val>peak){peak=val;at={o,label,point:o.xyz[o.labels.indexOf(label)]}}
        }
        if(n!==a.length||!peak)throw Error()
        field={at};cam.max=peak;cam.u=a;cam.mult=.13*cam.span/peak
      }
    }catch{field=null;notice=L('场数据未核实，请重新读取','Unverified data · reload')}
    loading=false
    for(const b of zoom.querySelectorAll('button'))b.disabled=false
    draw()
  }
  function resultPanel(){
    const m=initial
    button(bar,L('返回列表','Back'),()=>{if(!loading){disconnect?.();back()}})
    add(bar,'b',runInfo?runInfo.done:L('本轮结果','This run'))
    add(bar,'span',runInfo?runInfo.complete:L('仅诊断 · 未验收','Diagnostic only'))
    const labels=[L('位移','Displacement'),L('应力','Stress'),L('振型','Modes'),L('警告','Warnings')]
    if(runInfo){labels[3]=runInfo.warnings;labels.push(runInfo.diagnosis)}
    labels.forEach((s,i)=>button(tabs,s,()=>retrieve(i,0),tab===i?'active':'',iconsFor[i+1]||'log').disabled=loading||(i===2&&!m.modes.length))
    if(runInfo){
      tabs.children[3].style.color='#924508'
      if(runInfo.blocked)tabs.children[4].style.color='#ab2f22'
    }
    mixed=new Set(m.objects.filter(o=>o.faces.some(x=>x[2].length===2)&&o.faces.some(x=>x[2].length>2)).map(o=>o.name))
    for(const [i,s] of [L('全部','All'),L('内部','Inside'),L('梁系','Beam')].entries())
      button(rail,s,()=>{fit();cut=i;draw()},i===cut?'active':'')
    button(rail,target?L('返回全貌','Fit all'):L('适配','Fit'),()=>{fit();cut=0;draw()},target?'go':'','fit')
    const name=o=>m.objects.every(x=>/^I[1-9][0-9]{0,5}$/.test(x.name))?o.name:'I'+(1+m.objects.indexOf(o))
    cam.select=(o,e,stress)=>{note.textContent=name(o)+' · E'+e+(stress?' · '+stress[1].toPrecision(5)+' MPa':'')}
    note.textContent=notice
    cam.stress=fields
    disconnect=assemblyPane({root:mount,model:{...m,stress:field?.stress},L,pick:()=>{},studio:cam})
    meter.replaceChildren()
    add(status,'span',target?L('局部 · ','Detail · ')+name(target.o)+' / E'+target.e+' · '+L('轮廓透视标记','X-ray outline'):labels[tab]+(tab<2?' · '+(m.steps?.[idx]||'S'+(idx+1)):''))
    if(runInfo)add(status,'small',L('工程未验收','Not validated'))
    if(tab>=3){
      if(tab===3){
        say(L('网格初筛 ','Mesh screen ')+m.screen+L(' · Abaqus 畸变 ',' · Abaqus distorted ')+m.angles.length,!!m.angles.length)
        if(run)for(const txt of runNotes(run,L,false))say(txt)
        for(const [a,e,angle] of m.angles)
          button(line(),L('定位 ','Locate ')+name(m.objects.find(o=>o.name===a))+' · E'+e+' · '+angle+'°',()=>focus(a,e))
        if(run)return
      }
      if(run)for(const txt of runNotes(run,L,true))say(txt,txt.includes('ΔF')&&runInfo.blocked)
      if(m.balances){
        if(!run)for(const [i,x] of m.balances.entries()){
          if(x.unitErr==null){say('S'+(i+1)+' · ΔF '+x.raw.toPrecision(5)+' N',x.raw>=x.thresholdN);continue}
          say('S'+(i+1)+L(' 分量残差 ',' Components ')+x.raw.toPrecision(5)+L(' · 单位方向 ',' · Unit direction ')+x.unitErr.toPrecision(5)+' N',x.disagreement||x.raw>=x.thresholdN||x.unitErr>=x.thresholdN)
        }
        const g=m.balances.find(s=>s.unitErr!=null)
        if(g){
        say(L('门槛 ','Limit ')+g.thresholdN+L(' N · 两种结果分歧时不放行',' N · Disagreement blocks acceptance'),true)
        const more=add(box,'details')
        add(more,'summary',L('方向与质量打印精度','Direction and printed mass'))
        add(more,'p','DAT '+g.massText+' t')
        for(const [i,x] of m.balances.entries())if(x.unitErr!=null)add(more,'p','S'+(i+1)+' |d| '+x.directionNorm.toPrecision(12)+L(' · 按末位四舍五入估计 ±',' · If rounded ±')+x.roundingN.toPrecision(4)+' N')
        }
      }else say(L('旧记录 · 无并列核验','Legacy · No parallel check'))
      return
    }
    const f=line()
    if(tab===2){
      select(f,m.modes.map((v,i)=>[i,'M'+(i+1)+' · '+v+' Hz']),idx,i=>retrieve(2,+i),'Mode')
      button(f,L('末阶','Last mode'),()=>retrieve(2,m.modes.length-1))
    }else for(let i=0;i<count;i++)button(f,m.steps?.[i]||L('静力 ','Static ')+(i+1),()=>retrieve(tab,i),idx===i?'active':'')
    if(!field){
      button(line(),notice?L('重试','Retry'):L('读取位移','Load displacement'),()=>retrieve(tab,idx),'go')
      return
    }
    const legend=add(meter,'div')
    legend.style.cssText='height:7px;margin-bottom:3px;border-radius:4px;background:linear-gradient(90deg,#144ccc,#14bbbb,#88cd31,#f29024,#d91e17)'
    const s=field.stress
    if(s){
      add(meter,'span','Mises · 0 – '+s.value.toPrecision(6)+' MPa')
      say(L('已输出积分点包络 · ','Reported IP envelope · ')+name(m.objects.find(o=>o.name===s.instance))+' · E'+s.element+' · IP'+s.ip+' · SP'+(s.section??'—')+' '+s.description)
      button(line(),L('定位峰值','Locate peak'),()=>focus(s.instance,s.element),'go')
    }else{
      add(meter,'span',tab===2?L('振型归一化 0–1','Normalized 0–1'):'|U| · 0 – '+cam.max.toPrecision(6)+' mm')
      say(tab===2?L('相对振幅 · 非实际位移','Relative mode amplitude'):name(field.at.o)+' · N'+field.at.label+' · ×'+cam.mult.toPrecision(4))
    }
  }
  function draw(){
    if(!ui.isConnected)return
    if(disconnect)disconnect()
    box.scrollTop=0
    for(const el of [bar,rail,status,box,tabs])el.replaceChildren()
    if(initial.registered)resultPanel();else editorPanel()
  }
  draw()
}
