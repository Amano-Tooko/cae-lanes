"""Drawer, canvas and boundary editing in touch Chrome. No workstation or camera needed."""
import argparse
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright

from browser_device import SHIM, desktop

OUT = desktop.OUT.parent / 'canvas-qa'


def drag(p, x, y, dx, cancel=False):
    dev = p.context.new_cdp_session(p)
    try:
        for i in range(7):
            dev.send('Input.dispatchTouchEvent', dict(
                type='touchStart' if not i else 'touchMove',
                touchPoints=[dict(x=x+dx*i/6, y=y)]))
            p.wait_for_timeout(35)
        dev.send('Input.dispatchTouchEvent',
                 dict(type='touchCancel' if cancel else 'touchEnd',touchPoints=[]))
    finally:
        dev.detach()


def exercise(browser, width, lang, data):
    p = browser.new_page(viewport=dict(width=width, height=800),
                         is_mobile=True, has_touch=True, locale='zh-CN')
    p.set_default_timeout(4000)
    s = p.locator
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.route('**/*', lambda r: r.fulfill(body=data, content_type='text/html; charset=utf-8')
            if r.request.url.startswith('https://app.test/') else r.abort())
    p.add_init_script(SHIM+"""
    window.tries=[]
    Device.projectEdge=active=>window.handle=active
    Device.pair=(id,code)=>{tries.push(code);receiveNative(id,403,'{}')}
    """)

    def tap(q):
        s(q).first.tap()

    def shot(label):
        p.wait_for_timeout(260)
        p.screenshot(path=OUT/f'{label}-{lang}-{width}.png',animations='disabled')
        assert not errors,errors
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        for panel in s('#pk-drawer[open], .pk-views:visible, .sl-camera:visible').all():
            assert panel.evaluate('n=>n.scrollWidth<=n.clientWidth+1'),(label,panel)

    def back():
        assert p.evaluate('phoneBack()')
        expect(s('#pk-drawer')).to_be_hidden()

    try:
        p.goto('https://app.test/?lang='+lang)
        expect(s('#create')).to_be_visible()
        p.wait_for_function('window.handle===true')
        drag(p, 9, 340, 148, True)
        expect(s('#pk-drawer')).to_be_hidden()
        drag(p, 9, 340, 148)
        expect(s('#pk-drawer')).to_be_visible()
        p.wait_for_function('window.handle===false')
        shot('drawer')
        drag(p, 260, 679, -195)
        expect(s('#pk-drawer')).to_be_hidden()
        p.wait_for_function('window.handle===true')
        tap('header .pk-link')
        s('#pairPort').fill('65536')
        s('#code').fill('000000000000')
        tap('#connect')
        assert p.evaluate('tries.length')==0
        s('#code').fill('14831-000000000001')
        expect(s('#pairPort')).to_have_value('14831')
        expect(s('#code')).to_have_value('000000000001')
        p.evaluate("pairScanned('14832-000000000002')")
        expect(s('#pairPort')).to_have_value('14832')
        expect(s('#code')).to_have_value('000000000002')
        assert p.evaluate('tries.length')==0
        back()
        p.evaluate("pairScanned('14833-000000000003')")
        expect(s('#code')).to_have_value('')
        tap('[data-route=station]')
        if width<761:
            # Approximate a narrowed WebView with a soft keyboard, then rotate.
            p.set_viewport_size(dict(width=width,height=383))
            s('#code').focus()
            s('#code').fill('000000000005')
            s('#connect').scroll_into_view_if_needed()
            expect(s('#connect')).to_be_in_viewport()
            p.set_viewport_size(dict(width=800,height=width))
            expect(s('#code')).to_have_value('000000000005')
            s('#connect').scroll_into_view_if_needed()
            expect(s('#connect')).to_be_in_viewport()
            p.set_viewport_size(dict(width=width,height=800))
        s('#pairPort').fill('14834')
        s('#code').fill('000000000004')
        tap('#connect')
        expect(s('#code')).to_have_value('')
        expect(s('#connect')).to_be_enabled()
        assert p.evaluate('tries')==['14834-000000000004']
        expect(s('#disconnect')).to_be_hidden()
        tap('.pk-close')
        tap('main>header .pk-theme')
        tap('#station > summary')
        expect(s('#code')).to_have_value('')
        shot('dark')
        p.touchscreen.tap(width-5,210)
        expect(s('#pk-drawer')).to_be_hidden()
        # Inject just the public device list, no transport credentials or real network.
        p.evaluate("""() => {
          Device.computers=()=>JSON.stringify({items:[{id:'e'.repeat(64),name:'Pocket Lab · 1234abcd'}]})
          window.picks=[]
          Device.connectPC=(id,pin,only)=>{picks.push([pin,only]);receiveNative(id,0,'')}
        }""")
        tap('header .pk-link')
        expect(s('#code')).to_be_hidden()
        expect(s('#knownPC b')).to_have_text('可信电脑' if lang=='zh' else 'Trusted computers')
        assert s('#knownPC').evaluate("n=>getComputedStyle(n).backgroundColor==='rgba(0, 0, 0, 0)'")
        expect(s('#pathAuto')).to_contain_text('点对点' if lang=='zh' else 'Peer-to-peer')
        p.evaluate("""() => {
          const original=Device.computers
          Device.computers=()=>JSON.stringify({...JSON.parse(original()),active:'Pocket Lab',via:'p2p'})
          document.dispatchEvent(new Event('pc-route'))
          Device.computers=original
        }""")
        expect(s('#pathStatus')).to_have_text('点对点 · P2P' if lang=='zh' else 'Peer-to-peer · P2P')
        shot('mapped')
        p.evaluate("document.dispatchEvent(new Event('pc-route'))")
        tap('#relayPC')
        expect(s('#pathAuto')).to_contain_text('重新选择电脑' if lang=='zh' else 'Reselect a computer')
        tap('#remembered button')
        expect(s('#morePC')).to_be_enabled()
        assert p.evaluate('picks')==[['e'*64,True]]
        shot('trusted')
        tap('#morePC')
        expect(s('#code')).to_be_visible()
        p.evaluate("pairScanned('CAE2:Lab · 1234abcd')")
        expect(s('#candidatePC')).to_contain_text('Lab · 1234abcd')
        expect(s('#pairPort')).to_be_hidden()
        shot('confirm')
        back()
        p.evaluate("delete Device.computers")
        tap('main>header .pk-theme')
        tap('#create')
        p.wait_for_function('window.handle===false')
        tap('[data-tool=box]')
        tap('#fx-apply')
        tap('#fx-ids')
        expect(s('#fx-ids')).to_have_attribute('aria-pressed','false')
        tap('#fx-pan')
        expect(s('#fx-pan')).to_have_attribute('aria-pressed','true')
        box=s('#fx-board').bounding_box()
        def geometry():
            return p.evaluate("""JSON.stringify(JSON.parse(Device.readDomain()),
                (key,value)=>key==='view'?undefined:value)""")
        stored=geometry()
        assert stored
        before=s('#fx-board').screenshot()
        drag(p,box['x']+12,box['y']+box['height']/2,106)
        expect(s('#pk-drawer')).to_be_hidden()
        assert before!=s('#fx-board').screenshot()
        ruler=s('#fx-ruler').inner_html()
        tap('#fx-plus')
        assert ruler!=s('#fx-ruler').inner_html()
        tap('#fx-fit')
        expect(s('#fx-pan')).to_have_attribute('aria-pressed','false')
        tap('#fx-ids')
        assert stored==geometry()
        stored=p.evaluate('Device.readDomain()')
        shot('editor')
        tap('.pk-views .pk-full')
        expect(s('.fx-inspector')).to_be_hidden()
        tap('.pk-views .pk-link')
        expect(s('#pk-drawer')).to_be_visible()
        back()
        expect(s('.fx-inspector')).to_be_hidden()
        back()
        expect(s('.fx-inspector')).to_be_visible()
        assert stored==p.evaluate('Device.readDomain()')
        tap('#fx-exit')
        tap('[data-route=samples]')
        tap('.pk-samples button:nth-of-type(6)')
        tap('[data-page=bound]')
        box=s('#fx-board').bounding_box()
        scale=min((box['width']-80)/120,(box['height']-88)/40)
        p.touchscreen.tap(box['x']+box['width']/2+60*scale,box['y']+box['height']/2)
        expect(s('#fx-related button')).to_have_count(1)
        shot('edge')
        tap('#fx-related button')
        expect(s('#fx-lo')).to_have_value('20')
        expect(s('#fx-hi')).to_have_value('65')
        tap('.pk-views .pk-link')
        p.keyboard.press('Escape')
        expect(s('#fx-hi')).to_have_value('65')
        expect(s('#fx-bcs article')).to_have_count(3)
        tap('[data-page=grid]')
        tap('#fx-run')
        expect(s('#fx-output')).to_be_visible(timeout=20000)
        s('#fx-board').tap()
        expect(s('#fx-gate')).to_contain_text('未收敛' if lang=='zh' else 'not converged')
        shot('probe')
        tap('#fx-exit')
        tap('[data-route=samples]')
        tap('.pk-samples button:nth-of-type(2)')
        expect(s('#sv-run')).to_be_visible(timeout=15000)
        if width<761:
            tap('.pk-solid-grip')
            expect(s('#solidLab')).to_have_attribute('data-dock','mini')
            tap('.pk-solid-grip')
        assert not p.evaluate('window.handle')
        tap('.sl-camera .pk-full')
        expect(s('#sl-study')).to_be_hidden()
        tap('.sl-camera .pk-link')
        expect(s('#pk-drawer')).to_be_visible()
        back()
        back()
        tap('#sv-run')
        expect(s('#sv-summary')).to_contain_text('0.003',timeout=30000)
        shot('bar')
        print('CANVAS_OK',lang,width,'swipe, cancel, pair guards, editor, edge, probe, 3D',flush=True)
    except Exception:
        p.screenshot(path=OUT/'failed.png',animations='disabled')
        print(errors,flush=True)
        raise
    finally:
        p.close()


def web(browser,offline):
    p=browser.new_page(viewport=dict(width=360,height=800),is_mobile=True,has_touch=True)
    p.set_default_timeout(4500)
    s=p.locator
    try:
        for lang in ('en','zh'):
            p.goto(offline.resolve().as_uri()+'?lang='+lang+'#trial-create')
            s('.pk-views .pk-link').tap()
            expect(s('#pk-drawer ol')).to_be_visible()
            expect(s('#pk-drawer h2')).to_have_text('Workstation guide' if lang=='en' else '连接指南')
            expect(s('#pk-drawer input')).to_have_count(0)
            p.screenshot(path=OUT/f'web-{lang}.png',animations='disabled')
            p.keyboard.press('Escape')
            expect(s('#workstation ol')).to_have_count(1)
            expect(s('#fx-board')).to_be_visible()
        print('WEB_GUIDE_OK',flush=True)
    finally:
        p.close()


if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--offline',type=Path,required=True)
    offline=args.parse_args().offline
    OUT.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw, ZipFile(desktop.OUT/'android/CAE-Pocket-beta.apk') as apk:
        browser=pw.chromium.launch(channel='chrome')
        data=apk.read('assets/index.html')
        for w,language in ((360,'zh'),(393,'en'),(1366,'zh')):
            exercise(browser,w,language,data)
        web(browser,offline)
        browser.close()
