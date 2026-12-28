// The companion editor opens the local solver inside its own frame.
;(()=>{
  const page=/*PLATE_PAGE*/''
  const panel=document.createElement('div')
  panel.hidden=true
  panel.id='plateDesk'
  panel.style.cssText='position:fixed;inset:0;z-index:50;background:#fff;display:flex;flex-direction:column'
  const back=document.createElement('button')
  back.textContent='‹ 返回机械画布'
  panel.append(back)
  document.body.append(panel)
  back.onclick=()=>{panel.querySelector('iframe')?.remove();panel.hidden=true}
  async function launch(fromDraft){
    let picture=null
    if(fromDraft){
      const s=states[active]
      if(s.doc){
        const img=new Image()
        img.src=await s.api.exportPNG()
        await img.decode()
        const canvas=document.createElement('canvas')
        canvas.width=540;canvas.height=Math.round(img.height*540/img.width)
        canvas.getContext('2d').drawImage(img,0,0,canvas.width,canvas.height)
        picture=canvas.toDataURL()
      }
      dialog.close()
    }
    const f=document.createElement('iframe')
    f.title='工程工作台'
    f.style.cssText='position:relative;flex:1;min-height:0;width:100%;border:0'
    f.onload=()=>f.contentWindow.postMessage({type:'abc-studio',picture,source:fromDraft?active:null},'*')
    f.srcdoc=page
    panel.hidden=false;panel.append(f)
  }
  const direct=element('button','开孔板 · 工程工作台',home,'outline')
  direct.id='plateEntry'
  direct.style.cssText='margin:0 0 12px;width:100%;color:#076c68'
  $('.choices').before(direct)
  direct.onclick=()=>launch(false).catch(error)
  const showFiles=files
  files=()=>{
    showFiles()
    button('从草图建立中心开孔板',()=>launch(true),content,'accent')
  }
})()
