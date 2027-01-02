"""Paired page adapter in-process. No solve, intercepted submissions."""
import tempfile
from types import SimpleNamespace
from pathlib import Path
from playwright.sync_api import sync_playwright
from general import Project
from orbit_geometry import sample

HERE=Path(__file__).parent
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    root=Path(tmp)
    (root/'Orbit.orbit').write_bytes(sample())
    proj=Project(SimpleNamespace(engines=dict(abaqus=Path('abq2022.bat')),jobs={}),root)
    b=pw.chromium.launch(channel='msedge')
    for w,h in [(360,812),(844,390),(1340,840)]:
        p=b.new_page(viewport=dict(width=w,height=h),has_touch=True)
        p.set_default_timeout(4000)
        p.route('**/*',lambda r:r.fulfill(content_type='text/html',body='<dialog id="desk" open style="width:min(94vw,480px);max-height:88dvh;overflow:auto;box-sizing:border-box"></dialog>'))
        p.goto('https://pocket.invalid')
        p.expose_function('layout',lambda s,a,src:proj.page('qa',dict(op='survey',source=src,geometry=proj.geometry)))
        for name in ('assembly','general'):
            p.add_script_tag(path=HERE/'android'/(name+'.js'))
        p.evaluate("""h=>{window.start=()=>generalPane(desk,z=>z,h,()=>start(),layout,(s,key)=>window.proof={s,key});start()}""",dict(geometry=proj.geometry,draft=proj.draft))
        def clicks(*names):
            for n in names:
                p.get_by_text(n,exact=True).first.tap()
        clicks('导入几何 · Orbit.orbit','TRUSS','截面','壳层 +10%','斜杆 +10%','网格','轴向 4 段')
        p.get_by_text('96 节点').first.wait_for()
        clicks('约束')
        p.get_by_text('阻止提交').first.wait_for()
        clicks('差异')
        p.get_by_text('禁止提交').first.wait_for()
        assert not p.get_by_text('申请副本求解').count()
        clicks('约束','固定安装点')
        p.get_by_text('安装参考点固定').first.wait_for()
        clicks('返回任务','导入几何 · Orbit.orbit','差异','申请副本求解')
        r=p.evaluate('proof')
        assert r['s']['edits']==dict(skin=1.1,brace=1.65,root='support',seed=2)
        assert proj.candidate(r['s'])[2]['copy']==r['key']
        print('PASS',w,h)
        p.close()
    b.close()
