"""Offline regression for touch closure, the free-domain solve, and 3D geometry."""
import json
import math
import struct
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

OUT = Path(__file__).resolve().parents[3] / 'build/abc/cad04'


def fixture():
    # Only synthetic geometry, no solver export or machine-dependent metadata.
    from build123d import Box, export_step
    step = OUT / 'box.step'
    export_step(Box(30, 20, 10), step)
    return step


def check(browser, width, height, step):
    t = browser.new_page(viewport={'width': width, 'height': height},
                         is_mobile=width < 1000, has_touch=True)
    errors = []
    t.on('pageerror', lambda e: errors.append(str(e)[:200]))
    t.on('request', lambda r: errors.append(r.url[:150]) if r.url.startswith('http') else None)
    t.context.set_offline(True)
    t.set_default_timeout(7000)
    t.goto((OUT/'CAE工程台.html').as_uri())
    cdp = t.context.new_cdp_session(t)
    loc = t.locator

    def tap(item):
        loc('#' + item).tap()

    def snap(name):
        t.wait_for_timeout(110)
        t.screenshot(path=OUT/f'{name}-{width}.png')
        assert loc('dialog[open]').last.evaluate('d=>d.scrollWidth<=d.clientWidth+1')

    def drag(a, b, cancel=False):
        for kind, v in [('touchStart', a), ('touchMove', b),
                        ('touchCancel' if cancel else 'touchEnd', None)]:
            cdp.send('Input.dispatchTouchEvent', dict(type=kind,
                     touchPoints=[] if not v else [dict(id=0, x=v[0], y=v[1])]))
            t.wait_for_timeout(240 if kind == 'touchMove' else 110)

    def pos(x, y):
        b = loc('#fx-board').bounding_box()
        k = min((b['width']-80)/120, (b['height']-88)/60)
        return b['x']+b['width']/2+(x-60)*k, b['y']+b['height']/2+(20-y)*k

    def model():
        return t.evaluate("""()=>{const b=JSON.parse(localStorage.getItem('cae.domain.v1'))
                               return b.items[b.active].m}""")

    def apply(text='已生成三维'):
        tap('sl-apply')
        expect(loc('#sl-msg')).to_contain_text(text)
        assert not errors, errors
        return loc('#sl-details').inner_text()

    def volume():
        return float(loc('#sl-details').inner_text().split(' · ')[1].split()[0])

    tap('create')
    points = [[35, 0], [35, 45], [85, 45], [90, 5]]
    a, b, c, d = [pos(*v) for v in points]
    drag(a, b)
    for v in (c, d):
        t.touchscreen.tap(*v)
    assert model()['pts'] == points and not model()['closed']
    drag(a, d, True)
    assert not model()['closed']
    drag(a, c)
    expect(loc('#fx-tips')).to_contain_text('已有顶点')
    assert model()['pts'] == points
    tap('fx-snap')
    for start, end in [(a, d), (d, a)]:
        drag(start, (end[0]+3, end[1]+3))
        expect(loc('#fx-tips')).to_contain_text('轮廓有效')
        assert model()['closed'] and model()['pts'] == points
        tap('fx-undo')
        assert not model()['closed']
    tap('fx-redo')
    tap('fx-undo')
    t.touchscreen.tap(*d)
    t.touchscreen.tap(*a)
    assert model()['closed'] and model()['pts']==points
    tap('fx-undo')
    t.touchscreen.tap(*a)
    t.touchscreen.tap(*d)
    assert model()['closed'] and model()['pts']==points
    tap('fx-snap')
    for x,y in ((65,30),(50,15)):
        loc('[data-tool=hole]').tap()
        for name,n in [('x',x), ('y',y), ('r',7.0711)]:
            loc('#fx-'+name).fill(str(n))
        tap('fx-apply')
    assert len(model()['holes'])==2
    tap('fx-lift')
    assert '55 × 45 × 2' in apply()
    assert abs(volume() - 2*(2237.5-72*7.0711**2*math.sin(math.pi/36))) < .01
    snap('extrusion')
    tap('sl-back')
    assert model()['pts'] == points
    loc('[data-page=bound]').tap()
    b = loc('#fx-board').bounding_box()
    k = min((b['width']-80)/55, (b['height']-88)/45)
    for y, kind in [(45, 'fix'), (2.5, 'total')]:
        t.touchscreen.tap(b['x']+b['width']/2,b['y']+b['height']/2+(22.5-y)*k)
        loc('#fx-kind').select_option(kind)
        if kind == 'total':
            loc('#fx-a').fill('0')
            loc('#fx-b').fill('500')
        tap('fx-put')
    expect(loc('#fx-a')).to_have_value('0')
    expect(loc('#fx-b')).to_have_value('500')
    assert [b['keys'] for b in model()['bc']]==[['E1'],['E3']]
    loc('[data-page=grid]').tap()
    tap('fx-run')
    expect(loc('#fx-report')).to_contain_text('V0 位移')
    with t.expect_download() as download:
        tap('fx-export')
    path = OUT/f'double-{width}.json'
    download.value.save_as(path)
    data = json.loads(path.read_bytes())
    r = data['results'][-1]
    assert data['model']['watch']==0 and data['review']['checks'] and not data['review']['mesh']
    assert len(r['tri'])==2963 and len(r['X'])==1613
    assert abs(r['energy']-.410590178)<1e-7 and abs(r['reaction'][1]+500)<1e-6
    assert data['review']['changes'][-1]['u'] > .016
    snap('stress')
    t.reload()
    expect(loc('#fx-report')).to_contain_text('V0 位移')
    tap('fx-exit')
    print('TWO_WAY_AND_FIELDS_OK',width,flush=True)

    tap('create')
    loc('[data-tool=box]').tap()
    tap('fx-apply')
    tap('fx-lift')
    loc('#sl-kind').select_option('spin')
    loc('#sl-axis').fill('15')
    apply('跨旋转轴')
    assert loc('#sl-save').is_disabled()
    loc('#sl-axis').fill('0')
    apply()
    assert abs(volume()/(math.pi*120**2*40)-1) < .001
    tap('sl-back')
    tap('fx-exit')
    tap('cadCreate')
    assert '38400 mm³' in apply()
    loc('#sl-tree button').first.tap()
    loc('#sl-height').fill('17')
    assert '54400 mm³' in apply()
    tap('sl-undo')
    expect(loc('#sl-details')).to_contain_text('38400 mm³')
    tap('sl-redo')
    expect(loc('#sl-details')).to_contain_text('54400 mm³')
    for kind,mode in [('cyl','join'),('ball','common'),('cyl','cut')]:
        loc('#sl-kind').select_option(kind)
        loc('#sl-mode').select_option(mode)
        if mode=='join':
            loc('#sl-h').fill('30')
        if mode=='cut':
            loc('#sl-r').fill('3')
            loc('#sl-h').fill('40')
        before = volume()
        apply()
        assert (volume()>before if mode=='join' else 0<volume()<before)
    retained = loc('#sl-details').inner_text()
    loc('#sl-mode').select_option('cut')
    loc('#sl-x').fill('999')
    assert apply('未穿过') == retained
    tap('sl-back')
    t.reload()
    t.evaluate("document.getElementById('cadFolder').open=true")
    loc('#cadList article').first.locator('button').tap()
    expect(loc('#sl-details')).to_have_text(retained)
    loc('#sl-file').set_input_files(step)
    if not loc('#cad-occBin').count():
        expect(loc('#sl-msg')).to_contain_text('仅导入 STL')
        expect(loc('#sl-details')).to_have_text(retained)
        tap('sl-new')
        for key,value in [('l','30'), ('w','20'), ('h','10')]:
            loc('#sl-'+key).fill(value)
        tap('sl-apply')
    expect(loc('#sl-details')).to_contain_text('6000 mm³')
    tap('sl-top')
    tap('sl-hole')
    loc('#sl-view').tap()
    expect(loc('#sl-kind')).to_have_value('hole')
    apply()
    assert abs(volume()-(6000-90*math.pi)) < .3
    tap('sl-edit')
    expect(loc('#sl-kind')).to_have_value('hole')
    loc('#sl-r').fill('4')
    apply()
    assert abs(volume()-(6000-160*math.pi)) < .45
    tap('sl-undo')
    expect(loc('#sl-details')).to_contain_text('5717.46 mm³')
    if width == 393:
        t.set_viewport_size(dict(width=844,height=393))
        snap('landscape')
        t.set_viewport_size(dict(width=393,height=844))
    snap('drilled')
    with t.expect_download() as save:
        tap('sl-save')
    stl=OUT/f'solid-{width}.stl'
    save.value.save_as(stl)
    assert 84+50*struct.unpack_from('<I',stl.read_bytes(),80)[0] == stl.stat().st_size
    tap('sl-new')
    loc('#sl-file').set_input_files(stl)
    expect(loc('#sl-details')).to_contain_text('5717.46 mm³')
    tap('sl-new')
    loc('#sl-file').set_input_files(dict(name='cae-solid.stl (1)',mimeType='application/octet-stream',
                                         buffer=stl.read_bytes()))
    expect(loc('#sl-details')).to_contain_text('5717.46 mm³')
    loc('#sl-file').set_input_files(dict(name='cae-solid.stl.exe',mimeType='application/octet-stream',
                                         buffer=stl.read_bytes()))
    expect(loc('#sl-msg')).to_contain_text('请选择' if loc('#cad-occBin').count() else '仅导入 STL')
    assert volume()==5717.46
    loc('#sl-file').set_input_files(dict(name='truncated.stl', mimeType='model/stl',
                                         buffer=stl.read_bytes()[:-1]))
    expect(loc('#sl-msg')).to_contain_text('原模型已保留')
    assert volume()==5717.46
    loc('#sl-file').set_input_files(dict(name='open.stl',mimeType='model/stl',buffer=(
        b'solid open\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 1 0 0\n'
        b'vertex 0 1 0\nendloop\nendfacet\nendsolid open\n')))
    expect(loc('#sl-msg')).to_contain_text('仅供查看')
    assert loc('#sl-hole').is_disabled() and loc('#sl-apply').is_disabled()
    tap('sl-back')
    cdp.detach()
    t.close()
    assert not errors,errors
    print('OFFLINE_CAD_OK',width,height,flush=True)


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        sample=fixture()
        for dims in [(393,844),(360,800),(820,1040),(1366,820)]:
            check(browser,*dims,sample)
        browser.close()
