// Standalone Pages only. Replay contains the unaveraged element stresses of
// the built-in offset example, generated from its public inputs at build time.
;(() => {
  const rows = __OFFSET_FIELDS__
  const el = id => document.getElementById(id)
  if(!el('lite-status')){
  el('trial-create').onclick = () => el('create').click()
  el('trial-bar').onclick = () => el('sv-example').click()
  el('trial-again').onclick = el('trial-plate').onclick = () => el('sample').click()

  }
  const canvas=el('fieldReplay'), ctx=canvas.getContext('2d')
  const palette=['#6267d1','#379bea','#26c8dc','#47dbba','#bfe569','#f9da58','#ff9641','#ff5d55']
  document.querySelector('#trial .legend i').style.background='linear-gradient(to right,'+palette.join(',')+')'
  const lut=document.createElement('canvas')
  lut.width=256;lut.height=1
  const c=lut.getContext('2d'),gradient=c.createLinearGradient(0,0,255,0)
  palette.forEach((col,i)=>gradient.addColorStop(i/(palette.length-1),col))
  c.fillStyle=gradient;c.fillRect(0,0,256,1)
  const rgb=c.getImageData(0,0,256,1).data
  let active=Math.min(2,rows.length-1), wire=true, paths=[], hit=-1
  function levelButton({level},i){
    const b=document.createElement('button')
    b.textContent=level;b.setAttribute('aria-label','双孔板网格等级 '+level)
    el('trial-levels').insertBefore(b,el('load-replay')||el('trial-wire'))
    b.onclick=()=>{active=i;hit=-1;draw()}
    return b
  }
  const buttons=rows.map(levelButton)
  // Only the online split build supplies a replay loader. Offline rows stay inline.
  if(rows.length===1 && !el('lite-status') && window.pocketReplay){
    const more=document.createElement('button')
    more.textContent='20 / 32 / 48 →'
    el('trial-levels').insertBefore(more,el('trial-wire'))
    more.onclick=async()=>{
      more.disabled=true
      const rest=await window.pocketReplay()
      more.remove()
      for(const row of rest)buttons.push(levelButton(row,rows.push(row)-1))
      active=2;hit=-1;draw()
    }
    const deep=()=>{
      if(['#two-hole','#replay'].includes(location.hash)||el('projects').dataset.landing==='replay')more.click()
    }
    window.addEventListener('hashchange',deep)
    deep()
  }
  el('trial-wire').onclick=()=>{wire=!wire;draw()}
  function draw(){
    if(!canvas.clientWidth)return
    const {points,triangles,mises}=rows[active]
    const lo=Math.min(...mises),hi=Math.max(...mises)
    el('rangeLow').textContent=lo.toFixed(2)
    el('rangeHigh').textContent=hi.toFixed(2)
    el('readSample').textContent=hit<0
      ? points.length+' 节点　/　'+triangles.length+' 三角形　·　单元值'
      : '单元 #'+(hit+1)+'　Mises '+mises[hit].toFixed(4)+' MPa'
    buttons.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===active)))
    el('trial-wire').setAttribute('aria-pressed',String(wire))
    const d=Math.min(devicePixelRatio||1,3)
    const w=canvas.width=Math.round(canvas.clientWidth*d), h=canvas.height=Math.round(canvas.clientHeight*d)
    const scale=w/150, a=.16, u=scale*Math.cos(a), v=scale*Math.sin(a)
    const xy=([x,y])=>[w*.491+u*(x-60)-v*(y-20),h*.5-v*(x-60)-u*(y-20)]
    const coords=points.map(xy)
    ctx.lineJoin='round'
    paths=triangles.map(([i,j,k],idx)=>{
      const path=new Path2D()
      path.moveTo(...coords[i]);path.lineTo(...coords[j]);path.lineTo(...coords[k]);path.closePath()
      const t=Math.round((mises[idx]-lo)/(hi-lo)*255)*4
      ctx.fillStyle='rgb('+rgb[t]+','+rgb[t+1]+','+rgb[t+2]+')'
      ctx.fill(path)
      ctx.lineWidth=wire?.53*d:1
      ctx.strokeStyle=wire?'#061f3659':ctx.fillStyle
      ctx.stroke(path)
      return path
    })
    if(hit>=0){ctx.lineWidth=1.7*d;ctx.strokeStyle='white';ctx.stroke(paths[hit])}
    const line=(p,q,color)=>{
      ctx.strokeStyle=color;ctx.lineWidth=Math.max(1.4*d,scale*.4)
      ctx.beginPath();ctx.moveTo(...xy(p));ctx.lineTo(...xy(q));ctx.stroke()
    }
    // E3: UX=0, V0: UY=0. E1 traction occupies 20–65% of the right edge.
    for(let y=0;y<=40;y+=5)line([0,y],[-3,y-2],'#ccebe8')
    line([0,0],[0,40],'#ccebe8')
    line([0,0],[0,-3],'#ccebe8')
    for(const y of [8,14,20,26]){
      line([120,y],[130,y],'#ffb460')
      for(const k of [-1.2,1.2])line([127,y+k],[130,y],'#ffb460')
    }
  }
  canvas.onclick=e=>{
    const box=canvas.getBoundingClientRect()
    hit=paths.findIndex(path=>ctx.isPointInPath(path,(e.clientX-box.left)*canvas.width/box.width,
                                               (e.clientY-box.top)*canvas.height/box.height))
    draw()
  }
  new ResizeObserver(draw).observe(canvas)
  draw()
  if(el("lite-status"))return
  // Surface saved work before the import tools, without duplicating any project controls.
  const intro = el('projects').querySelector('.projectIntro')
  intro.textContent = '在这里继续编辑或重命名已保存的工程。草稿保存在当前浏览器中。'
  intro.after(el('projects').querySelector('.domainHead'), el('domainList'), el('cadFolder'), el('plateFolder'))
  const id = el('projects').dataset.landing
  // A frame may run before the inline locale script in the offline document.
  // Resolve the language before assigning a permanent name to the new project.
  if(id) document.addEventListener('DOMContentLoaded',()=>{
    if(['trial-create','trial-plate','trial-again','trial-bar'].includes(id))el(id).click()
    else el(id)?.scrollIntoView()
  },{once:true})
})()
