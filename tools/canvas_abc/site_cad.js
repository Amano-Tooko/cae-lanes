// Keep the journal and file picker available before the optional CAD module.
;(()=>{
'use strict'
const hasStep=false
/*catalogue*/
/*launcher*/
const byId=id=>document.getElementById(id)
let ready
async function load(){
  if(ready)return ready
  const popup=document.createElement('dialog')
  popup.className='cad-loading'
  const cancel=document.createElement('button')
  cancel.textContent=document.documentElement.lang==='en'?'Cancel':'取消'
  cancel.onclick=()=>popup.close()
  const stopped=new AbortController()
  popup.onclose=()=>stopped.abort()
  popup.append(cancel)
  document.body.append(popup)
  popup.showModal()
  try{
    const raw=await window.pocketPart('cad-ui',popup,stopped.signal)
    const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'))
    const source=await new Response(stream).arrayBuffer()
    if(!popup.open)return
    const url=URL.createObjectURL(new Blob([source],{type:'text/javascript'}))
    try{
      const module=await import(url)
      if(popup.open)ready=module.default({store,seenDates,catalogue})
    }finally{URL.revokeObjectURL(url)}
  }catch(e){
    if(!stopped.signal.aborted)window.PocketGuard.warn(window.pocketText('加载失败，请检查连接后重试。'))
  }finally{popup.close();popup.remove()}
  return ready
}
async function restoreSolid(d){(ready||await load())?.restoreSolid(d)}
byId('cadCreate').onclick=async()=>{(await load())?.start()}
byId('sv-example').onclick=async()=>{if(await load())byId('sv-example').click()}
window.cadFromSketch=async sketch=>(await load())?.start(sketch)
const picker=byId('sl-file')
byId('cadImport').onclick=()=>picker.click()
picker.onchange=async()=>{
  if(!picker.files.length)return
  if(await load()){
    ready.start()
    picker.onchange()
  }else picker.value=''
}
catalogue()
})()
