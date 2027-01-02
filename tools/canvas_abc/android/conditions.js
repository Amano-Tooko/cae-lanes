// Paired workstation. An eligible locked study may be sent for separate desktop approval.
function conditions19(root,L,model,route,exit,submit){
  const clone=x=>JSON.parse(JSON.stringify(x)), key='static-19-'+model.revision
  const fresh=()=>({steps:[],points:[],rows:[]})
  let s=fresh(),tab=0,saved=false,opened=false,dirty=false,pending=false,stop
  let pickingRP=false,pointDraft=false,editingPoint=-1,row=null,editing=-1,field='region',mode='node',who=model.objects[0].name,multi=false
  let conflict=null,proof=null,msg='',si=0,chosen=-1,stepName='',rpName='',coords=[0,0,0]
  const node=(p,tag,t='',c='')=>{const x=document.createElement(tag);x.textContent=t;x.className=c;p.append(x);return x}
  const button=(p,t,fn,c='')=>{const x=node(p,'button',t,c);x.type='button';x.onclick=()=>{if(!pending)fn()};return x}
  const line=(p,c='')=>node(p,'div','','ln '+c)
  const menu=(p,label,items,value,fn)=>{
    const x=node(p,'select');x.setAttribute('aria-label',label)
    for(const [id,t] of items)x.add(new Option(t,id))
    x.value=value;x.onchange=()=>{if(!pending)fn(x.value)}
    return x
  }
  const input=(p,t,x,fn,numeric=false)=>{
    const b=node(p,'label',t),v=node(b,'input')
    v.setAttribute('aria-label',t);v.value=x??''
    if(numeric){v.type='number';v.step='any'}
    v.oninput=()=>fn(numeric?(v.value!==''&&v.validity.valid?v.valueAsNumber:null):v.value)
    return v
  }
  const labels={force:L('集中力','Force'),pressure:L('面压','Pressure'),gravity:L('重力','Gravity'),
    fix:L('固定','Fix'),move:L('位移','Displace'),tie:'Tie',couple:L('耦合','Couple')}
  const dofs=['U1','U2','U3','UR1','UR2','UR3']
  const labelsFor={region:L('区域','Region'),main:L('主面','Main'),secondary:L('从属','Secondary'),anchor:'RP'}
  const icons={force:'↗',pressure:'⇊',gravity:'↓',fix:'▨',move:'⇥',tie:'⋈',couple:'◎'}
  const kinds={node:L('节点','Node'),edge:L('边','Edge'),face:L('面','Face'),nodeSet:L('节点集','Nset'),faceSet:L('面集','Elset'),rp:'RP'}
  const objects=new Map(model.objects.map(o=>[o.name,o]))
  const cells=new Map(model.objects.map(o=>[o.name,new Map(o.faces.map(([i,j,f])=>[i,f]))]))
  const cam={rx:.48,ry:-.65,zoom:.9,hidden:new Set(),stress:new Map(),max:0,mult:0,visible:()=>true}
  const sceneNames=()=>model.objects.map(o=>[o.name,o.name])
  const pointNames=()=>[...model.points,...s.points].map(o=>[o.name,o.name])
  const identifier=name=>/^[a-z][a-z0-9_-]{0,31}$/i.test(name)
  const warn=t=>{msg=t;note.textContent=t}
  const badName=()=>warn(L('名称请以英文字母开头，可用数字、- 和 _，最多 32 字符。','Use a letter first, then letters, digits, - or _ (32 max).'))
  function clear(){conflict=null;proof=null;msg='';dirty=true}
  function reset(){row=null;editing=-1;field='region';mode='node';multi=false}
  function fit(){Object.assign(cam,{rx:.48,ry:-.65,zoom:.9,center:null})}
  function pickText(x){
    if(!x)return L('未选','Not set')
    if(x.rp)return 'RP · '+x.rp
    const named=typeof x.ids==='string'
    const n=named?model.sets.find(([o,k,id])=>o===x.instance&&k+'Set'===x.kind&&id===x.ids)?.[3].length:x.ids.length
    const value=named?x.ids:x.ids.slice(0,3).map(a=>Array.isArray(a)?'E'+a[0]+' / '+L('边','edge ')+(a[1]+1):a).join(', ')+(n>3?' …':'')
    return x.instance+' · '+kinds[x.kind]+' × '+(n??'?')+' · '+value
  }
  function summary(r){
    if(r.kind==='gravity')return r.value+' mm/s² · ['+r.xyz.join(', ')+']'
    if(r.kind==='tie')return labelsFor.main+' '+pickText(r.main)+' → '+labelsFor.secondary+' '+pickText(r.secondary)
    return (r.anchor?pickText(r.anchor)+' → ':'')+pickText(r.region)+
      (r.xyz?' · ['+r.xyz.join(', ')+'] N':'')+(r.dofs?' · '+r.dofs.map(i=>dofs[i-1]).join(' '):'')+
      (r.value!=null?' · '+r.value+(r.kind==='move'?(r.dofs[0]>3?' rad':' mm'):' MPa'):'')
  }
  function resolve(v){
    if(!v||v.rp)return null
    const {instance,kind}=v
    const o=objects.get(instance),ids=typeof v.ids==='string'?model.sets.find(([n,t,k])=>n===instance&&kind===t+'Set'&&v.ids===k)?.[3]:v.ids
    if(!ids||!o)return null
    const m=cells.get(instance),ns=new Set(),es=new Set()
    for(const a of ids){
      if(kind==='edge'){
        const f=m.get(a[0]);if(!f)continue
        ns.add(o.labels[f[a[1]]]);ns.add(o.labels[f[(a[1]+1)%f.length]])
      }else if(kind.startsWith('face')){es.add(a);for(const i of m.get(a)||[])ns.add(o.labels[i])}
      else ns.add(a)
    }
    return {instance,ns,es}
  }
  function pick(v){
    row[field]=v
    if(v?.instance&&cam.hidden.delete(v.instance)){msg='';draw();return}
    msg='';note.textContent='';paint();form()
  }
  cam.select=(o,e,stress,q,x,y)=>{
    if(pending)return
    if(pickingRP&&!row&&tab===3){
      const ds=q.map(([u,v])=>Math.hypot(x-u,y-v))
      const i=cells.get(o.name).get(e)[ds.indexOf(Math.min(...ds))]
      coords=[...o.xyz[i]];who=o.name
      pickingRP=false;pointDraft=true;chosen=-1
      msg=who+' · N'+o.labels[i]+' → RP · '+coords.join(', ')+' mm'
      draw();return
    }
    if(!row||row.kind==='gravity')return
    if(!['node','face','edge'].includes(mode))return warn(L('请选择列表中的集合或参考点','Choose a set or RP from the list'))
    if(multi&&row[field]&&row[field].instance!==o.name)return warn(L('请先清选，再换实例','Clear the selection before switching instances'))
    const f=cells.get(o.name).get(e)
    if(mode==='face'&&f.length<3)return warn(L('梁没有壳面','No shell face on a beam'))
    const ds=q.map(([u,v],i)=>{
      const [a,b]=q[(i+1)%q.length],dx=a-u,dy=b-v
      const t=mode==='edge'?Math.max(0,Math.min(1,((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy||1))):0
      return Math.hypot(x-u-t*dx,y-v-t*dy)
    })
    const j=ds.indexOf(Math.min(...ds))
    const id=mode==='node'?o.labels[f[j]]:mode==='edge'?[e,f.length===2?0:j]:e
    const ids=multi&&row[field]?.kind===mode?row[field].ids.slice():[]
    const i=ids.findIndex(a=>String(a)===String(id))
    if(i<0)ids.push(id);else ids.splice(i,1)
    const changed=who!==o.name
    who=o.name
    toolbar.querySelector('select').value=who
    pick(ids.length?{instance:who,mesh:model.refs[who],kind:mode,ids}:null)
    if(changed)draw()
  }
  let note,panel,stage,toolbar
  function paint(){
    stop?.()
    const selected=row||s.rows[chosen], pins=new Map(), patches=new Map()
    for(const [i,k] of ['secondary','anchor','main','region'].entries()){
      const hit=resolve(selected?.[k])
      if(!hit)continue
      const {ns,es,instance}=hit
      if(!pins.has(instance))pins.set(instance,new Map())
      for(const id of ns)pins.get(instance).set(id,i<2?2:1)
      if(es.size){
        if(!patches.has(instance))patches.set(instance,new Map())
        for(const id of es)patches.get(instance).set(id,i<2?2:1)
      }
    }
    if(conflict?.instance&&tab===4){
      const {instance,node}=conflict
      if(!pins.has(instance))pins.set(instance,new Map())
      pins.get(instance).set(node,3)
    }
    cam.paint=(g,o,e)=>{
      const role=patches.get(o.name)?.get(e)
      if(role){g.fillStyle=role===1?'#67cead':'#fc948d';g.strokeStyle=role===1?'#006752':'#a12b3c';g.lineWidth=3}
    }
    cam.overlay=(g,faces,project)=>{
      if(!row&&tab===3&&pointDraft&&coords.every(Number.isFinite)){
        const [x,y]=project(coords)
        g.beginPath();g.arc(x,y,12,0,2*Math.PI);g.fillStyle='#c24e22';g.fill()
        g.lineWidth=3;g.strokeStyle='white';g.stroke()
      }
      if(!selected)return
      for(const k of ['main','secondary','region','anchor']){
        const v=selected[k]
        if(v?.kind!=='edge'||cam.hidden.has(v.instance))continue
        const byId=new Map(faces.filter(f=>f.obj.name===v.instance).map(f=>[f.id,f.q]))
        g.save();g.lineCap='round';g.lineWidth=8;g.strokeStyle=k==='secondary'||k==='anchor'?'#ce2644':'#007166'
        for(const [id,j] of v.ids){
          const q=byId.get(id)
          if(!q)continue
          const a=q[j],b=q[(j+1)%q.length]
          g.beginPath();g.moveTo(a[0],a[1]);g.lineTo(b[0],b[1]);g.stroke()
        }
        g.restore()
      }
      function rpOf(tag){return [...model.points,...s.points].find(v=>v.name===tag)?.xyz}
      for(const k of ['anchor','main','secondary','region']){
        const pt=rpOf(selected[k]?.rp)
        if(!pt)continue
        const [x,y]=project(pt)
        g.beginPath();g.arc(x,y,10,0,2*Math.PI);g.fillStyle=k==='main'?'#028975':'#c24e22'
        g.fill();g.strokeStyle='#fff';g.lineWidth=3;g.stroke()
      }
      // Show the geometric normal of the shell, labelled separately from signed P.
      if(selected.kind==='pressure'){
        const patch=patches.get(selected.region?.instance)
        if(!patch||cam.hidden.has(selected.region.instance))return
        const o=objects.get(selected.region.instance), elements=cells.get(o.name)
        let count=0
        for(const id of patch.keys()){
          if(count++>=10)break
          const vertices=elements.get(id).map(i=>o.xyz[i])
          if(vertices.length<3)continue
          const [p,q,r]=vertices,u=q.map((x,i)=>x-p[i]),v=r.map((x,i)=>x-p[i])
          const normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]]
          const [x,y]=project(p.map((_,j)=>vertices.reduce((sum,w)=>sum+w[j],0)/vertices.length))
          const [x0,y0]=project([0,0,0]),[x1,y1]=project(normal)
          if(Math.hypot(x1-x0,y1-y0)<1e-10)continue
          g.save();g.translate(x,y);g.rotate(Math.atan2(y1-y0,x1-x0))
          g.strokeStyle='#162f49';g.lineWidth=4;g.beginPath()
          g.moveTo(0,0);g.lineTo(36,0);g.lineTo(25,-7);g.moveTo(36,0);g.lineTo(25,7)
          g.stroke();g.restore()
        }
        return
      }
      const xyz=selected.kind==='gravity'?selected.xyz.map(n=>n*Math.sign(selected.value)):selected.xyz||(selected.kind==='move'&&selected.dofs[0]<=3?[1,2,3].map(k=>selected.dofs[0]===k?selected.value:0):null)
      if(!xyz||!Math.hypot(...xyz))return
      let origin=[0,0,0],count=0
      for(const [owner,ns] of pins){
        if(cam.hidden.has(owner))continue
        const obj=objects.get(owner)
        obj.labels.forEach((n,i)=>{if(ns.has(n)){count++;for(let j=0;j<3;j++)origin[j]+=obj.xyz[i][j]}})
      }
      if(count)origin=origin.map(x=>x/count)
      else if(selected.region?.rp)origin=rpOf(selected.region.rp)||origin
      const [x,y]=selected.kind==='gravity'?[90,87]:project(origin)
      const [a,b]=project([0,0,0]),[u,v]=project(xyz),l=Math.hypot(u-a,v-b)
      g.save();g.translate(x,y);g.strokeStyle='#a43316';g.lineWidth=6;g.lineCap='round'
      g.beginPath()
      if(l>1e-10){
        g.rotate(Math.atan2(v-b,u-a));g.moveTo(0,0);g.lineTo(64,0);g.lineTo(46,-12);g.moveTo(64,0);g.lineTo(46,12)
      }else g.arc(0,0,12,0,Math.PI*2)
      g.stroke();g.restore()
    }
    stop=assemblyPane({root:stage,model,L,studio:cam,pick:()=>{},mark:{pins}})
  }
  function choose(role){
    field=role
    const v=row[role]
    mode=v?.rp?'rp':v?.kind||(role==='main'||row.kind==='pressure'?'face':role==='anchor'?'rp':'node')
    who=v?.instance||who;multi=false
    if(v?.instance)cam.hidden.delete(who)
    draw()
  }
  function begin(type,i=-1){
    if(editingPoint>=0||pointDraft)return warn(L('请先更新或取消','Update or cancel first'))
    editing=i
    let number=s.rows.length+1
    while(s.rows.some(r=>r.name.toUpperCase()==='C'+number))number++
    const v={kind:type,name:'C'+number}
    if(!['tie','couple'].includes(type))v.step=si+1
    if(type==='tie')Object.assign(v,{side:'SPOS',adjust:false})
    if(type==='couple'||type==='fix')v.dofs=[1,2,3]
    if(type==='move')Object.assign(v,{value:0,dofs:[1]})
    if(type==='gravity')Object.assign(v,{value:9810,xyz:[0,0,-1]})
    if(type==='force')v.xyz=[0,0,0]
    if(type==='pressure')v.value=1
    row=i<0?v:clone(s.rows[i]);chosen=i
    choose(type==='tie'?'main':type==='couple'?'anchor':'region')
  }
  function selection(){
    const f=line(panel)
    const roles=row.kind==='tie'?['main','secondary']:row.kind==='couple'?['anchor','region']:['region']
    for(const k of roles)button(f,labelsFor[k]+(row[k]?' ✓':''),()=>choose(k),k===field?'sel':'')
    button(f,L('清选','Clear'),()=>pick(null))
    const onlyFace=row.kind==='pressure'||field==='main'&&row.side!=='POINT'
    const opts=onlyFace?['face','faceSet']:row.side==='POINT'?['rp']:field==='anchor'?['rp','node','nodeSet']:['node','edge','face','nodeSet','faceSet',...(row.kind!=='couple'&&row.kind!=='tie'?['rp']:[])]
    if(!opts.includes(mode))mode=opts[0]
    const m=line(panel)
    menu(m,L('拾取','Pick'),opts.map(x=>[x,kinds[x]]),mode,x=>{mode=x;multi=false;form()})
    if(mode==='rp'){
      menu(m,'RP',[['','—'],...pointNames()],row[field]?.rp||'',x=>pick(x?{rp:x}:null))
    }else if(mode.endsWith('Set')){
      const list=model.sets.filter(([n,t])=>n===who&&t+'Set'===mode).map(([n,t,k,ids])=>[k,k+' · '+ids.length])
      const chooseSet=x=>pick(x?{instance:who,mesh:model.refs[who],kind:mode,ids:x}:null)
      menu(m,L('集合','Set'),[['','—'],...list],row[field]?.instance===who?row[field]?.ids:'',chooseSet)
      if(list.some(([k])=>k.length>14)){
        const names=node(panel,'details')
        node(names,'summary',L('按全名选择','Show full names'))
        for(const [id,caption] of list)button(line(names),caption,()=>chooseSet(id))
      }
    }else if(field!=='anchor'){
      button(m,L('多选','Multi'),()=>{multi=!multi;form()},multi?'sel':'')
    }
    const targets=node(panel,'div','','targets')
    for(const k of roles){
      const t=node(targets,'div','','target '+(k==='secondary'||k==='anchor'?'red':'green'))
      node(t,'b',labelsFor[k]+(k===field?' › ':' · '))
      node(t,'span',(k==='anchor'&&row[k]?.rp?row[k].rp:pickText(row[k]))+(cam.hidden.has(row[k]?.instance)?L(' · 已隐藏',' · hidden'):''))
    }
  }
  function form(){
    panel.replaceChildren()
    const t=row.kind
    panel.scrollTop=0
    const header=line(panel,'apply')
    button(header,L('取消','Cancel'),()=>{reset();msg='';draw()})
    input(header,L('名称','Name'),row.name,x=>row.name=x)
    button(header,L('应用','Apply'),()=>{
      if(!identifier(row.name))return badName()
      if(s.rows.some((r,i)=>i!==editing&&r.name.toUpperCase()===row.name.toUpperCase()))return warn(L('名称重复','Duplicate name'))
      if((t==='tie'?!row.main||!row.secondary:t!=='gravity'&&!row.region)||t==='couple'&&!row.anchor)return warn(L('请选择完整区域','Select all regions'))
      if(row.dofs&&!row.dofs.length||row.xyz?.includes(null)||row.value===null)return warn(L('请完整输入数值和自由度','Complete values and DOF'))
      if(editing>=0)s.rows[editing]=row;else s.rows.push(row)
      si=(row.step||si+1)-1;chosen=s.rows.indexOf(row);reset();clear();draw()
    },'go')
    const kind=node(panel,'strong',icons[t]+' '+labels[t])
    if(row.dofs)node(kind,'small',' · '+(row.dofs.map(i=>dofs[i-1]).join(' ')||L('未选自由度','No DOF')))
    if(row.xyz)node(kind,'small','','direction')
    const vector=()=>{
      const caption=kind.querySelector('.direction')
      if(caption)caption.textContent=' · '+row.xyz.map((v,i)=>'XYZ'[i]+' '+(v??'—')).join(' / ')+(t==='force'?' N':'')
    }
    vector()
    if(t!=='gravity')selection()
    if(row.step)menu(panel,L('所属步','Step'),s.steps.map((n,j)=>[j+1,n]),row.step,x=>{row.step=+x})
    if(t==='tie'){
      const a=line(panel)
      menu(a,L('主面侧','Side'),[['SPOS','SPOS +'],['SNEG','SNEG −'],['POINT','RP → RP']],row.side,x=>{
        if((x==='POINT')!==(row.side==='POINT')){delete row.main;delete row.secondary}
        row.side=x;choose('main')
      })
      button(a,'Adjust '+(row.adjust?'✓':'–'),()=>{row.adjust=!row.adjust;form()})
    }
    if(row.dofs){
      const a=line(panel)
      dofs.forEach((n,j)=>button(a,n,()=>{
        row.dofs=t==='move'?[j+1]:row.dofs.includes(j+1)?row.dofs.filter(k=>k!==j+1):[...row.dofs,j+1]
        cam.draw();form()
      },row.dofs.includes(j+1)?'sel':'').setAttribute('aria-pressed',String(row.dofs.includes(j+1))))
    }
    if(t==='force')node(panel,'small',L('每个节点 · 全局坐标','Per node · global'))
    if(t==='gravity')node(panel,'small',L('全模型 · 单位方向','All · unit direction'))
    if(t==='pressure')node(panel,'small',L('壳面 P · 箭头示单元正法向（最多 10 个）','Shell P · arrows show positive normals (up to 10)'))
    if(row.xyz){
      const v=line(panel,'vector')
      row.xyz.forEach((x,i)=>input(v,'XYZ'[i]+(t==='force'?' N':''),x,w=>{row.xyz[i]=w;vector();cam.draw()},true))
    }
    if('value' in row)input(line(panel),t==='move'?(row.dofs[0]>3?'rad':'mm'):t==='gravity'?'mm/s²':'MPa',row.value,x=>{row.value=x;cam.draw()},true)
  }
  function list(){
    if(row)return form()
    const l=line(panel)
    if(tab===1){
      input(l,L('步名','Step name'),stepName,x=>stepName=x)
      button(l,L('＋ 静力步','+ Static'),()=>{
        if(!identifier(stepName))return badName()
        if(s.steps.some(x=>x.toUpperCase()===stepName.toUpperCase()))return warn(L('步名重复','Duplicate step'))
        if(s.steps.length>=8)return warn(L('最多 8 步','8 steps maximum'))
        si=s.steps.push(stepName)-1;stepName='';clear();draw()
      },'go')
      if(!s.steps.length&&!s.rows.length&&!s.points.length&&model.inherit){
        button(line(panel),L('复制原条件为可编辑草稿','Copy prior conditions'),()=>{
          s=clone(model.inherit);si=0;clear();msg=L('已复制步、重力、固定和连接 · 请另选输出','Steps, gravity, supports and links copied · check outputs');draw()
        })
      }
      for(const [j,name] of s.steps.entries()){
        const a=line(panel)
        const inp=input(a,'S'+(j+1),name,()=>{})
        button(a,L('改名','Rename'),()=>{
          const n=inp.value
          if(!identifier(n))return badName()
          if(s.steps.some((x,k)=>k!==j&&x.toUpperCase()===n.toUpperCase()))return warn(L('重复','Duplicate'))
          s.steps[j]=n;clear();draw()
        })
        if(j)button(a,'↑',()=>{
          s.steps.splice(j-1,0,s.steps.splice(j,1)[0])
          for(const r of s.rows)if(r.step===j)r.step++;else if(r.step===j+1)r.step--
          si=j-1;clear();draw()
        })
        button(a,'×',()=>{
          if(s.rows.some(r=>r.step===j+1))return warn(L('请先移除本步条件','Remove loads and supports first'))
          s.steps.splice(j,1);for(const r of s.rows)if(r.step>j+1)r.step--;si=0;clear();draw()
        })
      }
    }
    if(tab===2){
      if(!s.steps.length)return node(panel,'p',L('先新建静力步','Create a static step first'))
      menu(l,L('当前步','Current step'),s.steps.map((n,j)=>[j,n]),si,x=>{si=+x;chosen=-1;draw()})
      const a=line(panel)
      for(const k of ['fix','move','force','pressure','gravity'])button(a,icons[k]+' '+labels[k],()=>begin(k))
    }
    if(tab===3&&model.assemblyLinks){
      node(panel,'small',L('连接由装配管理。返回几何页修改并重新划分。','Edit links in Geometry, then remesh.'))
      for(const p of s.points)node(panel,'p',p.name+' · '+p.xyz.join(', ')+' mm')
    }
    if(tab===3&&!model.assemblyLinks){
      for(const k of ['tie','couple'])button(l,icons[k]+' '+labels[k],()=>begin(k))
      const details=node(panel,'details')
      details.open=editingPoint>=0||pointDraft
      node(details,'summary',editingPoint>=0?L('编辑参考点 · mm','Edit RP · mm'):L('＋ 参考点 · mm','+ RP · mm'))
      input(line(details),'RP',rpName,x=>{rpName=x.toUpperCase();pointDraft=true})
      const p=line(details)
      coords.forEach((v,i)=>input(p,'XYZ'[i],v,x=>{coords[i]=x;pointDraft=true;msg='';note.textContent='';cam.draw()},true))
      button(details,pickingRP?L('取消拾取','Stop picking'):L('拾取节点坐标','Pick coordinates'),()=>{
        pickingRP=!pickingRP;pointDraft=true
        msg=pickingRP?L('点选网格节点，复制坐标到 RP','Tap a node to copy its coordinates'):''
        draw()
      },pickingRP?'sel':'')
      const endEdit=()=>{editingPoint=-1;pickingRP=pointDraft=false;rpName='';coords=[0,0,0];msg='';draw()}
      button(details,editingPoint>=0?L('更新 RP','Update RP'):L('添加 RP','Add RP'),()=>{
        if(pickingRP)return warn(L('请先拾取或取消拾取','Pick a node or stop picking'))
        if(!identifier(rpName))return badName()
        const prev=s.points[editingPoint]
        if(coords.includes(null)||[...model.points,...s.points].some(p=>p!==prev&&p.name.toUpperCase()===rpName))return warn(L('坐标缺失或名称重复','Coordinates missing or name taken'))
        if(prev){
          for(const r of s.rows)for(const k of ['anchor','region','main','secondary'])
            if(r[k]?.rp===prev.name)r[k].rp=rpName
          s.points[editingPoint]={name:rpName,xyz:coords}
        }else s.points.push({name:rpName,xyz:coords})
        clear();endEdit()
      },'go')
      button(details,L('取消','Cancel'),endEdit)
      for(const [j,p] of s.points.entries()){
        const a=line(panel);node(a,'small','RP '+p.name+' · '+p.xyz.join(', '))
        button(a,L('编辑 RP','Edit RP'),()=>{editingPoint=j;pointDraft=true;rpName=p.name;coords=[...p.xyz];draw()}).disabled=editingPoint>=0||pointDraft
        button(a,'×',()=>{
          if(editingPoint>=0||pointDraft)return warn(L('请先更新或取消','Update or cancel first'))
          if(s.rows.some(x=>Object.values(x).some(v=>v?.rp===p.name)))return warn(L('先移除引用','Remove dependent conditions first'))
          s.points.splice(j,1);clear();draw()
        })
      }
    }
    if(tab===1||tab===2||tab===3){
      for(const [i,r] of s.rows.entries()){
        if(tab===1||(tab===2?r.step!==si+1:!!r.step))continue
        const card=node(panel,'div','','item')
        const a=line(card)
        button(a,r.name+' · '+labels[r.kind],()=>{chosen=i;draw()},i===chosen?'sel':'')
        if(tab===3&&model.assemblyLinks){node(card,'small',summary(r));continue}
        button(a,L('编辑','Edit'),()=>begin(r.kind,i))
        button(a,L('删除','Delete'),()=>{s.rows.splice(i,1);chosen=-1;clear();draw()})
        node(card,'small',summary(r))
      }
    }
    if(tab===4)review(l)
  }
  function review(l){
    const query=async action=>{
      if(pending)return
      pending=true;warn(L('工作站复核中…','Checking on PC…'))
      const expected=proof?.proof
      try{
        const v=await route({action,revision:model.revision,state:clone(s),...(action==='export'?{expected}:{})})
        if(v.error||v.proof)proof=v;else throw Error()
        const hint={incomplete:'每步都需支承和载荷',projection:'请核对主从面投影',stale:'网格已变化，请重选',direction:'请使用单位方向',conflict:'点选冲突定位',duplicate:'重复定义',cycle:'连接循环',anchor:'请选择一个独立参考点',force:'力不能为零',quality:'网格质量异常',pressure:'压力不能为零',steps:'请先新建静力步','duplicate force':'同节点重复施力','stale instance':'区域版本已过期'}
        msg=v.error?L('阻止导出 · ','Blocked · ')+L(hint[v.error]||v.error,v.error):v.exported?L('已写入电脑副本','Exported on PC'):L('已回读 · 未求解','Read back · unsolved')
      }catch{proof=null;msg=L('连接中断或版本变化，请重新打开','Disconnected or stale. Reopen.')}
      finally{pending=false;draw()}
    }
    button(l,L('检查并预览','Check & preview'),()=>query('preview'),'go')
    button(l,s.analysis?L('仅导出静力','Static export only'):L('配置分析与输出','Analysis & output'),()=>{
      if(s.analysis)delete s.analysis
      else s.analysis={modes:0,name:'',layers:false}
      clear();draw()
    })
    if(s.analysis){
      const a=s.analysis
      const modeRow=line(panel)
      menu(modeRow,L('频率阶数','Modes'),[[0,L('仅静力','Static only')],...Array.from({length:20},(_,i)=>[i+1,(i+1)+L(' 阶',' modes')])],a.modes,x=>{
        a.modes=+x;a.name=a.modes?(a.name||'Modes'):'';clear();draw()
      })
      if(a.modes)input(modeRow,L('频率步','Frequency step'),a.name,x=>{a.name=x;clear();panel.querySelector('.applyStudy')?.remove()})
      button(modeRow,(a.layers?'✓ ':'＋ ')+L('铺层中点 S','Mid-ply S'),()=>{a.layers=!a.layers;clear();draw()},a.layers?'sel':'')
      node(panel,'small','U · RF · S'+(a.modes?' · '+a.modes+L(' 阶振型',' modes'):''))
    }
    node(panel,'small',s.analysis&&model.studies?L('先导出锁定输入 · 求解须电脑逐单批准','Export exact input · PC approval required'):L('仅导出副本 · 不申请求解','Copy export only'))
    if(proof?.proof){
      const v=proof.readback
      node(panel,'div',v.steps+L(' 步 · ',' steps · ')+v.conditions+L(' 条件 · ',' conditions · ')+v.sets+L(' 组',' sets'),'item')
      const stamp=node(panel,'details')
      node(stamp,'summary',L('输入详情','Input details'))
      node(stamp,'small','SHA256 · '+proof.proof)
      if(proof.exported)node(stamp,'p','condition-copies/'+proof.exported)
      if(proof.requestable&&proof.exported&&submit){
        const r=line(panel,'applyStudy')
        button(r,L('申请电脑逐单批准','Request PC approval'),()=>{
          if(!proof?.requestable||!confirm(L('申请一次诊断计算？未确认支承、质量与收敛。','Request one diagnostic run? Support, mass and convergence unverified.')+'\nSHA256 '+proof.proof))return
          try{localStorage.setItem(key,JSON.stringify(s))}catch{return warn(L('保存失败，未申请','Save failed · not requested'))}
          pending=true;stop?.();submit(clone(s),proof.proof)
        },'go')
      }
    }
    if(proof?.conflicts)for(const c of proof.conflicts){
      button(panel,c.first+' × '+c.second+' · '+(c.instance||'RP')+' N'+c.node+' '+dofs[c.dof-1],()=>{
        chosen=s.rows.findIndex(r=>r.name.toUpperCase()===c.second)
        conflict=c
        if(c.instance)cam.hidden.delete(c.instance)
        paint()
      })
    }
    if(proof?.proof){
      button(l,L('导出 INP 到电脑','Export INP to PC'),()=>query('export'))
      const detail=node(panel,'details')
      node(detail,'summary',L('查看连接与分析步关键字','Connection & step keywords'))
      node(detail,'pre',proof.preview.join('\n'))
    }
    for(const r of s.rows)node(panel,'div',(r.step?s.steps[r.step-1]:L('全程','All'))+' · '+r.name+' / '+summary(r),'item')
  }
  function save(){
    if(row||editingPoint>=0||pointDraft)return warn(L('请先应用当前编辑','Apply the edit first'))
    try{localStorage.setItem(key,JSON.stringify(s));dirty=false;saved=true;warn(L('已存此设备','Saved locally'))}
    catch{warn(L('本机保存失败，请勿退出','Storage failed. Stay here.'))}
  }
  root.replaceChildren()
  const ui=node(root,'section','','cond19')
  node(ui,'style',".cond19{position:fixed;inset:0;z-index:10001;background:#edf4f5;color:#163b45;display:grid;grid-template-rows:auto minmax(0,1fr) auto;font:14px/1.45 system-ui;text-align:left;padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}.cond19 *{box-sizing:border-box;min-width:0}.cond19 .ln{display:flex;gap:5px;align-items:center;margin:5px 0;flex-wrap:wrap}.cond19 button,.cond19 select,.cond19 input{width:auto;min-height:40px;height:auto;margin:0;border:1px solid #bccfd3;border-radius:9px;padding:5px 8px;background:white;color:inherit;font:600 14px/1.25 system-ui;cursor:pointer;overflow-wrap:anywhere}.cond19 select{max-width:100%;flex:1 1 86px}.cond19 label{flex:1 1 55px;display:flex;gap:2px;flex-direction:column;font-size:12px}.cond19 input{width:100%}.cond19 .head,.cond19 .nav{display:flex;align-items:center;gap:4px;padding:6px 8px;background:white}.cond19 .head{color:white;background:#113c45}.cond19 .head button{background:#214e56;border:0}.cond19 .nav button{flex:1;font-size:13px;padding:4px}.cond19 .sel{background:#ddf5ee;color:#006456;border-color:#58a899}.cond19 .go{background:#046d63;color:white}.cond19 .wrap{display:grid;grid-template-rows:minmax(0,1fr) auto 42%;min-height:0}.cond19 .scene{display:grid;min-height:0;grid-template-rows:auto minmax(0,1fr)}.cond19 .tools{padding:0 6px;flex-wrap:nowrap}.cond19 .tools button{padding:4px 6px}.cond19 .sheet{grid-row:3;background:white;padding:9px 12px;overflow:auto;overscroll-behavior:contain;overflow-wrap:anywhere}.cond19 .note{grid-row:2;background:#fff3df;color:#854414;padding:5px 12px;overflow-wrap:anywhere}.cond19 .note:empty{display:none}.cond19 .item{padding:6px 0;border-bottom:1px solid #e4eced}.cond19 small{font-size:13px;color:#365763}.cond19 pre{white-space:pre-wrap}.cond19 summary{padding:10px 0}.cond19 .screen{overflow:hidden;min-height:0}.cond19 .head span{flex:1}.cond19 .head{font-size:13px}@media(min-aspect-ratio:6/5),(min-width:820px){.cond19 .wrap{grid-template-columns:minmax(0,1fr) min(45vw,410px);grid-template-rows:minmax(0,1fr) auto}.cond19 .scene{grid-row:1/3}.cond19 .sheet{grid-area:1/2}.cond19 .note{grid-area:2/2}}")
  node(ui,'style',`
    .cond19 .scene{position:relative;background:radial-gradient(ellipse at 48% 40%,white,#e6eff2)}
    .cond19 .sheet{scroll-padding-top:74px}
    @media(max-width:819px) and (max-aspect-ratio:6/5){
      .cond19 .wrap:has(.apply){grid-template-rows:minmax(0,1fr) auto min(50%,385px)}
    }
    .cond19 .apply{position:sticky;z-index:2;top:-9px;background:white;margin:0 -1px 6px;padding:3px 1px 7px;border-bottom:1px solid #e2eaeb}
    .cond19 .targets{display:grid;gap:4px;margin:6px 0}
    .cond19 .target,.cond19 .object{padding:5px 8px;font:13px/1.35 system-ui;border-radius:7px;overflow-wrap:anywhere}
    .cond19 .target.green{background:#e0f4ed;color:#005646;border-left:4px solid #007166}
    .cond19 .target.red{background:#ffedeb;color:#8c2537;border-left:4px solid #ce2644}
    .cond19 .object{position:absolute;top:51px;left:7px;max-width:95%;background:#ffffffde;pointer-events:none;font-weight:600}
    .cond19 .vector label{border-bottom:3px solid #c14830;padding-bottom:3px}
    .cond19 .vector label:nth-child(2){border-color:#00846d}
    .cond19 .vector label:nth-child(3){border-color:#3677c6}
    .cond19 button.sel{box-shadow:inset 0 -2px #007166}
    .cond19 .tools{background:white;margin:0;padding:5px 7px}
    .cond19 .item .ln button:first-child{flex:1;text-align:left}
  `)
  const top=node(ui,'div','','head'),body=node(ui,'div','','wrap'),nav=node(ui,'div','','nav')
  const scene=node(body,'div','','scene')
  toolbar=line(scene,'tools');stage=node(scene,'div','','screen')
  const owner=node(scene,'div','','object')
  note=node(body,'div','','note');panel=node(body,'div','','sheet')
  function draw(){
    for(const x of [toolbar,top,panel,nav])x.replaceChildren()
    panel.scrollTop=0
    button(top,L('返回','Back'),()=>{
      if((row||dirty||editingPoint>=0||pointDraft)&&!confirm(L('放弃未保存的编辑？','Discard unsaved edits?')))return
      stop?.();exit()
    })
    node(top,'span',L('静力副本 · 未求解','Static copy · unsolved')+(dirty?' *':''))
    if(opened)button(top,L('保存','Save'),save)
    const visible=cam.hidden.has(who)
    owner.textContent=who+(visible?L(' · 已隐藏',' · hidden'):'')
    menu(toolbar,L('实例','Instance'),sceneNames(),who,x=>{who=x;draw()})
    button(toolbar,visible?L('显示','Show'):L('隐藏','Hide'),()=>{
      if(visible)cam.hidden.delete(who);else cam.hidden.add(who);draw()
    })
    button(toolbar,L('全显','All'),()=>{cam.hidden.clear();draw()})
    button(toolbar,'−',()=>{cam.zoom=Math.max(.2,cam.zoom/1.4);cam.draw()})
    button(toolbar,'+',()=>{cam.zoom=Math.min(18,cam.zoom*1.4);cam.draw()})
    button(toolbar,L('适配','Fit'),()=>{fit();cam.draw()})
    note.textContent=msg
    if(!opened){
      node(panel,'strong',L('继承装配、材料、截面、集合与网格','Keep assembly, properties, sets & mesh'))
      const a=model.removed
      node(panel,'p',model.objects.length+L(' 实例 · mm、N、s、MPa',' instances · mm, N, s, MPa')+(model.assemblyLinks?'':' · RP '+model.points.length))
      if(model.mesh)node(panel,'small',L('已保存重划网格 · ','Saved remesh · ')+model.mesh.slice(0,12))
      if(model.assemblyLinks){
        const links=model.assemblyLinks.rows
        node(panel,'p','Tie '+links.filter(r=>r.kind==='tie').length+L(' · 耦合 ',' · Couplings ')+links.filter(r=>r.kind==='couple').length+' · RP '+model.assemblyLinks.points.length)
      }else node(panel,'p',L('独立新建，不沿用原分析及输出请求。','New copy excludes existing analysis and outputs. ')+L('步 ','Steps ')+a.STEP+' · Tie '+a.TIE+' · '+L('耦合 ','Couplings ')+a.COUPLING+' · BC '+a.BOUNDARY+' · DLOAD '+a.DLOAD)
      const l=line(panel)
      if(saved)button(l,L('恢复草稿','Restore'),()=>{
        try{
          s=JSON.parse(localStorage.getItem(key))
          if(!s||!['steps','rows','points'].every(k=>Array.isArray(s[k])))throw Error()
          opened=true;tab=2;draw()
        }catch{opened=false;warn(L('存档异常，未覆盖','Invalid draft. Kept original.'))}
      },'go')
      if(model.assemblyLinks)node(panel,'p',L('保留装配连接，修改连接请返回几何页。','Assembly links retained. Edit links in Geometry.')+' · '+model.assemblyLinks.rows.length)
      button(l,model.assemblyLinks?L('保留连接 · 新建分析','Keep links · New study'):L('从空白条件开始','Start blank'),()=>{
        opened=true;s=Object.assign(fresh(),clone(model.assemblyLinks||{}));tab=1;draw()
      },saved?'':'go')
    }else{
      for(const [i,t] of L(['静力步','载荷支承','连接','预览导出'],['Steps','Loads / BC','Links','Export']).entries()){
        button(nav,t,()=>{
          if(row||editingPoint>=0||pointDraft)return warn(L('请先应用或取消','Apply or cancel first'))
          tab=i+1;msg='';chosen=-1;conflict=null;draw()
        },tab===i+1?'sel':'')
      }
      list()
    }
    paint()
  }
  try{saved=!!localStorage.getItem(key)}catch{msg=L('存储不可用','Storage unavailable')}
  draw()
}
