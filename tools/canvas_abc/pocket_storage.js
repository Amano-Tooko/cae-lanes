// Read old journals without repacking them. Unknown schemas are exportable but never overwritten.
;(() => {
  const sources = {
    'cae/plate/v1/offline':()=>localStorage.getItem('cae/plate/v1/offline'),
    'cae.domain.v1':()=>localStorage.getItem('cae.domain.v1')
  }
  const android=!!window.Device?.readBook
  if(android){
    delete sources['cae.domain.v1']
    sources['plate-v1.json']=()=>Device.readBook()
    sources['domain-v1.json']=()=>Device.readDomain()
  }
  const blocked=new Set(), current=new Map(), pending=new Map(), notices=new Set()
  const isPlate=k=>k.includes('plate')
  const group=k=>isPlate(k)?'plate':'2D'
  const warn=t=>{
    notices.add(t)
    const el=document.getElementById('journal-warning')
    if(el){el.hidden=false;el.textContent=[...notices].join(' · ')}
  }
  function lock(k,msg){
    blocked.add(group(k))
    warn(group(k)+' · '+msg+'。为避免覆盖已停止保存。请先导出备份。')
  }
  const validVersion=x=>x&&typeof x==='object'&&!Array.isArray(x)&&
    (x.schema===undefined||x.schema===1)&&(x.schemaVersion===undefined||x.schemaVersion===1)
  const arrays=(v,keys)=>keys.every(k=>Array.isArray(v[k]))
  const point=p=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)
  const model=m=>m&&arrays(m,['pts','bc','holes'])&&
    m.pts.every(p=>point(p)||(Array.isArray(p)&&p.length===3&&p.every(Number.isFinite)))&&
    m.holes.every(h=>Array.isArray(h)&&h.length===3&&h.every(Number.isFinite))&&
    m.bc.every(c=>Array.isArray(c?.keys)&&c.keys.every(key=>typeof key==='string'))
  function compatible(k,v){
    if(!validVersion(v))return false
    if(isPlate(k))return Array.isArray(v.projects)&&v.projects.every(p=>
      p&&typeof p.name==='string'&&typeof p.id==='string'&&p.design&&Number.isInteger(p.version)&&
      arrays(p,['records','jobs','messages','undo'])&&p.messages.every(Array.isArray)&&p.jobs.every(j=>j&&typeof j==='object'&&(!j.details||Number.isFinite(j.details.s11)))&&
      (!p.view?.tab||['projects','talk','history','design','view'].includes(p.view.tab))&&
      p.records.every(r=>r?.p&&r.load&&r.audit?.checks&&r.rows?.length===4&&r.rows.every(x=>Number.isFinite(x?.crownStress))))
    return Array.isArray(v.items)&&v.items.every(p=>p&&typeof p.name==='string'&&model(p.m)&&
      Number.isInteger(p.rev)&&(!p.page||['sketch','bound','grid','result'].includes(p.page))&&
      Array.isArray(p.history)&&p.history.every(h=>h?.review&&model(h.model)&&Array.isArray(h.summaries)&&
        h.summaries.length===4&&h.summaries.every(s=>point(s?.probe))))
  }
  // A separate, write-once backup store leaves all v1 database versions and key paths intact.
  function backup(key,value){
    return new Promise((resolve,reject)=>{
      const r=indexedDB.open('cae-pocket-backup-082',1)
      r.onupgradeneeded=()=>r.result.createObjectStore('first')
      r.onerror=r.onblocked=()=>reject()
      r.onsuccess=()=>{
        const db=r.result
        if(!db.objectStoreNames.contains('first')){db.close();reject();return}
        const tx=db.transaction('first',value===undefined?'readonly':'readwrite')
        const s=tx.objectStore('first'),q=value===undefined?s.getAll():s.count(key)
        if(value!==undefined)q.onsuccess=()=>{if(q.result===0)s.add({key,value},key)}
        tx.oncomplete=()=>resolve(q.result)
        tx.onerror=tx.onabort=()=>reject()
        db.close()
      }
    })
  }
  const snapshot=(k,v)=>backup(k,v).catch(()=>warn('未能保存备份。请先导出备份。'))
  function load(k){
    let raw
    try{raw=sources[k]();current.set(k,raw)}
    catch{lock(k,'存储不可用');return}
    if(raw===null||(!raw&&k.endsWith('.json')))return
    if(raw==='!unreadable'){lock(k,'无法读取工程存档');return}
    snapshot(k,raw)
    try{
      const v=JSON.parse(raw)
      if(compatible(k,v))return v
    }catch{}
    lock(k,'旧格式或损坏的存档')
  }
  function allow(k,data){
    pending.set(k,data)
    if(blocked.has(group(k)))return false
    try{
      if(sources[k]()!==current.get(k)){
        lock(k,'检测到其他页面的改动');return false
      }
    }catch{lock(k,'存储不可用');return false}
    current.set(k,data)
    return true
  }
  let getSolids,first=true
  async function solids(all,get){
    getSolids=get
    if(first){
      first=false
      if(all.length)await snapshot('models',all)
    }
    return all.filter(d=>{
      if(validVersion(d)&&typeof d.name==='string'&&typeof d.id==='string'&&Number.isFinite(d.date)&&
         (d.coupled?d.model&&d.params:Array.isArray(d.ops)&&d.ops.every(op=>op&&typeof op==='object')))return true
      warn('3D · 旧格式或损坏的存档。原文件已保留。请先导出备份。')
      return false
    })
  }
  async function download(){
    const data={format:'cae-pocket-local-backup/1',journals:{},pending:Object.fromEntries(pending),unavailable:[]}
    for(const [k,get] of Object.entries(sources)){
      try{data.journals[k]=get()}catch{data.unavailable.push(k)}
    }
    try{data.original=await backup()}catch{data.unavailable.push('original')}
    try{data.solids=await getSolids()}catch{data.unavailable.push('models')}
    if(data.unavailable.length)warn('存储不可用 · '+data.unavailable.join(', '))
    const raw=JSON.stringify(data,(_,value)=>{
      if(value instanceof ArrayBuffer||ArrayBuffer.isView(value)){
        const a=value instanceof ArrayBuffer?new Uint8Array(value):new Uint8Array(value.buffer,value.byteOffset,value.byteLength)
        let s=''
        for(let i=0;i<a.length;i+=16384)s+=String.fromCharCode(...a.subarray(i,i+16384))
        return {type:value.constructor.name,base64:btoa(s)}
      }
      return value
    })
    if(android){
      if(raw.length>16000000)return warn('备份过大。无法导出。')
      Device.save('backup',raw);return
    }
    const a=document.createElement('a')
    a.href=URL.createObjectURL(new Blob([raw],{type:'application/json'}))
    a.download='cae-pocket-backup.json';a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),30000)
  }
  window.PocketGuard={load,allow,solids,warn}
  document.addEventListener('DOMContentLoaded',()=>{
    const el=document.getElementById('my-studies')||document.querySelector('#projects .head')
    const bar=document.createElement('div')
    bar.className='journal-tools'
    bar.innerHTML='<p id="journal-warning" role="alert" hidden></p><button type="button">导出本机备份</button><small>备份仅供本机保存。</small>'
    el.after(bar)
    bar.querySelector('button').onclick=()=>download().catch(()=>warn('无法导出。'))
    if(notices.size)warn([...notices][0])
  })
})()
