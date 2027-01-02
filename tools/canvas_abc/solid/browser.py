"""Run with a local Chrome installation, Playwright, build123d, Gmsh and CalculiX."""
import json
from http.client import HTTPConnection
import math
from pathlib import Path
import sys
import threading
import uuid

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop
from free.cad_test import fixture

OUT = desktop.OUT / 'solid'
PAGE = desktop.OUT / 'cad04' / 'CAE工程台.html'


def auth(srv):
    for extra,expected,body in [
        ({'X-Canvas-Session':'invalid'},403,{}),
        ({'Origin':'http://other.invalid'},403,{}),
        ({'Host':'other.invalid'},403,{}),
        ({'X-CAE-Phone':'bad','X-Canvas-Session':'bad'},403,{}),
        ({},422,{'action':'start','command':'no','path':'no'}),
        ({'Content-Length':'480001'},413,None)
    ]:
        conn=HTTPConnection('127.0.0.1',srv.server_port,timeout=5)
        headers={'Origin':'http://'+srv.host,'X-Canvas-Session':srv.token,'Content-Type':'application/json'}
        conn.request('POST','/solid-job',json.dumps(body) if body is not None else None,{**headers,**extra})
        res=conn.getresponse()
        assert res.status==expected and not res.getheader('Access-Control-Allow-Origin')
        res.read()
        conn.close()
    assert not (srv.root/'solid').exists()
    print('SOLID_AUTH_OK',flush=True)


def recheck(data):
    steps=data['levels']
    rates=[(math.dist(a['tip'],b['tip'])/math.hypot(*b['tip']),abs(a['energy']/b['energy']-1))
           for a,b in zip(steps,steps[1:])]
    for pair,original in zip(rates,data['assessment']['changes']):
        assert math.dist(pair,original)<1e-12
    numerical=all(max(pair)<=.02 for pair in rates) and all(r['strain']<=.01 for r in steps)
    finer=all(len(a['T'])<len(b['T']) for a,b in zip(steps,steps[1:]))
    assert data['assessment']['ok']==(numerical and finer)
    return max(map(max,rates))


def verify(browser, width, height, step, srv=None):
    app = browser.new_page(viewport={'width': width, 'height': height},
                           has_touch=True, is_mobile=width < 1000)
    errors = []
    calls = []
    app.on('pageerror', lambda e: errors.append(str(e)[:200]))
    app.set_default_timeout(8000)
    if not srv:
        app.context.set_offline(True)
        app.on('request', lambda r: errors.append('network') if r.url.startswith('http') else None)
    else:
        app.on('request', lambda r: calls.append(r.post_data_json) if r.url.endswith('/solid-job') else None)
    app.goto('http://' + srv.host + '/solid' if srv else PAGE.as_uri())

    def elem(name):
        return app.locator('#' + name)

    def tap(name):
        elem(name).tap()

    def snap(name):
        app.wait_for_timeout(230)
        assert elem('solidLab').evaluate('d=>d.scrollWidth<=d.clientWidth+1')
        app.screenshot(path=OUT/f'{name}-{width}.png')

    def export(name):
        with app.expect_download() as event:
            tap('sv-export')
        path = OUT/f'{name}-{width}.json'
        event.value.save_as(path)
        return json.loads(path.read_bytes())

    def solution():
        try:
            expect(elem('sv-results')).to_be_visible(timeout=40000)
        except AssertionError:
            print('SOLID_WAIT',elem('sv-status').inner_text(),[c.get('action') for c in calls],errors,flush=True)
            raise
        expect(elem('sv-summary')).to_contain_text('平衡与能量检查通过')

    def open_first():
        app.reload()
        expect(elem('cadFolder')).to_be_visible()
        elem('cadFolder').locator('summary').tap()
        elem('cadList').locator('button').first.tap()
        expect(elem('sl-sim')).to_be_enabled()
        tap('sl-sim')

    def faces():
        for key, direction in [('rest', '−X'), ('end', '+X')]:
            control = elem('sv-' + key)
            options = control.locator('option').all_text_contents()
            control.select_option(label=next(label for label in options if direction in label))

    tap('sv-example')
    expect(elem('sv-status')).to_contain_text('理论')
    if srv:
        elem('sv-engine').select_option('ccx')
        elem('sv-refine').check()
    elem('sv-run').evaluate('b=>{b.click();b.click()}')
    if srv:
        app.wait_for_timeout(250)
        assert len([p for p in calls if p['action'] == 'start']) == 1
        tap('sv-stop')
        open_first()
        expect(elem('sv-resume')).to_be_visible()
        tap('sv-resume')
    solution()
    data = export('axial')
    assert data['assessment']['ok']
    assert data['params']['refine'] == bool(srv)
    for r in data['levels']:
        assert abs(r['energy']-3) < 1.e-5 and abs(r['tip'][0]-.003) < 1.e-8
        assert abs(r['reaction'][0]+2000) < 1.e-3
        assert all(abs(v[0]-10) < 1.e-4 and math.hypot(*v[1:]) < 1.e-4 for v in r['S'])
    if srv:
        assert len([p for p in calls if p['action'] == 'start']) == 1
        assert {p.name for p in (srv.root/'solid').iterdir()}=={calls[0]['id'],'project-'+calls[0]['project']+'.json'}
    for i in [0, 1, 2]:
        elem('sv-levels').locator('button').nth(i).tap()
        expect(elem('sv-summary')).to_contain_text(str(len(data['levels'][i]['T']))+' 四面体')
    tap('sv-play')
    expect(elem('sv-play')).to_have_text('暂停')
    app.wait_for_timeout(400)
    assert '×0 ' not in elem('sv-amp').inner_text()
    tap('sv-play')
    tap('sv-cut')
    tap('sl-view')
    expect(elem('sv-probe')).to_contain_text('10 MPa')
    snap('axial')
    tap('sv-edit')
    elem('sv-x').fill('0')
    tap('sv-run')
    expect(elem('sv-status')).to_contain_text('非零')
    expect(elem('sv-export')).to_be_disabled()
    elem('sv-x').fill('2000')
    elem('sv-end').select_option(elem('sv-rest').input_value())
    tap('sv-run')
    expect(elem('sv-status')).to_contain_text('不同')
    faces()
    elem('sv-engine').select_option('wasm')
    tap('sv-run')
    solution()
    tap('sl-sim')
    tap('sl-edit')
    elem('sl-h').fill('12')
    tap('sl-sim')
    expect(elem('sl-msg')).to_contain_text('未应用')
    tap('sl-apply')
    expect(elem('sl-details')).to_contain_text('14400 mm³')
    tap('sl-sim')
    expect(elem('sv-view')).to_be_disabled()
    tap('sl-sim')
    tap('sl-undo')
    expect(elem('sl-details')).to_contain_text('12000 mm³')
    tap('sl-sim')
    expect(elem('sv-view')).to_be_disabled()
    tap('sl-back')
    tap('cadCreate')
    elem('sl-file').set_input_files(step)
    if not elem('cad-occBin').count():
        expect(elem('sl-msg')).to_contain_text('仅导入 STL')
        for field, value in [('l','30'),('w','20'),('h','10')]:
            elem('sl-'+field).fill(value)
        tap('sl-apply')
    expect(elem('sl-details')).to_contain_text('6000 mm³')
    tap('sl-sim')
    faces()
    elem('sv-poisson').fill('0')
    tap('sv-run')
    solution()
    expect(elem('sv-summary')).to_contain_text('0.00075')
    tap('sl-sim')
    tap('sl-top')
    tap('sl-hole')
    tap('sl-view')
    tap('sl-apply')
    expect(elem('sl-details')).to_contain_text('5717.46 mm³')
    with app.expect_download() as event:
        tap('sl-save')
    stl = OUT/f'part-{width}.stl'
    event.value.save_as(stl)
    tap('sl-new')
    elem('sl-file').set_input_files(stl)
    expect(elem('sl-details')).to_contain_text('5717.46 mm³')
    tap('sl-sim')
    faces()
    if srv:
        elem('sv-engine').select_option('both')
    else:
        elem('sv-engine').select_option('ccx')
        tap('sv-run')
        expect(elem('sv-status')).to_contain_text('未连接')
        elem('sv-engine').select_option('wasm')
    tap('sv-run')
    solution()
    data = export('hole-wasm')
    assert data['source']=='wasm' and not data['assessment']['ok']
    expect(elem('sv-status')).to_contain_text('仅诊断')
    open_first()
    solution()
    if srv:
        elem('sv-source').select_option('ccx')
        pc = export('hole-ccx')
        assert pc['source']=='ccx'
        first=recheck(pc)
        recheck(data)
        assert pc['params']==data['params']
        assert len([p for p in calls if p['action']=='start'])==2
        refs={p['id']:p for p in calls if p['action']=='start'}
        assert {p['action'] for p in calls}=={'start','poll','field'}
        for p in calls:
            submitted=refs[p['id']]
            assert all(submitted[k]==p[k] for k in ['project','revision','digest'])
            assert 'params' not in p and ('source' in p)==(p['action']=='start')
        latest=refs[calls[-1]['id']]
        old=dict(id=latest['id'],project=latest['project'],action=calls[-1]['action'],index=calls[-1]['index'],params=json.loads(latest['source']))
        print('GEOMETRY_ONCE',len(json.dumps(old,separators=(',',':')).encode()),
              len(json.dumps(calls[-1],separators=(',',':')).encode()),'B',flush=True)
        for i,r in enumerate(pc['levels']):
            original=srv.root/'solid'/calls[-1]['id']/str(i)/'field.json'
            assert json.loads(original.read_bytes())==r
        tap('sv-edit')
        elem('sv-dense').check()
        tap('sv-run')
        solution()
        elem('sv-source').select_option('ccx')
        expect(elem('sv-levels')).to_contain_text('18')
        dense=export('hole-dense')
        assert [r['level'] for r in dense['levels']]==[8,12,18]
        assert len(dense['levels'][-1]['T'])>len(pc['levels'][-1]['T'])
        worst=recheck(dense)
        print('CCX_REFINEMENT',first,worst,dense['assessment']['ok'],flush=True)
        print('REMOTE_RETURN_OK, one start per job, resume, raw match',srv.root.name,flush=True)
    for i in range(11):
        elem('sv-field').select_option(index=i)
    elem('sv-field').select_option(index=4)
    tap('sv-cut')
    tap('sl-top')
    snap('section')
    tap('sv-cut')
    tap('sl-fit')
    tap('sv-wire')
    snap('mises')
    tap('sl-back')
    assert not errors,errors
    app.close()
    print('SOLID_OK',width,height,'STEP gate, boolean, STL, solve, query, export, invalidation, diagnostic',flush=True)


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    step=fixture()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        for dims in ([] if '--desktop-only' in sys.argv else [(360,800),(820,1040),(1366,820)]):
            verify(b,*dims,step)
        if '--offline' not in sys.argv:
            root=OUT/uuid.uuid4().hex
            root.mkdir()
            with desktop.server(root,solids=True) as app:
                threading.Thread(target=app.serve_forever,daemon=True).start()
                try:
                    auth(app)
                    verify(b,393,844,step,app)
                finally:
                    app.shutdown()
        b.close()
