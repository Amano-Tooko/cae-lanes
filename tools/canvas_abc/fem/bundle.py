"""Build a single-file, offline, no-CDN browser solver."""
from base64 import b64encode
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2]/'build/abc/fem'


def build():
    import sys
    if str(HERE.parent) not in sys.path:
        sys.path.insert(0, str(HERE.parent))
    from free.panel import inject
    def src(name):
        return (HERE/name).read_text('utf8')
    engine = src('engine.js')
    module = b64encode((OUT/'plane.wasm').read_bytes()).decode()
    worker = engine + """
onmessage=async e=>{
  try{
    const bytes=Uint8Array.from(atob('""" + module + """'),c=>c.charCodeAt(0))
    await run(bytes,e.data.p,(field,review)=>postMessage({field,review},
      [field.xy.buffer,field.conn.buffer,field.ip.buffer,field.fields.buffer]),e.data.refine)
  }catch(err){postMessage({error:err.message})}
}
"""
    app = '\n'.join(["'use strict'","const WORKER="+json.dumps(worker,ensure_ascii=False),
                     engine,src('ui.js'),src('plot.js'),src('mesh.js'),src('project.js'),'boot()'])
    page = src('index.html').replace('/*theme*/',src('style.css')+src('mesh.css')).replace('/*app*/',app)
    dest=OUT/'开孔板求解.html'
    dest.write_bytes(inject(page,OUT).encode())
    print('HTML bytes',dest.stat().st_size)
    # Offline distribution contains no transport calls or host session handling.
    offline=page[:page.index('async function contact(')]+"""
function resumeJobs(){}
function boot(){
  if(parent===window){openProjects();return}
  addEventListener('message',e=>{
    if(e.source!==parent||e.data?.type!=='abc-studio'||project)return
    openProjects()
    if(['a','b','c'].includes(e.data.source)){
      const p=create('草图 '+e.data.source.toUpperCase()+' · '+(book.projects.length+1),{})
      p.picture=e.data.picture
      switchProject(p)
      $('sketch').open=true
      $('origin').textContent='请对照原图填写单个中心孔的矩形板尺寸，未自动识图。'
    }
  })
}
boot()
</script></body></html>"""
    offline=offline[:offline.index('function boot(){')]+offline[offline.index('// Nodal field renderer.'):]
    offline=inject(offline,OUT)
    (OUT/'开孔板离线.html').write_bytes(offline.encode())
    return offline


def attach(page):
    offline=build()
    code= (HERE/'attach.js').read_text('utf8').replace("/*PLATE_PAGE*/''",json.dumps(
        offline,ensure_ascii=False).replace('<',r'\u003c'))
    return (page.replace("script-src 'unsafe-inline';", "script-src 'unsafe-inline' 'wasm-unsafe-eval'; worker-src blob:;",1)
            .replace('</script></body>', '\n'+code+'\n</script></body>'))


if __name__=='__main__':
    build()
