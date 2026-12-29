// Translate presentation nodes only. Never use localized strings as solver inputs, keys or saved labels.
;(() => {
  const dict=__POCKET_EN__
  const query=new URLSearchParams(location.search).get('lang')
  const ok=x=>x==='zh'||x==='en'
  const pref='cae.pocket.language.v1'
  let stored
  try{stored=localStorage.getItem(pref)}catch{}
  let lang=ok(query)?query:ok(stored)?stored:/^zh/i.test(navigator.language)?'zh':'en'
  const raw=new WeakMap(),attrs=['aria-label','placeholder','title','data-tip']
  const skip='script,style,code,textarea,[translate=no],.locale-btn,#domainList article>b,#list article>b,#fx-projects,#project,#phoneTitle,#messages article p[data-original],#sl-license'
  const has=s=>/[\u4e00-\u9fff]/.test(s)
  function text(s){
    if(!s||lang==='zh')return s
    if(!has(s))return s.replace(/。/g,'.')
    const exact=dict[s.trim()]
    if(exact)return s.replace(s.trim(),exact)
    return s.replace(/[一-龥]+/g,(v,i)=>{
      let t=dict[v]
      if(!t){
        const tokens=[]
        for(let start=0;start<v.length;){
          let end=v.length
          while(end>start&&!dict[v.slice(start,end)])end--
          if(end===start)return v
          tokens.push(dict[v.slice(start,end)])
          start=end
        }
        t=tokens.join(' ')
      }
      const gap=c=>c&&/[\w%°²³¼×]/.test(c)?' ':''
      return gap(s[i-1])+t+gap(s[i+v.length])
    }).replace(/[。]/g,'. ').replace(/[，、]/g,', ').replace(/：/g,': ').replace(/；/g,'; ')
      .replace(/[「」]/g,'"').replace(/（/g,' (').replace(/）/g,')').replace(/　/g,' ').replace(/ +$/,'')
  }
  function update(n,key){
    const orig=key?n.getAttribute(key):n.data
    if(!orig)return
    const cache=raw.get(n)||{}
    const previous=cache[key]
    if(!previous&&!has(orig)&&!orig.includes("。"))return
    const src=previous&&orig===previous.out?previous.src:orig
    const out=text(src)
    cache[key]={src,out};raw.set(n,cache)
    if(out===orig)return
    if(key)n.setAttribute(key,out)
    else {
      const p=n.parentElement
      if(p?.tagName==='OPTION'){
        if(!p.hasAttribute('value'))p.value=src
        if(p.parentElement?.id==='fx-sample')p.dataset.originalLabel=src
      }
      n.data=out
    }
  }
  function walk(n){
    if(n.nodeType===3){
      const p=n.parentElement
      if(!p||p.closest(skip)||p.matches('#cadList b')||p.matches('#sl-title[data-name]'))return
      update(n,'');return
    }
    if(n.nodeType!==1||n.matches(skip))return
    for(const k of attrs)if(n.hasAttribute(k)&&!(k==='placeholder'&&n.id==='rename'))update(n,k)
    for(const child of n.childNodes)walk(child)
  }
  const observer=new MutationObserver(list=>{
    for(const m of list){
      if(m.type==='attributes')update(m.target,m.attributeName)
      else if(m.type==='characterData')walk(m.target)
      else for(const n of m.addedNodes)if(n.isConnected)walk(n)
    }
  })
  function apply(save){
    observer.disconnect()
    document.documentElement.lang=lang==='zh'?'zh-CN':'en'
    if(save){
      try{localStorage.setItem(pref,lang)}catch{}
      if(ok(query)&&location.protocol.startsWith('http')){
        const u=new URL(location.href)
        u.searchParams.set('lang',lang)
        try{history.replaceState(history.state,'',u)}catch{}
      }
    }
    window.Device?.language?.(lang)
    for(const b of document.querySelectorAll('.locale-btn')){
      b.textContent=lang==='zh'?'EN':'中文'
      b.setAttribute('aria-label',lang==='zh'?'English':'切换为中文')
    }
    walk(document.title?document.querySelector('title'):document.head)
    walk(document.body)
    for(const el of document.querySelectorAll('#project,#fx-projects'))if(el.hasAttribute('aria-label'))update(el,'aria-label')
    observer.observe(document.body,{childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:attrs})
    window.dispatchEvent(new Event('pocket-language'))
  }
  window.pocketText=text
  for(const parent of document.querySelectorAll('#trial .mast,main>header,.fx-title,.sl-head,#mesher>.head')){
    const b=document.createElement('button')
    b.className='locale-btn';b.type='button';b.translate=false
    b.onclick=()=>{lang=lang==='en'?'zh':'en';apply(true)}
    parent.append(b)
  }
  apply(ok(query))
})()
