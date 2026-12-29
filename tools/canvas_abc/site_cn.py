"""Build a separate Pocket-first static site. No access to DNS or hosting APIs."""
import argparse
from base64 import b64encode
import gzip
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_release import ROOT, URL, check_site, require, unpack
from pages import stage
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
    require(text.count(old) == 1, 'Review template hook: ' + old)
    return text.replace(old, new, 1)


def landing(full, packed):
    """No solver, drafts, or workstation sessions on the first request."""
    trial = full.decode()
    guide = (HERE/'pocket.html').read_text('utf8')
    guide = guide[:guide.index('<script>')] + guide[guide.index('<div class="mast">'):]
    guide = replace_once(guide, 'href="../"', 'href="./viewer/index.html"')
    guide = replace_once(guide, '此页不连接工作站。', '此页不连接工作站，未开启第三方访问统计。')
    guide = replace_once(guide, '<button id="trial-wire"',
                         '<button id="load-replay">20 / 32 / 48 →</button><button id="trial-wire"')
    guide = replace_once(guide, '<small class="compat">', '''<div id="load-note" hidden>
<span id="lite-status" role="status"></span> <button id="lite-retry" hidden>重试</button>
<button id="lite-refresh" hidden>刷新首页</button>
</div><!--launch--><small class="compat">''')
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
    loader = (HERE/'pocket_loader.js').read_text('utf8').replace('__SHA256__',
             b64encode(sha256(full).digest()).decode()).replace(
             '__BYTES__', str(len(full))).replace('__COMPRESSED__', str(len(packed)))
    language = inline('pocket_lang.js', {k:v for k,v in translations().items()
                      if k in guide+loader or k in ('手机有限元仿真','节点','三角形','单元值','单元','双孔板网格等级')})
    guide = replace_once(guide, '<!--launch-->', '<script>'+loader+'</script>')
    css = (HERE/'pocket_lang.css').read_text('utf8')
    return ('''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'self'; img-src data: blob:; worker-src blob:; script-src 'self' blob: 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<meta name="referrer" content="no-referrer"><title>CAE Pocket · 手机有限元仿真</title>
<meta name="description" content="在浏览器中建模、划分网格并运行有限元仿真。">
<link rel="canonical" href="https://caepocket.cn/">
<style>*{box-sizing:border-box}body,h1,h2,h3,p{margin:0}body{font:14px/1.52 "Segoe UI",system-ui,sans-serif}
button{font-family:inherit}#projects [hidden]{display:none!important}#my-studies{padding-top:10px}
#load-note{position:fixed;z-index:3;bottom:16px;left:50%;transform:translateX(-50%);max-width:94%;background:#103841;color:white;padding:10px 18px;border-radius:10px}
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
        '</script><script>' + replay + '</script></body></html>').encode()


def layout(project):
    """Derive from the verified, analytics-free build. No local app files."""
    check_site(project)
    trial = (project / 'pocket/index.html').read_text('utf8')
    require('umami' not in trial and 'trial-privacy' not in trial, 'Metrics belong to the project site only')
    trial = replace_once(trial, '</head>', f'<link rel="canonical" href="{DOMAIN}"></head>')
    trial = replace_once(trial, '此页不连接工作站。', '此页不连接工作站，未开启第三方访问统计。')
    files = {'.nojekyll': b''}
    full = replace_once(trial, '<a href="../">预计算回放</a>',
                        '<a href="../viewer/index.html">预计算回放</a>').encode()
    unpack(full)
    files['pocket/index.html'] = full
    # A data file, not Content-Encoding. Decompress on the client, then verify the full HTML.
    packed = gzip.compress(full, compresslevel=9, mtime=0)
    files['pocket/studio.bin'] = packed
    files['index.html'] = landing(full, packed)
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
    args = cli.parse_args()
    if args.archive and (args.out.resolve() in args.archive.resolve().parents or
                         args.archive.resolve() == args.out.resolve() or args.archive.is_symlink()):
        cli.error('Keep the archive outside the site and do not use a symlink')
    if not args.check and (args.out.exists() or (args.archive and args.archive.exists())):
        cli.error('Choose unused paths or use --check')
    with TemporaryDirectory() as tmp:
        project = Path(tmp) / 'project'
        stage(project)
        files = layout(project)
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
