const ax=(()=>{
  const D=['analysis','joint','pa','pb','gap','offset1','offset2','e0','e1','n0','n1','r0','r1','backend','element']
  let second=null,label='',items=[],index=-1,blocks=[],edge,mode=0,generation=0,busy=false
  const enabled=()=>s('analysis').value!=='quick'
  const modal=()=>s('analysis').value==='modal'
  const paired=()=>s('joint').value!=='none'
  const high=()=>s('element').value==='TET10'
  const snapshot=()=>({settings:Object.fromEntries(D.filter(k=>k!=='element'||high()).map(k=>[k,s(k).value])),second,label,items:structuredClone(items)})
  const viewCenter=()=>geom.studyBox?.center||geom.center
  const text=String
  const num=t=>String(t).trim()===''?NaN:Number(t)
  const sel=(el,v,options)=>{
    el.replaceChildren(...options.map(([x,name])=>new Option(name,x)))
    el.value=String(v)
  }
  const number=(v,fn)=>{
    const el=document.createElement('input')
    el.type='number';el.step='any';el.value=v
    el.oninput=()=>{fn(el.value);changed()}
    return el
  }
  function parts(){
    return !paired()?[params]:[params,second||params]
  }
  function settings(){
    const bodies=parts().map((o,i)=>({...o,E:num(s('e'+i).value),nu:num(s('n'+i).value),rho:modal()?num(s('r'+i).value):null}))
    const joint=paired()?{kind:s('joint').value,a:num(s('pa').value),b:num(s('pb').value),gap:num(s('gap').value),
      offset:['offset1','offset2'].map(k=>num(s(k).value))}:null
    const conditions=items.map(r=>({part:r.part,face:r.face,kind:r.kind,v:r.v.map(num)}))
    return {analysis:s('analysis').value,bodies,joint,conditions,...(high()?{element:'TET10'}:{})}
  }
  function faces(g){
    return g.groups.map((f,i)=>[i,'F'+(i+1)+'  '+direction(f)+'  ·  '+fmt(f.area)+' mm²'])
  }
  const find=(g,side)=>g.groups.findIndex(f=>direction(f)===side)
  function interfaces(a,b){
    sel(s('pa'),a??find(surface,'+X'),faces(surface))
    const other=second?SolidFE.surface(second):surface
    sel(s('pb'),b??find(other,'−X'),faces(other))
  }
  function insert(part,face,kind,v=[0,0,0]){items.push({part,face,kind,v:v.map(String)})}
  function drawList(){
    const list=s('items')
    list.replaceChildren()
    const all=parts().map(b=>faces(SolidFE.surface(b)))
    const kinds=[['fix','固定'],['ux','指定 Ux'],['uy','指定 Uy'],['uz','指定 Uz'],['force','合力'],['pressure','压力']]
    items.forEach((r,i)=>{
      const card=document.createElement('div')
      card.className='ax-condition'
      card.innerHTML='<div class="sv-row"><button class="ax-pick"></button><select aria-label="Boundary"></select><button class="ax-del">×</button></div><select aria-label="Face"></select><div class="ax-values"></div>'
      const [pick,del]=card.querySelectorAll('button'),[type,face]=card.querySelectorAll('select')
      pick.textContent=(i+1)+' · '+text('点面')
      press(pick,index===i)
      pick.onclick=()=>{index=index===i?-1:i;drawList();preview()}
      del.setAttribute('aria-label',text('移除条件'))
      del.onclick=()=>{items.splice(i,1);index=-1;drawList();changed()}
      sel(type,r.kind,kinds.filter(([k])=>!modal()||!['force','pressure'].includes(k)||k===r.kind).map(([k,t])=>[k,text(t)]))
      type.onchange=()=>{r.kind=type.value;r.v=['0','0','0'];drawList();changed()}
      sel(face,r.part+':'+r.face,[['0:-1',text('选择平面')],...all.flatMap((a,j)=>a.map(([f,t])=>[j+':'+f,'AB'[j]+' · '+t]))])
      face.onchange=()=>{[r.part,r.face]=face.value.split(':').map(Number);index=-1;drawList();changed()}
      const labels=r.kind==='fix'?[]:r.kind==='pressure'?['p · MPa']:r.kind==='force'?['Fx · N','Fy · N','Fz · N']:[r.kind.toUpperCase()+' · mm']
      labels.forEach((t,j)=>{
        const l=document.createElement('label')
        l.textContent=t;l.append(number(r.v[j],v=>r.v[j]=v));card.lastElementChild.append(l)
      })
      list.append(card)
    })
  }
  act('bend',()=>{
    const left=find(surface,'−X'),right=find(surface,'+X')
    if(Math.min(left,right)<0)return status('示例需要 ±X 端面。',true)
    items=[];insert(0,left,'fix');insert(0,right,'force',[0,0,-100])
    s('element').value='TET10'
    s('e0').value='200000';s('n0').value='0.30'
    index=-1;drawList();changed()
    status('TET10 · −X 面固定，+X 面施加 −100 N 沿 Z。')
  })
  function preset(isModal,sideLoad=false){
    const side=find(surface,'−Y')
    if(sideLoad&&side<0){status('侧向加载需要 −Y 平面。',true);return}
    const x=find(surface,'+X'),left=find(surface,'−X')
    if(Math.min(x,left)<0){status('示例需要 ±X 端面。',true);return}
    second=null;label='';s('second').value='copy'
    s('joint').value=isModal?'none':'contact';s('mate').open=!isModal
    s('gap').value=s('offset1').value=s('offset2').value='0'
    interfaces(x,left);items=[];insert(0,left,'fix')
    if(!isModal){
      insert(1,x,'uy');insert(1,x,'uz');insert(1,x,'pressure',[10,0,0])
      if(sideLoad)insert(1,side,'force',[0,400,0])
    }else{
      for(const side of ['+Y','−Y','+Z','−Z']){
        const f=find(surface,side)
        if(f>=0)insert(0,f,'u'+side[1].toLowerCase())
      }
    }
    for(const j of [0,1]){
      s('e'+j).value='200000';s('n'+j).value='0';s('r'+j).value='7850'
    }
    index=-1;drawList();changed()
    status(sideLoad?'示例 · 端面压强 10 MPa，B 的 −Y 面向 +Y 加 400 N。':isModal?'示例 · 横向导向，E 200000 MPa，ν 0，ρ 7850 kg/m³':'示例 · 复制 A，端面压强 10 MPa，E 200000 MPa，ν 0。')
  }
  act('compress',()=>preset(false));act('lateral',()=>preset(false,true));act('axial',()=>preset(true))
  act('addbc',()=>{
    if(items.length>=40)return status('最多 40 个条件。',true)
    insert(0,-1,modal()||!items.length?'fix':'force')
    index=items.length-1;drawList();changed()
    s('items').lastElementChild.scrollIntoView({block:'center'})
  })
  const notice=()=>{s('tip').textContent=modal()?'只用零位移支承。请填写密度并移除静力载荷。':'合力按所选面面积均布；正压力指向实体内。每个条件单独计入。'}
  function update(){
    const on=enabled(),pair=paired()
    s('advanced').hidden=!on;s('quick').hidden=on
    s('pair').hidden=s('matB').hidden=!pair
    s('bend').hidden=pair||modal()||!['+X','−X'].every(d=>find(surface,d)>=0)
    s('orderNote').hidden=!high()
    s('orderNote').textContent=modal()||pair?'TET10 仅支持单件静力。装配、接触或模态请先选 TET4。':'直边 TET10 · 曲面保持原平面分片。每单元四个积分点。'
    s('compress').hidden=s('lateral').hidden=modal()||high();s('axial').hidden=!modal()
    s('advanced').querySelectorAll('.ax-density').forEach(l=>l.hidden=!modal())
    s('gap').readOnly=s('joint').value==='bond'
    s('presets').hidden=high()||!['+X','−X'].every(d=>find(surface,d)>=0)
    const dir=surface.groups[+s('pa').value]?.normal||[1,0,0]
    xyzLabels(dir)
    s('limits').textContent=s('backend').value==='grid'?'主动发送几何至已配对工作站。Gmsh 仅划网格，方程在本机求解。':'离线支持长方体与沿 Z 直拉伸体。其他实体可选工作站网格。'
    s('limits').textContent+=' '+text(high()?'TET10 含中边节点最多 2500 个。':'四节点四面体，合计最多 2500 节点。')
    s('run').textContent=modal()?'③ 求解振型':'③ 三级求解'
    notice()
  }
  function xyzLabels(dir){
    const axes=['X','Y','Z'].filter((x,i)=>Math.abs(dir[i])<.999999)
    s('d1').textContent='Δ'+axes[0];s('d2').textContent='Δ'+axes[1]
  }
  function reset(saved){
    const tick=++generation
    busy=false;mode=0;index=-1;items=saved?.items?structuredClone(saved.items):[]
    second=saved?.second||null;label=saved?.label||''
    interfaces(saved?.settings.pa,saved?.settings.pb)
    const defaults={analysis:'quick',joint:'none',gap:0,offset1:0,offset2:0,e0:s('young').value,e1:s('young').value,
      n0:s('poisson').value,n1:s('poisson').value,r0:'',r1:'',backend:'wasm',element:'TET4'}
    for(const [k,x] of Object.entries(defaults))s(k).value=saved?.settings[k]??x
    if(!saved){
      if(s('rest').value!=='')insert(0,+s('rest').value,'fix')
      if(s('end').value!=='')insert(0,+s('end').value,'force',force())
    }
    sel(s('second'),second?'stored':'copy',[['copy',text('复制当前零件')],...(second?[['stored',label]]:[])])
    if(second)s('second').selectedOptions[0].translate=false
    store().then(all=>{
      if(generation!==tick)return
      const opts=all.filter(d=>!d.coupled&&d.id!==part.id)
      opts.forEach((d,i)=>s('second').add(Object.assign(new Option(d.name+' · '+(i+1),d.id),{translate:false})))
    }).catch(()=>{})
    s('material').open=modal();s('mate').open=paired()
    drawList();update()
  }
  function discard(){
    generation++;busy=false;mode=0;clearEdge()
    if(geom?.studyBox){delete geom.studyBox;cameraView()}
  }
  function clearEdge(){remove(edge);edge=null}
  function pick(hit){
    if(index<0||!blocks[hit.faceIndex])return
    const [part,face]=blocks[hit.faceIndex]
    Object.assign(items[index],{part,face});index=-1;drawList();changed()
  }
  for(const id of D){
    const input=s(id)
    input[input.tagName==='SELECT'?'onchange':'oninput']=()=>{
      if(id==='analysis'){
        if(!enabled()&&geom.studyBox){delete geom.studyBox;cameraView()}
        if(modal())s('material').open=true
        index=-1;drawList()
      }
      if(id==='joint'){
        if(!paired()){items=items.filter(r=>r.part===0);index=-1;drawList()}
        if(input.value==='bond')s('gap').value='0'
      }
      changed()
    }
  }
  s('second').onchange=async()=>{
    if(busy)return
    const id=s('second').value,tick=generation
    const previous=second?[...s('second').options].find(o=>o.value==='stored'||o.textContent===label)?.value:'copy'
    if(id==='stored')return
    let w,timer
    busy=true;lock(true);s('stop').hidden=true
    try{
      let next=null,name=''
      if(id!=='copy'){
        const src=(await store()).find(d=>d.id===id&&!d.coupled)
        if(!src)fail('找不到零件。')
        name=src.name
        const glue=(await unpack('man')).replaceAll('import.meta.url','self.location.href').replace('export default Module;','')
        const url=blob(glue+'\n'+await unpack('worker'))
        w=new Worker(url);URL.revokeObjectURL(url)
        const wasm=await unpack('manBin',true)
        const data=await new Promise((ok,no)=>{
          timer=setTimeout(()=>no(Error('建模超时，请简化模型。')),30000)
          w.onerror=()=>no(Error('零件加载失败。'))
          w.onmessage=e=>e.data.ok?ok(e.data.ok):no(Error(e.data.error))
          w.postMessage({ops:src.ops,input:src.input,wasm})
        })
        if(!data.volume||data.t.length>9000||data.v.length>9000)fail('零件数据不完整。')
        next={v:Array.from(data.v),t:Array.from(data.t),volume:data.volume}
        PocketMechanics.geometry({bodies:[next]})
      }
      if(tick!==generation)return
      s('second').querySelector('option[value="stored"]')?.remove()
      second=next;label=name;interfaces(s('pa').value)
      items=items.filter(r=>r.part===0);index=-1;drawList();changed()
      status('已更新零件 B，请重新确认接口与 B 的边界条件。')
    }catch(e){if(tick===generation){if(second&&!previous){
        const opt=Object.assign(new Option(label,'stored'),{translate:false})
        s('second').add(opt)
      }
      s('second').value=previous||'stored';status(e.message,true)}}
    finally{clearTimeout(timer);w?.terminate();if(tick===generation){busy=false;lock(false)}}
  }
  function preview(){
    update()
    const scroll=panel.scrollTop
    clear();restoreCamera();subview(false);solid.visible=true
    if(lines)lines.visible=keepLines
    panel.scrollTop=scroll
    let surfaces
    const spec=settings()
    try{surfaces=PocketMechanics.geometry(spec)}
    catch(e){
      if(geom.studyBox){delete geom.studyBox;cameraView()}
      blocks=[]
      s('pose').textContent=e.message;status(e.message,true)
      $('note').textContent='A · mm';render();return
    }
    const pos=[],colors=[],pts=surfaces.flatMap(g=>g.X)
    const low=[0,1,2].map(i=>Math.min(...pts.map(v=>v[i]))),high=[0,1,2].map(i=>Math.max(...pts.map(v=>v[i])))
    const box={center:mul(sum([low,high]),.5),mm:sub(high,low)}
    const resetView=JSON.stringify(box)!==JSON.stringify(geom.studyBox)
    geom.studyBox=box;blocks=[]
    s('pose').textContent=paired()?'B · ΔXYZ '+vector(surfaces[1].shift)+' mm':''
    surfaces.forEach((g,j)=>g.T.forEach((t,k)=>{
      const face=g.group[k],list=items.filter(r=>r.part===j&&r.face===face)
      const load=list.some(r=>r.kind==='pressure'||r.kind==='force')
      let color=load?0xe27023:list.length?0x2169ce:j?0x40998f:0x76aac4
      if(paired()&&(j?spec.joint.b:spec.joint.a)===face)color=0xc69638
      if(index>=0&&items[index]?.part===j&&items[index].face===face)color=0xeaa836
      blocks.push([j,face])
      const c=new T.Color(color)
      for(const i of t){pos.push(...sub(g.X[i],box.center));colors.push(c.r,c.g,c.b)}
    }))
    solid.visible=false;if(lines)lines.visible=false
    const g=new T.BufferGeometry()
    g.setAttribute('position',new T.Float32BufferAttribute(pos,3))
    g.setAttribute('color',new T.Float32BufferAttribute(colors,3))
    g.computeVertexNormals()
    skin=new T.Mesh(g,new T.MeshStandardMaterial({side:T.DoubleSide,vertexColors:true,roughness:.8,flatShading:true,polygonOffset:true,polygonOffsetFactor:1,polygonOffsetUnits:1}))
    edge=new T.LineSegments(new T.EdgesGeometry(g,18),new T.LineBasicMaterial({color:0x144859,transparent:true,opacity:.65}))
    scene.add(skin,edge)
    $('note').textContent=index>=0?text('点模型表面')+' · '+(index+1):text('蓝色支承 · 橙色加载 · 金色接口')
    if(resetView)cameraView()
    render()
  }
  function request(){
    const p=settings()
    Tet10.options(p)
    PocketMechanics.geometry(p)
    for(const b of p.bodies){
      if(![b.E,b.nu].every(Number.isFinite)||b.E<1||b.E>1e6||b.nu<0||b.nu>.45){s('material').open=true;fail('请核对弹性模量和泊松比。')}
      if(modal()&&!(b.rho>0&&b.rho<=1e6)){s('material').open=true;fail('模态分析需要正密度，单位 kg/m³。')}
    }
    if(!p.conditions.length||p.conditions.some(r=>r.face<0||!r.v.every(Number.isFinite)))fail('请选面并填完整每项条件。')
    if(modal()&&p.joint?.kind==='contact')fail('模态需单件或粘结装配，不支持接触预应力。')
    if(modal()&&p.conditions.some(c=>['pressure','force'].includes(c.kind)||c.v.some(x=>x!==0)))fail('模态只使用齐次支承，请移除静力载荷。')
    return p
  }
  function result(r){
    return modal()?{...r,U:r.modes[mode].U}:r
  }
  function report(r,a){
    const verdict=PocketMechanics.assessment(request(),a,false)
    const shown=modal()?verdict.modes[mode]:verdict
    const ok=shown.ok
    const common=[r.X.length+' '+text('节点')+' / '+r.T.length+' '+text('四面体'),text('最低质量')+' '+fmt(r.quality)+' · '+fmt(r.volume)+' mm³']
    if(modal()){
      const shape=r.modes[mode]
      s('modes').replaceChildren(...r.modes.map((v,i)=>{
        const btn=document.createElement('button')
        btn.textContent=(i+1)+' · '+fmt(v.hz)+' Hz';press(btn,i===mode)
        btn.onclick=()=>{mode=i;plot()}
        return btn
      }))
      status(text('第')+' '+(mode+1)+' '+text('阶')+' · '+fmt(shape.hz)+' Hz · '+text(ok?'频率与振型检查通过':'网格未收敛或振型次序变化 · 仅诊断'),!ok)
      s('summary').textContent=[...common,text('质量')+' '+fmt(r.kg)+' kg',text('相对残差')+' '+fmt(shape.residual)+' · '+text('质量正交误差')+' '+fmt(r.orth),
        text('相邻频差 / 顶点 MAC'),...shown.change.map(c=>percent(c.df)+' / '+fmt(c.mac)),
        text('振型按最大位移归一化。动画以慢速演示相位，不表示实际振幅或运动速度。')].join('\n')
    }else{
      const j=r.joint
      if(high())common.unshift('TET10 · '+r.resources.free+' '+text('自由度')+' · '+fmt(r.resources.bandBytes/1048576)+' MiB')
      const note=a.some(v=>v.zeroWork)?'零应变能 · 仅诊断':a.some(v=>v.strain>.01)?'应变分量超过 1% · 仅诊断':ok?'面均位移与能量检查通过':'网格未收敛 · 仅诊断'
      status((high()?'TET10 · ':'')+text(note)+(j?' · '+text(j.kind==='bond'?'粘结':'接触')+' '+fmt(j.normal)+' N':''),!ok)
      if(high()&&!ok){
        if(verdict.changes.some(c=>c.displacement>.02))common.push('加载面位移未收敛')
        if(verdict.changes.some(c=>c.energy>.02))common.push('应变能未收敛')
        if(a.slice(1).some((f,i)=>f.T.length<=a[i].T.length))common.push('网格未逐级细化')
      }
      if(j)common.push(text('界面合力')+' '+vector(j.force)+' N',text('法向合力 · 压为正')+' '+fmt(j.normal)+' N',
        ...(j.kind==='contact'?[text('活动接触节点')+' '+j.closed+'/'+j.contact.length+' · '+text('迭代')+' '+j.iterations,
        text('最大开口')+' '+fmt(Math.max(...j.contact.map(c=>c.gap)))+' mm',text('最大节点接触压强')+' '+fmt(Math.max(...j.contact.map(c=>c.pressure)))+' MPa']:[]))
      s('summary').textContent=[...common,text('合力')+' '+vector(r.forces)+' N',text('反力')+' '+vector(r.reaction)+' N',
        ...(high()?[text('反力矩')+' '+vector(r.reactionMoment)+' N·mm',text('力矩参考点')+' '+vector(r.momentOrigin)+' mm']:[]),
        ...r.probes.map((v,i)=>text('加载面均位移')+' '+(i+1)+'  '+vector(v)+' mm'),
        text('应变能')+' '+fmt(r.energy)+' N·mm',text('相对残差')+' '+fmt(r.errors.residual),
        text(high()?'相邻变化 · 位移 / 能量':'相邻变化 · 位移 / 能量 / 界面力'),...verdict.changes.map(c=>(high()?[c.displacement,c.energy]:Object.values(c)).map(percent).join(' / ')),
        text(high()?'仅检查加载面位移和能量收敛。应力峰值未验收。':'单元应力取积分点。局部峰值及接触压强未判定收敛。')].join('\n')
    }
  }
  function showControls(){
    s('modes').hidden=!modal()
    const labels=modal()?['|φ|','φx','φy','φz']:['位移幅值','Ux','Uy','Uz']
    labels.forEach((v,i)=>{s('field').options[i].textContent=v})
    s('reading').hidden=enabled()
    for(const [i,o] of Array.from(s('field').options).entries())o.disabled=o.hidden=modal()&&i>3||i===11&&!(enabled()&&paired()&&!modal())
    if(s('field').selectedOptions[0]?.disabled)s('field').selectedIndex=0
    s('scale').max=modal()?100:500
    s('source').hidden=enabled()
    if(enabled())s('edit').textContent=modal()?'支承与网格':'载荷与网格'
    else s('edit').textContent='载荷与网格'
  }
  return {high,snapshot,clearEdge,reset,enabled,modal,request,preview,report,pick,discard,update,viewCenter,result,showControls,
    resetMode:()=>{mode=0},get busy(){return busy},get index(){return index}}
})()
