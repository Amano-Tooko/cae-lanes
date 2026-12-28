"""Chrome offline interactions from a blank full-domain project and exported fields."""
from pathlib import Path
import json
from playwright.sync_api import sync_playwright, expect

OUT = Path(__file__).resolve().parents[3] / 'build/abc/free'
OUT.mkdir(exist_ok=True)
URL = (OUT.parent / 'fem' / '开孔板离线.html').as_uri()


def test(browser, width, height):
    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=width < 1000, has_touch=True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('request', lambda r: errors.append(r.url) if r.url.startswith('http') else None)
    page.context.set_offline(True)
    page.set_default_timeout(4500)
    page.goto(URL)

    def el(s):
        return page.locator('#fx-'+s)

    def tap(s):
        el(s).tap()

    def tab(s):
        page.locator('[data-page='+s+']').tap()

    def tool(s):
        page.locator('[data-tool='+s+']').tap()

    def pos(x,y):
        b=el('board').bounding_box()
        k=min((b['width']-80)/120,(b['height']-88)/40)
        return (b['x']+b['width']/2+(x-60)*k,b['y']+b['height']/2+(20-y)*k)

    def touch(x,y):
        page.touchscreen.tap(*pos(x,y))

    def snap(name):
        page.screenshot(path=OUT/f'{name}-{width}.png')
        assert page.locator('#free2').evaluate('(d)=>d.scrollWidth<=d.clientWidth+1')

    def solve():
        tap('run')
        expect(el('output')).to_be_visible()

    def export(name):
        with page.expect_download() as download:
            tap('export')
        path=OUT/f'{name}-{width}.json'
        download.value.save_as(path)
        return json.loads(path.read_bytes())

    home=page.locator('#create')
    expect(home).to_be_visible()
    expect(page.locator('#bar')).to_be_hidden()
    expect(page.locator('#newPlate')).to_be_hidden()
    assert page.evaluate("localStorage.getItem('cae/plate/v1/offline')") is None
    home.tap()
    expect(el('selection')).to_contain_text('0 顶点 / 0 孔')
    if width==393:
        tool('box')
        tap('apply')
        tap('exit')
        card=page.locator('#domainList article').first
        card.locator('summary').tap()
        card.locator('input').fill('保留原图')
        card.locator('details button').tap()
        expect(card.locator('b')).to_have_text('保留原图')
        home.tap()
        expect(el('selection')).to_contain_text('0 顶点 / 0 孔')
        tab('bound')
        expect(el('bcs article')).to_have_count(0)
        tab('result')
        expect(el('history article')).to_have_count(0)
        tap('exit')
        page.reload()
        expect(page.locator('#domainList article')).to_have_count(2)
        assert page.evaluate("localStorage.getItem('cae/plate/v1/offline')") is None
        page.locator('#domainList article').filter(has_text='保留原图').locator('.openDomain').tap()
        expect(el('selection')).to_contain_text('4 顶点 / 0 孔')
        tap('exit')
        home.tap()
        print('BLANK_HOME_OK distinct models, no implicit plate, rename and reopen',flush=True)
    tool('box')
    tap('apply')
    tab('bound')
    touch(0,20)
    tap('put')
    tap('points')
    touch(0,0)
    el('kind').select_option('uy')
    tap('put')
    tap('edges')
    touch(120,20)
    el('kind').select_option('traction')
    el('values button').first.tap()
    expect(el('a')).to_have_value('-10')
    el('values button').first.tap()
    expect(el('a')).to_have_value('10')
    tap('put')
    tap('audit')
    expect(el('tips')).to_contain_text('800')
    snap('bound')
    tab('grid')
    tap('generate')
    expect(el('counts')).to_contain_text('96 三角形')
    solve()
    expect(el('report')).to_contain_text('网格收敛')
    expect(el('report')).to_contain_text('0.006')
    snap('strip')
    page.reload()
    expect(el('output')).to_be_visible()
    assert export('plate')['review']['mesh']
    tab('sketch')
    for x,y,r in [(42,14,6),(78,27,4)]:
        tool('hole')
        for k,n in [('x',x),('y',y),('r',r)]:
            el(k).fill(str(n))
        tap('apply')
    tab('result')
    expect(el('output')).to_be_hidden()
    expect(el('history')).to_contain_text('历史')
    tab('bound')
    el('bcs article:last-child button:first-child').tap()
    el('lo').fill('20')
    el('hi').fill('65')
    tap('put')
    tap('audit')
    expect(el('tips')).to_contain_text('-6120')
    snap('partial')
    tab('grid')
    solve()
    expect(el('report')).to_contain_text('网格未收敛')
    data=export('offset')
    assert data['model']['holes']==[[42,14,6],[78,27,4]]
    assert abs(data['results'][-1]['reaction'][0]+360)<1e-5
    snap('offset')
    touch(28,18)
    expect(el('probe')).to_contain_text('Mises')
    tap('motion')
    page.wait_for_timeout(400)
    tap('motion')
    assert float(el('scale').input_value())>0
    el('field').select_option(index=0)
    snap('probe')
    tab('grid')
    tap('spot')
    touch(42,14)
    el('levels button:last-child').tap()
    snap('refine')
    solve()
    newer=export('zone')
    assert newer['results'][-1]['X']!=data['results'][-1]['X']
    tab('grid')
    el('t').fill('4')
    tab('result')
    expect(el('output')).to_be_hidden()
    tab('sketch')
    tap('undo')
    tap('redo')
    el('chat summary').tap()
    el('request').fill('板厚改为 2 mm，孔向右移一点')
    tap('parse')
    expect(el('patches')).to_contain_text('整句未应用')
    el('request').fill('板厚改为 2 mm，H0孔径改为 10 mm')
    tap('parse')
    el('patches button').tap()
    expect(el('tips')).to_contain_text('逐项')
    for c in el('patches input').all():
        c.check()
    el('patches button').tap()
    tab('grid')
    expect(el('t')).to_have_value('2')
    el('E').fill('210GPa')
    tap('run')
    expect(el('tips')).to_contain_text('无效')
    tab('sketch')
    tap('new')
    tool('box')
    tap('apply')
    touch(120,20)
    el('s').fill('12')
    tap('apply')
    tap('check')
    expect(el('tips')).to_contain_text('轮廓有效')
    tab('grid')
    tap('run')
    expect(el('tips')).to_contain_text('欠约束')
    tab('sketch')
    tap('new')
    for x,y in [(0,0),(120,40),(120,0),(0,40)]:
        touch(x,y)
    tap('close')
    expect(el('tips')).to_contain_text('自交')
    if width==393:
        tap('new')
        for x,y in [(0,0),(120,0),(120,40),(0,40)]:
            touch(x,y)
        tap('close')
        expect(el('tips')).to_contain_text('有效')
        tool('hole')
        touch(40,20)
        tab('bound')
        touch(0,20)
        touch(60,0)
        expect(el('targets')).to_contain_text('E3、E0')
        el('kind').select_option('fix')
        tap('put')
        touch(45,20)
        expect(el('targets')).to_contain_text('H0')
        el('kind').select_option('pressure')
        tap('put')
        tap('audit')
        expect(el('tips')).to_contain_text('映射有效')
        tab('grid')
        solve()
        assert export('wall')['review']['checks']
        tab('sketch')
        touch(120,20)
        tap('delete')
        tap('close')
        expect(el('tips')).to_contain_text('重新选择')
        tab('grid')
        tap('run')
        expect(el('tips')).to_contain_text('重新选择')
        tab('sketch')
        tap('new')
        tool('ink')
        cdp=page.context.new_cdp_session(page)
        def gesture(event,*points):
            # A zero-duration CDP drag is a fling and Chromium suppresses the next tap.
            if event=='touchEnd':
                page.wait_for_timeout(230)
            cdp.send('Input.dispatchTouchEvent',dict(type=event,
                touchPoints=[dict(id=i,x=x,y=y) for i,(x,y) in enumerate(points)]))
            page.wait_for_timeout(90)
        x,y=pos(30,20)
        gesture('touchStart',(x,y))
        gesture('touchMove',(x,y+20))
        gesture('touchCancel')
        gesture('touchStart',(x,y),(x+100,y))
        gesture('touchMove',(x-20,y),(x+120,y))
        gesture('touchEnd')
        page.wait_for_timeout(180)
        assert el('undo').is_disabled()
        gesture('touchStart',(x,y))
        gesture('touchMove',(x,y+40))
        gesture('touchEnd')
        expect(el('undo')).to_be_enabled()
        tap('undo')
        tap('redo')
        tap('new')
        tool('box')
        tap('apply')
        tool('hole')
        touch(40,20)
        gesture('touchStart',pos(40,20))
        gesture('touchMove',pos(50,20))
        gesture('touchEnd')
        expect(el('x')).to_have_value('50')
        tap('undo')
        touch(40,20)
        expect(el('x')).to_have_value('40')
        page.set_viewport_size({'width':844,'height':393})
        tab('grid')
        tap('generate')
        expect(el('counts')).to_contain_text('三角形')
        snap('landscape')
        page.set_viewport_size({'width':393,'height':844})
        cdp.detach()
    tap('exit')
    expect(page.locator('#free2')).to_be_hidden()
    assert not errors, errors
    page.close()
    print('DOMAIN_OFFLINE_OK',width,height,flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        for w,h in [(360,800),(393,844),(820,1040),(1366,820)]:
            test(b,w,h)
        b.close()
