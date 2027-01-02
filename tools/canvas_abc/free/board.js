let view,scale,w,h,draft=null,gesture=null,plotted
let panView=false,showIds=true
function setPan(on){
  panView=on
  board.classList.toggle('pk-pan',on)
  if($('pan'))press($('pan'),on)
}
let rulerScale
function updateRuler(){
  if(rulerScale===scale||!(scale>0))return
  const ruler=$('ruler')
  if(!ruler)return
  rulerScale=scale
  const limit=65/scale
  const unit=10**Math.floor(Math.log10(limit))
  const mm=[5,2,1].find(x=>unit*x<=limit)*unit
  ruler.lastChild.style.width=(mm*scale).toFixed(3)+'px'
  const label=num(mm,4)+' mm'
  if(ruler.firstChild.textContent!==label)ruler.firstChild.textContent=label
}
const pts=new Map(),plus=(a,b,t=1)=>[a[0]+b[0]*t,a[1]+b[1]*t]
const xy=a=>[w/2+(a[0]-view.x)*scale,h/2-(a[1]-view.y)*scale]
const world=a=>[view.x+(a[0]-w/2)/scale,view.y-(a[1]-h/2)/scale]
const snapped=a=>a.map(x=>snap?Math.round(x/5)*5:+x.toFixed(3))
function paths(){
  try{return F.edges(m)}
  catch{
    return m.pts.slice(0,m.closed?m.pts.length:-1).map((a,i)=>{
      const b=m.pts[(i+1)%m.pts.length]
      return {key:'E'+i,len:F.dist(b,a),at:t=>plus(a,F.sub(b,a),t)}
    })
  }
}
function fit(){
  const a=paths().flatMap(e=>[...F.sample(e),e.at(1)]).concat(m.pts)
  if(!a.length){view={x:60,y:20,dx:120,dy:60,z:1};return}
  const [x,y,X,Y]=[0,1,2,3].map(i=>(i>1?Math.max:Math.min)(...a.map(v=>v[i%2])))
  view={x:(x+X)/2,y:(y+Y)/2,dx:Math.max(1,X-x),dy:Math.max(1,Y-y),z:1}
}
function line(a,b,c,n=1){
  ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.lineWidth=n;ctx.strokeStyle=c;ctx.stroke()
}
function dot(a,c,r=4){
  ctx.beginPath();ctx.arc(...a,r,0,Math.PI*2);ctx.fillStyle=c;ctx.fill()
}
const darkBoard=()=>document.documentElement.dataset.theme==='dark'
function text(a,t,c=darkBoard()?'#dbeef4':'#183b56'){
  ctx.font='600 12px sans-serif';ctx.lineWidth=3;ctx.strokeStyle=darkBoard()?'#102533':'#f3f9fb'
  ctx.strokeText(t,...a);ctx.fillStyle=c;ctx.fillText(t,...a)
}
function arrow(o,v,c,L=23){
  if(!F.mag(v))return
  const d=[v[0]/F.mag(v),-v[1]/F.mag(v)],u=[-d[1],d[0]]
  const b=plus(o,d,L),s=plus(b,d,-6)
  line(o,b,c,2);line(b,plus(s,u,3),c,2);line(b,plus(s,u,-3),c,2)
}
function path(e,lo=0,hi=1,n=e.r?80:1){
  ctx.moveTo(...xy(e.at(lo)))
  for(let i=1;i<=n;i++)ctx.lineTo(...xy(e.at(lo+(hi-lo)*i/n)))
}
function markers(g){
  for(const [i,c] of m.bc.entries())if(!stale(c))for(const key of c.keys){
    const e=g.list.find(a=>a.key===key),support=F.support(c.type),color=darkBoard()?(support?'#89baff':'#ff976a'):(support?'#20479e':'#c03a18')
    if(e){ctx.beginPath();path(e,c.lo,c.hi);ctx.strokeStyle=color;ctx.lineWidth=3;ctx.stroke()}
    const ticks=e&&e.len*(c.hi-c.lo)*scale>54?[.18,.5,.82]:[.5]
    for(const k of ticks){
      const t=c.lo+(c.hi-c.lo)*k,o=xy(e?e.at(t):m.pts[index(key)])
      if(support){
        ctx.fillStyle=darkBoard()?'#162a39':'#fff';ctx.strokeStyle=color;ctx.lineWidth=1.8
        ctx.fillRect(o[0]-5,o[1]-5,10,10);ctx.strokeRect(o[0]-5,o[1]-5,10,10)
        if(c.type==='roller')dot(o,color,3)
        else{
          if(c.type==='fix'||c.type.endsWith('x'))line(plus(o,[-3,0]),plus(o,[3,0]),color,2)
          if(c.type==='fix'||c.type.endsWith('y'))line(plus(o,[0,-3]),plus(o,[0,3]),color,2)
        }
      }else{
        const v=c.type==='pressure'?e.normal(t).map(x=>-x*c.a):c.local?
          plus(e.normal(t).map(x=>x*c.a),e.tangent(t),c.b):[c.a,c.b]
        arrow(o,v,color)
      }
      if(k===.5)text(plus(o,[7,-8]),'#'+(i+1),color)
    }
  }
}
const colors=[[38,57,131],[25,129,195],[33,178,170],[220,233,104],[252,147,52],[186,37,67]]
function rgb(f){
  const t=Math.min(4.99999,Math.max(0,f*5)),i=Math.floor(t)
  return 'rgb('+colors[i].map((v,j)=>Math.round(v+(colors[i+1][j]-v)*(t-i))).join(',')+')'
}
function meshDraw(g,field){
  const k=$('field').selectedIndex,factor=+$('scale').value
  plotted=g.X.map((x,i)=>xy(field?plus(x,g.u[i],factor):x))
  let v,hi,lo
  if(field){
    set('mult','静力 ×'+factor)
    v=k<3?g.u.map(u=>k?u[k-1]:F.mag(u)):g.stress.map(s=>s[k-3])
    hi=Math.max(...v);lo=Math.min(...v)
    const labels=$('legend').querySelectorAll('span')
    labels[0].textContent=num(lo,5);labels[1].textContent=num(hi,5)+' '+(k<3?'mm':'MPa')
    const flat=hi-lo<1e-8*Math.max(1,Math.abs(hi))
    $('legend').querySelector('i').style.background=flat?rgb(.5):''
    if(flat)labels[0].textContent='近均匀'
    set('info',g.level+' · '+$('field').selectedOptions[0].text+' · 静力 ×'+factor)
  }
  for(const [i,a] of g.tri.entries()){
    ctx.beginPath();ctx.moveTo(...plotted[a[0]]);ctx.lineTo(...plotted[a[1]]);ctx.lineTo(...plotted[a[2]]);ctx.closePath()
    if(field){
      const s=k<3?(v[a[0]]+v[a[1]]+v[a[2]])/3:v[i]
      ctx.fillStyle=hi-lo<1e-8*Math.max(1,Math.abs(hi))?rgb(.5):rgb((s-lo)/(hi-lo));ctx.fill()
    }
    ctx.strokeStyle=!field||wire?(!field&&darkBoard()?'#78c8d6a6':'#183950aa'):ctx.fillStyle;ctx.lineWidth=wire?.65:.55;ctx.stroke()
  }
  if(field&&probe){
    const a=plotted[probe.node];dot(a,'white',6);dot(a,'#1e3347',4);text(plus(a,[5,-7]),'N'+(probe.node+1))
  }
}
function draw(){
  if(!root.open||!view||!m)return
  w=board.clientWidth;h=board.clientHeight
  if(!w||!h)return
  const dpr=Math.min(2,devicePixelRatio||1)
  if(board.width!==Math.round(w*dpr)||board.height!==Math.round(h*dpr)){
    board.width=Math.round(w*dpr);board.height=Math.round(h*dpr)
  }
  ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h)
  scale=Math.max(.0001,Math.min(Math.max(w-80,50)/view.dx,Math.max(h-88,50)/view.dy)*view.z)
  updateRuler()
  const field=page==='result'&&current(),grid=page==='grid'&&(preview?.level===level?preview:current())
  $('legend').hidden=!field;plotted=null
  set('info',page==='grid'&&grid?level+' · '+grid.X.length+' 节点 · '+grid.tri.length+' 三角形':
    'mm · '+(m.closed?'全域':'开放轮廓')+' · '+(m.holes.length)+' 孔')
  if(field){meshDraw(field,true);return}
  const o=xy([0,0])
  if(page==='bound'&&m.bc.length){
    const entries=m.bc.map((c,i)=>({c,i})).filter(({c})=>!F.support(c.type)&&!stale(c))
    if(entries.length){
      const {c,i}=entries.at(-1)
      set('info','#'+(i+1)+' · '+description(c)+(c.lo||c.hi!==1?' · '+pct(c.lo)+'–'+pct(c.hi):'')+(entries.length>1?' 等 '+entries.length+' 项':''))
    }
  }
  if(page==='sketch'){
    let step=scale*5
    while(step<10)step*=2
    const gridInk=darkBoard()?'#294453':'#dce7ec'
    for(let x=o[0]%step;x<w;x+=step)line([x,0],[x,h],gridInk,.75)
    for(let y=o[1]%step;y<h;y+=step)line([0,y],[w,y],gridInk,.75)
    for(const a of m.ink||[])for(let i=1;i<a.length;i++)line(xy(a[i-1]),xy(a[i]),'#667d91',2)
  }
  const a=[21,h-20]
  const axis=darkBoard()?'#aac4d4':'#517082'
  arrow(a,[1,0],axis,18);arrow(a,[0,1],axis,18)
  text(plus(a,[22,4]),'X');text(plus(a,[-4,-23]),'Y')
  const edges=paths()
  if(m.closed){
    ctx.beginPath()
    for(const e of edges){
      if(e.key==='O'||e.key[0]==='H'){path(e);ctx.closePath();continue}
      if(e.key==='E0')ctx.moveTo(...xy(e.at(0)))
      for(const v of F.sample(e).slice(1))ctx.lineTo(...xy(v))
      ctx.lineTo(...xy(e.at(1)))
    }
    ctx.fillStyle='#a6dcd448';ctx.fill('evenodd')
  }
  if(grid)meshDraw(grid,false)
  for(const e of edges){
    const active=selected.includes(e.key)
    ctx.beginPath();path(e);ctx.strokeStyle=active?'#f58a28':darkBoard()?'#6bddce':'#096f69';ctx.lineWidth=active?4:1.9;ctx.stroke()
    if(page==='grid')continue
    const c=xy(e.at(.5))
    if(active&&e.tangent){
      dot(xy(e.at(0)),'#e66c00',6);arrow(xy(e.at(.25)),e.tangent(.25),'#e66c00',15)
    }
    if(!showIds&&!active)continue
    if(e.key[0]==='H'||e.key==='O'){
      dot(xy(e.o),'#187b76',2.5);text(plus(xy(e.o),[4,14]),e.key)
    }else if(page!=='bound'||active||!m.bc.some(b=>b.keys.includes(e.key))){
      // Leave the ends of short edges clear for vertex names and touch handles.
      const [x,y]=F.sub(xy(e.at(1)),xy(e.at(0)))
      if(active||e.len*scale>=32){
        const label=e.key+(active?' · '+num(e.len,4)+' mm':'')
        ctx.font='600 12px sans-serif'
        const width=ctx.measureText(label).width
        const offset=Math.abs(y)>Math.abs(x)?[c[0]+width+10>w?-width-9:9,4]:[-width/2,16]
        const at=plus(c,offset)
        text([Math.max(3,Math.min(w-width-3,at[0])),at[1]],label)
      }
    }
  }
  if(page==='bound'||page==='sketch'){
    m.pts.forEach((v,i)=>{
      const a=xy(v)
      if(page==='sketch'&&tool==='chain'&&!m.closed&&(i===0||i===m.pts.length-1)){
        ctx.beginPath();ctx.arc(...a,8,0,Math.PI*2);ctx.strokeStyle='#168679';ctx.lineWidth=1.6;ctx.stroke()
      }
      dot(a,selected.includes('V'+i)?'#ea6803':darkBoard()?'#6bddce':'#0a5362',selected.includes('V'+i)?7:4)
      if(showIds||selected.includes('V'+i))text(plus(a,[4,-7]),'V'+i)
    })
  }
  if(page==='bound'||page==='grid'){
    let g
    try{g=F.geometry(m)}catch{}
    if(g)markers(g)
  }
  const ring=(p,r)=>{ctx.beginPath();ctx.arc(...xy(p),r*scale,0,2*Math.PI);ctx.lineWidth=2;ctx.strokeStyle='#db7008';ctx.stroke()}
  if(m.zone&&page==='grid'){ctx.setLineDash([5,5]);ring(m.zone,m.zone[2]);ctx.setLineDash([])}
  if(draft)dot(xy(draft),'#ce6221',6)
  if(gesture){
    const {start,end,ink}=gesture
    if(ink)for(let i=1;i<ink.length;i++)line(xy(ink[i-1]),xy(ink[i]),'#546b84',2)
    else if(end){
      if(spot||['hole','circle'].includes(tool))ring(start,F.dist(start,end))
      else if(tool==='box'){
        const b=xy(draft||start),c=xy(end)
        ctx.strokeStyle='#db7008';ctx.strokeRect(...b,c[0]-b[0],c[1]-b[1])
      }else line(xy(start),xy(end),'#db7008',2)
      set('info','( '+pair(end)+' ) mm')
    }
  }
}
function nearest(q,mode){
  let best=20/scale,key
  const take=(d,k)=>{if(d<best){best=d;key=k}}
  if(mode!=='edge')m.pts.forEach((v,i)=>take(F.dist(v,q),'V'+i))
  if(mode==='point'||key&&best<11/scale)return key
  for(const e of paths()){
    if(mode==='any'&&e.r&&e.key[0]!=='E')take(F.dist(e.o,q),e.key)
    const a=F.sample(e).concat([e.at(1)])
    for(let i=1;i<a.length;i++)take(F.segment(q,a[i-1],a[i]),e.key)
  }
  return key
}
function query(a){
  const r=current()
  if(!r||!plotted)return
  const i=r.tri.findIndex(t=>F.inside(a,t.map(j=>plotted[j])))
  if(i<0)bad('请点在单元内部。')
  const j=r.tri[i].reduce((x,y)=>F.dist(plotted[x],a)<F.dist(plotted[y],a)?x:y)
  probe={node:j,info:'最近节点 N'+(j+1)+' ('+pair(r.X[j])+') mm\nU ('+pair(r.u[j])+') mm · R ('+pair(r.reactions[j])+') N\n单元 T'+(i+1)+' · S11 / S22 / S12 / Mises\n'+r.stress[i].map(x=>num(x,5)).join(' / ')+' MPa'}
  report();tip(probe.info)
}
function finish(g,a){
  const start=g.start,q=world(a),end=snapped(q),drag=F.dist(a,g.a)>6
  if(page==='result')return query(a)
  if(spot){
    const r=drag?F.dist(start,end):12
    if(!r)bad('请拖出加密半径。')
    alter(v=>v.zone=[...start,r]);generate();return
  }
  if(page==='bound'){
    const k=nearest(q,vertex?'point':'edge')
    if(!k)bad('请点中'+(vertex?'轮廓顶点':'轮廓线或孔壁')+'。')
    if(selected.includes(k))selected=selected.filter(x=>x!==k)
    else selected.push(k)
    selection()
    if(vertex)tip(k+' · ('+pair(m.pts[index(k)].slice(0,2))+') mm')
    else{
      const e=paths().find(x=>x.key===k)
      tip(k+' · '+num(e.len)+' mm · 起点 ('+pair(e.at(0))+') → ('+pair(e.at(1))+')'+(e.key[0]==='E'?'':' · 逆时针'))
    }
    return
  }
  if(page!=='sketch')return
  if(g.ink){alter(v=>(v.ink??=[]).push(g.ink),'手绘参考已保存。');return}
  if(tool==='pick'){
    selected=g.key?[g.key]:[]
    if(drag&&g.key&&g.key[0]!=='E'){
      const k=g.key,c=k==='O'?m.round:k[0]==='H'?m.holes[index(k)]:m.pts[index(k)]
      move(k,snapped(plus(c,F.sub(q,world(g.a)))))
    }else dimensions()
  }else if(tool==='box'){
    if(!drag&&!draft){draft=start;tip('请点对角。');return}
    addShape(draft||start,end)
  }else if(tool==='chain'){
    if(m.closed)bad('轮廓已闭合。可以选择顶点继续修改。')
    const vertexAt=where=>{
      const exact=m.pts.findIndex(v=>F.dist(snapped(world(where)),v)<1e-7)
      if(exact>=0)return exact
      let i=-1,best=11
      m.pts.forEach((v,j)=>{
        const d=F.dist(xy(v),where)
        if(d<best){best=d;i=j}
      })
      return i
    }
    const last=m.pts.length-1,from=drag?vertexAt(g.a):last,to=vertexAt(a)
    if(last===-1&&drag&&F.dist(start,end)>1e-7){
      alter(v=>v.pts.push(start,end),'已画第一条边，点画或从任一端继续。')
    }else if(last>=2&&((to===0&&(from===last||from<0))||(from===0&&to===last))){
      $('close').click()
    }else if(from>0&&from<last||to>0&&to<last){
      bad('这里已有顶点。请从折线任一端继续，或连接首尾闭合。')
    }else if(to>=0){
      tip('从 V0 或 V'+last+' 拖到另一端即可闭合，或直接点「闭合轮廓」。')
    }else if(drag&&from===0&&last>0){
      if(m.pts.length>=80)bad('顶点上限为 80。')
      alter(v=>{v.pts.unshift(end);v.bc.forEach(b=>b.stamp='')},'已从首端延长，顶点按新起点编号。')
    }else addShape(end)
  }else addShape(start,null,drag?+F.dist(start,end).toFixed(4):5)
}
function touch(){
  const coord=e=>{const b=board.getBoundingClientRect();return [e.clientX-b.left,e.clientY-b.top]}
  function zoom(c,z,a){
    view.z=Math.max(.15,Math.min(50,z));draw()
    const d=F.sub(a,world(c));view.x+=d[0];view.y+=d[1];draw()
  }
  // The shared workbench adds these buttons after this standalone editor boots.
  root.addEventListener('click',e=>{
    if(!root.open||!view)return
    const b=e.target.closest('button')
    if(!b)return
    if(b===$('pan')){setPan(!panView);return}
    if(b===$('ids')){showIds=!showIds;press(b,showIds);draw();return}
    if(b===$('minus')||b===$('plus')){
      zoom([w/2,h/2],view.z*(b===$('plus')?1.3:1/1.3),[view.x,view.y])
      persist()
    }else if(b.matches('[data-tool],[data-page],#fx-spot,#fx-fit,#fx-points,#fx-edges'))setPan(false)
  })
  let pinch=null
  const fingers=()=>{const [a,b]=pts.values();return {c:plus(a,F.sub(b,a),.5),d:F.dist(a,b)}}
  board.onpointerdown=safely(e=>{
    if(e.button!==0)return
    const a=coord(e),q=world(a)
    board.setPointerCapture(e.pointerId);pts.set(e.pointerId,a)
    if(pts.size>1){
      gesture=null;draft=null
      const {c,d}=fingers();pinch={anchor:world(c),d,z:view.z};draw();return
    }
    gesture={a,start:snapped(q),key:page==='sketch'&&tool==='pick'?nearest(q,'any'):null}
    if(panView){gesture.pan=q;gesture.moveOnly=true;return}
    if(page==='sketch'&&tool==='ink')gesture.ink=[q]
    if(page==='result'||page==='grid'&&!spot)gesture.pan=world(a)
  })
  board.onpointermove=e=>{
    const a=coord(e)
    if($('coord')&&e.pointerType==='mouse')set('coord',pair(world(a).map(x=>+x.toFixed(2)))+' mm')
    if(!pts.has(e.pointerId))return
    pts.set(e.pointerId,a)
    if(pinch&&pts.size>=2){
      const {c,d}=fingers();zoom(c,pinch.z*d/Math.max(1,pinch.d),pinch.anchor);return
    }
    if(!gesture)return
    if(gesture.pan&&F.dist(a,gesture.a)>6){zoom(a,view.z,gesture.pan);return}
    if(gesture.moveOnly)return
    if(gesture.ink)gesture.ink.push(world(a))
    else if(page==='sketch'||spot)gesture.end=snapped(world(a))
    draw()
  }
  board.onpointercancel=board.onpointerup=safely(e=>{
    pts.delete(e.pointerId)
    if(pts.size)return
    const g=gesture
    gesture=pinch=null
    try{
      const a=coord(e)
      if(g&&!g.moveOnly&&e.type==='pointerup'&&!(g.pan&&F.dist(a,g.a)>6))finish(g,a)
    }finally{draw();persist()}
  })
  board.onpointerleave=()=>{if($('coord'))set('coord','')}
  board.onwheel=e=>{e.preventDefault();const a=coord(e);zoom(a,view.z*(e.deltaY>0?.88:1.14),world(a));persist()}
}
