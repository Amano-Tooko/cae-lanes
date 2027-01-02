"""Build a separate Pocket-first static site. No access to DNS or hosting APIs."""
import argparse
from base64 import b64encode, b64decode
import re
import gzip
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_release import ROOT, URL, check_site, require, unpack
from pages import stage
from pocket_metrics import ENDPOINT, HOOKS, public_id
from pocket_ui import HERE, inline, translations


DOMAIN = 'https://caepocket.cn/'
PROJECT = 'https://amano-tooko.github.io/cae-lanes/'
DEFAULT = ROOT / 'build/caepocket'
# Keep copied viewer queries useful on the new host. Never take a destination
# from the URL or pass through arbitrary query strings, fragments or campaign IDs.
ROUTE = """<script>
(() => {
  const q = new URLSearchParams(location.search)
  if (!['beam','plate','linear','nonlinear'].includes(q.get('case')) &&
      q.get('guide') !== 'responses') return
  const dest = new URL('./viewer/index.html', location.href)
  for (const [name, allowed] of Object.entries({
    case:['beam','plate','linear','nonlinear'], guide:['responses'], lang:['zh','en'], record:['1']
  })) if (allowed.includes(q.get(name))) dest.searchParams.set(name,q.get(name))
  location.replace(dest.href)
})()
</script>"""


def replace_once(text, old, new):
    require(text.count(old) == 1, 'Review template hook: ' + old[:90])
    return text.replace(old, new, 1)


def standalone_metrics(html, site, *, home=False):
    """Only the explicitly opted-in, named domain counts the existing events."""
    if not site:
        return html
    site = public_id(site)
    if home:
        # Before the footer and privacy controls have arrived, retain only
        # allowlisted actions in memory. Apply the same privacy checks at flush.
        html = replace_once(html, '<body>', """<body><script>
window.pocketEarly=[]
window.pocketCapture=e=>{
  if(!e.isTrusted||window.pocketEarly.length>=6)return
  for(const [selector,name] of [['#trial-create','model_click'],
    ['#trial-plate,#trial-again,#trial-bar','example_click'],['#trial a[href$=".apk"]','apk_click'],
    ['#trial a[href="https://github.com/Amano-Tooko/cae-lanes"]','repo_click']]){
    if(e.target.closest?.(selector)){window.pocketEarly.push(name);break}
  }
}
document.addEventListener('click',window.pocketCapture,true)
</script>""")
        html = replace_once(html, "connect-src 'self';", f"connect-src 'self' {ENDPOINT};")
    else:
        html = replace_once(html, "default-src 'none';", f"default-src 'none'; connect-src {ENDPOINT};")
        for line, condition, event in HOOKS:
            emit = f"window.dispatchEvent(new Event('pocket:{event}'))"
            html = replace_once(html, line, line + f"\n    if({condition}){{try{{{emit}}}catch{{}}}}")
    ui = (HERE/'site_privacy.html').read_text('utf8')
    html = replace_once(html, '</footer>', '</footer>' + ui)
    js = (HERE/'pocket_metrics.js').read_text('utf8')
    events = json.dumps([name for _,_,name in HOOKS])
    return replace_once(html, '</body>', f"<script>{js}\n('{site}', '{ENDPOINT}', {events}, true)</script></body>")


def digest(data):
    return b64encode(sha256(data).digest()).decode()


def split_studio(full, files):
    """Pin exact wire bytes, before inflating or executing any code."""
    manifest = {'full': ['index.html', len(full), digest(full)]}

    def add(key, body):
        filename = key+'-'+sha256(body).hexdigest()[:24]+'.bin'
        files['pocket/'+filename] = body
        manifest[key] = [filename, len(body), digest(body)]

    def extract(match):
        add('cad-'+match[1], b64decode(match[2], validate=True))
        return ''

    source, count = re.subn(r'<script type="application/octet-stream" id="cad-(\w+)">([^<]+)</script>',
                            extract, full.decode())
    require(count == 9 and len(manifest)==10, 'Review public CAD asset list')
    # document.write adds the studio CSP to the landing policy. Allow just the
    # original host for the pinned parts, without relaxing the offline file.
    if 'connect-src ' in source:
        source = replace_once(source, 'connect-src ', "connect-src 'self' ")
    else:
        source = replace_once(source, "default-src 'none';", "default-src 'none'; connect-src 'self';")
    # Split along explicit source markers. Only the tiny journal and launcher
    # need to be live when the user opens an existing 2D project.
    start = source.index("const $=k=>document.getElementById('sl-'+k),dialog=")
    original = source[source.rindex('<script>',0,start)+8:source.index('</script>',start)]
    module = original
    launcher = (HERE/'site_cad.js').read_text('utf8')
    for key in ('catalogue', 'launcher'):
        chunk = module.split('// '+key+':start\n')[1].split('// '+key+':end')[0]
        module = replace_once(module, chunk, '')
        launcher = replace_once(launcher, '/*'+key+'*/', chunk)
    module = replace_once(module, ";(()=>{\n'use strict'", 'export default function init({store,seenDates,catalogue}){')
    module = replace_once(module, 'catalogue()\n})()\n', 'return {start,restoreSolid}\n}\n')
    module = replace_once(module, "async function loadThree(){",
                          'function loadThree(){return initThree().catch(e=>{loadView=null;throw e})}\n'
                          'async function initThree(){')
    module = replace_once(module, "  const raw=atob(document.getElementById('cad-'+name).textContent)\n"
                          "  const packed=Uint8Array.from(raw,s=>s.charCodeAt(0))",
                          "  const packed=await window.pocketPart('cad-'+name)")
    source = replace_once(source, original, launcher)
    add('cad-ui', gzip.compress(module.encode(), mtime=0))
    start = source.index('[{"level":12,')
    rows, end = json.JSONDecoder().raw_decode(source, start)
    require([r['level'] for r in rows]==[12,20,32,48], 'Review replay levels')
    add('replay', gzip.compress(json.dumps(rows[1:],separators=(',',':')).encode(),mtime=0))
    source = source[:start]+json.dumps(rows[:1],separators=(',',':'))+source[end:]
    source = replace_once(source, '</head>', """<style>
.part-progress{display:flex;align-items:center;gap:8px;flex-wrap:wrap;font:600 13px/1.5 system-ui;
padding:10px 12px;background:#103841;color:white;border-radius:8px}
.cad-loading{border:0;border-radius:12px;max-width:92vw}
.cad-loading::backdrop{background:#11343f55}
.cad-loading>button{min-height:44px;width:100%;margin-top:6px}
.part-progress button{min-height:42px;padding:6px 12px}
</style></head>""")
    add('studio', gzip.compress(source.encode(),compresslevel=9,mtime=0))
    return manifest


def landing(full, manifest, site):
    """No solver, drafts, or workstation sessions on the first request."""
    trial = full.decode()
    guide = (HERE/'pocket.html').read_text('utf8')
    guide = guide[:guide.index('<script>')] + guide[guide.index('<div class="mast">'):]
    guide = replace_once(guide, 'href="../"', 'href="./viewer/index.html"')
    if not site:
        guide = replace_once(guide, '此页不连接工作站。', '此页不连接工作站，未开启第三方访问统计。')
    guide = replace_once(guide, '<button id="trial-wire"',
                         '<button id="load-replay">20 / 32 / 48 →</button><button id="trial-wire"')
    # Bind immediately after the buttons, before the manifest arrives on slow links.
    guide = replace_once(guide, '<small class="compat">', '''<div id="load-note" hidden>
<span id="lite-status" role="status"></span> <button id="lite-retry" hidden>重试</button>
<button id="lite-refresh" hidden>刷新首页</button>
</div><script>
for(const id of ['trial-create','trial-plate'])document.getElementById(id).onclick=()=>{
  window.pocketPending ||= id
  document.getElementById('load-note').hidden=false
  document.getElementById('lite-status').textContent='正在准备 · Preparing…'
}
</script><!--launch--><small class="compat">''')
    guide += '''<section id="my-studies"><h2>我的工程</h2>
<div id="draft-counts" aria-live="polite"></div>
<button id="load-my-studies">打开工程列表</button>
<a class="launch" href="./pocket/index.html" download="CAE-Pocket.html">下载离线版</a>
<p>加载工作台后可恢复本机草稿。</p></section>'''
    # Use the actual coarsest field, with the full set one click away.
    start = trial.index('[{"level":12,')
    first = json.JSONDecoder().raw_decode(trial[start:])[0][0]
    replay = (HERE/'pocket.js').read_text('utf8').replace('__OFFSET_FIELDS__',
             json.dumps([first], separators=(',',':')))
    if site:
        guide = replace_once(guide, './pocket/index.html', './pocket/offline.html')
    loader = (HERE/'pocket_loader.js').read_text('utf8').replace('__ASSETS__',
             json.dumps(manifest, separators=(',',':')))
    language = inline('pocket_lang.js', {k:v for k,v in translations().items()
                      if k in guide+loader or k in ('手机有限元仿真','节点','三角形','单元值','单元','双孔板网格等级')})
    guide = replace_once(guide, '<!--launch-->', '<script>'+loader+'</script>')
    css = (HERE/'pocket_lang.css').read_text('utf8')
    home = ('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'self'; img-src data: blob:; worker-src blob:; script-src 'self' blob: 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer"><title>CAE Pocket · 手机有限元仿真</title>
<meta name="description" content="在浏览器中建模、划分网格并运行有限元仿真。">
<link rel="canonical" href="https://caepocket.cn/">
<style>*{box-sizing:border-box}body,h1,h2,h3,p{margin:0}body{font:14px/1.52 "Segoe UI",system-ui,sans-serif}
button{font-family:inherit}#projects [hidden]{display:none!important}#my-studies{padding-top:10px}
#load-note{position:fixed;z-index:3;bottom:max(16px,env(safe-area-inset-bottom));left:50%;transform:translateX(-50%);
width:max-content;max-width:94vw;background:#103841;color:white;padding:10px 14px;border-radius:10px;text-align:center;font-variant-numeric:tabular-nums}
#trial #load-note button{color:white;padding:5px 10px}
#trial #load-note button:hover{color:#103841}
#my-studies{color:#103841;border-top:1px solid #c6d8d8}
#my-studies h2{font-size:24px;margin:10px 0}
#my-studies p{margin:12px 0;color:#42616b}
#my-studies button,#my-studies a{display:inline-block;font:600 15px/1.4 system-ui;color:#006f60;border:1px solid #b7d2cd;
border-radius:9px;padding:12px;margin-right:6px;background:white;text-decoration:none;cursor:pointer}
#my-studies button{background:#006f60;color:white}
#draft-counts div{margin:12px 0;padding:12px 14px;border-radius:10px;background:#fff;overflow-wrap:anywhere}''' + css + '</style>' + ROUTE +
        '</head><body><main id="projects">' + guide + '</main><script>' + language +
        '</script><script>' + replay + '</script></body></html>')
    return standalone_metrics(home, site, home=True).encode()


def layout(project, site=None):
    """Derive from the verified, analytics-free build. No local app files."""
    check_site(project)
    trial = (project / 'pocket/index.html').read_text('utf8')
    require('umami' not in trial and 'trial-privacy' not in trial, 'Metrics belong to the project site only')
    trial = replace_once(trial, '</head>', f'<link rel="canonical" href="{DOMAIN}"></head>')
    files = {'.nojekyll': b''}
    trial = replace_once(trial, '<a href="../">预计算回放</a>',
                         '<a href="../viewer/index.html">预计算回放</a>')
    private = replace_once(trial, '<small>仅限公开算例。此页不连接工作站。', '<small>仅限公开算例。此页不连接工作站，未开启第三方访问统计。')
    unpack(private.encode())
    if site:
        files['pocket/offline.html'] = private.encode()
    full = standalone_metrics(trial if site else private, site).encode()
    files['pocket/index.html'] = full
    manifest = split_studio(full, files)
    files['index.html'] = landing(full, manifest, site)
    for source in project.iterdir():
        if source.name == 'pocket':
            continue
        data = source.read_bytes()
        if source.name == 'index.html':
            view = replace_once(data.decode(), f'href="{URL}"', 'href="../index.html"')
            view = replace_once(view, f'content="{PROJECT}"', f'content="{DOMAIN}viewer/"')
            data = view.encode()
        files['viewer/' + source.name] = data
    return files


def verify(dest, files):
    require(dest.is_dir() and not dest.is_symlink(), 'Expected site directory')
    actual = set()
    for item in dest.rglob('*'):
        require(not item.is_symlink(), 'No links in public site')
        name = item.relative_to(dest).as_posix()
        if item.is_dir():
            require(name in ('viewer','pocket'), 'Unexpected directory')
            continue
        require(name in files and item.is_file() and item.read_bytes() == files[name],
                'Extra or modified site file: ' + name)
        actual.add(name)
    require(actual == set(files), 'Missing site assets')


def archive(path, files, check):
    if not check:
        with ZipFile(path, 'x') as out:
            for name in sorted(files):
                out.writestr(ZipInfo(name), files[name], compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as bundle:
        require(sorted(bundle.namelist()) == sorted(files), 'Unexpected archive layout')
        require(all(bundle.read(k) == body for k,body in files.items()), 'Archive mismatch')
    print(sha256(path.read_bytes()).hexdigest(), path.name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, default=DEFAULT)
    cli.add_argument('--archive', type=Path, help='Optional ZIP outside the site tree')
    cli.add_argument('--check', action='store_true', help='Compare existing output against a clean build')
    cli.add_argument('--umami-id', type=public_id, help='Optional caepocket.cn public website UUID')
    args = cli.parse_args()
    if args.archive and (args.out.resolve() in args.archive.resolve().parents or
                         args.archive.resolve() == args.out.resolve() or args.archive.is_symlink()):
        cli.error('Keep the archive outside the site and do not use a symlink')
    if not args.check and (args.out.exists() or (args.archive and args.archive.exists())):
        cli.error('Choose unused paths or use --check')
    with TemporaryDirectory() as tmp:
        project = Path(tmp) / 'project'
        stage(project)
        files = layout(project, args.umami_id)
    if not args.check:
        args.out.mkdir(parents=True, exist_ok=False)
        for name, data in files.items():
            path = args.out / name
            path.parent.mkdir(exist_ok=True)
            with path.open('xb') as out:
                out.write(data)
    verify(args.out, files)
    if args.archive:
        archive(args.archive, files, args.check)
    print('POCKET_DOMAIN_OK', len(files), 'files,', sum(map(len,files.values())), 'bytes')


if __name__ == '__main__':
    main()
