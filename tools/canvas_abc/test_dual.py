"""Offline Pocket CTA, editable load, replay, and private control panel tests."""
import argparse
import io
from pathlib import Path
import secrets
import subprocess
import sys
from urllib.request import build_opener, ProxyHandler
import threading

from PIL import Image
from playwright.sync_api import expect, sync_playwright
import zxingcpp

import desktop
from station import gateway
from test_station import call

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'build/evidence'


def launch():
    # Start and resume a disposable session on private loopback, with no browser.
    cli=[sys.executable,'-B',str(Path(__file__).with_name('station.py')),'--no-open','--minutes','1']
    flags=[]
    with_proxy_disabled=build_opener(ProxyHandler({}))
    for i in range(2):
        with subprocess.Popen(cli+flags,stdout=subprocess.PIPE,text=True) as child:
            try:
                url=child.stdout.readline().strip()
                assert url.startswith('http://127.0.0.1:') and url.endswith('/pair')
                summary=child.stdout.readline().strip().split()
                assert summary[:2]==['Station','session']
                with with_proxy_disabled.open(url,timeout=10) as response:
                    assert response.status==200 and 'CAE Pocket' in response.read().decode('utf8')
                if not i:
                    flags=['--resume',summary[2],'--phone-port',summary[-1]]
                    original=url,summary
                else:
                    assert (url,summary)==original
            finally:
                child.terminate()
    print('STATION_CLI_OK management and mobile ports retained')


def workstation(browser):
    root = desktop.OUT / 'station-ui' / secrets.token_hex(8)
    root.mkdir(parents=True)
    with desktop.server(root, solids=True) as pc, gateway(pc) as link:
        threading.Thread(target=pc.serve_forever,daemon=True).start()
        p=browser.new_page(locale='zh-CN',viewport={'width':1200,'height':850})
        try:
            errors=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.goto('http://'+pc.host+'/pair')
            s=p.locator
            expect(s('#qr')).to_be_visible()
            pin=s('#pin').inner_text()
            qr=zxingcpp.read_barcode(Image.open(io.BytesIO(s('#qr').screenshot())))
            assert qr.text=='CAE1:'+pin and pin.startswith(str(link.port)+'-')
            p.screenshot(path=OUT/'workstation.png',mask=[s('#pin'),s('#qr')],mask_color='#d0dfde')
            other=link.control('issue')
            expect(s('#qr')).to_be_hidden()
            assert not s('#pin').inner_text()
            claim={'client':secrets.token_hex(32),'code':other['pair'].split('-')[1]}
            key=call(link.port,'/pair',claim)['token']
            expect(s('#status')).to_contain_text('1 台已配对')
            p.screenshot(path=OUT/'paired.png')
            s('#revoke').click()
            expect(s('#status')).to_contain_text('0 台已配对')
            call(link.port,'/fem-options',token=key,expected=403)
            s('#issue').click()
            expect(s('#qr')).to_be_visible()
            assert s('#pin').inner_text()!=pin
            s('a[href="/solid"]').click()
            expect(s('#sv-example')).to_be_visible()
            assert not errors,errors
            print('STATION_UI_OK QR decode, rotation, revoke, desktop hand-off')
        finally:
            p.close()
            pc.shutdown()


def trial(browser, site, w, h):
    p=browser.new_page(locale='zh-CN',viewport={'width':w,'height':h},is_mobile=w<900,has_touch=True)
    s=p.locator
    requests=[]
    errors=[]
    p.on('request',lambda r:requests.append(r.url) if r.url.startswith('http') else None)
    p.on('pageerror',lambda err:errors.append(str(err)))
    p.context.set_offline(True)
    url=(site/'pocket/index.html').resolve().as_uri()
    p.goto(url+'?case=two-hole')
    expect(s('#replay')).to_be_in_viewport()
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    for i,elems in enumerate([123,307,731,1562]):
        s('#trial-levels button').nth(i).tap()
        expect(s('#readSample')).to_contain_text(str(elems)+' 三角形')
    s('#trial-wire').tap()
    s('#fieldReplay').tap()
    expect(s('#readSample')).to_contain_text('单元 #')
    p.screenshot(path=OUT/f'replay-{w}.png')
    p.goto(url)
    s('.copy a[href="#workstation"]').tap()
    expect(s('#workstation')).to_be_in_viewport()
    p.screenshot(path=OUT/f'connect-{w}.png')
    s('#trial-plate').tap()
    control=s('input[name="traction"]')
    expect(control).to_have_value('10')
    control.fill('5')
    s('#meshOpen').tap()
    s('#meshSteps [data-value="48"]').tap()
    s('#meshSolve').tap()
    expect(s('#save')).to_be_enabled(timeout=30000)
    stress=float(s('#stress').inner_text())
    assert abs(stress-31.529/2)<.002,stress
    p.screenshot(path=OUT/f'half-{w}.png')
    assert not requests and not errors,(requests,errors)
    p.close()
    print('DUAL_OFFLINE_OK',w,h,'5 MPa',stress,flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--site',type=Path,default=ROOT/'build/pages')
    OUT.mkdir(exist_ok=True,parents=True)
    args=cli.parse_args()
    launch()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        workstation(b)
        for size in [(360,800),(844,390),(1366,850)]:
            trial(b,args.site,*size)
        b.close()
