"""Offline Android WebView presentation check with a simulated Device in touch Chrome."""
from zipfile import ZipFile
from playwright.sync_api import sync_playwright, expect
from browser_device import SHIM, desktop

OUT = desktop.OUT.parent/'ui-qa'

def test(browser,width,height):
    p=browser.new_page(viewport=dict(width=width,height=height), is_mobile=True,
                       has_touch=True, locale='zh-CN',color_scheme='light')
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    # Mirror the persistent native domain file across a WebView navigation.
    p.add_init_script(SHIM+"""
    Device.storeDomain=data=>{sessionStorage.setItem('domain',data);return true}
    Device.readDomain=()=>sessionStorage.getItem('domain')||''
    """)
    with ZipFile(desktop.OUT/'android/CAE-Pocket-beta.apk') as z:
        data=z.read('assets/index.html')
    p.route('https://app.test/**',lambda r:r.fulfill(body=data,content_type='text/html; charset=utf-8'))
    p.set_default_timeout(3500)
    s=p.locator
    def tap(q):
        s(q).first.tap()
    def shot(label):
        p.wait_for_timeout(330)
        p.screenshot(path=OUT/f'{label}-{width}.png')
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        for box in s('#free2[open],#free2[open] .fx-space,#free2[open] .fx-inspector,#projects:visible').all():
            assert box.evaluate('n=>n.scrollWidth<=n.clientWidth+1'),(label,box)
        assert not errors, errors
    try:
        p.goto('https://app.test/?lang=zh')
        p.context.set_offline(True)
        shot('home')
        expect(s('#questHub')).to_be_hidden()
        tap('#create')
        shot('blank')
        if width<761:
            handle=s('.pk-grip')
            board=s('#fx-board')
            before=board.bounding_box()['height']
            tap('.pk-grip')
            expect(s('#free2')).to_have_attribute('data-dock','mini')
            assert board.bounding_box()['height']>before
            tap('.pk-grip')
            def drag(dy,cancel=False):
                box=handle.bounding_box()
                dev=p.context.new_cdp_session(p)
                for kind,offset in [('touchStart',0),('touchMove',dy/2),('touchMove',dy),('touchCancel' if cancel else 'touchEnd',None)]:
                    pts=[] if offset is None else [dict(x=box['x']+box['width']/2,y=box['y']+16+offset)]
                    dev.send('Input.dispatchTouchEvent',dict(type=kind,touchPoints=pts))
                    p.wait_for_timeout(60)
                dev.detach()
            drag(-150,True)
            assert abs(before-board.bounding_box()['height'])<2
            drag(-164)
            expect(s('#free2')).to_have_attribute('data-dock','large')
            assert board.bounding_box()['height']<before
            shot('expanded')
            drag(round(height*.45))
            expect(s('#free2')).to_have_attribute('data-dock','mini')
            tap('.pk-grip')
            expect(s('#fx-selection')).to_contain_text('0 顶点')
        tap('[data-tool=box]')
        tap('#fx-apply')
        expect(s('#fx-selection')).to_contain_text('4 顶点')
        tap('#fx-undo')
        expect(s('#fx-selection')).to_contain_text('0 顶点')
        tap('#fx-redo')
        expect(s('#fx-selection')).to_contain_text('4 顶点')
        tap('#fx-exit')
        expect(s('#domainList .profile-thumb')).to_have_count(1)
        tap('[data-route=samples]')
        shot('examples')
        tap('.pk-samples button:nth-of-type(6)')
        tap('[data-page=bound]')
        shot('boundary')
        box=s('#fx-board').bounding_box()
        scale=min((box['width']-80)/120,(box['height']-88)/40)
        if width<761:
            tap('.pk-grip')
            box=s('#fx-board').bounding_box()
            scale=min((box['width']-80)/120,(box['height']-88)/40)
        p.touchscreen.tap(box['x']+box['width']/2,box['y']+box['height']/2+20*scale)
        expect(s('#fx-targets')).to_contain_text('已选')
        expect(s('#free2')).to_have_attribute('data-dock','normal')
        shot('selected')
        tap('#fx-clear')
        tap('.fx-title .pk-theme')
        shot('dark')
        tap('[data-page=grid]')
        tap('#fx-levels button:nth-of-type(3)')
        tap('#fx-generate')
        expect(s('#fx-counts')).to_contain_text('440 节点')
        shot('mesh')
        tap('#fx-run')
        expect(s('#fx-output')).to_be_visible(timeout=20000)
        expect(s('#fx-report')).to_contain_text('网格未收敛')
        expect(s('#fx-report')).to_contain_text('仅诊断')
        tap('#fx-export')
        assert p.evaluate("saved.results.length===4 && !saved.review.mesh && Math.abs(saved.results[3].reaction[0]+360)<1e-5")
        shot('result')
        tap('.fx-title .locale-btn')
        shot('result-en')
        expect(s('#fx-report')).to_contain_text('not converged')
        if width<761:
            p.set_viewport_size(dict(width=height,height=width))
            shot('landscape')
            p.set_viewport_size(dict(width=width,height=height))
        p.reload()
        expect(s('html')).to_have_attribute('data-theme','dark')
        expect(s('#fx-output')).to_be_visible(timeout=20000)
        tap('.fx-title .pk-theme')
        tap('#fx-exit')
        tap('[data-route=home]')
        shot('records')
        tap('[data-route=tasks]')
        shot('tasks')
        tap('.pk-local .pk-entry:nth-of-type(2)')
        expect(s('#fx-output')).to_be_visible(timeout=20000)
        tap('#fx-exit')
        tap('[data-route=samples]')
        tap('.pk-samples .pk-entry')
        tap('#workspace')
        tap('#plateFolder summary')
        # A driver tap would scroll to the button and mask a fixed tab covering it.
        p.wait_for_function("""() => {
            const b=document.querySelector('#list article button')
            if (!b) return false
            const r=b.getBoundingClientRect()
            return r.height>0 && r.bottom<=document.querySelector('.pk-nav').getBoundingClientRect().top
              && b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }""")
        shot('resume-list')
        box=s('#list article button').first.bounding_box()
        p.touchscreen.tap(box['x']+box['width']/2,box['y']+box['height']/2)
        expect(s('body')).to_have_attribute('data-tab','design')
        assert not errors,errors
        print('WORKBENCH_OK',width,height,'blank, resume, browse, select, mesh, diagnostic, export, reopen',flush=True)
    except Exception:
        print('ERROR',errors)
        shot('error')
        raise
    finally:
        p.close()

if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',headless=True)
        for w,h in [(393,852),(360,800),(820,1040),(1366,820)]:
            test(b,w,h)
        b.close()
