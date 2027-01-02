"""Browser harness, live layout, intercepted request (no solver)."""
import tempfile
from types import SimpleNamespace
from pathlib import Path
from playwright.sync_api import sync_playwright
from general import Project
from general_examples import make
from assembly_cases import example

HERE=Path(__file__).parent
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    root=Path(tmp)/'parts'
    make(root)
    proj=Project(SimpleNamespace(engines=dict(abaqus=Path('abq2022.bat')),jobs={}),root)
    b=pw.chromium.launch(channel='msedge')
    for w,h in [(360,812),(844,390),(1340,840)]:
        p=b.new_page(viewport=dict(width=w,height=h),has_touch=True)
        p.set_default_timeout(4500)
        p.route('**/*',lambda route:route.fulfill(content_type='text/html',body='<dialog id="desk" open style="width:min(94vw,480px);max-height:88dvh;overflow:auto;box-sizing:border-box"></dialog>'))
        p.goto('https://pocket.invalid')
        p.expose_function('layout',lambda s,align=None:proj.layout(dict(op='layout',state=s,align=align,geometry=proj.geometry)))
        for name in ('assembly','general'):
            p.add_script_tag(path=HERE/'android'/(name+'.js'))
        p.evaluate("""h=>{window.start=()=>generalPane(desk,z=>z,h,()=>start(),layout,(s,key)=>window.proof={s,key});start()}""",dict(geometry=proj.geometry,draft=proj.draft))
        def clicks(*names):
            for n in names:
                p.get_by_text(n,exact=True).first.tap()
        clicks('+ Bridge.inp','定位','复制实例','删除实例','属性','E × 0.5','返回任务','条件',
               'A I1:Z-','写入条件','位移','1 mm','写入条件','检查')
        p.get_by_text('contradictory values').first.tap()
        assert not p.get_by_text('核对后申请求解').count()
        clicks('删除冲突条件 #2','条件','连接','A → I2','A I2:Z-','B · I2:ALL','B → I1','B I1:Z+',
               'Tie','写入条件','载荷 / 支承','A I2:Z+','总力','+1000 N','写入条件','检查','输入关键字预览','核对后申请求解')
        e=example(proj)
        e['items'][1]['props']['E']=100000
        assert p.evaluate('window.proof.s')==e
        clicks('定位','绕零件原点旋转','检查')
        p.get_by_text('reference invalid').first.wait_for()
        assert not p.get_by_text('核对后申请求解').count()
        if w==360:
            p.evaluate('localStorage.clear();start()')
            clicks('+ Prism.step','定位','复制实例','B · I1:ALL','B → I2','B I2:X-','A · I1:ALL','A I1:X+','平面贴合')
            p.wait_for_function('''() => {const x=JSON.parse(localStorage.getItem(Object.keys(localStorage)[0]))
                return Math.abs(x.s.items[1].pose[0]-20)<1e-8}''')
            clicks('条件','A I1:X-','写入条件','连接','A → I2','A I2:X-','B · I2:X-','B → I1','B I1:X+','Tie','写入条件',
                   '载荷 / 支承','A I2:X+','面压')
            p.locator('input[type=number]').first.fill('-10')
            clicks('写入条件','检查','核对后申请求解')
            result=p.evaluate('window.proof.s')
            assert result['rows'][-1]['value']==-10
            clicks('属性')
            p.locator('input[type=number]').last.fill('3')
            clicks('应用本区','检查')
            p.get_by_text('reference invalid').first.wait_for()
            assert not p.get_by_text('核对后申请求解').count()
        p.close()
        print(w,h,'OK')
    b.close()
