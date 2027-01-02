// Invoked only by the explicit Pages build. Never load third-party code.
// An event means an action, not acceptance, a completed download, or a Star.
;(function (website, endpoint, events, standalone) {
  'use strict'
  const path = standalone ? (location.pathname.startsWith('/pocket/') ? '/pocket/' : '/') : '/cae-lanes/pocket/'
  const host = standalone ? 'caepocket.cn' : 'amano-tooko.github.io'
  if (location.origin !== 'https://'+host ||
      ![path, path+'index.html'].includes(location.pathname) || window.top !== window) return

  const ui = document.getElementById('trial-privacy')
  const option = document.getElementById('trial-opt')
  const note = document.getElementById('trial-pref')
  const preference = 'cae/pocket/no-metrics/v1'
  const pending = new Set()
  let viewed = standalone && window.__pocketViewSent === true, stopped = false

  function refresh() {
    const blocked = navigator.globalPrivacyControl === true ||
      [navigator.doNotTrack, window.doNotTrack].some(d => d === '1' || d === 'yes')
    let disabled = blocked, stored = false
    try { stored = localStorage.getItem(preference) === '1' }
    catch { disabled = true }
    option.disabled = disabled
    option.checked = !(stopped || disabled || stored)
    note.textContent = standalone && document.documentElement.lang==='en' ?
      (option.checked ? 'On' : 'Off') : blocked ? '已遵循浏览器隐私设置' :
      disabled ? '存储不可用，已关闭' : option.checked ? '已开启，可关闭' : '已关闭'
    if (!option.checked) for (const req of pending) req.abort()
  }

  // Never send raw URL, referrer, clipboard, project data, IDs or free text.
  function source() {
    const sites = {
      douyin: ['douyin.com', 'iesdouyin.com'],
      xiaohongshu: ['xiaohongshu.com', 'xhslink.com'],
      bilibili: ['bilibili.com', 'b23.tv'],
      github: ['github.com']
    }
    if (standalone) Object.assign(sites, {zhihu:['zhihu.com'], reddit:['reddit.com']})
    const tag = new URLSearchParams(location.search).get('utm_source')
    if (Object.keys(sites).includes(tag)) return tag
    try {
      const host = new URL(document.referrer).hostname
      for (const [key, names] of Object.entries(sites))
        if (names.some(n => host === n || host.endsWith('.'+n))) return key
    } catch { /* direct, hidden or unknown */ }
    return ''
  }
  const channel = source()
  const url = path + (channel ? '?utm_source='+channel : '')
  function post(name) {
    if (pending.size >= 6 || !option.checked || navigator.onLine === false) return
    let timer, req
    try {
      const payload = {website, hostname: host, url, title: 'CAE Pocket'}
      if (name) payload.name = name
      req = new AbortController()
      pending.add(req)
      timer = setTimeout(() => req.abort(), 2500)
      const done = () => { clearTimeout(timer); pending.delete(req) }
      fetch(endpoint, {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify({type:'event', payload}),
        credentials:'omit', referrerPolicy:'no-referrer', redirect:'error',
        keepalive:true, signal:req.signal
      }).then(done, done)
    } catch {
      clearTimeout(timer)
      pending.delete(req)
    }
  }
  function count(name) {
    if (!option.isConnected || stopped || !option.checked || navigator.onLine === false || document.prerendering) return
    if (!viewed) {
      if (document.visibilityState !== 'visible') return
      viewed = true
      if (standalone) window.__pocketViewSent = true
      post()
    }
    if (name) post(name)
  }

  option.addEventListener('change', () => {
    stopped = !option.checked
    try {
      if (stopped) localStorage.setItem(preference,'1')
      else localStorage.removeItem(preference)
    } catch { stopped = true }
    refresh()
    if (!stopped) count()
  })
  window.addEventListener('storage', e => {
    if (e.key === preference || e.key === null) {
      stopped = false
      refresh()
    }
  })
  window.addEventListener('pageshow', refresh)
  refresh()
  ui.hidden = false

  for (const name of events) window.addEventListener('pocket:'+name, () => count(name))
  if (standalone) window.addEventListener('pocket-language',refresh)
  const links = standalone ? [
    ['#trial-create,#create','model_click'],
    ['#trial-plate,#trial-again,#trial-bar','example_click'],
    ['#trial a[href$=".apk"]','apk_click'],
    ['#trial a[href="https://github.com/Amano-Tooko/cae-lanes"]','repo_click']
  ] : [
    ['#trial a[href$=".apk"]','apk_click'],
    ['#trial-repo','repo_click'],
    ['#trial-feedback','feedback_click']
  ]
  function clicked(e) {
    if (!e.isTrusted || (e.type==='auxclick' && e.button!==1)) return
    for (const [selector,name] of links) {
      if (e.target.closest?.(selector)) { count(name); break }
    }
  }
  if (standalone && window.pocketCapture) {
    document.removeEventListener('click',window.pocketCapture,true)
    for (const name of window.pocketEarly) count(name)
    delete window.pocketCapture
    delete window.pocketEarly
  }
  document.addEventListener('click',clicked,true)
  document.addEventListener('auxclick',clicked,true)
  function schedule() {
    if (!viewed && document.visibilityState === 'visible')
      setTimeout(() => count(), 1500)
  }
  document.addEventListener('visibilitychange', schedule)
  window.addEventListener('load', schedule, {once:true})
})
