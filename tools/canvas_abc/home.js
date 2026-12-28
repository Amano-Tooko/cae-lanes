// Only static, build-time editor documents can be loaded in a frame.
// All imported content travels as data through the selected editor's validator.
'use strict'
const $ = selector => document.querySelector(selector)
const home = $('#home'), studio = $('#studio'), area = $('#area')
const dialog = $('#sheet'), content = $('#content'), issue = $('#issue')
// In Go the host supplies a script-only sandbox with ephemeral storage.
const go = typeof pages === 'function'
const names = {a:'自由白板', b:'二维制图', c:'对话与图片'}
const modes = Object.keys(names), states = {}, maxBytes = 12 * 1024 * 1024
const key = id => 'cae-lanes.canvas.v1.' + id
let active = null, busy = false, timeout, canStore = !go
const isObject = value => value && typeof value === 'object' && !Array.isArray(value)
function read(text) {
  if (text.length > maxBytes) throw Error('文件过大，请选择 12 MB 以内的草稿。')
  let data
  try { data = JSON.parse(text) } catch { throw Error('无法读取 JSON，请检查草稿是否完整。') }
  if (!isObject(data) || data.format !== 'cae-lanes/canvas-1' || !modes.includes(data.mode) ||
      !isObject(data.data) || typeof data.time !== 'number' || !Number.isFinite(new Date(data.time).valueOf()))
    throw Error('草稿格式或版本不匹配，请使用本页导出的 JSON。')
  return data
}
function notice(text) {
  const n = $('#notice')
  clearTimeout(timeout)
  n.textContent = text
  n.hidden = false
  timeout = setTimeout(() => { n.hidden = true }, 3300)
}
function modal(title) {
  $('#caption').textContent = title
  content.replaceChildren()
  issue.textContent = ''
  if (!dialog.open) dialog.showModal()
  dialog.scrollTop = 0
}
function element(tag, text, parent=content, cls='') {
  const el=document.createElement(tag)
  if (text) el.textContent=text
  el.className=cls
  parent.append(el)
  return el
}
function error(e) {
  const msg = '操作未完成。' + (e.message || '请检查文件和浏览器权限。')
  if (dialog.open) issue.textContent=msg
  else notice(msg)
}
function button(title, fn, parent, cls='outline') {
  const b=element('button',title,parent,cls)
  b.onclick=async () => {
    b.disabled=true
    try {await fn()} catch (e) {error(e)} finally {b.disabled=false}
  }
  return b
}
function ask(title, reason, fn) {
  modal(title)
  element('p',reason)
  const row=element('div','',content,'row')
  button('取消',()=>dialog.close(),row)
  button('确定替换',async()=>{await fn(); dialog.close()},row,'accent')
}
function update() {
  for (const id of modes) {
    const s=states[id]
    const when=s.doc && new Date(s.doc.time)
    $( '#home [data-go="'+id+'"] .go span').textContent= s.broken ? '本地草稿损坏 · 查看' :
      !when ? '打开空白画布' : '继续 · '+ (s.transient?'仅本次':when.toLocaleString('zh-CN',
        {month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit',hour12:false}))
    $('#studio [data-go="'+id+'"]').setAttribute('aria-pressed', String(id===active))
  }
  const s=states[active], warn=s?.transient||!canStore
  $('#status').dataset.warn=String(warn)
  $('#status').textContent=busy?'打开中':go?(s?.doc?'仅本次':'空白'):warn?'需导出':s?.doc?'已保存':'空白'
  $('#memo').textContent= (!canStore||modes.some(id=>states[id].transient))?
    (go?'退出前请复制草稿或截屏':'存储受限，请导出备份'):'概念草图 · 不用于加工或求解'
}
if (go) {
  $('.title p').textContent='草稿仅限本次打开，退出前请复制草稿或截屏。'
  $('#privacy').textContent='仅本次打开'
} else try {
  const probe=key('probe')
  localStorage.setItem(probe,'1')
  localStorage.removeItem(probe)
} catch {
  canStore=false
  $('#privacy').textContent='仅本次打开，请导出备份'
}
for (const id of modes) {
  const s=states[id]={}
  if (!canStore) continue
  try {
    const text=localStorage.getItem(key(id))
    if (text) {
      const doc=read(text)
      if (doc.mode!==id) throw Error()
      s.doc=doc
    }
  } catch { s.broken=true }
}
function save(id, clear=false) {
  const s=states[id]
  if (s.restoring) return
  const data=s.api.getDraft()
  const empty = clear || JSON.stringify(data) === s.empty
  s.doc=empty ? null : {format:'cae-lanes/canvas-1',mode:id,time:Date.now(),data}
  s.broken=false
  if (canStore) {
    try {
      if (empty) localStorage.removeItem(key(id))
      else localStorage.setItem(key(id),JSON.stringify(s.doc))
      s.transient=false
    } catch {
      if (!s.transient) notice('存储空间不足，旧备份未更新。请立即导出 JSON。')
      s.transient=true
    }
  } else s.transient=true
  update()
}
function apply(id, doc) {
  const s=states[id]
  s.restoring=true
  try {
    s.api.loadDraft((go ? JSON : s.frame.contentWindow.JSON).parse(JSON.stringify(doc.data)))
  } catch {
    throw Error('图形数据不符合 '+names[id]+' 的格式或安全限制，未替换原稿。')
  } finally {s.restoring=false}
}
async function mount(id) {
  const s=states[id]
  if (s.api) {s.frame.hidden=false;return}
  if (go) {
    const f=s.frame=document.createElement('div')
    f.id='editor-'+id
    f.style.cssText='position:absolute;inset:0'
    area.append(f)
    try {
      s.api=pages(f,id,()=>save(id))
      s.empty=JSON.stringify(s.api.getDraft())
    } catch (e) {f.remove(); throw e}
  } else await mountWeb(id,s)
  if (s.doc) {
    try {apply(id,s.doc)} catch {s.broken=true}
  }
}
async function mountWeb(id,s) {
  const f=s.frame=document.createElement('iframe')
  f.title=names[id]
  f.id='editor-'+id
  const ready=new Promise((resolve,reject)=>{
    const timed=setTimeout(()=>reject(Error('画布打开超时。')),8000)
    f.onload=()=>{
      clearTimeout(timed)
      const api=f.contentWindow.canvasABC
      if (!api) return reject(Error('当前浏览器未能加载编辑器。'))
      s.api=api
      s.empty=JSON.stringify(api.getDraft())
      f.contentWindow.addEventListener('abc-change',()=>save(id))
      resolve()
    }
  })
  f.srcdoc=pages[id]
  area.append(f)
  try { await ready } catch(e) { f.remove(); throw e }
}
function show(id) {
  clearTimeout(timeout)
  $('#notice').hidden=true
  active=id
  if (go) lineButton.hidden=id==='a'
  for (const mode of modes) {
    const s=states[mode]
    if (s.frame) s.frame.hidden=mode!==id
  }
  home.hidden=!!id
  studio.hidden=!id
  update()
}
async function openEditor(id, incoming) {
  if (busy) throw Error('画布正在打开，请稍后再试。')
  const old=active
  busy=true
  try {
    show(id)
    await mount(id)
    const s=states[id]
    if (incoming) {
      apply(id,incoming)
      save(id)
      notice('已在'+names[id]+'中打开草稿')
    } else if (s.broken) {
      show(old)
      ask('本地草稿已损坏','无法完整读取 '+names[id]+' 的本地备份。确认要用空白画布替换吗？',async()=>{
        show(id); s.api.reset();save(id,true)
      })
    }
  } catch (e) {
    show(old)
    throw e
  } finally {busy=false;update()}
}
function importText(text) {
  const doc=read(text)
  const s=states[doc.mode]
  const load=()=>openEditor(doc.mode,doc)
  if (s.doc||s.broken) {
    ask('导入到'+names[doc.mode],'将替换这块画布的草稿和编辑历史。其他两块不变。请先导出需要保留的内容。',load)
  } else return load().then(()=>dialog.close())
}
function importDialog() {
  modal('导入草稿')
  element('p',go?'粘贴完整 JSON 草稿，打开对应的画布。':'选择本工具导出的 JSON 文件，或粘贴完整草稿。将自动打开对应的画布。')
  if (!go) button('选择 JSON 文件',()=>$('#pick').click(),content,'accent')
  const box=element('textarea')
  box.placeholder='在此粘贴草稿文本'
  box.spellcheck=false
  button('打开粘贴的草稿',()=>importText(box.value))
}
$('#pick').onchange=async e=>{
  const file=e.target.files[0]
  e.target.value=''
  if (!file) return
  try {
    if (file.size>maxBytes) throw Error('仅支持 12 MB 以内的 JSON 文件。')
    await importText(await file.text())
  } catch (e) {error(e)}
}
function download(name, href) {
  const a=document.createElement('a')
  a.href=href
  a.download=name
  document.body.append(a)
  a.click()
  a.remove()
}
function filename(ext) {
  return 'cae-'+active+'-'+new Date().toISOString().slice(0,19).replace(/:/g,'-')+'.'+ext
}
function jsonText() {
  const data=states[active].api.getDraft()
  const text=JSON.stringify({format:'cae-lanes/canvas-1',mode:active,time:Date.now(),data})
  if (new Blob([text]).size>maxBytes) throw Error('超过草稿导入上限，请先导出 PNG 并简化图形。')
  return text
}
function saveJSON() {
  const url=URL.createObjectURL(new Blob([jsonText()],{type:'application/json'}))
  download(filename('json'),url)
  setTimeout(()=>URL.revokeObjectURL(url),60000)
}
async function png() {
  const url=await states[active].api.exportPNG()
  if (!/^data:image\/png;base64,/.test(url)) throw Error('图片生成失败，请先检查画布。')
  modal('导出 PNG')
  const img=element('img')
  img.src=url;img.alt='当前画布预览'
  element('p',go?'请截屏保留图片。':'手机无法下载时可长按图片另存，或截屏。')
  if (!go) button('下载 PNG',()=>download(filename('png'),url),content,'accent')
  button('返回文件',files)
}
function hand() {
  modal('交给电脑或 AI')
  element('p',go?'1　从「文件」复制草稿文本或截屏保存图片。请先检查私人信息。':'1　从「文件」导出 JSON 和 PNG。图片可能含有私人信息，请先检查。')
  element('p','2　通过你选择的私有连接或文件传输，把草稿和离线网页复制到电脑。打开网页，点「导入草稿」可接着修改。')
  element('p','3　要请 AI 继续，可手动附上两份文件，并说明哪些要求已确认。建议先让它列出固定件、活动件、运动方向、行程与待确认尺寸。')
  element('p','这里不发送文件，不连接模型或求解器。示例尺寸只用于表达意图。')
  if (active) button('返回文件',files)
}
function copyText(){
  modal('复制草稿文本')
  element('p','下载受限时，可手动全选、复制到电脑，再从「导入草稿」粘贴。包含图片的文本可能超出剪贴板限制。')
  const box=element('textarea')
  box.readOnly=true
  box.value=jsonText()
  button('全选文本',()=>{box.focus();box.select()})
  button('返回文件',files)
}
function replace(kind) {
  const s=states[active]
  const action=()=>{
    if (kind==='example') s.api.example()
    else s.api.reset()
    save(active,kind==='reset')
    dialog.close()
  }
  if (s.doc) {
    ask(kind==='example'?'载入可编辑示例':'重置当前画布','将替换'+names[active]+'的当前内容。其他画布不变。请先导出需要保留的草稿。',action)
  } else action()
}
function example() {
  modal('试画 · '+names[active])
  element('p',$('#brief').textContent)
  element('p',({
    a:'用笔画轮廓，添加文字和尺寸。载入示例后选中 50 mm，编辑数值。',
    b:'从组件放入方管、丝杆和挡板。选中行程标注，输入新长度并应用。',
    c:'输入上面的要求，核对已知条件与假设，再输入“行程改成 35 mm”。本地规则不会分析照片。'
  })[active])
  button('载入可编辑示例',()=>replace('example'),content,'accent')
  button('自己画',()=>dialog.close())
}
function files() {
  modal(names[active]+' · 文件')
  element('p',canStore&&!states[active].transient?
    '草稿保存在当前浏览器，换设备或清理数据前请导出。':'仅在本次打开期间保留，退出前请复制草稿或截屏。')
  const row=element('div','',content,'row')
  if(go) button('复制草稿文本',copyText,row,'accent')
  else button('导出 JSON',saveJSON,row,'accent')
  button('导出 PNG',png,row)
  const list=element('div','',content,'list')
  button('导入草稿',importDialog,list)
  if(!go) button('复制草稿文本',copyText,list)
  button('交给电脑或 AI',hand,list)
  button('重置当前画布',()=>replace('reset'),list)
}
for (const b of document.querySelectorAll('[data-go]')) b.onclick=()=>openEditor(b.dataset.go).catch(error)
for (const b of document.querySelectorAll('[data-action]')) b.onclick=()=>{
  if (!busy) ({import:importDialog,hand,example})[b.dataset.action]()
}
$('#files').onclick=()=>{if(!busy)files()}
$('#dismiss').onclick=()=>dialog.close()
$('#back').onclick=()=>{if(!busy)show(null)}
dialog.onclose=()=>{if(!dialog.open)content.replaceChildren()}
const resize=()=>{
  const height=window.visualViewport?.height||innerHeight
  if (!window.visualViewport || window.visualViewport.scale===1)
    document.documentElement.style.setProperty('--viewport',height+'px')
}
window.visualViewport?.addEventListener('resize',resize)
window.addEventListener('resize',resize)
resize()
update()
if(go) window.dshCanvas?.ready()
else if(!canStore)notice('本地存储不可用，请手动导出 JSON 备份。')
