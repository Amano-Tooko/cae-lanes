"""Real STEP, browser and loopback server. Synthetic plate only, no live inbox or Quest."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect
from build123d import Box, Cylinder, export_step
from build import OUT
from desktop import server, state, watch, mark_read, check
from model_return import deliver, asset, catalog


def rejects(f):
    try:
        f()
    except (ValueError, KeyError, FileNotFoundError):
        return
    raise AssertionError('expected rejection')


def test(root,app):
    target='http://'+app.host
    part=root/'test.step'
    export_step(Box(120,80,8)-Cylinder(7,20),str(part))
    ticket=uuid4().hex
    worker=threading.Thread(target=watch,args=(root,ticket,2),daemon=True)
    worker.start()
    for _ in range(100):
        if state(root)['phase']=='waiting':
            break
        time.sleep(.02)
    assert state(root)['ticket']==ticket
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        p=browser.new_page(viewport={'width':1280,'height':810},locale='zh-CN')
        p.set_default_timeout(6000)
        errors,requests=[],[]
        p.on('pageerror',lambda exc:errors.append(str(exc)))
        def route(r):
            url=r.request.url
            requests.append(url)
            if url.startswith(target+'/'):
                r.continue_()
            else:
                errors.append(url[:32])
                r.abort()
        p.route('**/*',route)
        p.goto(target+'/')
        p.locator('#home [data-go=a]').click()
        a=p.frame_locator('#editor-a')
        board=a.locator('canvas')
        def draw():
            a.locator('[data-tool=pen]').click()
            b=board.bounding_box()
            x,y=b['x']+.31*b['width'],b['y']+.30*b['height']
            p.mouse.move(x,y)
            p.mouse.down()
            p.mouse.move(x+102,y+76,steps=15)
            p.mouse.up()
        def draft():
            return board.evaluate('()=>canvasABC.getDraft()')
        board.wait_for()
        draw()
        saved=draft()
        p.locator('#toCodex').click()
        p.get_by_text('确认提交',exact=True).click()
        p.get_by_text('继续画图',exact=True).click()
        worker.join(4)
        assert not worker.is_alive()
        rejects(lambda:deliver(root,ticket,part,'model',''))
        check(root/ticket)
        mark_read(root,ticket)
        draw()
        changed=draft()
        assert saved!=changed
        bad=root/'bad.step'
        bad.write_bytes(b'ISO-10303-21;')
        rejects(lambda:deliver(root,ticket,bad,'bad',''))
        assert not catalog(root)
        data=deliver(root,ticket,part,'开孔板','通过真实 STEP 回读')
        rev=data['revision']
        assert data['mm']==[120,80,8] and data['section']
        assert asset(root,'a',rev,'step')==part.read_bytes()
        rejects(lambda:asset(root,'b',rev,'step'))
        rejects(lambda:asset(root,'a','incorrect','mesh'))
        rejects(lambda:asset(root,'a',rev,'../ready.json'))
        assert p.request.get(target+'/result/a/step').status==404
        assert p.request.get(target+'/result/a/draft').status==404
        assert p.request.get(target+'/view/desktop.py').status==404
        p.locator('#returnBar').wait_for(timeout=9500)
        assert p.locator('#toCodex').inner_text()=='模型已返回'
        assert not p.locator('#returned').is_visible() and draft()==changed
        assert not any('/view/' in url for url in requests)
        print('Verified read required, invalid input rejected, live notice, no editor replacement or eager WebGL')
        def click(name):
            p.locator('[data-result='+name+']').click()
        c=p.locator('#sceneBox canvas[data-drawn=true]')
        click('pair')
        c.wait_for()
        assert '草图已改' in p.locator('.partHeading span').inner_text()
        assert '120 × 80 × 8' in p.locator('#measures').inner_text()
        first=c.screenshot()
        r=c.bounding_box()
        x,y=r['x']+.48*r['width'], r['y']+.6*r['height']
        p.mouse.move(x,y)
        p.mouse.down()
        p.mouse.move(x+80,y+35,steps=7)
        p.mouse.up()
        turned=c.screenshot()
        assert turned!=first
        p.mouse.wheel(0,-180)
        p.wait_for_timeout(200)
        assert c.screenshot()!=turned
        for name in ('top','focus','cut','iso'):
            p.locator('[data-camera='+name+']').click()
            expect(c).to_have_attribute('data-view',name)
        with p.expect_download() as info:
            p.locator('#getStep').click()
        assert info.value.path().read_bytes()==part.read_bytes()
        click('model')
        assert not p.locator('.submitted').is_visible()
        click('edit')
        assert draft()==changed
        a.locator('#undo').click()
        assert draft()==saved
        for i in range(4):
            click('pair')
            c.wait_for()
            assert not p.locator('#loadSubmitted').is_visible()
            p.locator('#studio [data-go=b]').click()
            assert not p.locator('#returnBar').is_visible()
            assert not c.count()
            p.locator('#studio [data-go=a]').click()
            assert draft()==saved
        print('Rotate, zoom, views, exact STEP bytes, undo and four editor/model switches OK')
        p.reload()
        p.locator('[data-returned=a]').click()
        c.wait_for()
        assert p.locator('#toCodex').inner_text()=='模型已返回'
        assert draft()==saved
        p.set_viewport_size({'width':360,'height':760})
        assert p.locator('#studio').evaluate('el=>el.scrollWidth<=el.clientWidth')
        click('edit')
        draw()
        changed=draft()
        assert changed!=saved
        click('pair')
        p.locator('#loadSubmitted').click()
        p.locator('#sheet').get_by_text('取消',exact=True).click()
        assert draft()==changed
        click('pair')
        p.locator('#loadSubmitted').click()
        p.locator('#sheet').get_by_text('确定替换',exact=True).click()
        assert draft()==saved
        tab=browser.new_page(viewport={'width':390,'height':800})
        tab.goto(target+'/#model-a')
        tab.locator('#sceneBox canvas[data-drawn=true]').wait_for(timeout=6000)
        tab.locator('#loadSubmitted').click()
        assert tab.frame_locator('#editor-a').locator('canvas').evaluate('()=>canvasABC.getDraft()')==saved
        tab.close()
        broken=root/ticket/rev/'part.step'
        broken.write_bytes(b'damaged')
        rejects(lambda:asset(root,'a',rev,'step'))
        rejects(lambda:asset(root,'../a',rev,'step'))
        print('Reload, 360 px, restore confirmation, fresh profile and corruption checks OK')
        assert not errors,errors
        browser.close()


if __name__=='__main__':
    with TemporaryDirectory(dir=OUT) as tmp, server(Path(tmp).resolve()) as app:
        thread=threading.Thread(target=app.serve_forever,daemon=True)
        thread.start()
        try:
            test(Path(tmp).resolve(),app)
        finally:
            app.shutdown()
            thread.join()
    print('MODEL_RETURN_OK')
