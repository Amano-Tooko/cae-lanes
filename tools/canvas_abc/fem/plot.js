// Nodal field renderer. Each CPS6 is displayed as four subtriangles through
// its real midsides. Values for probing/checking never come from the pixels.
const palette=['#233c83','#1968ad','#159fc1','#36b89d','#bae46d','#ffe370','#f58a43','#c1293c']
const LUT=palette.map(c=>[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)))
const colours=new Uint8Array(3*512)
for(let i=0;i<512;i++){
  const t=i/511*(LUT.length-1),lo=Math.min(LUT.length-2,Math.floor(t))
  for(let k=0;k<3;k++)colours[3*i+k]=Math.round(LUT[lo][k]+(LUT[lo+1][k]-LUT[lo][k])*(t-lo))
}
const facets=[0,3,5,3,1,4,5,4,2,3,4,5]
const copies=[[1,1],[-1,1],[1,-1],[-1,-1]]
function sign(f,x,y){return f===3?x*y:f===5?x:f===6?y:1}
function shade(pixels,w,h,p,k,i,j,l,flip,offset,gain){
  const ax=p[2*i],ay=p[2*i+1],bx=p[2*j],by=p[2*j+1],cx=p[2*l],cy=p[2*l+1]
  const x0=Math.max(0,Math.ceil(Math.min(ax,bx,cx)-.5)),y0=Math.max(0,Math.ceil(Math.min(ay,by,cy)-.5))
  const x1=Math.min(w-1,Math.floor(Math.max(ax,bx,cx)+.5)),y1=Math.min(h-1,Math.floor(Math.max(ay,by,cy)+.5))
  if(x0>x1||y0>y1)return
  const det=(bx-ax)*(cy-ay)-(by-ay)*(cx-ax)
  if(Math.abs(det)<1e-10)return
  const u=(cy-ay)/det,v=(ax-cx)/det,m=(ay-by)/det,n=(bx-ax)/det
  const a=(flip*k[i]-offset)*gain,b=flip*(k[j]-k[i])*gain,c=flip*(k[l]-k[i])*gain
  for(let y=y0;y<=y1;y++){
    let s=(x0+.5-ax)*u+(y+.5-ay)*v,t=(x0+.5-ax)*m+(y+.5-ay)*n
    for(let x=x0;x<=x1;x++,s+=u,t+=m){
      if(s< -1e-7||t< -1e-7||s+t>1.0000001)continue
      const rgb=3*Math.min(511,Math.max(0,Math.round(a+s*b+t*c))),d=4*(y*w+x)
      pixels[d]=colours[rgb];pixels[d+1]=colours[rgb+1];pixels[d+2]=colours[rgb+2];pixels[d+3]=255
    }
  }
}
const view=$('view'),ctx=view.getContext('2d')
$('legend').querySelector('i').style.background='linear-gradient(90deg,'+palette.join(',')+')'
let zoom=1, wire=false, probe=null, hit=[], redrawId=null
function redraw(){
  if(!redrawId)redrawId=requestAnimationFrame(()=>{redrawId=null;paint()})
}
function paint(){
  const rect=view.getBoundingClientRect()
  if(!rect.width||!rect.height)return
  const d=Math.min(devicePixelRatio,2,Math.sqrt(1450000/(rect.width*rect.height)))
  const w=Math.round(rect.width*d),h=Math.round(rect.height*d),cx=w/2,cy=h/2
  if(view.width!==w||view.height!==h){view.width=w;view.height=h}
  ctx.clearRect(0,0,w,h)
  const r=fields[index],p=params||read(),f=$('field').selectedIndex
  hit=[]
  $('legend').hidden=!r
  if(!r){
    $('badge').textContent='尺寸预览 · 尚未求解'
    $('probe').textContent='求解后点板面查看节点，双指或滚轮放大。'
    if(![p.length,p.width,p.diameter].every(x=>x>0&&x<1e4)||p.diameter>=Math.min(p.width,p.length))return
  }
  const scale=Number($('scale').value)
  const s=Math.min((w-76*d)/p.length,(h-90*d)/p.width)*zoom
  if(s<=0)return
  const right=p.length*s/2,top=p.width*s/2
  if(!r){
    ctx.beginPath();ctx.rect(cx-right,cy-top,2*right,2*top);ctx.moveTo(cx+p.diameter*s/2,cy)
    ctx.arc(cx,cy,p.diameter*s/2,0,2*Math.PI)
    ctx.fillStyle='#bedae1';ctx.fill('evenodd');ctx.lineWidth=d;ctx.strokeStyle='#437588';ctx.stroke()
  }else{
    const a=r.fields,nn=r.row.nn,C=r.conn,X=r.xy,k=new Float64Array(nn)
    for(let i=0;i<nn;i++)k[i]=a[7*i+f]
    let lo=Math.min(...k),hi=Math.max(...k)
    if([3,5,6].includes(f)){hi=Math.max(Math.abs(lo),Math.abs(hi));lo=-hi}
    const legend=$('legend').querySelectorAll('b')
    legend[0].textContent=fmt(lo);legend[1].textContent=fmt(hi)
    const image=ctx.createImageData(w,h)
    for(const [sx,sy] of copies){
      const pos=new Float64Array(nn*2)
      for(let i=0;i<nn;i++){
        pos[2*i]=cx+sx*s*(X[2*i]+scale*a[7*i+5])
        pos[2*i+1]=cy-sy*s*(X[2*i+1]+scale*a[7*i+6])
      }
      hit.push({sx,sy,pos})
      for(let e=0;e<C.length;e+=6)for(let g=0;g<12;g+=3){
        shade(image.data,w,h,pos,k,C[e+facets[g]],C[e+facets[g+1]],C[e+facets[g+2]],sign(f,sx,sy),lo,511/(hi-lo||1))
      }
    }
    ctx.putImageData(image,0,0)
    if(wire){
      ctx.beginPath()
      for(const {pos} of hit)for(let e=0;e<C.length;e+=6){
        const v=2*C[e];ctx.moveTo(pos[v],pos[v+1])
        for(const j of [3,1,4,2,5,0]){const k=2*C[e+j];ctx.lineTo(pos[k],pos[k+1])}
      }
      ctx.lineWidth=.65*d;ctx.strokeStyle='rgba(7,34,56,.58)';ctx.stroke()
    }
    const {id,side}=probe||{id:r.crown,side:0}
    const {pos,sx,sy}=hit[side]
    const x=pos[2*id],y=pos[2*id+1]
    ctx.beginPath();ctx.arc(x,y,d*4.5,0,2*Math.PI)
    ctx.fillStyle='#152c40';ctx.fill();ctx.lineWidth=d*2;ctx.strokeStyle='white';ctx.stroke()
    $('probe').textContent='N'+(id+1)+'　('+fmt(sx*X[2*id])+', '+fmt(sy*X[2*id+1])+') mm　'+(id===r.crown?(sy===1?'孔顶':'孔底'):'对称重建')+
      '\n'+$('field').selectedOptions[0].text.split(' ·')[0]+' '+fmt(k[id]*sign(f,sx,sy))+(f<4?' MPa':' mm')+'　|U| '+fmt(a[7*id+4])+' mm'
    $('badge').textContent=(index<levels.length-1?r.row.n+' 段预览 · ':'')+(f<4?'外推 · 节点平均':'节点位移')+'　'+(zoom>1?zoom.toFixed(1)+'× 视野':'全板')
  }
  if(right<cx-20*d){
    ctx.lineWidth=d*1.6;ctx.strokeStyle='#0a5c68'
    for(const sign of [-1,1])for(const v of [-.68,0,.68]){
      const y=cy+top*v,x=cx+sign*(right+23*d)
      ctx.beginPath();ctx.moveTo(x-sign*19*d,y);ctx.lineTo(x,y)
      ctx.lineTo(x-sign*6*d,y-4*d);ctx.moveTo(x,y);ctx.lineTo(x-sign*6*d,y+4*d);ctx.stroke()
    }
  }
}
const pointers=new Map()
let start=null,span=0
function magnify(z){zoom=Math.max(1,Math.min(24,z));redraw()}
function distance(){
  const [a,b]=pointers.values()
  return Math.hypot(a.clientX-b.clientX,a.clientY-b.clientY)
}
view.onpointerdown=e=>{
  view.setPointerCapture(e.pointerId);pointers.set(e.pointerId,e)
  start=pointers.size===1?e:null
  if(pointers.size===2)span=distance()
}
view.onpointermove=e=>{
  if(!pointers.has(e.pointerId))return
  pointers.set(e.pointerId,e)
  if(pointers.size===2){
    const next=distance()
    if(span>0)magnify(zoom*next/span)
    span=next
  }
}
view.onpointerup=e=>{
  if(start&&Math.hypot(e.clientX-start.clientX,e.clientY-start.clientY)<9){
    const b=view.getBoundingClientRect(),d=view.width/b.width,x=(e.clientX-b.left)*d,y=(e.clientY-b.top)*d
    let best=(19*d)**2
    hit.forEach(({pos},side)=>{
      for(let i=0;i<pos.length;i+=2){
        const ds=(x-pos[i])**2+(y-pos[i+1])**2
        if(ds<best){best=ds;probe={id:i/2,side}}
      }
    })
    redraw()
  }
  start=null;pointers.delete(e.pointerId)
}
view.onpointercancel=view.onlostpointercapture=e=>{pointers.delete(e.pointerId);start=null}
view.addEventListener('wheel',e=>{e.preventDefault();magnify(zoom*Math.exp(-.001*e.deltaY))},{passive:false})
$('wire').onclick=()=>{$('wire').setAttribute('aria-pressed',wire=!wire);redraw()}
$('focus').onclick=()=>{probe=null;magnify((params?.width||1)/(params?.diameter||1)*.57)}
$('fit').onclick=()=>magnify(1)
$('crown').onclick=()=>{probe=null;redraw()}
new ResizeObserver(redraw).observe(view)
