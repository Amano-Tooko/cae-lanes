"""Build the optional offline solid editor from integrity-pinned local package archives."""
import base64
import gzip
import hashlib
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'build/abc'
CACHE=OUT/'cad04'
PACKAGES={
    'manifold-3d':('4.0.0','156cb8f8e693d1b13bf3702618cd17ba0e3779133584d1160d4b3295ef4bfa65'),
    'occt-import-js':('0.0.23','eaab9ca7bf02799360d8fc70468dc8bf78eb2073c3fafb1ff982006e558fc1f3'),
}


def csp_bindings(source):
    code=source.decode()
    invoker,callback=(HERE/'cad-csp.js').read_text('utf8').split('// emval callbacks')
    for start,end,replacement in [
        ('function createJsInvoker(', 'var ensureOverloadTable', invoker),
        ('var __emval_get_method_caller=', 'var __emval_get_property', callback),
    ]:
        left=code.index(start)
        code=code[:left]+replacement+code[code.index(end,left):]
    if 'newFunc(Function' in code:
        raise ValueError('Unexpected dynamic JS in the STEP reader')
    return code.encode()


def attach(page, fetch=False, *, local_step=False):
    CACHE.mkdir(exist_ok=True, parents=True)
    data={}
    def add(k,raw):
        data[k]=base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode()
    licenses=['cae-lanes | MIT', (HERE.parents[2]/"LICENSE").read_text("utf8"),'Three.js (MIT)',(OUT/'three/LICENSE').read_text('utf8')]
    for k,f in [('core','three.core.min.js'),('three','three.module.min.js'),('orbit','OrbitControls.js')]:
        add(k,(OUT/'three'/f).read_bytes())
    for package,(version,digest) in PACKAGES.items():
        # Public bundles omit OCCT. Register STEP with the workstation instead.
        if package=='occt-import-js' and not local_step:
            continue
        archive=CACHE/f'{package}-{version}.tgz'
        if not archive.is_file() and fetch:
            CACHE.mkdir(exist_ok=True,parents=True)
            url=f'https://registry.npmjs.org/{package}/-/{archive.name}'
            with urlopen(url,timeout=60) as src:
                raw=src.read(20_000_000)
            if hashlib.sha256(raw).hexdigest()!=digest:
                raise ValueError('Unexpected package hash')
            archive.write_bytes(raw)
        if not archive.is_file() or hashlib.sha256(archive.read_bytes()).hexdigest()!=digest:
            raise ValueError(f'Check {archive.name} or run free/cad.py --fetch')
        with tarfile.open(archive) as tar:
            def read(name):
                return tar.extractfile('package/'+name).read()
            if package=='manifold-3d':
                licenses.extend(['Manifold 4.0.0 | https://github.com/elalish/manifold',read('LICENSE').decode()])
                base='manifold'
            else:
                licenses.extend(['occt-import-js 0.0.23 (modified JS glue for CSP, see cad-csp.js) | https://github.com/kovacsv/occt-import-js',
                    read('dist/license.occt-import-js.txt').decode(),
                    'Open CASCADE Technology | https://dev.opencascade.org/',read('dist/license.occt.txt').decode()])
                base='dist/occt-import-js'
            k='man' if package=='manifold-3d' else 'occ'
            js=read(base+'.js')
            add(k,csp_bindings(js) if k=='occ' else js)
            add(k+'Bin',read(base+'.wasm'))
    add('local3',b'\n'.join((HERE/f).read_bytes() for f in ['core.js','../solid/mechanics.js','../solid/tet10.js','../solid/advanced.js','../solid/worker.js']))
    add('band3',(OUT/'fem/band.wasm').read_bytes())
    add('worker',(HERE/'cad-worker.js').read_bytes())
    add('licenses','\n\n'.join(licenses).encode())
    blocks=''.join(f'<script type="application/octet-stream" id="cad-{key}">{value}</script>' for key,value in data.items())
    def src(f):
        return (HERE/f).read_text('utf8')
    page=page.replace("script-src 'unsafe-inline'", "script-src 'unsafe-inline' blob:",1)
    page=page.replace("script-src 'self' 'unsafe-inline'", "script-src 'self' 'unsafe-inline' blob:",1)
    page=page.replace('id="fx-check">检查轮廓</button>', 'id="fx-check">检查轮廓</button><button id="fx-lift">转三维</button>',1)
    if 'id="fx-lift"' not in page or 'id="plateFolder"' not in page:
        raise ValueError('Viewer integration controls are missing')
    cad=src('cad.js').replace('/*embed-study*/',src('../solid/mechanics.js')+'\n'+src('../solid/tet10.js')+'\n'+src('../solid/advanced.js')+'\n'+src('../solid/study.js').replace('/*advanced-controls*/',src('../solid/advanced-ui.js'))+'\n'+src('../solid/coupling.js'))
    modal=src('cad.html').replace('<!--study-->',src('../solid/panel.html')+src('../solid/coupling.html'))
    if not local_step:
        modal=modal.replace('.step,.stp,.stl','.stl').replace('STEP 仅转面网格，','')
    return page.replace('</body>',blocks+'<style>'+src('cad.css')+src('../solid/panel.css')+src('../solid/coupling.css')+'</style>'+modal+
                        '<script>'+cad+'</script></body>',1)


if __name__=='__main__':
    target=OUT/'cad04'/'CAE工程台.html'
    html=attach((OUT/'fem/开孔板离线.html').read_text('utf8'),'--fetch' in sys.argv,local_step='--local-step' in sys.argv)
    target.write_bytes(html.encode())
    print('Offline CAD',target.stat().st_size)
