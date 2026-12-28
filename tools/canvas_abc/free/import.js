// Free 2D projects are created only after the user reviews units and the repaired outline.
function setupImport(){
  const input=document.createElement('input'),btn=document.createElement('button')
  input.type='file';input.accept='.dxf';input.hidden=true
  btn.id='openDXF';btn.textContent='导入 DXF · 二维仿真'
  document.getElementById('plateFolder').before(btn,input)
  const dialog=$('import'),ok=$('acceptDXF'),unit=$('unit'),gap=$('gap')
  const cv=$('proof'),ctx=cv.getContext('2d')
  let doc,prepared,token=0
  const reset=()=>{
    ok.disabled=true;prepared=null;set('diagnosis','')
    ctx.clearRect(0,0,cv.width,cv.height)
  }
  const problem=e=>{
    reset();$('diagnosis').className='bad';set('diagnosis',e.message)
  }
  function previewFile(){
    if(!doc)return
    reset()
    try{
      const {model,g}=FlatDXF.build(doc,+unit.value,+gap.value,F)
      const [x,y,X,Y]=g.box,k=Math.min(590/(X-x),250/(Y-y))
      const plot=a=>[330+k*(a[0]-(X+x)/2),155-k*(a[1]-(Y+y)/2)]
      ctx.beginPath()
      for(const list of [g.poly,...g.list.filter(e=>e.key[0]==='H').map(e=>F.sample(e))]){
        ctx.moveTo(...plot(list[0]))
        for(const a of list.slice(1))ctx.lineTo(...plot(a))
        ctx.closePath()
      }
      ctx.fillStyle='#b5dfde';ctx.fill('evenodd')
      ctx.strokeStyle='#065860';ctx.lineWidth=3;ctx.stroke()
      const meta=model.sourceDXF
      set('diagnosis',num(X-x)+' × '+num(Y-y)+' mm · '+(model.round?'圆板':model.pts.length+' 外边')+' · '+model.holes.length+' 孔'+
        '\n合并 '+meta.repairs+' 处断口，最大 '+num(meta.largestGapMM)+' mm。移除 '+meta.duplicates+' 条重复边或闭合点。'+
        (doc.unit?'':'\n原图未注明单位，请确认换算。'))
      $('diagnosis').className='';prepared=model;ok.disabled=false
    }catch(err){problem(err)}
  }
  btn.onclick=()=>input.click()
  input.onchange=async()=>{
    const f=input.files[0];input.value=''
    if(!f)return
    const current=++token
    doc=null;reset();unit.value='';unit.disabled=gap.disabled=true;gap.value='0'
    dialog.showModal();set('diagnosis','正在本机检查…')
    try{
      if(!/\.dxf(?: \(\d+\))*$/i.test(f.name)||f.size>2097152)bad('请选择不超过 2 MiB 的文本 DXF。')
      const text=await f.text()
      if(token!==current||!dialog.open)return
      doc=FlatDXF.read(text)
      unit.value=doc.unit||'';unit.disabled=!!doc.unit;gap.disabled=false
      previewFile()
    }catch(err){if(current===token)problem(err)}
  }
  const close=()=>{token++;doc=prepared=null;dialog.close()}
  dialog.oncancel=e=>{e.preventDefault();close()}
  unit.onchange=gap.onchange=previewFile
  $('cancelDXF').onclick=close
  ok.onclick=()=>{
    if(!prepared||!dialog.open||ok.disabled)return
    const model=prepared
    close();root.showModal();create('DXF 轮廓',model)
    tip('已导入 · 请设置边界，在网格页确认材料及板厚。')
  }
}
