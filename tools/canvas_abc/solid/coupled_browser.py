"""Local end-to-end RP test. Generate a split bar in the ignored lab, never load user files."""
from http.client import HTTPConnection
from pathlib import Path
import json
import sys
import threading
import uuid

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop
from solid import coupled


from solid.bar import bar


def exercise(app,folder):
    for headers,status in [({},403),({'X-Canvas-Session':app.token},200)]:
        conn=HTTPConnection('127.0.0.1',app.server_port,timeout=5)
        conn.request('GET','/solid-fixture',headers=headers)
        res=conn.getresponse()
        assert res.status==status and b'block.step' not in res.read()
        conn.close()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        t=b.new_page(viewport=dict(width=375,height=812),has_touch=True)
        errors=[]
        t.on('pageerror',lambda err: errors.append(str(err)))
        t.goto('http://'+app.host+'/solid')
        t.set_default_timeout(12000)
        def tap(k):t.locator('#cp-'+k).tap()
        tap('open');tap('move');tap('clear')
        tap('run')
        expect(t.locator('#cp-state')).to_contain_text('分别选择')
        for f in app.fixture['model']['preset']['move']:
            t.locator('#cp-face').select_option(str(f));tap('toggle')
        with t.expect_download() as transfer:tap('input')
        request=folder/'request.json'
        transfer.value.save_as(request)
        assert set(json.loads(request.read_bytes()))=={'schema','units','params'}
        t.locator('#sl-back').tap()
        t.locator('#cp-file').set_input_files(request)
        expect(t.locator('#cp-groups')).to_contain_text('32 mm²')
        tap('run')
        expect(t.locator('#cp-summary')).to_be_visible(timeout=90000)
        assert len(list((folder/'solid').iterdir()))==1
        with t.expect_download() as export:tap('save')
        packet=folder/'packet.json'
        export.value.save_as(packet)
        f=json.loads(next((folder/'solid').glob('*/0/field.json')).read_bytes())
        # Uniform stress bar with zero Poisson contraction, RF = E A u / L.
        assert abs(f['stats']['R']-32)<1e-4 and abs(f['stats']['peak']-1)<1e-4
        tap('back');t.locator('#cp-delta').fill('-.01')
        assert t.locator('#cp-save').is_disabled() and t.locator('#cp-results').is_hidden()
        t.locator('#sl-back').tap()
        t.context.set_offline(True)
        t.locator('#cp-file').set_input_files(packet)
        expect(t.locator('#cp-state')).to_contain_text('未独立复核')
        tap('wire');t.locator('#sl-view').tap()
        expect(t.locator('#cp-probe')).to_contain_text('MPa')
        t.screenshot(path=folder/'query.png')
        t.locator('#sl-back').tap()
        bad=json.loads(packet.read_bytes())
        bad['params']['axis']=2
        packet.write_text(json.dumps(bad))
        t.locator('#cp-file').set_input_files(packet)
        expect(t.locator('#cp-message')).to_contain_text('不匹配')
        assert not errors,errors
        b.close()
    print('COUPLED_OK split bar, auth, RF, IP, change, offline probe, stale file rejected')


if __name__=='__main__':
    root=desktop.OUT/'solid'/uuid.uuid4().hex
    root.mkdir(parents=True)
    with desktop.server(root,solids=True) as server:
        server.fixture=coupled.prepare(bar(root))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:exercise(server,root)
        finally:server.shutdown()
