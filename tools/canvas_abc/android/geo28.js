// Native part assembly. The workbench never executes CAE or accepts paths.
function geo28Pane(root,L,files,rpc,back,openStudy,requestSolve){
  root.replaceChildren()
  root.scrollTop=0
  function el(p,t,s='',cls=''){
    const a=document.createElement(t)
    if(cls)a.className=cls
    a.textContent=s;p.append(a);return a
  }
  const box=(p,cls='')=>el(p,'div','',cls), row=p=>box(p,'g28row')
  let promptOpen=false,requested=false
  async function ask(message,run=false){
    if(promptOpen||busy||!wrap.isConnected||requested)return false
    promptOpen=true
    const current=state,version=current?.version,source=current?.proof,trigger=document.activeElement
    const dlg=el(wrap,'dialog')
    dlg.className='geo-confirm'
    const title=run?L('确认计算申请','Confirm run request'):L('确认操作','Confirm action')
    dlg.setAttribute('aria-label',title)
    dlg.style.cssText='margin:auto;width:min(92vw,460px);max-height:86dvh;padding:16px;border:none;border-radius:18px;background:white;color:#113c43;box-shadow:0 16px 50px #052b3833'
    el(dlg,'style','.geo-confirm::backdrop{background:#082d3c88}.geo-confirm[open]{display:flex;flex-direction:column;gap:12px}.geo-confirm>strong,.geo-confirm>.g28row{flex:none}.geo-confirm .g28row button{flex:1}')
    el(dlg,'strong',title).style.fontSize='18px'
    const content=box(dlg)
    content.style.cssText='overflow:auto;overscroll-behavior:contain;white-space:pre-wrap;overflow-wrap:anywhere;font-size:15px;line-height:1.55'
    if(run)el(content,'div',L('仅申请已保存的诊断研究。须由电脑逐单核准，计算完成不代表工程验收。','Request the saved diagnostic study only. Each run requires PC approval. Completion does not imply engineering acceptance.')).style.cssText='color:#8c4405;padding:10px;background:#fff5e6;margin-bottom:10px'
    el(content,'div',message)
    const actions=row(dlg),cancel=el(actions,'button',L('取消','Cancel')),ok=el(actions,'button',run?L('发送申请','Send request'):L('确认','Confirm'),'on')
    cancel.type=ok.type='button'
    try{
      const accepted=await new Promise(resolve=>{
        let ended=false
        const end=value=>{
          if(ended)return
          ended=true
          ok.disabled=cancel.disabled=true
          if(dlg.open)dlg.close()
          resolve(value)
        }
        dlg.oncancel=e=>{e.preventDefault();end(false)}
        dlg.onclose=cancel.onclick=()=>end(false)
        ok.onclick=()=>end(true)
        dlg.showModal()
        cancel.focus()
      })
      if(!accepted||busy||!wrap.isConnected||current!==state||version!==state?.version||source!==state?.proof||
         (trigger&&!trigger.isConnected)||wrap.closest('dialog:not([open])'))return false
      if(run)requested=true
      return true
    }finally{dlg.remove();promptOpen=false}
  }
  const askRun=message=>ask(message,true)
  function button(p,s,f,primary=false){
    const a=el(p,'button',s,primary?'on':'')
    a.type='button'
    a.onclick=async()=>{if(!busy&&!promptOpen&&a.isConnected)try{await f()}catch(e){tell(e.message)}}
    return a
  }
  function select(p,items,initial,fn,label){
    const a=el(p,'select')
    a.setAttribute('aria-label',label)
    items.forEach(([value,name])=>el(a,'option',name).value=value)
    a.value=initial
    if(fn)a.onchange=()=>fn(a.value)
    return a
  }
  function field(p,title,value,text=false){
    const a=el(el(p,'label',title),'input')
    if(!text){a.type='number';a.step='any';a.inputMode='decimal'}
    a.value=value;a.required=true
    return ()=>{
      if(!a.reportValidity())throw Error(title)
      return text?a.value.trim():a.valueAsNumber
    }
  }
  function triple(p,title,values){
    const bar=row(p),fields=values.map((v,j)=>field(bar,title+'XYZ'[j],v))
    return ()=>fields.map(f=>f())
  }
  const clone=v=>JSON.parse(JSON.stringify(v))
  const wrap=box(root,'geo28')
  el(wrap,'style',[
    'dialog[open]:has(>.geo28){inset:0!important;position:fixed!important;width:100vw!important;height:100dvh!important;max-width:none!important;max-height:none!important;margin:0!important;border:none!important;border-radius:0!important;padding:0!important}',
    '.geo28{display:grid;height:100dvh;overflow:hidden;background:#eff6f6;color:#103e46;text-align:left;grid-template-rows:auto minmax(0,1fr) auto minmax(0,40%);font:14px/1.35 system-ui,sans-serif}',
    '.geo28 *{box-sizing:border-box;min-width:0;min-height:0}.geo28 .g28row{display:flex;align-items:center;gap:5px;padding:4px 0}.geo28 .g28row>*{flex:1;overflow-wrap:anywhere}',
    '.geo28>.g28row{padding:6px;background:#fff}.geo28>.g28row:first-of-type{background:#113c43;color:white;grid-column:1/-1}.geo28>.g28row:first-of-type b{flex:2}',
    '.geo28 button,.geo28 label,.geo28 select,.geo28 input{font-size:14px!important;line-height:1.2;margin:0!important;display:block;width:100%!important;white-space:normal;overflow-wrap:anywhere}',
    '.geo28 button,.geo28 select,.geo28 input{border:1px solid #b0c8ce!important;min-height:40px!important;padding:5px 3px!important;background:white!important;color:#153c49!important;border-radius:8px}',
    '.geo28 button.on{background:#056d67!important;color:white!important;border-color:#056d67!important}.geo28 button:disabled{opacity:.55}.geo28 label{color:#375662}.geo28 label input{margin-top:3px!important;font-size:16px!important}',
    '.geo28 .stage28{display:grid;grid-template-rows:auto 1fr auto auto;padding:0 6px;overflow:hidden}.geo28 canvas{height:100%!important;width:100%!important;position:static;touch-action:none;display:block}',
    '.geo28 .sheet28{background:white;overflow:auto;padding:6px 10px 40px;overscroll-behavior:contain}.geo28 .info28{padding:6px 8px;background:#d8eeeb;overflow-wrap:anywhere}.geo28 .warn28:not(:empty){color:#933900;background:#ffedda;padding:5px;overflow:auto;max-height:58px;overflow-wrap:anywhere}',
    '.geo28 .line28{font-size:13px;padding:5px 0;overflow-wrap:anywhere}.geo28 .chips28{display:grid;grid-template-columns:repeat(auto-fill,minmax(60px,1fr));gap:4px;padding-block:6px}.geo28 summary{padding:10px 0;font-weight:600}.geo28 details{overflow-wrap:anywhere}',
    '@media(min-aspect-ratio:6/5){.geo28{grid-template-columns:1fr min(45%,410px);grid-template-rows:auto auto minmax(0,1fr)}.geo28 .stage28{grid-column:1;grid-row:2/4}.geo28 .sheet28{grid-column:2;grid-row:3}}'
  ].join('\n'))
  const header=row(wrap),stage=box(wrap,'stage28'),tools=row(stage),canvas=el(stage,'canvas')
  const ctx=canvas.getContext('2d'),status=box(stage,'info28'),warning=box(stage,'warn28')
  const tabs=row(wrap),sheet=box(wrap,'sheet28')
  const tell=s=>warning.textContent=s
  const line=(s,p=sheet)=>el(p,'div',s,'line28')
  const labels={point:L('点','Point'),edge:L('边','Edge'),face:L('面','Face'),body:L('体','Body')}
  const modes=[L('装配','Parts'),L('定位','Pose'),L('属性','Assign'),L('网格','Mesh'),L('连接','Links')]
  let busy=false,tab=0,az=-.36,tilt=.58,drag=null,mode='face',scene=[],picks=[]
  const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b)
  const axes=['X','Y','Z']
  const add=(a,b)=>a.map((x,j)=>x+b[j]),sub=(a,b)=>a.map((x,j)=>x-b[j])
  function fit(){az=-.36;tilt=.58;paint()}
  const observer=new ResizeObserver(()=>wrap.isConnected?paint():observer.disconnect())
  observer.observe(canvas)

  let marks=[]
  let state,draft={items:[],ties:[],couplings:[]},active='',selected=null,master=null,slave=null,anchor=null,dirty=false
  const fileFor=x=>files.find(f=>f.id===x.source),geo=x=>fileFor(x).geo
  const obj=id=>draft.items.find(x=>x.id===id), item=()=>obj(active)
  const domain=x=>({wire:'edge',shell:'face',solid:'body'})[geo(x).kind]
  const wireIds=x=>[...(geo(x).wires||[]),...(x.ribs||[])]
  const wireSlot=(x,i)=>wireIds(x).indexOf(i)
  const attrIndex=(x,k,i)=>k===domain(x)?i:k==='edge'&&wireSlot(x,i)>=0?geo(x).faces.length+wireSlot(x,i):-1
  const count=(x,k)=>k==='body'?Number(domain(x)==='body'):geo(x)[{point:'points',edge:'edges',face:'faces'}[k]].length
  const refName=r=>r?.[1]==='sphere'?r[0]+' · '+L('球选','Sphere'):r?r[0]+' · '+labels[r[1]]+(r[2]+1):L('未选','None')
  const options=k=>draft.items.flatMap(x=>Array.from({length:count(x,k)},(_,i)=>[x.id,k,i]))
  const display=x=>x.id+' · '+fileFor(x).name
  function move(x,p){
    const [a,b,c]=x.axis,[u,v,w]=p,t=x.angle*Math.PI/180,s=Math.sin(t),co=Math.cos(t)
    const dot=a*u+b*v+c*w,cross=[b*w-c*v,c*u-a*w,a*v-b*u]
    return p.map((n,j)=>x.t[j]+n*co+s*cross[j]+(1-co)*x.axis[j]*dot)
  }
  // CAE writes mesh vertex coordinates as float32 in part space, before placement.
  const meshVertex=(x,p)=>move(x,p.map(Math.fround))
  function spot(r){
    const [id,k,i]=r,x=obj(id),g=geo(x)
    const p=k==='point'?g.points[i]:k==='edge'?g.samples[i].reduce(add,[0,0,0]).map(y=>y/g.samples[i].length):g.faces[i].center
    return move(x,p)
  }
  function rebuild(){
    scene=[]
    function shape(x,k,i,pts,style){scene.push({ref:[x.id,k,i],pts:pts.map(p=>move(x,p)),style})}
    for(const x of draft.items){
      if(x.hidden)continue
      const g=geo(x),mesh=dirty?null:state?.meshes?.[x.id]
      if(mesh){
        const xyz=new Map(mesh.nodes.map(([n,...p])=>[n,p]))
        const regions=new Map()
        mesh.regions.forEach((ids,j)=>ids.forEach(i=>regions.set(i,j)))
        const sides=new Map()
        for(const [n,...v] of mesh.elements){
          if(g.kind==='solid'){
            for(let i=0;i<4;i++){
              const side=v.filter((_,j)=>j!==i),key=side.slice().sort((a,b)=>a-b).join(',')
              if(sides.has(key))sides.delete(key);else sides.set(key,side)
            }
          }else if(wireIds(x).length&&v.length===2)shape(x,'edge',wireIds(x)[regions.get(n)-g.faces.length],v.map(n=>xyz.get(n)),'wire')
          else shape(x,domain(x),regions.get(n),v.map(n=>xyz.get(n)),'mesh')
        }
        if(mesh.frames){
          for(const [id,...nodes] of mesh.elements){
            const frame=mesh.frames[id]
            if(!frame)continue
            const vs=nodes.map(n=>xyz.get(n))
            const c=vs.reduce(add,[0,0,0]).map(t=>t/vs.length)
            const length=Math.min(...vs.map(p=>Math.hypot(...sub(p,c))))*.78
            shape(x,'face',regions.get(id),[c,add(c,frame.slice(0,3).map(t=>t*length))],'axis')
          }
        }
        if(g.kind==='solid'){
          const sets=mesh.mapping.face.map(ids=>new Set(ids))
          for(const v of sides.values())shape(x,'face',sets.findIndex(a=>v.every(i=>a.has(i))),v.map(i=>xyz.get(i)),'mesh')
        }
      }else g.faces.forEach((f,i)=>{
        const curves=f.edges.map(j=>g.samples[j]).filter(p=>p.length>2&&p.some(q=>{
          const d=sub(q,p[0]),e=sub(p.at(-1),p[0])
          return Math.hypot(...sub(d,e))+Math.hypot(...d)>Math.hypot(...e)+1e-5
        }))
        if(curves.length===2&&curves[0].length===curves[1].length){
          const a=curves[0],b=curves[1].slice()
          const score=()=>b.reduce((v,p,k)=>v+Math.hypot(...sub(p,a[k])),0)
          const initial=score();b.reverse();if(score()>initial)b.reverse()
          for(let j=1;j<a.length;j++)shape(x,'face',i,[a[j-1],a[j],b[j],b[j-1]],'patch')
        }else for(const j of f.edges){
          const p=g.samples[j]
          for(let k=1;k<p.length;k++)shape(x,'face',i,[f.center,p[k-1],p[k]],'patch')
        }
      })
      g.samples.forEach((path,i)=>{
        for(let j=1;j<path.length;j++)shape(x,'edge',i,[path[j-1],path[j]],g.kind==='wire'||wireSlot(x,i)>=0?'wire':'outline')
      })
      g.points.forEach((p,i)=>shape(x,'point',i,[p],'vertex'))
    }
    paint()
  }
  function paint(){
    const w=canvas.clientWidth,h=canvas.clientHeight,d=Math.min(2,devicePixelRatio)
    if(!w||!h)return
    canvas.width=w*d;canvas.height=h*d;ctx.scale(d,d)
    picks=[]
    if(!scene.length){
      ctx.fillStyle='#325966';ctx.font='15px system-ui';ctx.textAlign='center'
      ctx.fillText(draft.items.length?L('全部隐藏','All hidden'):L('选择零件创建实例','Select a part below'),w/2,h/2)
      return
    }
    let lo=[Infinity,Infinity,Infinity],hi=lo.map(x=>-x)
    for(const s of scene)for(const p of s.pts)for(let i=0;i<3;i++){
      lo[i]=Math.min(lo[i],p[i]);hi[i]=Math.max(hi[i],p[i])
    }
    const center=add(lo,hi).map(v=>v/2),scale=.9*Math.min(w,h)/Math.max(1e-9,Math.hypot(...sub(hi,lo)))
    function proj(p){
      const [x,y,z]=sub(p,center).map(a=>a*scale)
      const v=x*Math.sin(az)+y*Math.cos(az)
      return [w/2+x*Math.cos(az)-y*Math.sin(az),h/2-v*Math.cos(tilt)-z*Math.sin(tilt),z*Math.cos(tilt)-v*Math.sin(tilt)]
    }
    const layers=scene.map(s=>{
      const pts=s.pts.map(proj)
      return {...s,pts,z:pts.reduce((a,p)=>a+p[2],0)/pts.length}
    }).sort((a,b)=>a.z-b.z)
    function same(a,b){return a&&b&&a[0]===b[0]&&(a[1]==='body'||a[1]===b[1]&&a[2]===b[2])}
    function draw(s){
      const {ref:r,pts,style}=s
      if(style==='axis'){
        const [[a,b],[u,v]]=pts
        ctx.beginPath();ctx.moveTo(a,b);ctx.lineTo(u,v);ctx.strokeStyle='#732066';ctx.lineWidth=1.6;ctx.stroke()
        ctx.beginPath();ctx.arc(u,v,2,0,Math.PI*2);ctx.fillStyle='#732066';ctx.fill();return
      }
      const color=same(staticMarks?.edge,r)?'#2260cc':same(staticMarks?.point,r)?'#e77217':same(selected,r)?'#e77217':tab===4&&same(master,r)?'#2260cc':tab===4&&same(slave,r)?'#c34583':null
      if(r[1]===mode||mode==='body'&&r[1]==='face'&&domain(obj(r[0]))==='body')picks.push(s)
      if(pts.length===1){
        if(mode!=='point'&&!color)return
        ctx.beginPath();ctx.arc(...pts[0].slice(0,2),color?7:4,0,7);ctx.fillStyle=color||'#11364d';ctx.fill()
      }else{
        ctx.beginPath();for(const p of pts)ctx.lineTo(...p.slice(0,2))
        if(pts.length>2){
          ctx.closePath();ctx.fillStyle=color?color+'95':r[0]===active?'#86c1d4':'#b1c8cf';ctx.fill()
          ctx.strokeStyle=style==='patch'?ctx.fillStyle:'#25515a';ctx.lineWidth=.75
        }else{ctx.strokeStyle=color||(style==='wire'?'#006469':'#224c60');ctx.lineWidth=color?4:style==='wire'?3:1.2}
        ctx.stroke()
      }
    }
    for(const n of [3,2,1])for(const s of layers)if(Math.min(3,s.pts.length)===n)draw(s)
    for(const c of draft.couplings){
      if(obj(c.region[0])?.hidden)continue
      const [x,y]=proj(c.rp),[u,v]=proj(c.radius?c.rp:spot(c.region))
      ctx.strokeStyle='#854ba2';ctx.lineWidth=1.8;ctx.beginPath();ctx.moveTo(u,v);ctx.lineTo(x,y);ctx.stroke()
      ctx.fillStyle='#854ba2';ctx.fillRect(x-4,y-4,8,8);ctx.fillText('RP'+(draft.couplings.indexOf(c)+1),x+5,y)
    }
    ctx.fillStyle='#de3122'
    for(const p of marks){
      const [u,v]=proj(p)
      ctx.beginPath();ctx.arc(u,v,3,0,Math.PI*2);ctx.fill()
    }
  }
  canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,az,tilt]}
  canvas.onpointermove=e=>{
    if(!drag)return
    az=drag[2]+(e.clientX-drag[0])*.013;tilt=drag[3]+(e.clientY-drag[1])*.013;paint()
  }
  canvas.onpointercancel=()=>drag=null
  canvas.onpointerup=e=>{
    const origin=drag;drag=null
    if(!origin||busy||staticMarks||Math.hypot(e.clientX-origin[0],e.clientY-origin[1])>7)return
    const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top
    let best=20,target
    for(const {ref,pts} of picks){
      if(pts.length>=3){
        const path=new Path2D()
        for(const p of pts)path.lineTo(p[0],p[1])
        ctx.save();ctx.resetTransform()
        if(ctx.isPointInPath(path,x,y))target=mode==='body'?[ref[0],'body',0]:ref
        ctx.restore()
      }else{
        const [a,b=a]=pts,[u,v]=a,[dx,dy]=sub(b,a)
        const t=Math.max(0,Math.min(1,((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy||1)))
        const dist=Math.hypot(x-u-dx*t,y-v-dy*t)
        if(dist<=best){target=ref;best=dist}
      }
    }
    if(target)pick(target)
  }

  function pick(r){
    selected=r;active=r[0];mode=r[1];render()
  }
  function choose(x){
    active=x?.id||'';mode=x?domain(x):'face';selected=x?[active,mode,0]:null
  }
  function update(fn){
    if(busy||state.pending)return
    fn();dirty=true;render()
  }
  function initialSize(g){
    const points=g.samples.flat()
    const span=Math.hypot(...[0,1,2].map(i=>{
      const values=points.map(p=>p[i])
      return Math.max(...values)-Math.min(...values)
    }))
    return Math.max(7,Math.ceil(span/({wire:400,shell:64,solid:15}[g.kind])))
  }
  function create(f,from=null){
    const i=1+Math.max(0,...draft.items.map(x=>Number(x.id.slice(1))))
    const x=from?clone(from):{source:f.id,t:[0,0,0],axis:[0,0,1],angle:0,size:initialSize(f.geo),local:[],attrs:[]}
    x.id='I'+i;x.hidden=false
    if(!from)x.attrs=Array(count(x,domain(x))+(geo(x).wires||[]).length).fill(null)
    update(()=>{draft.items.push(x);choose(x)})
  }
  let tables=new Map(),bound=''
  const tableKey=()=>JSON.stringify(draft.items.map(x=>[x.id,x.source,x.t,x.axis,x.angle]))

  function batchPane(){
    if(busy||state.pending)return
    sheet.replaceChildren()
    const sources=[...files].sort((a,b)=>a.name.localeCompare(b.name))
    const actions=[
      [L('添加实例','Add instances'),L('文件号,X,Y,Z,h (mm) [,轴X,Y,Z,角度°]','File#, X,Y,Z,h (mm) [,axis X,Y,Z,deg]')],
      [L('全壳面铺层','All shell faces'),'I#, X,Y,Z, E1,E2,ν12,G12,G13,G23 (MPa), ρ (kg/m³), t (mm), θ° …'],
      [L('全梁圆截面','All beam edges'),'I#, E (MPa), ν, ρ (kg/m³), R (mm), X,Y,Z'],
      [L('壳面分布质量','Shell NSM'),L('I#, kg [,面号…] 省略为全部','I#, kg [,face#…] default all')],
      ['Tie · SPOS · Adjust',L('主壳号(全部面), 从梁号, 边号','Shell# (all), beam#, edge#')],
      [L('端点耦合','Vertex coupling'),'I#, V#, I#, E#, DOF'],
      [L('球选耦合','Sphere coupling'),'I#, X,Y,Z, R (mm), DOF'],
      [L('边种子','Edge seeds'),'I#, E#, h (mm)'],
      [L('壳网格','Shell mesh'),L('I#, 全局尺寸 mm, 3 三角或 4 四边形优先','I#, size mm, 3 triangles or 4 quad dominant')],
      [L('壳边加筋','Shell ribs'),'I#, E# …'],
      [L('壳截面 · 分面','Shell sections'),'I#, E, ν, kg/m³, t (mm), F# …'],
      [L('梁截面 · 工程常数','Beam · engineering constants'),'I#, E#, E1,E2,E3,ν12,ν13,ν23,G12,G13,G23,kg/m³,X,Y,Z,R '+L('或箱形 a,b,t1…4','or box a,b,t1…4')],
      [L('铺层 · 工程常数','Stack · engineering constants'),'I#, F#, '+L('逐层连续输入，MPa','successive plies, MPa')+' (3,E1,E2,E3,ν12,ν13,ν23,G12,G13,G23,kg/m³,t mm,°) '+L('或','or')+' (2,E1,E2,ν12,G12,G13,G23,kg/m³,t mm,°)'],
      [L('离散方向组','Discrete group'),'I#, '+L('主轴反向 0/1, 法向翻转 0/1, 面数, 面号…, 边号…','reverse 0/1, flip 0/1, face count, F#…, E#…')],
      [L('多面 Tie','Multi-face Tie'),L('主I#, 从I#, 从E#, 面侧 ±1, 调整0/1, 主F#…','main I#, secondary I#, E#, side ±1, adjust 0/1, F#…')],
      [L('重合 RP · 球选 Tie','Coincident RP · tied spheres'),'I#, I#, X,Y,Z, R1,R2 (mm)'],
      [L('顶点控制 · 球选','Vertex · sphere'),L('控制I#, V#, 目标I#, R mm, DOF','control I#, V#, target I#, R mm, DOF')]
    ]
    const bar=row(sheet)
    const op=select(bar,actions.map(([s],i)=>[i,s]),0,refresh,'Operation')
    button(bar,L('返回','Back'),render)
    const chooser=el(bar,'input')
    chooser.type='file';chooser.accept='.txt,text/plain';chooser.hidden=true;chooser.style.display='none'
    button(bar,L('读取数表','Read tables'),()=>chooser.click())
    chooser.onchange=async()=>{
      const file=chooser.files[0]
      if(!file)return
      chooser.value=''
      try{
        if(file.size>200000)throw Error()
        const rows=new Map(),lines=(await file.text()).trim().split(/\r?\n/)
        const header=lines.shift()
        if(!draft.items.length||!header.startsWith('@')||JSON.stringify(JSON.parse(header.slice(1)))!==tableKey())
          return tell(L('数表未绑定或零件、顺序、姿态已变化','Unbound table or changed parts, order or pose'))
        for(const t of lines){
          const m=/^(\d+):([0-9,./+eE \-]+)$/.exec(t)
          if(!m||+m[1]===0||!actions[+m[1]]||rows.has(+m[1])||m[2].length>96000)throw Error()
          rows.set(+m[1],m[2])
        }
        if(!rows.size||!chooser.isConnected)return
        bound=tableKey();tables=rows;refresh()
      }catch{tell(L('数表须为 操作号:数值行','Expected operation number:numeric rows'))}
    }
    const queue=row(sheet)
    const hint=line(''),input=el(sheet,'textarea')
    input.style.cssText='width:100%;height:62px;font:16px monospace'
    input.maxLength=96000
    input.setAttribute('aria-label','Rows')
    const apply=button(row(sheet),L('应用到草稿','Apply to draft'),run,true)
    const legend=line('')
    const help=el(sheet,'details')
    el(help,'summary',L('数表首行 · 复制绑定','Copy binding as first line'))
    const token=el(help,'textarea')
    token.value='@'+tableKey();token.readOnly=true;token.onclick=()=>token.select()
    if(bound!==tableKey()){tables.clear();bound=''}
    function refresh(){
      input.value=''
      const i=+op.value
      queue.replaceChildren()
      for(const [k,txt] of tables)button(queue,String(k),()=>{op.value=String(k);refresh()},k===i)
      if(tables.has(i))input.value=tables.get(i)
      hint.textContent='#'+i+' · '+actions[i][1]+' · '+L('/ 分行，编号从 1 起','/ separates rows, start at 1')+
        ([1,2].includes(i)?L(' · 0 全部同类',' · 0 all of type'):'')
      legend.textContent=(i?draft.items.map(display):sources.map((f,j)=>(j+1)+' '+f.name)).join(' · ')
      sheet.scrollTop=0
    }
    refresh()
    function run(){
      if(state.pending||!input.value.trim())return
      if(tables.size&&tableKey()!==bound)return tell(L('请重选数表','Reload table'))
      const d=clone(draft),i=+op.value
      const check=v=>{if(!v)throw Error(hint.textContent)}
      const one=(a,k)=>{check(Number.isInteger(k)&&a[k-1]!=null);return a[k-1]}
      const part=(n,k)=>{const x=d.items.find(x=>x.id==='I'+n);check(x&&(!k||geo(x).kind===k));return x}
      const dofs=n=>{check(/^1?2?3?4?5?6?$/.test(String(n)));return String(n).split('').map(Number)}
      const assigned=new Set()
      const unique=(x,k,n)=>{const id=x.id+'/'+k+'/'+n;check(!assigned.has(id));assigned.add(id)}
      function ids(list,raw){
        check(raw.length&&new Set(raw).size===raw.length)
        return raw.map(t=>{one(list,t);return t-1})
      }
      function elastic(arr){
        const [E1,E2,E3,nu12,nu13,nu23,G12,G13,G23,density]=arr
        check(Math.min(E1,E2,E3,G12,G13,G23,density)>0)
        return {E1,E2,E3,nu12,nu13,nu23,G12,G13,G23,density}
      }
      for(const text of input.value.trim().split(/[\/\n]/)){
        const v=text.split(',').map(t=>{check(/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(t.trim())&&Number.isFinite(+t));return +t})
        const [a,b,c,e,f,g,h]=v
        if(i===0)check(v.length===5||v.length===9)
        else if(i===3)check(v.length>=2)
        else if(i<8&&i!==1)check(v.length===[5,0,8,2,3,5,6,3][i])
        if(i>=8){
          const x=part(a,i===11||i===16?null:'shell'),g0=geo(x)
          if(i===8){
            check(v.length===3&&b>0&&[3,4].includes(c));unique(x,'mesh',0)
            x.size=b;x.quad=c===4
          }else if(i===9){
            for(const n of ids(g0.edges,v.slice(1))){
              check(!wireIds(x).includes(n)&&g0.samples[n].length===2&&g0.faces.some(t=>t.edges.includes(n)))
              ;(x.ribs??=[]).push(n);x.attrs.push(null)
            }
          }else if(i===10){
            check(b>0&&e>0&&f>0&&c>-.95&&c<.499)
            for(const n of ids(g0.faces,v.slice(5))){
              unique(x,'face',n)
              check(!x.attrs[n]?.discrete)
              x.attrs[n]={E:b,nu:c,density:e,thickness:f}
            }
          }else if(i===11){
            check([16,21].includes(v.length)&&g0.kind!=='solid')
            const n=ids(g0.edges,[b])[0],j=attrIndex(x,'edge',n)
            unique(x,'beam',n);check(j>=0)
            const axis=v.slice(12,15)
            check(Math.abs(Math.hypot(...axis)-1)<1e-6&&Math.min(...v.slice(15))>0)
            x.attrs[j]={...elastic(v.slice(2,12)),axis,...(v.length===16?{radius:v[15]}:{box:v.slice(15)})}
          }else if(i===12){
            check(v.length>=22&&v.length<=210)
            const n=ids(g0.faces,[b])[0],plies=[]
            unique(x,'ply',n)
            for(let k=2;k<v.length;){
              const law=v[k++],width=law===3?10:7
              check([2,3].includes(law)&&k+width+1<v.length&&v[k+width]>0)
              const [E1,E2,nu12,G12,G13,G23,density]=v.slice(k)
              const mat=law===3?elastic(v.slice(k,k+10)):{E1,E2,nu12,G12,G13,G23,density}
              check(Math.min(mat.E1,mat.E2,mat.G12,mat.G13,mat.G23,mat.density)>0)
              plies.push({...mat,thickness:v[k+width],angle:v[k+width+1]})
              k+=width+2
            }
            check(plies.length>=2&&plies.length<=16)
            const old=x.attrs[n]
            x.attrs[n]={...(old?.axis&&old.plies?old:{}),plies}
          }else if(i===13){
            check([0,1].includes(b)&&[0,1].includes(c)&&Number.isInteger(e)&&e>0&&v.length>4+e)
            const faces=ids(g0.faces,v.slice(4,4+e)).sort((a,b)=>a-b)
            const edges=ids(g0.edges,v.slice(4+e)).sort((a,b)=>a-b)
            const ends=edges.map(k=>g0.samples[k])
            check(ends.every((s,i)=>s.length===2&&faces.some(j=>g0.faces[j].edges.includes(edges[i]))))
            const [u,w]=ends[0],dir=b?sub(u,w):sub(w,u),mag=Math.hypot(...dir)
            check(mag>0)
            for(const face of faces){
              unique(x,'frame',face)
              const plies=x.attrs[face]?.plies
              check(plies?.every(z=>z.E1))
              x.attrs[face]={plies,axis:dir.map(y=>y/mag),discrete:{face,faces,edges,ends,normal:g0.faces[face].normal,source:x.source,reverse:!!b,flip:!!c}}
            }
          }else if(i===14){
            const y=part(b),faces=ids(g0.faces,v.slice(5)).sort((a,b)=>a-b)
            check(a!==b&&[-1,1].includes(e)&&[0,1].includes(f));one(geo(y).edges,c)
            d.ties.push({master:[x.id,'face',faces[0]],slave:[y.id,'edge',c-1],faces,adjust:!!f,side:e===1?'SPOS':'SNEG'})
          }else if(i===15){
            check(v.length===7&&a!==b&&g>0&&h>0)
            for(const q of [x,part(b,'shell')])d.couplings.push({region:[q.id,'sphere',0],rp:[c,e,f],radius:q===x?g:h,dofs:[1,2,3,4,5,6],...(q===x?{}:{join:true})})
          }else{
            check(v.length===5&&a!==c&&e>0)
            d.couplings.push({region:[part(c,'shell').id,'sphere',0],control:[x.id,'point',b-1],rp:meshVertex(x,one(g0.points,b)),radius:e,dofs:dofs(f)})
          }
        }else if(i===0){
          const file=one(sources,a)
          check(f>0&&d.items.length<16)
          const x={id:'I'+(1+Math.max(0,...d.items.map(x=>+x.id.slice(1)))),source:file.id,t:[b,c,e],axis:[0,0,1],angle:0,size:f,hidden:false,local:[]}
          if(v.length===9){x.axis=v.slice(5,8);x.angle=v[8];check(Math.abs(Math.hypot(...x.axis)-1)<1e-6)}
          x.attrs=Array(count(x,domain(x))+(geo(x).wires||[]).length).fill(null)
          d.items.push(x)
        }else if(i===1||i===2){
          const kind=i===1?'shell':'wire'
          const group=a?[part(a,kind)]:d.items.filter(x=>geo(x).kind===kind)
          check(group.length)
          let attr
          if(i===1){
            check(v.length>=13&&(v.length-11)%2===0)
            const [E1,E2,nu12,G12,G13,G23,density]=v.slice(4)
            attr={axis:[b,c,e],plies:[]}
            for(let j=11;j<v.length;j+=2)attr.plies.push({E1,E2,nu12,G12,G13,G23,density,thickness:v[j],angle:v[j+1]})
          }else attr={E:b,nu:c,density:e,radius:f,axis:v.slice(5)}
          for(const x of group)for(let j=0;j<count(x,domain(x));j++)x.attrs[j]=clone(attr)
        }else if(i===3){
          const x=part(a,'shell');check(b>0)
          const faces=v.length===2?geo(x).faces.map((_,j)=>j):v.slice(2).map(k=>{one(geo(x).faces,k);return k-1})
          check(new Set(faces).size===faces.length)
          x.mass={kg:b,faces}
        }else if(i===4){
          const x=part(a,'shell'),y=part(b,'wire')
          one(geo(y).edges,c)
          d.ties.push({master:[x.id,'face',0],faces:geo(x).faces.map((_,j)=>j),slave:[y.id,'edge',c-1],adjust:true,side:'SPOS'})
        }else if(i===5){
          const x=part(a,'wire'),y=part(c,'shell')
          one(geo(y).edges,e)
          d.couplings.push({control:[x.id,'point',b-1],region:[y.id,'edge',e-1],rp:meshVertex(x,one(geo(x).points,b)),dofs:dofs(f)})
        }else if(i===6){
          check(f>0)
          d.couplings.push({region:[part(a,'shell').id,'sphere',0],rp:[b,c,e],radius:f,dofs:dofs(g)})
        }else{
          const x=part(a)
          one(geo(x).edges,b);check(c>0&&c<x.size)
          x.local=x.local.filter(z=>z.edge!==b-1).concat({edge:b-1,size:c})
        }
      }
      update(()=>{draft=d;choose(d.items[0])})
      tables.delete(i);batchPane()
      tell(actions[i][0]+L(' · 已更新草稿',' · draft updated'))
    }
  }
  function parts(){
    button(row(sheet),L('批量建模','Batch editor'),batchPane)
    if(!draft.items.length&&state.templateDraft){
      const a=state.templateDraft
      button(row(sheet),L('从电脑导入装配草稿','Load PC assembly draft')+' · '+a.items.length,async()=>{
        if(!await ask(L('导入实例、属性和连接，不含网格与分析步','Import placements, properties and links without mesh or steps')+' · '+a.ties.length+' Tie · '+a.couplings.length+L(' 耦合',' couplings')))return
        update(()=>{draft=clone(a);choose(draft.items[0])})
      },true)
    }
    line(L('导入 · 新建实例','Import · New instance'))
    for(const f of files)button(row(sheet),'+ '+f.name,()=>create(f),true)
    const poses=files.flatMap(f=>f.poses||[]).sort((a,b)=>a.seq-b.seq)
    if(!draft.items.length&&poses.length)button(row(sheet),L('载入登记姿态','Load placements')+' · '+poses.length,async()=>{
      if(!await ask(L('仅载入实例位置，属性与工况留空','Positions only. Properties and studies remain blank.')))return
      update(()=>{
        for(const {seq,source,axis,angle,t} of poses){
          const x={id:'I'+seq,source,axis:clone(axis),angle,t:clone(t),hidden:false,size:initialSize(files.find(f=>f.id===source).geo),local:[]}
          x.attrs=Array(count(x,domain(x))+(geo(x).wires||[]).length).fill(null)
          draft.items.push(x)
        }
        choose(draft.items[0])
      })
    })
    if(draft.items.length&&!state.pending)button(row(sheet),L('重置为未赋值装配','Clear assignments'),async()=>{
      if(!await ask(L('保留姿态，清除属性、种子和连接？保存后旧记录不再活动。','Keep poses only? Clear assignments, seeds and links. Saving retires active revision.')))return
      update(()=>{
        for(const x of draft.items){
          delete x.ribs;delete x.mass;delete x.quad
          x.size=initialSize(geo(x));x.local=[];x.hidden=false
          x.attrs=Array(count(x,domain(x))+(geo(x).wires||[]).length).fill(null)
        }
        master=slave=anchor=null;tables.clear();draft.ties=[];draft.couplings=[];choose(draft.items[0])
      })
    })
    draft.items.forEach(x=>{
      const bar=row(sheet)
      button(bar,display(x),()=>{choose(x);render()},active===x.id).style.flex=2
      button(bar,x.hidden?L('显示','Show'):L('隐藏','Hide'),()=>update(()=>{x.hidden=!x.hidden}))
      button(bar,L('复用','Reuse'),()=>create(fileFor(x),x))
    })
    const x=item()
    if(x)button(row(sheet),L('删除实例 ','Delete ')+x.id,async()=>{
      if(draft.ties.some(t=>[t.master,t.slave].some(r=>r[0]===active))||draft.couplings.some(c=>c.region[0]===active||c.control?.[0]===active))
        return tell(L('请先删除关联连接','Remove linked constraints first'))
      if(await ask(display(x)+' ?'))update(()=>{
        draft.items.splice(draft.items.indexOf(x),1);choose(draft.items[0]);master=slave=anchor=null
      })
    })
  }
  function pose(x){
    const t=triple(sheet,L('平移 mm ','Move mm '),x.t),ax=triple(sheet,L('转轴 ','Axis '),x.axis)
    const bar=row(sheet),a=field(bar,L('角度 °','Angle °'),x.angle)
    button(bar,L('应用位置','Set pose'),()=>{
      const v=ax(),len=Math.hypot(...v),angle=a(),pos=t()
      if(!len)return tell(L('转轴不可为零','Zero axis'))
      update(()=>{x.t=pos;x.angle=angle;x.axis=v.map(u=>u/len)})
    },true)
    const mate=row(sheet)
    button(mate,L('设基准','Anchor')+' · '+refName(anchor),()=>{if(selected&&mode!=='body'){anchor=selected;render()}})
    button(mate,L('中心对齐','Align centers'),()=>{
      if(!anchor||!selected||anchor[0]===active||mode==='body')return tell(L('选不同实例的点、边或面','Pick points, edges or faces on different instances'))
      update(()=>{x.t=add(x.t,sub(spot(anchor),spot(selected)))})
    })
    line(L('仅平移定位，不建立连接','Translation only · no constraint'))
  }
  function assign(x){
    const g=geo(x),k=mode
    const wires=wireIds(x)
    if(g.kind==='shell'&&k==='edge'&&selected){
      const edge=selected[2],rib=x.ribs?.indexOf(edge)??-1
      if(rib>=0)button(row(sheet),L('移除共节点梁','Remove stringer'),()=>update(()=>{
        x.attrs.splice(g.faces.length+(g.wires||[]).length+rib,1)
        x.ribs.splice(rib,1)
      }))
      else if(!wires.includes(edge)&&g.samples[edge].length===2){
        button(row(sheet),L('沿直边添加共节点梁','Add stringer along edge'),()=>update(()=>{
          ;(x.ribs??=[]).push(edge);x.attrs.push(null)
        }))
        return
      }
    }
    if(wires.length){
      const b=row(sheet)
      button(b,L('壳面','Shell')+' '+g.faces.length,()=>pick([active,'face',0]))
      button(b,L('梁线','Beam')+' '+wires.length,()=>pick([active,'edge',wires[0]]))
    }
    const index=selected?attrIndex(x,k,selected[2]):-1
    if(index<0)return tell(wires.length?L('请选择独立梁线或壳面','Pick a wire or shell face'):L('请选','Pick ')+labels[domain(x)])
    const old=x.attrs[index]
    if(k==='face'){
      const quick=row(sheet)
      button(quick,L('当前面 · 分布质量','Mass on face'),()=>{
        sheet.replaceChildren()
        line(refName(selected))
        const kg=field(row(sheet),'kg',x.mass?.kg??'')
        button(row(sheet),L('应用到当前面','Apply to this face'),async()=>{
          const amount=kg()
          if(amount<=0)throw Error('kg > 0')
          if(x.mass&&!await ask(L('替换本实例原有分布？','Replace existing distribution?')))return
          update(()=>x.mass={kg:amount,faces:[index]})
        },true)
        button(row(sheet),L('返回','Back'),render)
      })
    }
    const filled=x.attrs.filter(Boolean).length
    const bar=row(sheet),forms=box(sheet)
    function mat(p,m){
      const r=row(p),E=field(r,'E MPa',m?.E??70000),nu=field(r,'ν',m?.nu??.32),density=field(r,'kg/m³',m?.density??2700)
      return ()=>({E:E(),nu:nu(),density:density()})
    }
    let read
    function plain(){
      forms.replaceChildren()
      let getMaterial
      if(k==='edge'){
        const m=box(forms)
        function law(kind){
          m.replaceChildren()
          if(kind==='iso'){getMaterial=mat(m,old);return}
          const fields={}
          let b
          ;['E1','E2','E3','nu12','nu13','nu23','G12','G13','G23','density'].forEach((name,j)=>{
            if(j%3===0)b=row(m)
            fields[name]=field(b,name==='density'?'kg/m³':name,old?.[name]??'')
          })
          getMaterial=()=>Object.fromEntries(Object.entries(fields).map(([k,f])=>[k,f()]))
        }
        select(bar,[['iso',L('各向同性','Isotropic')],['eng',L('三维工程常数 · MPa','Engineering constants · MPa')]],old?.E3?'eng':'iso',law,'Beam elasticity')
        law(old?.E3?'eng':'iso')
      }else getMaterial=mat(forms,old)
      const base=()=>getMaterial()
      if(k==='face'){
        const th=field(forms,L('壳厚 mm','Thickness mm'),old?.thickness??2)
        read=()=>({...base(),thickness:th()})
      }else if(k==='edge'){
        const form=box(forms)
        const ax=triple(forms,L('局部方向 ','Local axis '),old?.axis??(Math.abs(sub(...geo(x).samples[selected[2]])[2])>1e-5?[1,0,0]:[0,0,1]))
        function profile(kind){
          form.replaceChildren()
          if(kind==='BOX'){
            const dims=['a','b','t1','t2','t3','t4'].map((n,i)=>field(form,n+' mm',old?.box?.[i]??(i<2?10:1)))
            read=()=>({...base(),box:dims.map(get=>get()),axis:ax()})
          }else{
            const rad=field(form,L('梁半径 mm','Beam radius mm'),old?.radius??2)
            read=()=>({...base(),radius:rad(),axis:ax()})
          }
        }
        select(bar,[['CIRC',L('圆梁','Circle')],['BOX',L('箱梁','Box')]],old?.box?'BOX':'CIRC',profile,'Profile')
        profile(old?.box?'BOX':'CIRC')
      }else read=base
    }
    function lamina(){
      forms.replaceChildren()
      const panel=box(forms)
      const ref=triple(panel,L('零度轴 ','0° axis '),old?.axis??[0,0,1])
      const inputs=panel.querySelectorAll('input')
      const controls=row(forms)
      const face=geo(x).faces[index]
      let edgeRef=old?.edgeRef?clone(old.edgeRef):null
      const straight=face.edges.filter(e=>geo(x).samples[e].length===2)
      if(straight.length){
        const options=[['',L('手填向量','Enter vector')],...straight.map(e=>[String(e),L('沿边 ','Use edge ')+(e+1)])]
        const picker=select(controls,options,edgeRef?String(edgeRef.edge):'',v=>{
          edgeRef=null
          if(v==='')return
          const [a,b]=geo(x).samples[Number(v)]
          const delta=sub(b,a),length=Math.hypot(...delta)
          if(!length){picker.value='';return tell(L('零长度边','Zero length edge'))}
          edgeRef={source:x.source,face:index,edge:Number(v),ends:[a,b],reverse:false}
          inputs.forEach((input,i)=>input.value=delta[i]/length)
        },'Ply reference edge')
        inputs.forEach(input=>input.oninput=()=>{picker.value='';edgeRef=null})
      }
      button(controls,L('反向','Reverse axis'),()=>{
        const v=ref()
        if(edgeRef)edgeRef.reverse=!edgeRef.reverse
        inputs.forEach((input,i)=>input.value=-v[i])
      })
      const discrete=el(forms,'details')
      el(discrete,'summary',L('离散方向 · 多边集','Discrete · edge set'))
      const choice=(p,label,initial)=>{
        const a=el(p,'label'),c=el(a,'input')
        c.type='checkbox';c.checked=!!initial;c.style.width='auto'
        a.append(document.createTextNode(label));return c
      }
      const prior=old?.discrete
      discrete.open=!!prior
      const use=choice(discrete,L('启用离散方向','Enable discrete field'),prior)
      const group=row(discrete)
      const flip=choice(group,L('翻转面法向','Flip face normal'),prior?.flip)
      const rev=choice(group,L('反向主轴','Reverse primary'),prior?.reverse)
      const refs=[]
      const normals=el(discrete,'details')
      el(normals,'summary',L('面法向组 · 多选','Normal faces · multiple'))
      let faceRow
      const faces=geo(x).faces.map((f,i)=>{
        if(i%3===0)faceRow=row(normals)
        const check=choice(faceRow,labels.face+' '+(i+1),i===index||prior?.faces?.includes(i))
        check.disabled=i===index;check.onchange=refresh
        return check
      })
      const faceIds=()=>faces.flatMap((c,i)=>c.checked?[i]:[])
      const edgeList=box(discrete)
      function refresh(){
        const kept=refs.filter(r=>r[1].checked).map(r=>r[0])
        refs.length=0;edgeList.replaceChildren()
        let edgeRow
        const ids=new Set(faceIds().flatMap(i=>geo(x).faces[i].edges))
        ;[...ids].filter(e=>geo(x).samples[e].length===2).sort((a,b)=>a-b).forEach((e,i)=>{
          if(i%3===0)edgeRow=row(edgeList)
          refs.push([e,choice(edgeRow,labels.edge+' '+(e+1),kept.includes(e))])
        })
        toggleAxis()
      }
      refresh()
      for(const [e,c] of refs)c.checked=!!prior?.edges.includes(e)
      line(L('面组内直边 · 仅前处理','Straight edges of selected faces · preprocessing only'),discrete)
      function toggleAxis(){
        panel.hidden=use.checked;controls.style.display=use.checked?'none':''
        for(const c of [flip,rev,...refs.map(r=>r[1])])c.disabled=!use.checked
      }
      use.onchange=toggleAxis;toggleAxis()
      const layers=[],list=box(forms)
      function append(m,i=layers.length){
        const p=box(list),r=row(p)
        const th=field(r,L('层厚 mm','Ply mm'),m?.thickness??.5),a=field(r,L('角度 °','Angle °'),m?.angle??(i%2?45:0))
        const more=el(p,'details')
        el(more,'summary',L('正交材料 · MPa','Lamina · MPa'))
        const getValues={}
        let bar
        Object.entries({E1:135000,E2:9000,nu12:.28,G12:5000,G13:4500,G23:3300,density:1580}).forEach(([k,v],j)=>{
          if(j%3===0)bar=row(more)
          getValues[k]=field(bar,({density:'kg/m³',nu12:'ν12'})[k]||k,m?.[k]??v)
        })
        const extra=box(more)
        let full=!!m?.E3,inputs={}
        function toggle(on){
          full=on;extra.replaceChildren()
          if(!full)return
          const cols=row(extra)
          for(const k of ['E3','nu13','nu23'])inputs[k]=field(cols,k,m?.[k]??'')
        }
        select(more,[['plane',L('层片','Lamina')],['full',L('三维工程常数','Engineering constants')]],full?'full':'plane',v=>toggle(v==='full'),'Elastic law')
        toggle(full)
        const get=()=>Object.assign({thickness:th(),angle:a()},Object.fromEntries(Object.entries(full?{...getValues,...inputs}:getValues).map(([k,f])=>[k,f()])))
        layers.push(get)
        button(r,L('删除层','Remove'),()=>{p.remove();layers.splice(layers.indexOf(get),1)})
      }
      ;(old?.plies||[null,null]).forEach(append)
      button(row(forms),L('增加层','Add ply'),()=>append())
      line(L('零度轴按零件坐标投影至壳面。自底向上，示例常数请核对。','Local 0° axis projected onto shell. Bottom up. Check sample values.'))
      read=()=>{
        if(use.checked){
          const edges=refs.filter(r=>r[1].checked).map(r=>r[0]).sort((a,b)=>a-b)
          if(!edges.length||edges.length>64)throw Error(L('请选择 1–64 条直边','Pick 1–64 straight edges'))
          const ends=edges.map(e=>geo(x).samples[e]),[a,b]=ends[0]
          const v=rev.checked?sub(a,b):sub(b,a),n=Math.hypot(...v)
          if(!n||layers.length<2)throw Error(L('检查边和铺层','Check edge and plies'))
          return {axis:v.map(u=>u/n),plies:layers.map(f=>f()),discrete:{edges,ends,faces:faceIds(),normal:face.normal,face:index,source:x.source,reverse:rev.checked,flip:flip.checked}}
        }
        const v=ref(),n=Math.hypot(...v)
        if(!n||layers.length<2)throw Error(L('需非零方向、至少两层','Nonzero axis and at least two plies required'))
        return {axis:v.map(u=>u/n),plies:layers.map(f=>f()),...(edgeRef?{edgeRef}:{} )}
      }
    }
    function stack(){
      forms.replaceChildren()
      line(L('各向同性层 · 自底向上','Isotropic plies · bottom up'),forms)
      const list=box(forms),layers=[]
      function append(m){
        const p=box(list),base=mat(p,m),r=row(p)
        const th=field(r,L('厚度 mm','Ply mm'),m?.thickness??1),a=field(r,'°',m?.angle??0)
        const get=()=>({...base(),thickness:th(),angle:a()})
        layers.push(get)
        button(r,L('删除层','Delete ply'),()=>{p.remove();layers.splice(layers.indexOf(get),1)})
      }
      ;(old?.plies||[null,null]).forEach(append)
      button(row(forms),L('增加层','Add ply'),()=>append())
      read=()=>({plies:layers.map(f=>f())})
    }
    line(filled+'/'+x.attrs.length+' · '+(old?L('已赋予','Assigned'):L('未赋予','Unset')),bar)
    if(k==='face')select(bar,[['single',L('均质壳','Uniform')],['plies',L('各向同性铺层','Isotropic layup')],['lamina',L('正交层片','Orthotropic layup')]],old?.axis?'lamina':old?.plies?'plies':'single',v=>v==='lamina'?lamina():v==='plies'?stack():plain(),'Section')
    if(k==='face'&&old?.axis)lamina();else if(old?.plies)stack();else plain()
    const r=row(sheet)
    button(r,L('赋予选区','Assign'),async()=>{const m=read()
      if(!m.discrete)return update(()=>x.attrs[index]=m)
      const ids=m.discrete.faces
      if(ids.length>1&&!await ask(L('将同一铺层及方向赋予选中面，覆盖原属性。面数 ','Replace layup and orientation on selected faces. Count ')+ids.length))return
      update(()=>{for(const i of ids){
        const v=clone(m);v.discrete.face=i;v.discrete.normal=g.faces[i].normal;x.attrs[i]=v
      }})},true)
    forms.before(r)
    button(r,L('填充未赋区','Fill unset'),()=>{const m=read();if(m.edgeRef||m.discrete)return tell(L('沿边方向需逐面赋予','Assign edge directions one face at a time'));update(()=>x.attrs=x.attrs.map((a,i)=>a||(!wires.length||(k==='edge')===(i>=g.faces.length)?clone(m):null)))})
    if(k==='face'){
      const panel=el(sheet,'details')
      el(panel,'summary',L('非结构质量 · 体积比例','Nonstructural mass · volume proportional')+(x.mass?' · '+x.mass.kg+' kg':''))
      const kg=field(row(panel),L('本实例总量 kg','Total on instance kg'),x.mass?.kg??'')
      const faces=new Set(x.mass?.faces??[])
      const list=box(panel,'chips28')
      for(let i=0;i<g.faces.length;i++){
        const l=el(list,'label',labels.face+(i+1)),c=el(l,'input')
        c.type='checkbox';c.checked=faces.has(i)
        c.onchange=()=>c.checked?faces.add(i):faces.delete(i)
      }
      const ops=row(panel)
      button(ops,L('应用分布','Set distribution'),()=>{
        const v=kg()
        if(!faces.size||v<=0)throw Error(L('选壳面并输入正质量','Select faces and enter positive mass'))
        update(()=>x.mass={kg:v,faces:[...faces].sort((a,b)=>a-b)})
      })
      if(x.mass)button(ops,L('移除质量','Remove mass'),()=>update(()=>delete x.mass))
    }
  }
  function studyReview(x,review){
    sheet.replaceChildren()
    sheet.scrollTop=0
    const top=row(sheet)
    button(top,L('返回网格','Back to mesh'),()=>render())
    button(top,L('求解未开放','Solve disabled'),()=>{}).disabled=true
    line(L('研究副本 · 只读 · 无分析步','Study copy · Read only · No steps'))
    const mesh=state.meshes[x.id]
    for(const r of review.regions){
      line(r.instance+' · '+L('面','Face ')+(r.face+1)+' · '+r.plies+L(' 层 · ',' plies · ')+r.elements+
           L(' 单元 · ',' elements · ')+r.axes+L(' 组方向',' orientations'))
    }
    if(mesh.frames){
      const bar=row(sheet),ids=Object.keys(mesh.frames)
      const value=field(bar,L('单元号','Element ID'),ids[0])
      const detail=box(sheet)
      function inspect(){
        const id=value(),v=mesh.frames[id]
        detail.replaceChildren()
        if(!v)return line(L('该单元无离散方向','No discrete field for this element'),detail)
        for(const [i,label] of [[0,'1'],[3,'2']]){
          line(L('局部轴 ','Local axis ')+label+' · '+v.slice(i,i+3).map(t=>Number(t.toPrecision(7))).join(', '),detail)
        }
      }
      button(bar,L('查看方向','Inspect axes'),inspect);inspect()
    }
    const d=el(sheet,'details')
    el(d,'summary',L('版本与摘要','Revision and digests'))
    for(const t of [review.revision,review.source,review.proof])line(t,d)
  }
  let staticMarks=null
  function staticPanel(x){
    selected=null
    staticMarks={}
    tools.replaceChildren()
    button(tools,L('适配','Fit'),fit)
    sheet.replaceChildren()
    sheet.scrollTop=0
    const old=state.staticCopy,prev=old?.settings,m=state.meshes[x.id].mapping
    const top=row(sheet)
    button(top,L('返回网格','Back to mesh'),()=>render())
    let submit
    if(old&&state.shellLock&&requestSolve){
      submit=button(top,L('申请计算已存版','Request saved run'),async()=>{
        if(!await askRun(old.settings.step+' · '+old.settings.force.join(', ')+' N\nSHA256 '+old.proof+'\n'+L('仅提交已保存版本，需电脑批准。','Saved copy only. PC approval required.')))return
        submit.disabled=true
        observer.disconnect()
        requestSolve({shell:state.shellLock},old.proof)
      },true)
      const invalidate=()=>{submit.disabled=true;tell(L('请先保存更改','Save changes first'))}
      sheet.oninput=sheet.onchange=invalidate
    }else button(top,L('求解未开放','Solve disabled'),()=>{}).disabled=true
    line(x.id+' · '+(old?L('已导出版本 ','Exported revision ')+old.sequence+' · '+old.proof.slice(0,10):L('新建静力步','New static step')))
    const name=field(row(sheet),L('静力步名称','Static step'),prev?.step||'LoadCase',true)
    function region(k,title){
      const p=row(sheet)
      el(p,'span',title)
      const items=m[k].map((ids,i)=>[i,labels[k]+(i+1)+' · '+ids.length+L(' 节点',' nodes')])
      const set=v=>{staticMarks[k]=v===''?null:[active,k,+v];refreshMarks()}
      return select(p,[['',L('请选择','Select')],...items],prev?.[k]??'',set,title)
    }
    const edge=region('edge',L('固定 · 六自由度','Clamp · all 6 DOFs'))
    const point=region('point',L('集中力','Point force'))
    function refreshMarks(){
      const e=staticMarks.edge,p=staticMarks.point
      status.textContent=x.id+' · '+L('蓝色固定边 ','Blue clamp ')+(e?e[2]+1:'—')+' · '+L('橙色加载点 ','Orange load ')+(p?p[2]+1:'—')
      paint()
    }
    if(prev)staticMarks={edge:[active,'edge',prev.edge],point:[active,'point',prev.point]}
    refreshMarks()
    const force=triple(sheet,L('力 N · ','Force N · '),prev?.force||[0,0,-10])
    const out=select(row(sheet),[['s','U · RF · S'],['e','U · RF · S · E']],prev?.strain?'e':'s',null,L('场输出','Field output'))
    button(row(sheet),L('保存并导出静力 INP','Save & export static INP'),()=>{
      if(!edge.value||!point.value)return tell(L('请选择固定边和加载点','Select a clamp edge and a load point'))
      const settings={step:name(),edge:+edge.value,point:+point.value,force:force(),strain:out.value==='e'}
      if(m.edge[settings.edge].includes(m.point[settings.point][0]))return tell(L('加载点位于固定边','Load point on clamped edge'))
      send('staticExport',settings)
    },true)
    if(old)line('Static.inp · '+old.proof)
  }
  function mixedPanel(){
    selected=null
    tools.replaceChildren()
    button(tools,L('适配','Fit'),fit)
    sheet.replaceChildren()
    sheet.scrollTop=0
    const old=state.mixedCopy,prev=old?.settings
    button(row(sheet),L('返回网格','Back to mesh'),()=>{choose(item());render()})
    if(old&&state.mixedLock&&requestSolve){
      const submit=button(row(sheet),L('申请梁壳诊断','Request mixed diagnostic'),async()=>{
        if(!await askRun('RP'+prev.rp+' · '+prev.forces.map(f=>f.join(', ')+' N').join(' / ')+' · '+prev.modes+L(' 阶',' modes')+'\nSHA256 '+old.proof+'\n'+L('提交已存副本，需电脑逐单批准。','Submit saved copy for individual PC approval.')))return
        submit.disabled=true
        observer.disconnect()
        requestSolve({mixed:state.mixedLock},old.proof)
      },true)
      sheet.oninput=sheet.onchange=()=>{submit.disabled=true;tell(L('请先导出更改','Export changes first'))}
    }else line(L('两步静力 + 模态 · 仅导出','Two statics + modes · export only'))
    const edges=[['',L('选择全固定边','Select clamped edge')]]
    for(const [id,m] of Object.entries(state.meshes))if(m.kind==='shell')
      m.mapping.edge.forEach((ns,i)=>edges.push([id+':'+i,id+' · '+labels.edge+(i+1)+' · '+ns.length+L(' 节点',' nodes')]))
    const mark=()=>{
      const v=edge.value
      const [id,i]=v.split(':')
      const link=draft.couplings[+rp.value-1]
      staticMarks={edge:id?[id,'edge',+i]:null,point:link?.region}
      status.textContent=L('蓝色固定 ','Clamp ')+refName(staticMarks.edge)+' · '+(link?'RP'+rp.value+' '+refName(link.region):L('选择 RP','Select RP'))
      paint()
    }
    const edge=select(row(sheet),edges,prev?prev.instance+':'+prev.edge:'',mark,L('固定边','Clamp'))
    const links=draft.couplings.map((c,i)=>[i+1,'RP'+(i+1)+' · '+refName(c.region)])
    const rp=select(row(sheet),[['',L('选择加载参考点','Select load RP')],...links],prev?.rp??'',mark,L('加载参考点','Load RP'))
    mark()
    const forces=[0,1].map(i=>triple(sheet,'STATIC'+(i+1)+' N ',prev?.forces[i]||['','','']))
    line(L('第二步替换上一步力 · U RF S E','Step 2 replaces force · U RF S E'))
    const count=field(row(sheet),L('模态阶数 1–20 · U','Modes 1–20 · U'),prev?.modes??'')
    button(row(sheet),L('导出梁壳分析副本','Export mixed study'),()=>{
      if(!edge.value||!rp.value)return tell(L('请选择固定边和参考点','Choose clamp and RP'))
      const [instance,i]=edge.value.split(':')
      const settings={instance,edge:+i,rp:+rp.value,forces:forces.map(f=>f()),modes:count()}
      if(settings.forces.some(v=>!v.some(Boolean))||!Number.isInteger(settings.modes)||settings.modes<1||settings.modes>20)
        return tell(L('每步需非零力，阶数 1–20','Nonzero force required per step, modes 1–20'))
      send('mixedExport',settings)
    },true)
    if(old)line('Mixed.inp · v'+old.sequence+' · '+old.clamped+L(' 个固定节点',' fixed nodes')+' · '+old.proof.slice(0,12))
  }
  function gravityPanel(){
    sheet.replaceChildren();sheet.scrollTop=0
    tools.replaceChildren();button(tools,L('适配','Fit'),fit)
    staticMarks={}
    const copy=state.gravityCopy,review=state.stressCopy?.settings.regional?null:state.stressCopy
    const prev=review?{supports:review.settings.regions.map(x=>x.slice(0,3)),steps:review.settings.steps,modes:review.settings.modes}:copy?.settings
    button(row(sheet),L('返回网格','Back to mesh'),()=>render())
    if(review){
      if(state.lock28&&requestSolve)button(row(sheet),L('申请 REVIEW · 仅 S','Request REVIEW · S only'),async()=>{
        if(!eq(prev.supports,selectedEdges)||!eq(prev.steps,steps.map(f=>f()))||prev.modes!==modes())return tell(L('请重新导出','Export changes first'))
        if(!await askRun(JSON.stringify(prev)+'\nREVIEW · S · SHA256 '+review.proof))return
        observer.disconnect()
        requestSolve({review28:state.lock28},review.proof)
      },true)
      else line(state.block28||L('仅预检','Review only'))
      line('REVIEW · S · '+review.supported+L(' 固定节点',' fixed nodes'))
    }
    if(copy){
      if(state.gravityBlock)line(state.gravityBlock)
      if(state.gravityLock&&requestSolve){
        button(row(sheet),L('申请已保存的重力诊断','Request saved gravity study'),async()=>{
          if(!eq(copy.settings.supports,selectedEdges)||!eq(copy.settings.steps,steps.map(f=>f()))||copy.settings.modes!==modes())
            return tell(L('请先重新导出研究','Export changes first'))
          if(!await askRun(JSON.stringify(copy.settings)+'\nSHA256 '+copy.proof))return
          observer.disconnect()
          requestSolve({gravity:state.gravityLock},copy.proof)
        },true)
      }
      line(L('已存副本 · 固定节点 ','Saved · fixed nodes ')+copy.clamped+' · '+prev.modes+L(' 阶',' modes'))
      const details=el(sheet,'details')
      el(details,'summary','Gravity.inp · SHA256');line(copy.proof,details)
    }
    line(L('固定边 · U1–3 / UR1–3','Clamped edges · U1–3 / UR1–3'))
    const edges=options('edge'), selectedEdges=clone(prev?.supports||[])
    const mark=r=>{staticMarks.edge=r;paint();status.textContent=refName(r)+' · '+L('已选 ','Selected ')+selectedEdges.length}
    const bar=row(sheet),list=box(sheet)
    const edge=select(bar,edges.map((r,i)=>[i,refName(r)]),0,i=>mark(edges[i]),'Support edge')
    const same=(a,b)=>a.every((v,i)=>v===b[i])
    function redraw(){
      list.replaceChildren()
      selectedEdges.forEach((r,i)=>{
        const b=row(list)
        button(b,refName(r)+' · '+state.meshes[r[0]].mapping.edge[r[2]].length+L(' 节点',' nodes'),()=>mark(r))
        button(b,L('移除','Remove'),()=>{selectedEdges.splice(i,1);redraw();mark(edges[+edge.value])})
      })
    }
    button(bar,L('添加固定','Add clamp'),()=>{
      const r=edges[+edge.value]
      if(!selectedEdges.some(a=>same(a,r)))selectedEdges.push(r)
      redraw();mark(r)
    })
    redraw();mark(edges[0])
    const steps=[0,1].map(i=>{
      const v=prev?.steps[i]
      const b=row(sheet),mag=field(b,'GRAV'+(i+1)+' · mm/s²',v?.[0]??'')
      const directions=[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]
      const normal=v?.slice(1),k=normal?directions.findIndex(a=>same(a,normal)):-1
      const dir=select(b,[['',L('选方向','Direction')],...['+X','−X','+Y','−Y','+Z','−Z'].map((n,j)=>[j,n]),['custom',L('单位向量','Unit vector')]],k<0?(v?'custom':''):k,null,'Direction '+(i+1))
      const custom=box(sheet),vector=triple(custom,'',normal||['','',''])
      dir.onchange=()=>custom.hidden=dir.value!=='custom';dir.onchange()
      return ()=>{
        if(!dir.value)throw Error(L('请选择方向','Pick direction'))
        return [mag(),...(dir.value==='custom'?vector():directions[+dir.value])]
      }
    })
    const modes=field(row(sheet),L('模态阶数 1–20','Modes 1–20'),prev?.modes??'')
    const exports=row(sheet)
    button(exports,L('导出 S + E','Export S + E'),()=>{
      if(!selectedEdges.length)return tell(L('请添加固定边','Add a clamp'))
      send('gravityExport',{supports:selectedEdges,steps:steps.map(f=>f()),modes:modes()})
    },true)
    button(exports,L('导出 REVIEW · 仅 S','Export REVIEW · S only'),()=>{
      if(!selectedEdges.length)return tell(L('请添加固定边','Add a clamp'))
      send('stressExport',{regions:selectedEdges.map(r=>[...r,[1,2,3,4,5,6]]),exclude:false,steps:steps.map(f=>f()),modes:modes()})
    })
  }
  function diagnosticPanel(){
    sheet.replaceChildren();sheet.scrollTop=0
    const record=state.diagnosticCopy,prev=record?.settings
    const regions=clone(prev?.regions||[])
    const bar=row(sheet)
    button(bar,L('返回网格','Back'),render)
    line(L('分区支承 · 逐单审核','Regional supports · individual review'),bar)
    const study=state.stressCopy
    if(record&&state.gravityEditor){
      const stored=study?.settings.regional?.source===state.diagnosticToken
      const unchanged=()=>eq(regions,prev.regions)&&eq(raw.value.trim().split(/[\n/]/).map(t=>t.split(',').map(Number)),prev.steps)&&modes()===prev.modes&&exclude.checked===prev.exclude
      if(!stored)button(row(sheet),L('从已存诊断另建研究','New study from saved review'),async()=>{
        if(!unchanged())return tell(L('请先另存诊断并核对排除选项','Save the review and check exclusions'))
        if(await ask(L('锁定选区与排除记录？','Lock selections and exclusions?')+' '+record.excluded+' DOF'))send('regionalExport',{source:state.diagnosticToken})
      })
      else if(state.lock28&&requestSolve)button(row(sheet),L('申请分区研究 · 仅 S','Request regional study · S only'),async()=>{
        if(!unchanged())return tell(L('请核对支承及排除选项','Check constraints and exclusions'))
        if(!await askRun(JSON.stringify(prev)+'\n'+study.excluded+' DOF · SHA256 '+study.proof))return
        observer.disconnect();requestSolve({review28:state.lock28},study.proof)
      },true)
      else line(state.block28||L('预检未通过','Review blocked'))
    }
    if(record)line(L('已导出 · 支承 / 排除节点 ','Exported · support / excluded nodes ')+record.supported+' / '+record.excludedNodes+' · '+record.settings.modes+L(' 阶',' modes'))
    if(record){
      if(state.review21){
        const {report:r,ticket}=state.review21
        line(L('待电脑复核 · 求解锁定','Awaiting PC review · solver locked')+' · '+ticket.slice(-8))
        line(r.nodes+L(' 节点 · ',' nodes · ')+r.elements+L(' 单元 · ',' elements · ')+r.ties+' Tie · '+r.rp.length+' RP')
        const names={reviewOnly:'仅预检',restraintRank:'支承充分性未验',size:'规模超限',quad:'四边形壳',section:'截面类型',pairedRP:'成对控制点',tieType:'连接类型',direction:'方向模长',support:'支承排除假设',mass:'附加质量待核'}
        line(r.blocks.map(v=>L(names[v]||v,v)).join(' · '))
      }else button(row(sheet),L('送审已保存副本 · 不求解','Review saved copy · no solve'),async()=>{
        if(await ask(L('仅发送已保存的输入，忽略未导出的编辑。','Send saved input only, excluding unsaved edits.')+' SHA256 '+record.proof))send('requestReview',true)
      },true)
    }
    const scope=row(sheet),opts=draft.items.map(x=>[x.id,'all',0])
    for(const x of draft.items)for(const kind of ['edge','face','point']){
      const groups=state.meshes[x.id].mapping[kind]||[]
      if(groups.length<=128)groups.forEach((ns,i)=>{if(ns.length)opts.push([x.id,kind,i])})
    }
    if(selected&&['edge','face','point'].includes(selected[1]))opts.unshift(selected)
    const region=select(scope,opts.map((r,i)=>[i,r[1]==='all'?r[0]+L(' · 全部',' · All'):refName(r)]),0,null,'Support region')
    const mask=field(scope,'DOF','123456',true)
    button(scope,L('添加','Add'),()=>{
      const v=mask()
      if(!v||!/^1?2?3?4?5?6?$/.test(v))throw Error('DOF 123456')
      regions.push([...opts[+region.value],v.split('').map(Number)])
      refresh()
    })
    button(scope,L('撤回','Undo'),()=>{regions.pop();refresh()})
    const list=box(sheet)
    const raw=el(sheet,'textarea')
    raw.style.cssText='width:100%;height:70px;font-size:16px'
    raw.setAttribute('aria-label','Gravity steps')
    raw.placeholder=L('两行或 / 分步 · mm/s²,X,Y,Z','Two rows or / · mm/s²,X,Y,Z')
    raw.value=prev?.steps.map(a=>a.join(',')).join('/')||''
    const cfg=row(sheet),modes=field(cfg,L('阶次','Modes'),prev?.modes||20)
    const exclude=el(el(cfg,'label',L('排除冲突自由度','Exclude conflicting DOFs')),'input')
    exclude.type='checkbox'
    const note=line('')
    const action=button(row(sheet),L('另存诊断 INP','Export diagnostic INP'),async()=>{
      const steps=raw.value.trim().split(/[\n/]/).map(t=>t.split(',').map(v=>v.trim()?Number(v):NaN))
      if(steps.length!==2||steps.some(v=>v.length!==4||!v.every(Number.isFinite)||v[0]<=0||!Math.hypot(...v.slice(1))))throw Error(raw.placeholder)
      if(!await ask(L('另存诊断副本？方向原值保留，未验证支承充分性。','Export only? Raw directions retained, restraint sufficiency unchecked.')+' |d| '+steps.map(v=>Math.hypot(...v.slice(1)).toPrecision(10)).join(' / ')))return
      send('diagnosticExport',{regions,steps,modes:modes(),exclude:exclude.checked})
    },true)
    function refresh(){
      list.replaceChildren();exclude.checked=false
      marks=[]
      let conflict=false
      for(const [id,k,i,ds] of regions){
        const m=state.meshes[id],x=obj(id)
        const ids=new Set(k==='all'?m.nodes.map(n=>n[0]):m.mapping[k][i])
        line(id+' · '+k+(k==='all'?'':' '+(i+1))+' · DOF '+ds.join('')+' · '+ids.size,list)
        const hits=new Set()
        for(const c of state.supportScreen[id]){
          const overlap=ds.filter(j=>c.dofs.includes(j)),ns=c.nodes.filter(n=>ids.has(n))
          if(overlap.length&&ns.length){
            conflict=true;ns.forEach(n=>hits.add(n))
            line(c.source+' × '+ns.length+' · DOF '+overlap.join('')+(x.hidden?L(' · 已隐藏',' · hidden'):''),list)
          }
        }
        if(!x.hidden)marks.push(...m.nodes.filter(n=>hits.has(n[0])).map(n=>move(x,n.slice(1))))
      }
      exclude.disabled=!conflict
      if(conflict&&prev?.exclude&&eq(regions,prev.regions))exclude.checked=true
      note.textContent=conflict?L('重叠候选 · 请重选或明确排除','Overlap · reselect or exclude'):L('按层中面 S · U RF RM','Ply midpoints S · U RF RM')
      exclude.onchange=()=>{action.disabled=!regions.length||conflict&&!exclude.checked}
      exclude.onchange();paint()
    }
    refresh()
  }
  function supportPanel(){
    sheet.replaceChildren()
    const bar=row(sheet)
    button(bar,L('返回网格','Back to mesh'),render)
    const info=box(sheet)
    function show(id){
      const x=obj(id),links=state.supportScreen[id],nodes=state.meshes[id].nodes
      status.textContent=display(x)+L(' · 支承预检',' · Support check')
      const ids=new Set(links.flatMap(c=>c.nodes))
      marks=x.hidden?[]:nodes.filter(n=>ids.has(n[0])).map(n=>move(x,n.slice(1)))
      info.replaceChildren()
      line(L('假设全固定 · 未施加 · 可能重叠 ','Clamp preview only · potential overlap ')+ids.size+' / '+nodes.length,info)
      if(x.hidden)line(L('实例已隐藏','Hidden instance'),info)
      for(const c of links)line(c.source+' · '+c.nodes.length+' · '+c.dofs.map(n=>n>3?'UR'+(n-3):'U'+n).join(' ')+' · #'+c.nodes.slice(0,6).join(', ')+(c.nodes.length>6?'…':''),info)
      if(links.some(c=>c.source.startsWith('Tie')))line(L('Tie 转角取决于两侧活动自由度','Tie rotations depend on active DOFs on both sides'),info)
      paint()
    }
    select(bar,draft.items.map(x=>[x.id,display(x)]),active,show,'Support scope')
    show(active);sheet.scrollTop=0
  }
  function meshPanel(x){
    if(!dirty&&state.diagnosticEditor)button(row(sheet),L('分区支承 · 诊断副本','Support sets · review'),diagnosticPanel,true)
    if(!dirty&&state.supportScreen)button(row(sheet),L('整实例固定 · 冲突预检','Full clamp · check overlap'),supportPanel)
    if(!dirty&&state.gravityEditor)
      button(row(sheet),L('重力与模态 · 预检','Gravity & modes · review'),gravityPanel,true)
    const review=state.readOnlyStudy
    if(!dirty&&review&&review.readOnly&&review.eligible===false&&review.source===state.proof&&review.revision===state.version)
      button(row(sheet),L('研究副本 · 只读','Study copy · Read only'),()=>studyReview(x,review),true)
    if(!dirty&&state.mixedEditor)
      button(row(sheet),L('梁壳分析副本','Mixed study'),mixedPanel,true)
    if(!dirty&&state.staticEditor){
      button(row(sheet),state.staticCopy?L('编辑静力副本','Edit static copy'):L('新建静力副本','New static copy'),()=>staticPanel(x),true)
    }
    if(!dirty&&review&&!state.diagnosticEditor&&!state.gravityEditor&&!state.mixedEditor&&draft.items.length>1)
      line(L('分析副本需梁壳分件、Tie 和独立六自由度 RP','Mixed study requires separate beam/shell parts, Tie and independent 6-DOF RPs'))
    const bar=row(sheet),size=field(bar,L('全局尺寸 mm','Seed mm'),x.size)
    if(domain(x)==='face'){
      select(bar,[['tri','S3'],['quad','S4R + S3']],x.quad?'quad':'tri',v=>update(()=>x.quad=v==='quad'),'Shell mesh')
      if(wireIds(x).length)line('+ B31',bar)
    }else line(domain(x)==='edge'?'B31':'C3D4',bar)
    button(bar,L('应用尺寸','Set size'),()=>{const v=size();update(()=>x.size=v)})
    const local=row(sheet),edge=selected?.[2],e=x.local.find(a=>a.edge===edge)
    const seed=field(local,L('局部 mm','Local mm'),e?.size??Number((x.size/2).toPrecision(4)))
    button(local,L('加密选边','Seed edge'),()=>{
      if(!selected||mode!=='edge')return tell(L('请选边','Pick an edge'))
      const size=seed()
      update(()=>{if(e)e.size=size;else x.local.push({edge,size})})
    })
    x.local.forEach((a,i)=>{
      const b=row(sheet)
      button(b,labels.edge+(a.edge+1)+' · '+a.size+' mm',()=>pick([active,'edge',a.edge]))
      button(b,L('移除','Clear'),()=>update(()=>x.local.splice(i,1)))
    })
    const actions=row(sheet)
    button(actions,L('只划分 · 无 INP','Mesh only · no INP'),()=>send('layout'))
    const mixed=draft.items.length>1&&draft.items.some(i=>domain(i)==='body')
    button(actions,L('划分并导出 INP','Mesh & INP'),()=>send('mesh'),true).disabled=mixed
    if(mixed)line(L('包含实体的多件装配仅支持网格预览','Multi-part models containing solids support mesh preview only.'))
    if(!dirty&&state.meshes){
      if(state.meshes[x.id]?.frames)line(L('紫点指向主轴正向 · 仅前处理','Purple tip = positive primary · preview only'))
      for(const [id,m] of Object.entries(state.meshes))line(id+' · '+m.nodes.length+L(' 节点 · ',' nodes · ')+m.elements.length+L(' 单元',' elements'))
      if(state.proof){
        if(openStudy&&draft.items.every(i=>domain(i)!=='body'&&!i.attrs.some(a=>a?.discrete))){
          button(row(sheet),L('新建研究 · 载荷与求解','Study · Loads & solve'),()=>{
            observer.disconnect()
            openStudy({assembly:state.version,proof:state.proof})
          },true)
        }
        const d=el(sheet,'details')
        el(d,'summary','INP · SHA256');line(state.proof,d)
      }else line(L('仅网格 · 无 INP','Mesh only · no INP'))
    }
  }
  function links(x){
    const bar=row(sheet)
    button(bar,L('主面','Master')+' · '+refName(master),()=>{
      if(!selected||mode!=='face'||domain(x)!=='face')return tell(L('选壳面','Pick shell face'))
      master=selected;render()
    })
    button(bar,L('从边','Slave')+' · '+refName(slave),()=>{
      if(!selected||mode!=='edge')return tell(L('选边','Pick edge'))
      slave=selected;render()
    })
    const opt=el(sheet,'details')
    el(opt,'summary',L('主面组合 · 法向 · 调整','Main faces · side · adjustment'))
    const sides=select(opt,[['SPOS','SPOS'],['SNEG','SNEG']],'SPOS',null,'Tie side')
    const adjust=el(el(opt,'label',L('调整 · 求解器默认','Adjust · solver default')),'input')
    adjust.type='checkbox'
    const selectedFaces=new Set()
    if(master){
      selectedFaces.add(master[2])
      for(let i=0;i<geo(obj(master[0])).faces.length;i++){
        const cb=el(el(opt,'label',labels.face+(i+1)),'input')
        cb.type='checkbox';cb.checked=cb.disabled=i===master[2]
        cb.onchange=()=>cb.checked?selectedFaces.add(i):selectedFaces.delete(i)
      }
    }
    button(bar,L('添加 Tie','Add Tie'),()=>{
      if(!master||!slave||master[0]===slave[0])return tell(L('选不同实例的主面与从边','Select master and slave on separate parts'))
      const t={master,slave}
      if(adjust.checked)t.adjust=true
      if(sides.value==='SNEG')t.side='SNEG'
      if(selectedFaces.size>1)t.faces=[...selectedFaces].sort((a,b)=>a-b)
      update(()=>{draft.ties.push(t);master=slave=null})
    },true)
    draft.ties.forEach((t,i)=>{
      const b=row(sheet)
      button(b,'Tie '+(i+1)+' · '+refName(t.master)+(t.faces?' ['+t.faces.map(n=>n+1).join(',')+']':'')+' '+(t.side||'SPOS')+(t.adjust?' ADJ':'')+' → '+refName(t.slave),()=>{master=t.master;slave=t.slave;pick(master)}).style.flex=3
      button(b,L('删除','Delete'),()=>update(()=>{draft.ties.splice(i,1);master=slave=null}))
    })
    line(L('运动耦合 · 全局坐标 mm','Kinematic coupling · global mm'))
    const rp=triple(sheet,'RP ',selected&&mode!=='body'?spot(selected).map(v=>Number(v.toPrecision(9))):[0,0,0])
    const bar2=row(sheet),dofs=new Set([1,2,3])
    for(let i=1;i<=6;i++){
      const a=button(bar2,(i<=3?'U':'R')+axes[(i-1)%3],()=>{
        if(dofs.has(i))dofs.delete(i);else dofs.add(i)
        a.classList.toggle('on',dofs.has(i))
      },i<=3)
    }
    const range=row(sheet)
    const radial=el(range,'label',L('整实例球选','Instance sphere')),ball=el(radial,'input')
    ball.type='checkbox'
    const radius=field(range,L('半径 mm','Radius mm'),'')
    const controls=row(sheet)
    const target=el(controls,'label',L('以定位基准顶点控制','Use anchor vertex')),vertex=el(target,'input')
    vertex.type='checkbox'
    line(refName(anchor),controls)
    const pair=el(el(controls,'label',L('Tie 至已有同坐标 RP','Tie to coincident RP')),'input')
    pair.type='checkbox'
    button(row(sheet),L('创建 RP 耦合','Create RP coupling'),()=>{
      if(!selected||!['edge','face'].includes(mode)||!dofs.size)return tell(L('请选择区域和自由度','Select region and DOFs'))
      const c={region:selected,rp:rp(),dofs:[...dofs].sort()}
      if(pair.checked){
        if(vertex.checked||dofs.size!==6||!draft.couplings.some(a=>!a.control&&!a.join&&a.region[0]!==active&&a.dofs.length===6&&a.rp.every((v,i)=>v===c.rp[i])))throw Error(L('需另一实例同坐标的六自由度 RP','Requires coincident six-DOF RP on another instance'))
        c.join=true
      }
      if(vertex.checked){
        if(!anchor||anchor[1]!=='point'||anchor[0]===active)throw Error(L('定位页先设另一实例顶点为基准','Anchor a vertex on another instance first'))
        c.control=clone(anchor);c.rp=meshVertex(obj(anchor[0]),geo(obj(anchor[0])).points[anchor[2]])
      }
      if(ball.checked){
        c.radius=radius()
        if(!(c.radius>0))throw Error(L('半径必须为正','Positive radius required'))
        c.region=[active,'sphere',0]
      }
      update(()=>draft.couplings.push(c))
    },true)
    draft.couplings.forEach((c,i)=>{
      const b=row(sheet)
      button(b,(c.join?'Tie · ':'')+'RP '+(i+1)+' · '+refName(c.region)+' · ('+c.rp.join(',')+') · DOF '+c.dofs.join(',')+(c.radius?' R '+c.radius+' mm':'')+(c.control?' ← '+refName(c.control):''),()=>{if(c.radius){choose(obj(c.region[0]));render()}else pick(c.region)}).style.flex=3
      button(b,L('删除','Delete'),()=>update(()=>draft.couplings.splice(i,1)))
    })
  }

  function render(){
    marks=[]
    staticMarks=null
    sheet.oninput=sheet.onchange=null
    tell('')
    const locked=busy||state?.pending
    header.replaceChildren();tools.replaceChildren();sheet.replaceChildren();tabs.replaceChildren()
    button(header,L('返回','Back'),async()=>{if(!dirty||await ask(L('放弃未保存修改？','Discard unsaved edits?'))){observer.disconnect();back()}})
    el(header,'b',L('几何装配 · mm','Parts · mm'))
    button(header,L('保存','Save'),()=>send('save')).disabled=locked||!dirty
    button(header,L('取回','Load'),async()=>{if(!dirty||await ask(L('放弃未保存修改？','Discard unsaved edits?')))send()})
    modes.forEach((s,i)=>button(tabs,s,()=>{
      tab=i
      if(i===2&&item()&&mode!==domain(item())&&!(mode==='edge'&&domain(item())==='face'&&selected))choose(item())
      if(i===3&&item()&&mode!=='edge'){mode='edge';selected=[active,'edge',0]}
      render()
    },tab===i).disabled=!!i&&!item())
    const x=item()
    for(const k of Object.keys(labels))if(options(k).length)button(tools,labels[k],()=>{mode=k;selected=null;render()},mode===k)
    button(tools,L('适配','Fit'),fit)
    const m=!dirty&&state?.meshes?.[active]
    status.textContent=(selected?refName(selected)+(m?' · '+m.mapping[mode][selected[2]].length+L(' 节点',' nodes'):''):L('请选择','Pick'))+'  |  '+
      (busy?L('同步中…','Syncing…'):state?.pending?L('待电脑核对 · 选 3','PC review · 3'):dirty?L('未保存 · 旧映射停用','Unsaved · old map off'):m?m.elements.length+L(' 单元',' elements'):L('零网格','Unmeshed'))
    if(tab&&x){
      const b=row(sheet)
      select(b,draft.items.map(v=>[v.id,(v.hidden?'◌ ':'')+display(v)]),active,id=>{choose(obj(id));render()},'Instance')
      const refs=options(mode).filter(r=>r[0]===active)
      select(b,[['',L('选区','Select')],...refs.map(r=>[String(r[2]),(mode==='edge'&&wireSlot(x,r[2])>=0?L('梁线','Beam'):labels[mode])+(r[2]+1)+(x.attrs[attrIndex(x,mode,r[2])]?' ✓':'')])],selected?.[2]??'',v=>{
        if(v===''){selected=null;render()}else pick(refs[Number(v)])
      },'Region')
      if(x.hidden)tell(L('实例已隐藏','Hidden instance'))
    }
    ;[parts,pose,assign,meshPanel,links][tab](x)
    if(locked)for(const a of sheet.querySelectorAll('input,select,button'))a.disabled=true
    if(state?.failed)tell(L('划分失败，请查电脑日志','Failed · inspect PC log')+' · '+(state.reason||''))
    sheet.scrollTop=0
    rebuild()
  }
  async function send(action,settings){
    if(busy)return
    if(action&&!settings&&action!=='mixedExport'&&action!=='staticExport'&&action!=='save'&&!await ask(L('请求电脑核对划分？旧映射将停用。','Request PC mesh review? Old mappings expire.')+' · '+(action==='mesh'?'INP':L('仅划分','Mesh only'))))return
    if(action==='save'&&state.meshes&&!await ask(L('保存将停用旧网格，继续？','Save and retire current mesh?')))return
    busy=true
    status.textContent=L('正在读取…','Loading…')
    sheet.inert=true
    try{
      const next=await rpc(action==='requestReview'?{action,version:state.version,mesh:state.proof,record:state.diagnosticToken,input:state.diagnosticCopy.proof}:settings?{action,settings,base:state.version,proof:state.proof,previous:(action==='stressExport'||action==='regionalExport')?state.stressToken:action==='diagnosticExport'?state.diagnosticToken:action==='gravityExport'?state.gravityToken:action==='mixedExport'?state.mixedToken:state.staticToken}:action?{action,base:state.version,draft:clone(draft)}:{})
      if(!wrap.isConnected)return
      if(next.error||!next.version)throw Error(next.error||'version')
      state=next
      draft=clone(next.draft||{items:[],ties:[],couplings:[]})
      dirty=false
      master=slave=anchor=null
      choose(item()||draft.items[0])
      if(!item())tab=0
      busy=false;render()
      if(settings){if(action==='requestReview'||action==='diagnosticExport'||action==='regionalExport')diagnosticPanel();else if(action==='gravityExport'||action==='stressExport')gravityPanel();else if(action==='mixedExport')mixedPanel();else staticPanel(item());tell(L('已回读 · 仅前处理','Verified · preprocessing only'))}
      if(action==='save')tell(L('已保存','Saved'))
    }catch(e){
      busy=false
      if(state)render()
      else{
        header.replaceChildren()
        button(header,L('返回','Back'),back)
        button(header,L('重试','Retry'),()=>send())
        status.textContent=L('无法读取','Unavailable')
      }
      tell(L('请核对设置或重新取回 · ','Check or reload · ')+String(e.message).slice(0,90))
    }finally{sheet.inert=false;busy=false}
  }
  send()
}
