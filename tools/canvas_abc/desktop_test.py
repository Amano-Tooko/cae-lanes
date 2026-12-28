"""Exercise explicit desktop submissions with a temporary local receiver, no agent."""
import base64
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
from uuid import uuid4

from playwright.sync_api import sync_playwright

from desktop import OUT, PAGE, check, mark_read, server, state, watch


def run(root, app):
    target = 'http://'+app.host
    folder=OUT/'desktop'
    folder.mkdir(exist_ok=True)
    assert b'/submit' not in PAGE.read_bytes()
    headers = {'Origin': target, 'X-Canvas-Session': app.token, 'Content-Type':'application/json'}

    def probe(path, status, body=None, **change):
        conn = HTTPConnection('127.0.0.1',app.server_port,timeout=5)
        conn.request('GET' if body is None else 'POST',path,
                     None if body is None else json.dumps(body),headers={**headers,**change})
        reply=conn.getresponse()
        assert reply.status==status, (path,reply.status,status)
        assert not reply.getheader('Access-Control-Allow-Origin')
        reply.read()
        conn.close()

    probe('/state',404,**{'X-Canvas-Session':'wrong'})
    probe('/',403,Host='other.invalid')
    probe('/draft.json',404)
    probe('/../../tools',404)
    probe('/submit',403,{},Origin='http://other.invalid')
    probe('/submit',403,{},**{'X-Canvas-Session':'wrong'})
    probe('/submit',400,{})
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='chrome')
        p=browser.new_page(viewport={'width':1360,'height':830},locale='zh-CN')
        p.set_default_timeout(4000)
        errors, attempts=[],[]
        p.on('pageerror',lambda err:errors.append(str(err)))
        def allowed(route):
            req=route.request
            if req.method=='POST':
                attempts.append(req.post_data_json)
            if not req.url.startswith(target+'/'):
                errors.append(req.url[:36])
                route.abort()
            else:
                route.continue_()
        p.route('**/*',allowed)
        p.goto(target+'/')
        p.locator('#home [data-go=a]').click()
        p.locator('#toCodex').click()
        p.get_by_text('当前没有接收任务',exact=False).wait_for()
        p.locator('#dismiss').click()
        for i,mode in enumerate('abc'):
            ticket=uuid4().hex
            t=threading.Thread(target=watch,args=(root,ticket,1),daemon=True)
            t.start()
            for _ in range(80):
                if state(root)['phase']=='waiting':
                    break
                time.sleep(.02)
            assert state(root)==dict(phase='waiting',ticket=ticket)
            if i:
                p.locator('#studio [data-go='+mode+']').click()
            p.locator('#toCodex').click()
            p.get_by_text('当前画布是空的',exact=False).wait_for()
            p.locator('#dismiss').click()
            p.locator('[data-action=example]').click()
            p.get_by_text('载入可编辑示例',exact=True).click()
            board=p.frame_locator('#editor-'+mode).locator('canvas').first
            snapshot=board.evaluate('()=>canvasABC.getDraft()')
            p.locator('#toCodex').click()
            p.get_by_text('返回修改',exact=True).click()
            assert not (root/ticket/'ready.json').exists() and len(attempts)==i
            p.locator('#toCodex').click()
            field=p.locator('#content textarea')
            field.fill(' ')
            p.get_by_text('确认提交',exact=True).click()
            p.locator('#issue').get_by_text('请写下你的问题。').wait_for()
            assert len(attempts)==i
            q='请核对四片挡板的运动方向和行程。'
            field.fill(q)
            png=p.locator('.preview').get_attribute('src')
            p.screenshot(path=folder/f'{mode}-handoff.png')
            p.get_by_text('确认提交',exact=True).click()
            p.get_by_text('继续画图',exact=True).wait_for()
            t.join(3)
            assert not t.is_alive()
            assert state(root)['phase']=='verified'
            assert len(attempts)==i+1
            received=root/ticket
            check(received)
            assert (received/'question.txt').read_text('utf8')==q
            assert (received/'drawing.png').read_bytes()==base64.b64decode(png[22:])
            doc=json.loads((received/'draft.json').read_bytes())
            assert doc['mode']==mode and doc['data']==snapshot
            probe('/submit',409,attempts[-1])
            probe('/submit',400,{**attempts[-1],'png':'not PNG'})
            probe('/submit',400,{**attempts[-1],'filename':'../bad'})
            probe('/submit',400,{**attempts[-1],'question':'x'*1601})
            probe('/submit',400,{**attempts[-1],'draft':{**doc,'mode':'x'}})
            if i==2:
                (received/'question.txt').write_text('edited','utf-8')
                try:
                    mark_read(root,ticket)
                    raise AssertionError('accepted tampered file')
                except ValueError:
                    assert not (received/'read').exists()
                (received/'question.txt').write_text(q,'utf-8')
            if not i:
                p.get_by_text('继续画图',exact=True).click()
                p.locator('#toCodex',has_text='等待读图').wait_for()
                p.screenshot(path=folder/'waiting.png')
                p.reload()
                p.locator('#home [data-go=a]').click()
                p.locator('#toCodex',has_text='等待读图').wait_for()
                assert len(attempts)==1
            mark_read(root,ticket)  # isolated simulated acknowledgement only
            p.locator('#toCodex',has_text='已读图').wait_for()
            if not i:
                p.locator('#toCodex').click()
                p.locator('#sheet').get_by_text('已读图',exact=False).wait_for()
                p.locator('#dismiss').click()
            else:
                p.locator('#sheet').get_by_text('已读图',exact=False).wait_for()
                p.get_by_text('继续画图',exact=True).click()
            assert len(attempts)==i+1
            assert board.evaluate('()=>canvasABC.getDraft()')==snapshot
            print(mode,'preview, cancel, payload, duplicate and simulated read OK',flush=True)
        assert not errors, errors
        browser.close()


if __name__=='__main__':
    with TemporaryDirectory(dir=OUT) as tmp, server(Path(tmp)) as app:
        thread=threading.Thread(target=app.serve_forever,daemon=True)
        thread.start()
        try:
            run(Path(tmp),app)
        finally:
            app.shutdown()
            thread.join()
    print('DESKTOP_CANVAS_OK')
