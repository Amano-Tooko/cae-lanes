"""Layout and save/restore test for generated geometry. No station or CAE."""
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright
from bare18 import Parts, key

HERE=Path(__file__).resolve().parent


def check(browser,w,h,en):
    p=browser.new_page(viewport=dict(width=w,height=h),has_touch=True)
    p.set_default_timeout(4000)
    p.set_content('<dialog id="mscDesk" open></dialog>')
    for css in ('fem/style.css','android/phone.css'):
        p.add_style_tag(path=HERE/css)
    p.add_script_tag(path=HERE/'android/general.js')
    with TemporaryDirectory() as folder:
        state=Parts.__new__(Parts)
        state.root=Path(folder)
        state.check=lambda:None
        state.inv=dict(counts=[[0,0]]*2,parts=[dict(edges=3,faces=1,seed=9,sections=['cap'],layups=[]),
                        dict(edges=1,faces=0,seed=0,sections=['link'],layups=[])],
                       instances=[dict(part=i,curves=[[[0,0,0],[5,2,2+i]]]) for i in (1,0,0)])
        state.rev=key(state.inv)
        p.expose_function('survey',lambda a,b,q:state.page('device',q))
        p.evaluate("""([id,en])=>{window.openParts=()=>generalPane(mscDesk,(z,e)=>en?e:z,
        {geometry:id,draft:{library:[],errors:[],decks:[],native:{bare:true,id}}},openParts,survey,()=>{throw Error()});openParts()}""",
                   [state.rev,en])
        def tap(en_label,zh_label):
            p.get_by_text(en_label if en else zh_label,exact=True).first.tap()
        def verify():
            assert p.locator('.bare-view header small').is_visible()
            assert p.evaluate("""()=>['.bare-view','.bare-view header','.bare-view article'].every(s=>{
              const n=document.querySelector(s);return n.scrollWidth<=n.clientWidth+1&&n.getBoundingClientRect().bottom<=innerHeight+1})""")
        def enter():tap('Native CAE · start unmeshed','原生几何 · 从零网格开始')
        enter()
        p.locator('.bare-view').wait_for()
        verify()
        tap('Import part 1','导入零件 1')
        p.get_by_text('Import part 2' if en else '导入零件 2',exact=True).wait_for()
        tap('Back','返回')
        enter()
        tap('Import part 2','导入零件 2')
        for n in '123':tap('Restore instance '+n,'恢复实例 '+n)
        for n in '12':tap('Restore sections P'+n,'恢复分区属性 P'+n)
        verify()
        tap('Request global mesh','申请整体划分')
        p.get_by_text('Load global mesh' if en else '取回整体网格',exact=True).wait_for()
        assert state.request()['instances']==[0,1,2]
        verify()
        p.close()
        print(w,h,'EN' if en else 'ZH','OK')


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w,h in [(360,812),(844,390),(1340,840)]:
            for en in [False,True]:check(browser,w,h,en)
        browser.close()
