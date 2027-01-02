// Runs on the standalone HTTPS home page only. Keep the full file:// build self-contained.
;(() => {
  const url=new URL('./pocket/index.html',location.href)
  const manifest=__ASSETS__
  const packed=typeof DecompressionStream==='function'
  const el=k=>document.getElementById(k)
  const status=el('lite-status'), again=el('lite-retry'), refresh=el('lite-refresh')
  const parsed=new Promise(resolve=>document.addEventListener('DOMContentLoaded',resolve,{once:true}))
  const transfers=new Map(), bypass=new Set(), decode=new TextDecoder('utf-8',{fatal:true})
  const studio=packed?'studio':'full'
  let busy=false,action
  const text=(zh,en)=>document.documentElement.lang.startsWith('en')?en:zh
  const mismatch=()=>Error('version')
  async function verify(data,sha){
    const hash=await crypto.subtle.digest('SHA-256',data)
    if(btoa(String.fromCharCode(...new Uint8Array(hash)))!==sha)throw mismatch()
  }
  // This cache contains only build assets, never projects. Cache failures are non-fatal.
  async function transfer(key,state,background){
    const [path,size,sha]=manifest[key], asset=new URL(path,url).href
    const controller=new AbortController()
    let bucket,timer
    const reset=()=>{
      clearTimeout(timer)
      timer=setTimeout(()=>controller.abort(),30000)
    }
    async function read(r){
      if(r.status===404||r.status===410)throw mismatch()
      if(!r.ok||!r.body)throw Error('network')
      const reader=r.body.getReader(),data=new Uint8Array(size)
      let n=0
      for(;;){
        const {done,value}=await reader.read()
        if(done)break
        if(n+value.length>size){reader.cancel().catch(()=>{});throw mismatch()}
        data.set(value,n);n+=value.length
        state.n=n;reset()
      }
      if(n!==size)throw mismatch()
      await verify(data,sha)
      return data
    }
    try{
      bucket=await caches.open('cae-pocket-public-v1')
      const saved=await bucket.match(asset)
      if(saved)return await read(saved)
    }catch{
      if(bucket){
        bypass.add(key)
        try{await bucket.delete(asset)}catch{}
      }
      state.n=0
    }finally{clearTimeout(timer)}
    try{
      reset()
      const r=await fetch(asset,{mode:'same-origin',credentials:'omit',redirect:'error',
        cache:bypass.has(key)?'reload':'force-cache',priority:background?'low':'auto',
        signal:controller.signal})
      const data=await read(r)
      clearTimeout(timer)
      bypass.delete(key)
      try{await bucket?.put(asset,new Response(data))}catch{}
      return data
    }catch(e){
      bypass.add(key);controller.abort();throw e
    }finally{clearTimeout(timer)}
  }
  function get(key,background=false){
    if(!Object.hasOwn(manifest,key))throw Error('resource')
    if(!transfers.has(key)){
      const state={n:0}
      transfers.set(key,state)
      state.promise=transfer(key,state,background).catch(e=>{transfers.delete(key);throw e})
    }
    return transfers.get(key).promise
  }
  function progress(keys,node,label){
    const start=performance.now(),size=keys.reduce((n,k)=>n+manifest[k][1],0)
    const show=()=>{
      const n=keys.reduce((n,k)=>n+(transfers.get(k)?.n||0),0)
      const slow=performance.now()-start>6000?text(' · 网络较慢，请稍候',' · Slow network, please wait'):''
      node.textContent=label+' '+Math.floor(100*n/size)+'% · '+Math.ceil(size/1024)+' KiB'+slow
    }
    show()
    const timer=setInterval(show,160)
    return ()=>clearInterval(timer)
  }
  async function inflate(data){
    const stream=new Blob([data]).stream().pipeThrough(new DecompressionStream('gzip'))
    return decode.decode(await new Response(stream).arrayBuffer())
  }
  function problem(e){
    return e.message==='version'?text('版本不一致，请重试。','Version mismatch. Please retry.'):
      text('加载失败，请检查连接后重试。','Could not load. Check the connection and retry.')
  }
  // A failed dependency never replaces the editor. Retry the same pinned part in place.
  async function part(key,popup,signal){
    const note=document.createElement('div'),line=document.createElement('span')
    note.className='part-progress';note.translate=false;note.setAttribute('role','status')
    note.append(line)
    const closing=new AbortController()
    if(popup)popup.prepend(note)
    else if(key==='replay')el('trial-levels').append(note)
    else{
      const solver=key==='cad-local3'||key==='cad-band3'
      const status=el(solver?'sv-status':'sl-msg')
      status.after(note)
      status.parentElement.scrollTop=0
      signal=closing.signal
      for(const id of (solver?['sv-stop','sl-back','sl-sim']:['sl-back'])){
        if(key!=='cad-licenses')el(id).addEventListener('click',()=>closing.abort(),{once:true,signal})
      }
      if(key!=='cad-licenses')el('solidLab').addEventListener('close',()=>closing.abort(),{once:true,signal})
    }
    try{
      for(;;){
        const end=progress([key],line,(key==='replay'?text('回放','Replay'):'3D')+' · '+text('正在加载','Loading'))
        try{
          if(!signal)return await get(key)
          return await new Promise((resolve,reject)=>{
            signal.throwIfAborted()
            signal.addEventListener('abort',()=>reject(signal.reason),{once:true})
            get(key).then(resolve,reject)
          })
        }
        catch(e){
          end()
          line.textContent=problem(e)
          const again=document.createElement('button')
          again.textContent=text('重试','Retry')
          note.append(again)
          signal?.throwIfAborted()
          await new Promise(ok=>{
            again.onclick=ok
            signal?.addEventListener('abort',ok,{once:true})
          })
          signal?.throwIfAborted()
          again.remove()
        }finally{end()}
      }
    }finally{closing.abort();note.remove()}
  }
  async function launch(id){
    if(busy)return
    if(location.protocol==='file:'){
      url.hash=id
      url.searchParams.set('lang',document.documentElement.lang.slice(0,2))
      location.href=url.href;return
    }
    action=id;busy=true;again.hidden=refresh.hidden=true
    status.parentElement.hidden=false
    status.translate=false
    const end=progress([studio],status,text('正在加载','Loading'))
    try{
      const bytes=await get(studio)
      const source=packed?await inflate(bytes):decode.decode(bytes)
      await parsed
      window.pocketLaunch=action
      window.pocketPart=part
      window.pocketReplay=async()=>JSON.parse(await inflate(await part('replay')))
      document.open()
      document.write(source)
      document.close()
    }catch(e){
      status.textContent=problem(e)
      again.hidden=false
      refresh.hidden=e.message!=='version'
    }finally{end();busy=false}
  }
  // Only speculate after the landing page has finished rendering on a fast connection.
  function warm(){
    const net=navigator.connection
    if(!el('lite-status')||!packed||busy||document.hidden||!navigator.onLine||!net||net.saveData||
        net.effectiveType!=='4g'||net.downlink<1.5||net.rtt>350||location.protocol!=='https:')return
    const nav=performance.getEntriesByType('navigation')[0]
    if(!nav||nav.responseEnd>2400||nav.responseEnd-nav.responseStart>800)return
    get(studio,true).catch(()=>{})
  }
  window.addEventListener('load',()=>setTimeout(()=>{
    if(el('lite-status'))(window.requestIdleCallback||setTimeout)(warm)
  },1800),{once:true})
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
    if(['trial-create','trial-plate','trial-again','trial-bar','my-studies'].includes(where))launch(where)
    else if(['replay','two-hole'].includes(where))launch('replay')
  }
  window.addEventListener('hashchange',deep)
  if(window.pocketPending)launch(window.pocketPending)
  else if(new URLSearchParams(location.search).get('case')==='two-hole')launch('replay')
  else deep()
})()
