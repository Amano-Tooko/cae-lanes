// One material domain per source. Boundary picks inspect the current mapping only.
function geometryPane(root,L,file,rpc,back){
  root.replaceChildren()
  root.scrollTop=0
  const add=(p,t,s='')=>{const a=document.createElement(t);a.textContent=s;p.append(a);return a}
  const btn=(p,s,fn)=>{const b=add(p,'button',s);b.type='button';b.onclick=fn;return b}
  const wrap=add(root,'div')
  wrap.className='geo27'
  add(wrap,'style',[
    'dialog[open]:has(>.geo27){inset:0!important;position:fixed!important;width:100vw!important;height:100dvh!important;max-width:none!important;max-height:none!important;margin:0!important;border:none!important;border-radius:0!important;padding:0!important}',
    '.geo27{height:100dvh;overflow:hidden;display:grid;grid-template-rows:auto minmax(0,1fr) 44%;background:#eff6f6;text-align:left;color:#113e46}',
    '.geo27 *{box-sizing:border-box;min-width:0;min-height:0}.geo27 geo-nav{display:flex;align-items:center;gap:5px;padding:5px;flex-wrap:wrap}',
    '.geo27>geo-nav{background:#103941;color:white;grid-column:1/-1}.geo27>geo-nav b{flex:1;overflow-wrap:anywhere}',
    '.geo27 button{flex:1;min-height:40px!important;padding:4px!important;font-size:14px!important;margin:0!important;width:auto!important}.geo27 button.active{background:#006e67!important;color:white!important}',
    '.geo27 geo-main{display:grid;grid-template-rows:auto minmax(0,1fr) auto;padding:0;max-width:none;margin:0;width:100%;height:100%}.geo27 canvas{width:100%!important;height:100%!important;touch-action:none;display:block;position:static}',
    '.geo27 output{display:block;padding:6px 10px;font-size:14px;background:#d7eeeb;color:#104846}.geo27 geo-aside{display:block;overflow:auto;background:white;padding:8px;overscroll-behavior:contain}',
    '.geo27 fieldset{border:0;display:grid;grid-template-columns:1fr 1fr;gap:7px;padding:4px;margin:0}.geo27 label{display:block;font-size:13px}.geo27 input,.geo27 select{display:block;width:100%!important;min-height:40px!important;margin:2px 0!important;font-size:16px!important;padding:5px!important}',
    '.geo27 geo-aside div{overflow-wrap:anywhere;font-size:14px;padding:5px}.geo27 geo-aside strong{display:block;font-size:14px;color:#904400}',
    '@media(min-aspect-ratio:6/5){.geo27{grid-template-rows:auto 1fr;grid-template-columns:1fr min(42%,400px)}}'
  ].join('\n'))
  const head=add(wrap,'geo-nav')
  btn(head,L('返回','Back'),back).style.flex='0 0 66px'
  add(head,'b',file.name+' · mm')
  const main=add(wrap,'geo-main'),tools=add(main,'geo-nav'),c=add(main,'canvas'),note=add(main,'output')
  const pane=add(wrap,'geo-aside'),ctx=c.getContext('2d')
  const names={point:L('点','Point'),edge:L('边','Edge'),face:L('面','Face'),body:L('体','Body')}
  let data,g,mesh,mode,domain,hit=-1,az,el,projected=[],faces=[],cells=[],dirty=false,busy=false
  function fit(){az=domain==='body'?-.46:0;el=domain==='body'?.61:.18;paint()}
  function surface(m){
    if(!m)return []
    const map=new Map()
    for(const [id,...v] of m.elements){
      if(domain!=='body')map.set(id,v)
      else for(let i=0;i<4;i++){
        const side=v.filter((_,j)=>i!==j),k=side.slice().sort((a,b)=>a-b).join(',')
        if(map.has(k))map.delete(k);else map.set(k,side)
      }
    }
    const xyz=new Map(m.nodes.map(([i,...p])=>[i,p]))
    return [...map.values()].map(v=>v.map(i=>xyz.get(i)))
  }
  function paint(){
    if(!g||!c.clientWidth||!c.clientHeight)return
    const w=c.clientWidth,h=c.clientHeight,d=Math.min(devicePixelRatio,2)
    c.width=w*d;c.height=h*d;ctx.scale(d,d)
    const center=[0,1,2].map(i=>{const a=g.points.map(p=>p[i]);return (Math.min(...a)+Math.max(...a))/2})
    const scale=.44*Math.min(w,h)/Math.max(...g.points.map(p=>Math.hypot(...p.map((x,i)=>x-center[i]))))
    function project(p){
      const [x,y,z]=p.map((v,i)=>(v-center[i])*scale)
      const u=Math.sin(az)*x+Math.cos(az)*y
      return [w/2+Math.cos(az)*x-Math.sin(az)*y,h/2-u*Math.cos(el)-z*Math.sin(el),z*Math.cos(el)-u*Math.sin(el)]
    }
    const depth=v=>v.reduce((a,p)=>a+p[2],0)/v.length
    function path(v,stroke,width,fill){
      ctx.beginPath();for(const [x,y] of v)ctx.lineTo(x,y)
      if(v.length>2)ctx.closePath()
      if(fill){ctx.fillStyle=fill;ctx.fill()}
      ctx.strokeStyle=stroke;ctx.lineWidth=width;ctx.stroke()
    }
    projected=g.points.map(project)
    const pts=v=>v.map(i=>projected[i])
    faces=g.faces.map((f,i)=>({i,v:pts(f.loop)})).sort((a,b)=>depth(a.v)-depth(b.v))
    const whole=mode==='body'&&hit===0
    for(const {i,v} of faces)path(v,'#25596b',1.6,whole?'#ffcc84':['#83bacd','#acd9dd','#629fb4'][i%3])
    if(domain==='edge')path(pts(g.edges[0]),'#246d86',5)
    if(mesh&&!dirty){
      for(const v of cells.map(a=>a.map(project)).sort((a,b)=>depth(a)-depth(b)))
        path(v,'#1d5865',v.length===2?3:.8,whole?'#ffd497':'#acd7de')
      if(domain==='edge')for(const [i,...p] of mesh.nodes){
        const [x,y]=project(p);ctx.fillStyle='#0d303e';ctx.fillRect(x-2,y-3,5,6)
      }
    }
    if(mode==='face'&&hit>=0)path(pts(g.faces[hit].loop),'#b94b03',3,'#ff9d4288')
    if(mode==='edge'&&hit>=0)path(pts(g.edges[hit]),'#e36700',5)
    if(mode==='point')projected.forEach(([x,y],i)=>{
      ctx.beginPath();ctx.arc(x,y,i===hit?8:5,0,7);ctx.fillStyle=i===hit?'#e36700':'#0b404e';ctx.fill()
    })
    note.textContent=(hit<0?L('轻点选择','Tap to pick')+' · '+names[mode]:names[mode]+' '+(hit+1)
      +(mesh&&!dirty?' · '+mesh.mapping[mode][hit].length+L(' 节点',' nodes'):''))+'   |   '+
      (dirty?L('未应用 · 旧映射停用','Edited · mapping off'):mesh?mesh.nodes.length+L(' 节点 · ',' nodes · ')+mesh.elements.length+L(' 单元',' elements'):L('0 节点','0 nodes'))
  }
  const observer=new ResizeObserver(()=>{if(!wrap.isConnected)observer.disconnect();else paint()})
  observer.observe(c)
  let drag
  c.onpointerdown=e=>{c.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY,az,el]}
  c.onpointermove=e=>{
    if(!drag||!g)return
    az=drag[2]+(e.clientX-drag[0])*.013;el=drag[3]+(e.clientY-drag[1])*.013;paint()
  }
  c.onpointercancel=()=>drag=null
  c.onpointerup=e=>{
    if(!drag||!g)return
    const a=drag;drag=null
    if(Math.hypot(e.clientX-a[0],e.clientY-a[1])>7)return
    const {left,top}=c.getBoundingClientRect(),x=e.clientX-left,y=e.clientY-top
    hit=-1
    if(mode==='point'||mode==='edge'){
      let best=23
      const pairs=mode==='point'?projected.map((_,i)=>[i,i]):g.edges
      pairs.forEach(([i,j],k)=>{
        const [u,v]=projected[i],dx=projected[j][0]-u,dy=projected[j][1]-v
        const t=Math.min(1,Math.max(0,((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy||1)))
        const d=Math.hypot(u+dx*t-x,v+dy*t-y)
        if(d<best){best=d;hit=k}
      })
    }else for(const {i,v} of faces){
      const p=new Path2D()
      for(const [u,w] of v)p.lineTo(u,w)
      ctx.save();ctx.resetTransform()
      if(ctx.isPointInPath(p,x,y))hit=mode==='body'?0:i
      ctx.restore()
    }
    paint()
  }

  function show(){
    g=data.geo;mesh=data.mesh;domain={solid:'body',wire:'edge',shell:'face'}[g.kind]
    cells=surface(mesh);dirty=false;mode=domain;hit=data.settings?0:-1
    tools.replaceChildren();pane.replaceChildren()
    function choose(k,i){mode=k;hit=i;for(const b of tools.children)b.classList.toggle('active',b.dataset.k===mode);paint()}
    for(const k of Object.keys(names)){
      if(k==='body'&&domain!=='body'||k==='face'&&!g.faces.length)continue
      btn(tools,names[k],()=>choose(k,-1)).dataset.k=k
    }
    btn(tools,L('适配','Fit'),fit)
    btn(tools,L('选整件','Whole'),()=>choose(domain,0))
    fit();choose(mode,hit)
    const warn=add(pane,'strong')
    if(data.pending)warn.textContent=L('待电脑核对划分 · 请在工作站选 3','Awaiting PC mesh review · option 3')
    if(data.failed)warn.textContent=L('划分失败，请查工作站日志','Failed · see PC log')
    const actions=add(pane,'geo-nav')
    const reload=btn(actions,L('取回','Load'),()=>{if(!dirty||confirm(L('放弃未应用修改？','Discard edits?')))load()})
    const s=data.settings||{material:'Alloy',E:70000,nu:.32,density:2700,size:7,thickness:2,radius:2,axis:[0,0,1]}
    const fields=add(pane,'fieldset'),inputs={}
    function field(k,label,v=s[k],options){
      const l=add(fields,'label',label),f=inputs[k]=add(l,options?'select':'input')
      if(options)for(const type of options)add(f,'option',type)
      else if(k!=='material'){f.inputMode='decimal';f.type='number';f.step='any';f.required=true}
      f.value=v
    }
    field('size',L('全局尺寸 mm','Seed mm'))
    const types=domain==='body'?['C3D4']:domain==='edge'?['B31']:g.points.length===4?['S4R','S3']:['S3']
    field('element',L('单元','Element'),s.element||types[0],types)
    field('material',L('材料名 · 英文','Material · ASCII'))
    field('E','E · MPa');field('nu',L('泊松比','Poisson ratio'));field('density',L('密度 kg/m³','Density kg/m³'))
    if(domain==='face')field('thickness',L('壳厚 mm','Shell mm'))
    if(domain==='edge'){
      field('radius',L('圆梁半径 mm','Radius mm'))
      for(let i=0;i<3;i++)field('axis'+i,L('梁方向 ','Axis ')+'XYZ'[i],s.axis[i])
    }
    fields.disabled=!!data.pending
    const info=add(pane,'div')
    if(mesh){
      info.textContent=(data.before?L('上轮节点/单元 ','Prior nodes/elements ')+data.before.join('/')+' · ':'')+
        L('最小','Min ')+({edge:L('长度','length'),face:L('面积','area'),body:L('体积','volume')})[domain]+' '+data.minimum.toPrecision(5)+' '+({edge:'mm',face:'mm²',body:'mm³'})[domain]
      const details=add(info,'details');add(details,'summary','INP · SHA256');add(details,'div',data.proof)
    }
    fields.oninput=()=>{dirty=true;info.hidden=true;paint()}
    if(!data.pending){
      const run=btn(actions,mesh?L('赋予并重划','Assign & remesh'):L('赋予并划分','Assign & mesh'),()=>{
        if(hit!==0||mode!==domain){warn.textContent=L('请先选整件','Select Whole first');return}
        const settings={region:[domain,0]}
        for(const [k,f] of Object.entries(inputs)){
          if(!f.reportValidity())return
          if(k.startsWith('axis'))(settings.axis??=[]).push(+f.value)
          else settings[k]=k==='material'||k==='element'?f.value:+f.value
        }
        if(confirm(file.name+' · '+settings.material+' · '+settings.element+' · '+settings.size+' mm\n'+L('整件赋予并请求工作站划分？旧网格映射将失效。','Assign to whole part and request meshing? Old references expire.'))){
          run.disabled=true;reload.disabled=true;fields.disabled=true
          load({base:data.version,settings})
        }
      })
      run.className='active'
    }
    pane.scrollTop=0
  }
  async function load(q={}){
    if(busy)return
    busy=true
    note.textContent=L('读取中…','Loading…')
    try{
      const a=await rpc({id:file.id,...q})
      if(!wrap.isConnected)return
      if(a.id!==file.id||!a.geo||a.error)throw Error()
      data=a;show()
    }catch{
      dirty=true;mesh=null;paint();pane.replaceChildren()
      add(pane,'strong',L('请取回核对状态，检查材料、尺寸、版本与连接。','Reload to verify status. Check material, size, version and connection.'))
      btn(pane,L('重新取回','Reload'),()=>load())
    }finally{busy=false}
  }
  load()
}
