"""Build a separate Pocket-first static site. No access to DNS or hosting APIs."""
import argparse
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from check_release import ROOT, URL, check_site, require, unpack
from pages import stage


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


def layout(project):
    """Derive from the verified, analytics-free build. No local app files."""
    check_site(project)
    trial = (project / 'pocket/index.html').read_text('utf8')
    require('umami' not in trial and 'trial-privacy' not in trial, 'Metrics belong to the project site only')
    trial = replace_once(trial, '</head>', f'<link rel="canonical" href="{DOMAIN}"></head>')
    trial = replace_once(trial, '此页不连接工作站。', '此页不连接工作站，未开启第三方访问统计。')
    files = {'.nojekyll': b''}
    for path, target in [('index.html', './viewer/index.html'), ('pocket/index.html', '../viewer/index.html')]:
        text = replace_once(trial, '<a href="../">预计算回放</a>',
                            f'<a href="{target}">预计算回放</a>')
        if path == 'index.html':
            text = replace_once(text, '</head>', ROUTE + '</head>')
        files[path] = text.encode()
        unpack(files[path])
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
