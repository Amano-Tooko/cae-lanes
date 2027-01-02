"""UI / PC layout integration. Local Chromium with isolated storage; no solver."""
from pathlib import Path
import tempfile
import json
from zipfile import ZipFile
from types import SimpleNamespace
from playwright.sync_api import sync_playwright
from general import Project,inspect
from general_examples import make

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]/'build'
apk=OUT/'abc/android/CAE-Pocket-beta.apk'


def test(b,project,out,w,h):
    p=b.new_page(viewport=dict(width=w,height=h),has_touch=True)
    p.set_default_timeout(5000)
    p.route('**/*',lambda r:r.fulfill(content_type='text/html',body='<meta name="viewport" content="width=device-width"><dialog id="mscDesk" open></dialog>'))
    p.goto('https://pocket.invalid')
    p.expose_function('layout',lambda s,align=None:project.layout(dict(op='layout',geometry=project.geometry,state=s,align=align)))
    for name in ('workbench.css','android/phone.css'):
        p.add_style_tag(path=HERE/name)
    p.add_style_tag(content='*{box-sizing:border-box;}body{margin:0} button{min-height:38px} .primary{background:#006968;color:white}')
    package=ZipFile(apk).read('assets/index.html').decode() if apk.exists() else None
    for name in ('assembly','general'):
        code=(HERE/'android'/(name+'.js')).read_text(encoding='utf8')
        if package:assert code.strip() in package, 'rebuild APK'
        p.add_script_tag(content=code)
    p.evaluate("""h=>{window.start=()=>generalPane(mscDesk,(z,e)=>e,h,()=>start(),layout,(settings,key)=>window.proof={settings,key});start()}""",
               dict(geometry=project.geometry,draft=project.draft))
    def tap(*args):
        for label in args:
            p.get_by_text(label,exact=True).first.tap()
    def fill(label,value):
        p.get_by_label(label,exact=True).fill(str(value))
    def menu(label,v):
        p.locator('select[aria-label="'+label+'"]').select_option(str(v))
    def shot(tag):
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
        p.screenshot(path=out/f'{w}-{tag}.png')
    tap('+ Wing.inp','Assign')
    fill('Density kg/m³',7800)
    tap('Materials · New / reuse')
    p.get_by_placeholder('Material name').fill('Linear test')
    tap('Save material')
    fill('E MPa',70000)
    tap('Linear test','Apply region')
    menu('Section','SET_WEB')
    fill('Shell t',2)
    tap('Apply region','BC','Steps','+ Static','+ Static')
    fill('Step name','Reversal')
    fill('Initial increment 1/n · n (1–20)',6)
    tap('Apply','Loads / BC')
    menu('Region A','I1:SET_SUPPORT')
    tap('Add','Gravity')
    menu('Region A','I1:ALL')
    fill('Instance or element set · mm/s²',-9810)
    menu('Step',3)
    tap('Add','Steps','↑ Earlier')
    p.get_by_text('2 · Reversal',exact=True).wait_for()
    shot('ordered')
    tap('Loads / BC','Moment')
    menu('Region A','I1:SET_END')
    fill('Moment · N·mm',80)
    menu('Step',1)
    tap('Add','Edit #3')
    fill('Moment · N·mm',25)
    tap('Update references','Disable','Enable','Jobs','BC','Check','Keyword preview','Request reviewed solve')
    proof=p.evaluate('window.proof')
    s=proof['settings']
    assert s['stepInfo'][1]==dict(name='Reversal',increments=6)
    assert s['items'][0]['props']['E']==200000 and s['items'][0]['overrides']['SET_WEB']['t']==2
    assert [(i['step'],i['value']) for i in s['rows']]==[(0,0),(2,-9810),(1,25)]
    _,v,result=inspect(project.catalog,s)
    assert v['inp']==proof['key'] and abs(result[2][1][2]+720*7800e-12*9810)<1e-10
    assert b'GRAV' in result[0] and b'*Cload' in result[0]
    (out/'wing-preview.inp').write_bytes(result[0])
    (out/'wing.json').write_text(json.dumps(proof),encoding='utf8')
    tap('BC','Steps','2 · Reversal')
    p.once('dialog',lambda d:d.accept())
    tap('Delete step','Check','Request reviewed solve')
    s=p.evaluate('window.proof.settings')
    assert s['steps']==2 and [x['type'] for x in s['rows']]==['fix','moment']
    tap('BC','Remove #2','Links','Kinematic')
    menu('Region A','I1:ALL')
    tap('UR1','UR3','Add','View 3D')
    p.get_by_text('Edit #2',exact=True).wait_for()
    shot('link')
    tap('Collapse','Check')
    p.get_by_text('boundary on eliminated DOF',exact=False).first.wait_for()
    assert not p.get_by_text('Request reviewed solve').count()
    p.close()
    print(w,h,'steps / material / gravity / moment / RP conflict OK',flush=True)


if __name__=='__main__':
    out=OUT/'general16-browser'
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as td,sync_playwright() as pw:
        folder=Path(td)/'parts'
        make(folder)
        project=Project(SimpleNamespace(engines=dict(abaqus=Path('abq2022.bat')),jobs={}),folder)
        b=pw.chromium.launch(channel='msedge')
        for w,h in [(360,812),(844,390),(1340,840)]:test(b,project,out,w,h)
        b.close()
