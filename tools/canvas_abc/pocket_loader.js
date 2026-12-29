// Only the static root may request this one same-origin document. The full offline page never fetches code.
;(() => {
  const url=new URL('./pocket/index.html',location.href)
  const packed=typeof DecompressionStream==='function'
  const resource=packed?new URL('./studio.bin',url):url
  const expected='__SHA256__', size=__BYTES__
  const el=k=>document.getElementById(k)
  const status=el('lite-status'), again=el('lite-retry')
  const refresh=el('lite-refresh')
  const parsed=new Promise(resolve=>document.addEventListener('DOMContentLoaded',resolve,{once:true}))
  let busy=false,action
  async function launch(id){
    if(busy)return
    if(location.protocol==='file:'){
      url.hash=id
      url.searchParams.set('lang',document.documentElement.lang.slice(0,2))
      location.href=url.href;return
    }
    action=id;busy=true;again.hidden=refresh.hidden=true
    status.parentElement.hidden=false
    status.textContent='正在加载 0%'
    const controller=new AbortController()
    const transfer=packed?__COMPRESSED__:size
    let timer
    function reset(){
      clearTimeout(timer)
      timer=setTimeout(()=>controller.abort(),30000)
    }
    try{
      reset()
      const r=await fetch(resource,{mode:'same-origin',credentials:'omit',redirect:'error',cache:'no-store',signal:controller.signal})
      if(!r.ok||!r.body)throw Error()
      let bytes=0
      const input=r.body.pipeThrough(new TransformStream({
        transform(value,next){
          reset()
          bytes+=value.byteLength
          if(bytes>transfer)throw Error('version')
          status.textContent='正在加载 '+Math.floor(100*bytes/transfer)+'%'
          next.enqueue(value)
        }
      }))
      const stream=packed?input.pipeThrough(new DecompressionStream('gzip')):input
      const reader=stream.getReader(),buf=new Uint8Array(size)
      let n=0
      for(;;){
        const {done,value}=await reader.read()
        if(done)break
        if(n+value.length>size){controller.abort();throw Error('version')}
        buf.set(value,n);n+=value.length
      }
      const hash=await crypto.subtle.digest('SHA-256',buf)
      if(n!==size||bytes!==transfer||btoa(String.fromCharCode(...new Uint8Array(hash)))!==expected)throw Error('version')
      const source=new TextDecoder().decode(buf)
      // Keep the root URL and storage origin. Only pinned, complete build bytes reach the parser.
      await parsed
      window.pocketLaunch=action
      document.open()
      document.write(source)
      document.close()
      return
    }catch(e){
      controller.abort()
      status.textContent=e.message==='version'?'版本不一致，请重试。':'加载失败，请检查连接后重试。'
      again.hidden=false
      refresh.hidden=e.message!=='version'
    }finally{clearTimeout(timer);busy=false}
  }
  refresh.onclick=()=>location.reload()
  again.onclick=()=>launch(action)
  for(const id of ['trial-create','trial-plate'])el(id).onclick=()=>launch(id)
  parsed.then(()=>{
    for(const id of ['trial-again','trial-bar','my-studies','replay']){
      const button=el('load-'+id)||el(id)
      button.onclick=()=>launch(id)
    }
    const box=el('draft-counts')
    // Read the index on scroll. Don't load 3D fields, create databases or start the solver.
    const observer=new IntersectionObserver(entries=>{
      if(!entries.some(e=>e.isIntersecting))return
      observer.disconnect()
      const add=(label,preview)=>{
        const row=document.createElement('div')
        row.textContent=label
        if(preview){
          const names=document.createElement('span')
          names.translate=false
          names.textContent=' · '+preview
          row.append(names)
        }
        box.append(row)
      }
      try{
        for(const [key,field] of [['cae.domain.v1','items'],['cae/plate/v1/offline','projects']]){
          const raw=localStorage.getItem(key)
          if(raw===null)continue
          const rows=JSON.parse(raw)[field]
          if(rows.length)add((field==='items'?'2D':'2D · Ø')+' × '+rows.length,rows.slice(0,3).map(p=>p.name).join(' · '))
        }
        if(indexedDB.databases)indexedDB.databases().then(dbs=>{
          if(!dbs.some(d=>d.name==='cae-solids-v1'&&d.version===1))return
          const request=indexedDB.open('cae-solids-v1',1)
          request.onupgradeneeded=()=>request.transaction.abort()
          request.onsuccess=()=>{
            const db=request.result
            if(db.objectStoreNames.contains('models')){
              const q=db.transaction('models').objectStore('models').count()
              q.onsuccess=()=>{if(q.result)add('3D × '+q.result)}
            }
            db.close()
          }
        }).catch(()=>add('读取工程列表失败'))
      }catch{add('读取工程列表失败')}
    })
    observer.observe(box.parentElement)
  })
  const deep=()=> {
    const where=location.hash.slice(1)
    if(['replay','two-hole','my-studies'].includes(where))launch(where==='my-studies'?where:'replay')
  }
  window.addEventListener('hashchange',deep)
  if(new URLSearchParams(location.search).get('case')==='two-hole')launch('replay')
  else deep()
})()
