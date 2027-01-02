"""Interactive workstation-only mesh preparation. No Standard submit or job approval."""
from pathlib import Path
import math
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
if __name__ == '__main__':
    sys.path.insert(1, str(BASE))
from bare18 import Parts, prepare, generate, ready, filehash, key
from edge_review14 import validate
from sol101 import require


def local(text, folder=False):
    p = Path(text.strip().strip('"'))
    require(p.is_absolute() and not str(p).startswith(('\\', '//')) and
            not any(c in str(p) for c in '%!&|<>^()') and '..' not in p.parts and
            (p.is_dir() if folder else p.is_file()), 'Choose an existing absolute local path')
    require(not any(x.is_symlink() or getattr(x, 'is_junction', lambda: False)()
                    for x in (p, *p.parents)) and p.resolve(strict=True) == p, 'No linked paths')
    return p


def confirm(token):
    print('SHA256', token)
    value = input('核对来源和本次范围，输入摘要末八位继续，回车取消 / Last 8 to confirm: ')
    require(value.strip() == token[-8:], 'Cancelled / 已取消')


def describe(session):
    session.check()
    print('零网格 / Bare', session.manifest['bare'])
    for i, p in enumerate(session.inv['parts'], 1):
        print('P%d'%i, p['name'], 'seed mm', p['seed'], 'sections', p['sections'],
              'layups', p['layups'], 'nodes/elements', session.inv['counts'][i-1])
    for obj in session.inv['instances']:
        print(obj['name'], '→ P%d'%(obj['part']+1))


def new_copy(folder, exe, sample):
    require(not any(folder.iterdir()), 'Choose a new empty folder')
    radius = None
    if sample:
        example = HERE/'cae_example26.py'
        print('创建独立底板 + 立柱示例，使用 CAE 许可 / Create plate and post with CAE')
        token = filehash(example)
        confirm(token)
        work = folder/'example'
        work.mkdir()
        script = work/'example.py'
        script.write_bytes(example.read_bytes())
        require(filehash(script) == token, 'Sample changed')
        with (work/'create.log').open('xb') as log:
            subprocess.run([str(exe),'cae','noGUI=example.py'], cwd=work,
                           stdout=log,stderr=log,timeout=400,check=True)
        src = work/'Bracket.cae'
        folder = folder/'library'
        folder.mkdir()
    else:
        src = local(input('已核查的有网格副本 / Trusted meshed .cae: '))
        require(src.suffix.lower()=='.cae' and 0<src.stat().st_size<=80000000, 'Invalid CAE')
        value = input('球选半径 mm，无球选留空 / RP radius if needed: ').strip()
        if value:
            radius = float(value)
            require(math.isfinite(radius) and 0<radius<1e6, 'Invalid radius')
    print('仅去网格副本 / Prepare only', src, '→', folder, 'RP mm', radius)
    fingerprint = filehash(src)
    confirm(fingerprint)
    require(filehash(src)==fingerprint, 'Source changed')
    session = prepare(folder, src, exe, radius)
    require(filehash(src)==filehash(session.root/'reference/trusted.cae')==fingerprint, 'Source drift')
    describe(session)
    print('打开 abaqus.cmd，选自己的目录，允许副本编辑 / Use this library:', folder)
    print('手机申请整体划分后重新打开 mesh.cmd 选 3 / Request on phone, then choose 3')


def review(folder, exe, edge):
    session = Parts(folder)
    describe(session)
    request = session.request()
    print('核对手机绑定、来源、全部部件和属性 / Check device and scope', request)
    if not edge:
        if (session.root/'receipt.json').exists():
            print('已有网格 / Already generated', ready(session).pose)
            return
        require(not (folder/'native09').exists(), 'Inspect previous attempt first')
        token = key(request)
        print('整体划分 / Generate global mesh', folder)
        confirm(token)
        fresh = Parts(folder)
        require(fresh.rev == session.rev, 'Registration changed')
        print(generate(fresh, exe, token))
        print('手机取回整体网格 / Load global mesh on phone')
    else:
        copy = ready(session)
        req, pick = validate(copy)
        token = key(req)
        print('局部重划 / Refine', pick['part'], pick['ends'], 'mm', pick['length'],
              len(pick['ids']), '→', req['count'])
        confirm(token)
        require(Parts(folder).rev==session.rev, 'Registration changed')
        subprocess.run([sys.executable, '-B', str(HERE/'edge_review14.py'), str(folder/'native09'),
                        '--approve', token, '--cae', str(exe)], check=True)
        print('手机核对并选择网格 / Review and choose mesh on phone')


def main():
    print('CAE Pocket  |  零网格 / Native mesh   ·   Abaqus/CAE 2022')
    print('仅前处理，不提交求解 / Preprocessing only. See BARE18.md')
    print('1  从示例开始 / Create sample + library\n2  登记已有装配副本 / Prepare own copy')
    print('3  复核整体划分 / Review global mesh\n4  复核直梁加密 / Review local refinement')
    mode = input('选择 / Select: ').strip()
    require(mode in ('1','2','3','4'), 'Cancelled')
    exe = local(input('本机可信启动器 / Trusted abq2022.bat: '))
    require(exe.name.lower()=='abq2022.bat', 'Expected abq2022.bat')
    label = '新建空目录 / Empty folder' if mode in ('1','2') else '手机所用模型库 / Library'
    folder = local(input(label+' (ASCII): '), True)
    require(str(folder).isascii() and not folder.is_relative_to(BASE) and
            folder not in (folder.parent,Path.home()), 'Separate local ASCII directory required')
    if mode in ('1','2'):
        new_copy(folder, exe, mode=='1')
    else:
        review(folder, exe, mode=='4')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('未完成 / Stopped:', type(exc).__name__, str(exc))
        print('先检查目录及日志，勿重复执行 / Check files and logs before retry.')
        sys.exit(1)
