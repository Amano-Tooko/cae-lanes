// Preview uses exactly the same CPS6 generator as the worker. Editing here
// is provisional until the user applies a plan or starts a study.
const ringNames=['标准','孔边加密','扩大加密']
const mesher=$('mesher'),paper=$('meshCanvas')
let plan=null
function meshSummary(){
  $('meshHint').textContent='CPS6 · '+ringNames[project.refine||0]+' · 6 → 12 → 24 → 48 段'
}
function drawMesh(){
  if(!mesher.open||!plan)return
  const {g,p,focus}=plan
  const d=Math.min(2.5,devicePixelRatio)
  const w=paper.width=Math.round(paper.clientWidth*d),h=paper.height=Math.round(paper.clientHeight*d)
  if(!w||!h||!g)return
  const c=paper.getContext('2d'),a=d*18
  const scale=focus?Math.min(w-2*a,h-2*a)/(p.diameter*.82):
    Math.min((w-2*a)/(p.length/2),(h-2*a)/(p.width/2))
  const x=focus?a:(w-scale*p.length/2)/2,y=focus?h-a:(h+scale*p.width/2)/2
  c.setTransform(scale,0,0,-scale,x,y)
  const {xy:X,conn:C}=g
  const start=i=>c.moveTo(X[2*i],X[2*i+1])
  function side(i,k,j){
    // Convert a quadratic Lagrange edge through its midside to a Bezier path.
    c.quadraticCurveTo(2*X[2*k]-(X[2*i]+X[2*j])/2,2*X[2*k+1]-(X[2*i+1]+X[2*j+1])/2,X[2*j],X[2*j+1])
  }
  for(const newBand of [false,true]){
    c.beginPath()
    for(let i=0;i<C.length;i+=6){
      if((C[i]%g.stride<4*g.extra)!==newBand)continue
      start(C[i])
      for(let j=0;j<3;j++)side(C[i+j],C[i+j+3],C[i+(j+1)%3])
      c.closePath()
    }
    c.fillStyle=newBand?'#d6f3e9':'#f6fafc';c.fill()
    c.lineWidth=d*(g.n>=24&&!focus ? .53 : .78)/scale
    c.strokeStyle=newBand?'#087f71':'#506c86'
    c.stroke()
  }
  c.beginPath()
  start(0)
  for(let j=0;j<2*g.n;j+=2)side(j*g.stride,(j+1)*g.stride,(j+2)*g.stride)
  c.lineWidth=1.85*d/scale;c.strokeStyle='#d4692e';c.stroke()
  if(g.n<=12||focus&&g.n<=24){
    c.fillStyle='#244660'
    for(let i=0;i<X.length;i+=2){
      if(x+X[i]*scale>w||y-X[i+1]*scale<0)continue
      c.beginPath();c.arc(X[i],X[i+1],1.26*d/scale,0,Math.PI*2);c.fill()
    }
  }
}
function meshView(){
  const {p,n,refine,focus}=plan
  for(const button of $('meshSteps').children)button.setAttribute('aria-pressed',Number(button.dataset.value)===n)
  for(const button of $('meshRings').children)button.setAttribute('aria-pressed',Number(button.dataset.value)===refine)
  $('meshNext').disabled=n===levels.at(-1)
  $('meshFocus').textContent=focus?'看全貌':'看孔边'
  $('meshTag').textContent='右上 ¼ · '+n+' 段 · CPS6'
  $('meshDims').textContent=fmt(p.length)+' × '+fmt(p.width)+' mm　Ø'+fmt(p.diameter)
  $('meshQuality').classList.remove('warn')
  try{
    const g=plan.g=grid(p,n,refine,true)
    const standard=refine?grid(p,n,0,true):g
    $('meshNodes').textContent=g.nn.toLocaleString('en-US')
    $('meshCells').textContent=g.ne.toLocaleString('en-US')
    $('meshFirst').textContent=g.first.toPrecision(3)
    $('meshDiff').textContent=g.extra?
      '绿色区域将孔边前 '+g.extra+' 层各分为两层，增加 '+(g.ne-standard.ne)+' 个单元。其余区域保留原网格。':
      '橙线为孔边。可在孔边增加径向分层，或逐级增加全板网格密度。'
    $('meshQuality').textContent='无翻转 · 最小雅可比行列式 '+fmt(g.minJac)+' mm²'
    $('meshKeep').disabled=$('meshSolve').disabled=false
  }catch(e){
    plan.g=null
    for(const id of ['meshNodes','meshCells','meshFirst'])$(id).textContent='—'
    $('meshDiff').textContent=''
    $('meshQuality').textContent=e.message
    $('meshQuality').classList.add('warn')
    $('meshKeep').disabled=$('meshSolve').disabled=true
  }
  drawMesh()
}
function prepareMesh(){
  if(worker||blocked())return
  const p=read()
  try{validate(p,true)}catch(e){$('error').textContent=e.message;$('error').scrollIntoView({block:'center'});return}
  pause()
  plan={p,owner:project,version:project.version,n:project.previewN||6,refine:project.refine||0,focus:false}
  mesher.showModal()
  $('meshScroll').scrollTop=0
  meshView()
}
function useMesh(run){
  if(!plan?.g||project!==plan.owner||plan.version!==project.version||!mesher.open)return
  const {refine,n,p}=plan
  if(run){
    try{
      validate(p)
      for(const k of levels)grid(p,k,refine,true)
    }catch(e){
      $('meshQuality').classList.add('warn')
      $('meshQuality').textContent=e.message+' 可先应用网格，返回设计页补充参数。'
      $('meshQuality').scrollIntoView({block:'nearest'})
      return
    }
  }
  mesher.close()
  project.previewN=n
  if(refine!==(project.refine||0))updateDesign(inputs(),project.load,project.force,refine)
  else persist()
  if(run){
    if($form.reportValidity())submit(null,false,n)
  }
}
for(const [k,n] of levels.entries()){
  const b=document.createElement('button')
  b.textContent=n;b.dataset.value=n
  b.onclick=()=>{plan.n=levels[k];meshView()}
  $('meshSteps').append(b)
}
ringNames.forEach((text,r)=>{
  const b=document.createElement('button')
  b.textContent=text;b.dataset.value=r
  b.onclick=()=>{plan.refine=r;if(r)plan.focus=true;meshView()}
  $('meshRings').append(b)
})
$('meshNext').onclick=()=>{plan.n=levels[levels.indexOf(plan.n)+1]||levels.at(-1);meshView()}
$('meshBack').onclick=()=>mesher.close()
$('meshOpen').onclick=prepareMesh
$('meshFocus').onclick=()=>{plan.focus=!plan.focus;meshView()}
$('meshKeep').onclick=()=>useMesh(false)
$('meshSolve').onclick=()=>useMesh(true)
mesher.addEventListener('close',()=>{if(!mesher.open)plan=null})
new ResizeObserver(drawMesh).observe(paper)
