"""Inline the same full-domain UI and solver in the two self-contained builds."""
import json
from pathlib import Path
from base64 import b64encode

HERE = Path(__file__).resolve().parent


def inject(page, out):
    def src(name):
        return (HERE / name).read_text(encoding='utf8')

    wasm = b64encode((out/'band.wasm').read_bytes()).decode()
    worker = src('core.js') + """
onmessage=async e=>{
  try{
    const bytes=Uint8Array.from(atob('""" + wasm + """'),x=>x.charCodeAt(0))
    const data=await FEA.run(bytes,e.data,step=>postMessage({step}))
    postMessage({data})
  }catch(error){postMessage({error:error.message})}
}
"""
    script = '\n'.join([';(()=>{', "'use strict'", src('core.js'),
        'const JOB='+json.dumps(worker,ensure_ascii=False).replace('<',r'\u003c'),
        src('dxf.js'),src('ui.js'),src('board.js'),src('import.js'),'startFree();setupImport()', '})()'])
    assert '</script' not in script
    return page.replace('</body>', '<style>'+src('panel.css')+'</style>'+
                        src('panel.html')+'<script>'+script+'</script></body>',1)
