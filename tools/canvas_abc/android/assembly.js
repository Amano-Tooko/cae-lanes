// Local, replaceable orthographic display. Picks carry instance, element and local side.
function assemblyPane({model,root,L,send,fetchField,back,rebuilt=false,pick,mark,studio}){
  root.replaceChildren()
  root.scrollTop=0
  const objects=model.objects, editable=!!send
  let focus='', selected=[], hidden=new Set(), rx=model.objects.some(o=>o.bad)?.35:.48, ry=.42, split=editable, kind='contact',um=-2,zoom=1
  const el=(parent,t,caption='')=>{const x=document.createElement(t);x.textContent=caption;parent.append(x);return x}
  const row=()=>{let x=el(root,'div');x.style.cssText='display:flex;flex-wrap:wrap;gap:5px;align-items:center;margin:4px 0';return x}
  const button=(r,label,cb)=>{const b=el(r,'button',label);b.style.cssText='font-size:14px;min-height:40px;padding:6px 8px;flex:auto';b.onclick=cb;return b}
  const top=row()
  if(!pick)button(top,L('返回列表','Back'),back)
  if(!pick)el(top,'strong',editable?L('装配选面','Assembly'):L('只读 · 未验收','Read only · unchecked'))
  if(model.replay)el(root,'small',model.sourceJob+L(' · 桌面回放 · 未验收',' · Desktop replay · unverified'))
  const tools=row(),tree=row(),c=el(root,'canvas')
  c.style.cssText='display:block;width:100%;height:31dvh;min-height:195px;touch-action:none;border-radius:10px;background:#edf2f6'
  if(model.replay){
    const parts=el(root,'details')
    el(parts,'summary',L('选择部件','Select part'))
    parts.append(tree)
  }
  const info=el(root,'div'),note=el(root,'small')
  info.style.cssText='font-size:14px;overflow-wrap:anywhere;color:#086c69'
  note.style.cssText='display:block;color:#864006'
  // Large result meshes issue many small paths. Prefer CPU rasterization on Android.
  const dense=studio&&model.registered&&objects.reduce((n,o)=>n+o.faces.length,0)>10000
  const g=c.getContext('2d',dense?{willReadFrequently:true}:{}), colors=['#75b0c3','#abc7d8','#4c9f99','#80c4b4','#909cc6','#d8b789']
  const bounds=[Infinity,Infinity,Infinity],high=bounds.map(x=>-x)
  for(const obj of objects)for(const x of obj.xyz)x.forEach((v,i)=>{bounds[i]=Math.min(bounds[i],v);high[i]=Math.max(high[i],v)})
  const center=bounds.map((v,i)=>(v+high[i])/2),span=Math.max(...bounds.map((v,i)=>high[i]-v))
  let faces=[],U=null,peak=0,mult=0,waiting=false
  const marked=new Set()
  for(const o of objects)if(o.name===mark?.instance)for(const [id,j,ids] of o.faces)if(mark.nodes?ids.some(i=>mark.nodes.has(o.labels[i])):mark.node==null||ids.some(i=>o.labels[i]===mark.node))marked.add(o.name+'.'+id+'.S'+j)
  if(mark?.regions)for(const o of objects){
    const ids=mark.regions.get(o.part)
    if(ids)for(const [id,j] of o.faces)if(ids.has(id))marked.add(o.name+'.'+id+'.S'+j)
  }
  let start=null
  function render(){
    if(studio){
      rx=studio.rx;ry=studio.ry;zoom=studio.zoom;U=studio.u;peak=studio.max;mult=studio.mult
    }
    const w=c.width=c.clientWidth*2,h=c.height=c.clientHeight*2
    const a=Math.cos(ry),b=Math.sin(ry),d=Math.cos(rx),e=Math.sin(rx)
    const scale=zoom*Math.min(w/(span*1.45),h/(span*(split?1.65:1.55)))
    faces=[]
    const pins=[]
    let offset=0
    for(const [k,obj] of objects.entries()){
      const base=offset;offset+=obj.xyz.length
      if(hidden.has(obj.name)||studio?.hidden.has(obj.name))continue
      const pts=obj.xyz.map((pt,i)=>{
        let [x,y,z]=pt.map((v,t)=>v-(studio?.center||center)[t]+(U?U[3*(base+i)+t]*mult:0))
        if(editable){
          if(split)z+=obj.name.endsWith('T')?5:-5
          ;[y,z]=[z,-y]
        }
        const l=a*x+b*z,m=a*z-b*x
        return [w/2+scale*l,h/2-scale*(d*y-e*m),e*y+d*m,U?Math.hypot(U[3*(base+i)],U[3*(base+i)+1],U[3*(base+i)+2]):0]
      })
      const points=mark?.pins?.get(obj.name)
      if(points)for(let i=0;i<pts.length;i++){
        const color=points.get(obj.labels[i])
        if(color)pins.push([pts[i],color])
      }
      const stride=start&&!studio?Math.max(1,Math.ceil(obj.faces.length/1600)):1
      for(let fi=0;fi<obj.faces.length;fi+=stride){
        const [id,j,ids]=obj.faces[fi]
        if(studio&&!studio.visible(obj,id,ids))continue
        const q=ids.map(i=>pts[i])
        faces.push({obj,id,k,stress:studio?studio.stress.get(obj.name)?.get(id):obj.stress?.get(id),key:dense?'':obj.name+'.'+id+'.S'+j,q,depth:q.reduce((s,v)=>s+v[2],0)/q.length})
      }
    }
    faces.sort((a,b)=>a.depth-b.depth)
    for(const {obj,id,key,k,q,stress} of faces){
      g.beginPath()
      for(const pt of q)g.lineTo(pt[0],pt[1])
      const chosen=marked.has(key)||selected.includes(key)||obj.bad?.includes(id)
      if(dense&&!stress&&!U){
        studio.paint(g,obj,id,q,stress,U)
        if(q.length>2){g.closePath();g.fill()}
        g.stroke()
        continue
      }
      const t=stress?stress[1]/(model.stress.value||1):U?q.reduce((s,v)=>s+v[3],0)/(peak*q.length):0
      g.fillStyle=chosen?'#ff983a':U||stress?'hsl('+(220-216*t)+' 72% 47%)':focus===obj.name?'#29c1bb':colors[k%6]
      g.strokeStyle=(stress||(model.replay||studio)&&U)&&!chosen?g.fillStyle:chosen?'#983d05':q.length===2?(focus===obj.name?'#dc6708':'#243643'):editable||obj.bad?'#31516a':g.fillStyle
      if(U&&focus===obj.name&&q.length>2)g.strokeStyle='#1d293c'
      g.lineWidth=chosen?4:q.length===2&&focus===obj.name?7:editable||q.length===2?2:1
      if(studio)studio.paint(g,obj,id,q,stress,U)
      if(q.length>2){g.closePath();g.fill()}
      g.stroke()
    }
    if(studio){
      const project=point=>{
        const [x,y,z]=point.map((v,t)=>v-(studio.center||center)[t])
        return [w/2+scale*(a*x+b*z),h/2-scale*(d*y-e*(a*z-b*x))]
      }
      studio.overlay(g,faces,project)
    }
    for(const [[x,y],color] of pins.sort((a,b)=>a[1]-b[1])){
      g.beginPath();g.arc(x,y,color===3?12:5,0,Math.PI*2)
      g.fillStyle=['','#007166','#ce2644','#ffe060'][color];g.fill()
      if(color===3){g.strokeStyle='#222';g.lineWidth=3;g.stroke()}
    }
  }
  function nodes(){
    tree.replaceChildren()
    for(const o of objects){
      const tag=o.name
      const b=button(tree,tag,()=>{focus=tag;hidden.delete(tag);selected=[];refresh()})
      b.style.opacity=hidden.has(tag)?.45:1
      b.setAttribute('aria-pressed',String(focus===tag))
      if(focus===tag)b.className='primary'
    }
  }
  function refresh(){
    nodes();render()
    info.textContent=selected.join(' + ')||focus||L('拖动旋转 · 点选面','Rotate · tap face')
    if(editable)preview()
    else if(!mark?.pins&&model.info.overlap.length)info.textContent+=' · '+L('约束重叠 ','Overlap ')+model.info.overlap.length
  }
  button(tools,L('隐藏选中','Hide'),()=>{if(focus)hidden.add(focus);focus='';selected=[];refresh()})
  button(tools,L('全部显示','Show all'),()=>{hidden.clear();refresh()})
  button(tools,L('复位','Fit'),()=>{rx=.48;ry=.42;zoom=1;refresh()})
  button(tools,'+',()=>{zoom=Math.min(5,zoom*1.3);render()})
  button(tools,'−',()=>{zoom=Math.max(.5,zoom/1.3);render()})
  if(editable)button(tools,L('分解 / 合拢','Separate'),()=>{split=!split;refresh()})
  c.onpointerdown=ev=>{c.setPointerCapture(ev.pointerId);start=[ev.clientX,ev.clientY,ry,rx]}
  c.onpointermove=ev=>{
    if(!start)return
    ry=start[2]+(ev.clientX-start[0])*.012;rx=start[3]+(ev.clientY-start[1])*.012
    if(studio){studio.ry=ry;studio.rx=rx}
    render()
  }
  c.onpointercancel=()=>{start=null;render()}
  c.onpointerup=ev=>{
    const down=start;start=null
    if(!down||Math.hypot(ev.clientX-down[0],ev.clientY-down[1])>6){render();return}
    const box=c.getBoundingClientRect(),x=2*(ev.clientX-box.left),y=2*(ev.clientY-box.top)
    for(let i=faces.length-1;i>=0;i--){
      const {key,obj,q,stress}=faces[i]
      if(q.length<2)continue
      g.beginPath();for(const pt of q)g.lineTo(pt[0],pt[1]);g.closePath()
      g.lineWidth=14; if(q.length===2?!g.isPointInStroke(x,y):!g.isPointInPath(x,y))continue
      if(studio){studio.select(obj,faces[i].id,stress,q,x,y);return}
      focus=obj.name
      if(stress)model.onStress(obj.name,stress)
      if(pick)pick(obj,key.slice(obj.name.length+1))
      selected=selected.includes(key)?selected.filter(t=>t!==key):editable?[...selected.slice(-1),key]:[key]
      refresh();return
    }
  }

  c.setAttribute('role','img');c.setAttribute('aria-label','Model 3D')
  for(const angle of [.55,-.55])button(tools,angle>0?L('俯看','Above'):L('仰看','Below'),()=>{rx=angle;ry=0;render()})
  if(studio){
    root.replaceChildren(c)
    c.style.cssText='display:block;width:100%;height:100%;touch-action:none'
    // The initial synchronous draw already covers the observer's first notification.
    const observer=new ResizeObserver(()=>{
      if(!c.isConnected)observer.disconnect()
      else if(c.width!==2*c.clientWidth||c.height!==2*c.clientHeight)render()
    })
    observer.observe(c)
    studio.span=span
    studio.draw=render
    render()
    return ()=>observer.disconnect()
  }
  let approve
  function preview(){
    const side=['A','B'].find(id=>[id+'L.1.S2',id+'T.1.S1'].every(key=>selected.includes(key)))
    note.textContent=side?side+' · Tie → '+kind+' · Uz −2 → '+um+' μm · '+L('另一组保持 Tie −2 μm','Other pair stays tied at −2 μm'):
      L('选择同一列下块顶面、上块底面。其余面仅可查看。','Pick lower top + upper bottom in one column. Other faces are inspectable only.')
    approve.disabled=!side
    approve.onclick=()=>{if(side)send(side,kind,um,[...selected])}
  }
  if(editable){
    function choose(opts,initial,set){
      const r=row()
      for(const [v,label] of opts){
        const b=button(r,label,()=>{for(const x of r.children)x.className='';b.className='primary';set(v);preview()})
        if(v===initial)b.className='primary'
      }
    }
    choose([['contact',L('无摩擦 · 可分离','Frictionless')],['tie','Tie']],kind,v=>kind=v)
    choose([-4,-2,2].map(x=>[x,x+' μm']),um,v=>um=v)
    approve=button(row(),L('请求电脑批准','Request approval'))
    approve.className='primary'
  }else{
    note.textContent=model.objects.some(o=>o.bad)?L('网格预览 · 橙色为选中或异常','Preview · orange selection or quality flag'):L('只读导入 · 不启动求解器','Read only · no solver run')
    if(pick)note.textContent=mark?.pins?L('A 绿 · B 红 · 点面选区','A green · B red · tap face'):L('点面选区域 · 橙色定位','Tap face · orange selection')
    if(model.stress)note.textContent=L('仅显示本组 · 单元内取已输出截面点最大值，芯层仅中面 · 无节点外推 · 非强度判据','Group only · maximum over reported section points, core mid only · no extrapolation or strength verdict')
    if(model.modes||model.staticCount){
      note.textContent=model.staticCount?L('新算 · 未验证网格收敛','New solve · convergence unverified'):rebuilt?L('副本新算 · 约束、液量未裁决 · 仅诊断','New run · overlap and fill unresolved'):model.modes.length===4?L('跨区新算 · 仅诊断','Connected run · diagnostic'):L('既有结果回放 · 约束重叠、充液未裁决','Replay · constraint overlap and fill unresolved')
      if(model.replay)note.textContent=L('静力末帧 · 振型仅示意 · 未验证收敛','Final static frames · illustrative modes · convergence unverified')
      const r=row(),sel=el(r,'select')
      sel.style.width='62%'
      const read=el(root,'small')
      const names=model.staticCount&&!model.modes?(model.stepNames||Array.from({length:model.staticCount},(_,i)=>L('静力步 ','Static ')+(i+1))):['SG1','SG2',...model.modes.map((v,i)=>'M'+(i+1)+' · '+v+' Hz')]
      for(const name of names)el(sel,'option',name)
      const shortcuts=row()
      for(const [i,label] of model.staticCount&&!model.modes?names.map((s,i)=>[i,s]):[[0,'SG1'],[1,'SG2'],[2,'M1'],[model.modes.length+1,'M'+model.modes.length]]){
        button(shortcuts,'→ '+label,()=>{if(!waiting){sel.selectedIndex=i;sel.onchange();play.click()}})
      }
      const scale=model.replay?el(root,'input'):null
      if(scale){
        scale.type='range';scale.min=-100;scale.max=100;scale.value=100
        scale.setAttribute('aria-label',L('变形显示比例','Display amplitude'))
        scale.style.cssText='width:100%;height:42px';scale.disabled=true
      }
      const play=button(r,L('读取场','Load field'),async()=>{
        if(waiting)return
        const k=sel.selectedIndex
        waiting=sel.disabled=play.disabled=true
        read.textContent=L('读取中…','Loading…')
        try{
          const bytes=await fetchField(k+1)
          const hash=await crypto.subtle.digest('SHA-256',bytes)
          if(Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')!==model.hashes[k])throw Error()
          const field=new Float32Array(bytes)
          if(field.length!==objects.reduce((s,o)=>s+3*o.xyz.length,0)||!field.every(Number.isFinite))throw Error()
          peak=0
          for(let i=0;i<field.length;i+=3)peak=Math.max(peak,Math.hypot(field[i],field[i+1],field[i+2]))
          if(model.replay&&(!peak||!root.contains(sel)))throw Error()
          mult=span*.06/(peak||1);U=field
          read.textContent=sel.value+' · '+(k<(model.staticCount||2)?'|U| 0–'+peak.toPrecision(5)+' mm ×'+mult.toPrecision(3):L('归一化振型示意','Normalized mode'))+' · '+L('蓝低红高 · 面均值','Blue to red · face mean')
          if(scale){
            const max=mult
            scale.value=100;scale.disabled=false
            scale.oninput=()=>{
              mult=max*Number(scale.value)/100
              read.textContent=sel.value+' · '+(k<(model.staticCount||2)?'|U| 0–'+peak.toPrecision(6)+' mm ×'+mult.toPrecision(4):
                L('归一化振型 · 示意幅值 ','Normalized mode · display amplitude ')+(span*.06*scale.value/100).toPrecision(4)+' mm')+
                L(' · 蓝低红高 · 面节点均值',' · Blue to red · face mean')
              render()
            }
            scale.oninput()
          }else render()
        }catch{read.textContent=L('读取失败 · 可重试','Read failed · retry');U=null;if(scale)scale.disabled=true;render()}
        finally{waiting=sel.disabled=play.disabled=false}
      })
      sel.onchange=()=>{U=null;if(scale)scale.disabled=true;read.textContent='';render()}
    }
  }
  const legend=el(root,'small')
  legend.style.display='block'
  legend.textContent=L('对象 · ','Parts · ')+objects.map(o=>o.name+' / '+o.part).join(' · ')
  const details=el(root,'details')
  el(details,'summary',L('装配清单 · 版本','Inventory · revision'))
  const raw=el(details,'pre')
  raw.style.cssText='white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px'
  details.ontoggle=()=>{raw.textContent=details.open?JSON.stringify([model.sourceJob,model.info],null,2):''}
  refresh()
  const observer=new ResizeObserver(()=>{if(c.isConnected)render();else observer.disconnect()})
  observer.observe(c)
}
