"""Test the actual candidate via an ephemeral HTTPS server, never public DNS."""
import argparse
from base64 import b64encode
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from playwright.sync_api import sync_playwright, expect

from check_release import APK_URL, ROOT
from site_cn import DEFAULT, DOMAIN, PROJECT, layout, verify

OUT = ROOT/'build/site-qa'
MIME = {'.bin':'application/octet-stream', '.js':'text/javascript', '.css':'text/css', '.html':'text/html', '.svg':'image/svg+xml'}


@contextmanager
def local_https(files):
    # This disposable certificate is trusted only by this test browser.
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'caepocket.cn')])
    now = datetime.now(timezone.utc)
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number()).not_valid_before(now-timedelta(minutes=1))
            .not_valid_after(now+timedelta(hours=1)).add_extension(x509.SubjectAlternativeName(
                [x509.DNSName(n) for n in ('caepocket.cn','amano-tooko.github.io')]),critical=False)
            .sign(key, hashes.SHA256()))
    spki = key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    pin = b64encode(sha256(spki).digest()).decode()
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    with TemporaryDirectory() as td:
        pem = Path(td)/'loopback.pem'
        pem.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                          serialization.NoEncryption())+cert.public_bytes(serialization.Encoding.PEM))
        context.load_cert_chain(pem)
    seen, missing = set(), []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path).path
            if path.endswith('/'):
                path += 'index.html'
            link = 'https://'+self.headers['Host']+path
            if path == '/favicon.ico':
                self.send_response(204)
                self.end_headers()
                return
            if link not in files:
                missing.append(link)
                self.send_error(404)
                return
            seen.add(link)
            data = files[link]
            self.send_response(200)
            self.send_header('Content-Type',MIME[Path(path).suffix]+'; charset=utf-8')
            self.send_header('Content-Length',str(len(data)))
            self.send_header('X-Content-Type-Options','nosniff')
            self.end_headers()
            self.wfile.write(data)

    with ThreadingHTTPServer(('127.0.0.1',0), Handler) as server:
        server.socket = context.wrap_socket(server.socket,server_side=True)
        thread = Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            rules = ','.join(f'MAP {host}:443 127.0.0.1:{server.server_port}'
                             for host in ('caepocket.cn','amano-tooko.github.io'))
            yield ['--no-proxy-server','--host-resolver-rules='+rules+',MAP * ~NOTFOUND',
                   '--ignore-certificate-errors-spki-list='+pin], seen
        finally:
            server.shutdown()
            thread.join()
    assert not missing, missing


def setup(browser,w,h):
    phone = w < 900
    ctx = browser.new_context(locale='zh-CN',viewport={'width':w,'height':h}, device_scale_factor=3 if w==393 else 2,
                              has_touch=phone, is_mobile=phone, service_workers='block')
    ctx.set_default_timeout(10000)
    errors = []
    def guard(r):
        if (r.request.url=='https://api.github.com/repos/Amano-Tooko/cae-lanes'
                and r.request.frame.url.startswith(PROJECT+'?') and r.request.method=='GET'):
            # Only the old project viewer may look up GitHub stars. No real API call.
            r.fulfill(status=200,headers={'Access-Control-Allow-Origin':'*'},json={})
        elif r.request.url.startswith((DOMAIN,PROJECT)):
            r.continue_()
        else:
            errors.append(r.request.url)
            r.abort()
    ctx.route('**/*',guard)
    p = ctx.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda e:errors.append(e.text) if e.type=='error' else None)
    return ctx,p,errors


def pocket(browser,w,h):
    ctx,p,errors = setup(browser,w,h)
    s = p.locator
    def touch(selector):
        (s(selector).tap if w<900 else s(selector).click)()
    def shot(name):
        p.screenshot(path=OUT/f'{name}-{w}.png',animations='disabled')
    resp = p.goto(DOMAIN)
    assert resp.status==200 and p.evaluate('window.isSecureContext && location.origin==="https://caepocket.cn"')
    assert resp.security_details()['protocol'].startswith('TLS')
    entries = s('#trial .actions').locator('button, a')
    expect(entries).to_have_text(['立即开始建模','体验仿真算例','下载 Android'])
    for entry in entries.all():
        expect(entry).to_be_in_viewport()
    assert entries.evaluate_all('''buttons => buttons.every(b =>
        b.offsetTop === buttons[0].offsetTop && b.clientWidth >= b.scrollWidth &&
        b.clientHeight >= 44)''')
    expect(s('#trial a[href$=".apk"]')).to_have_attribute('href',APK_URL)
    expect(s('#trial a[href$=".sha256"]')).to_have_attribute('href',APK_URL+'.sha256')
    expect(s('.compat')).to_contain_text('不支持新版')
    expect(s('#replay .caption')).to_contain_text('未收敛')
    expect(s('#readSample')).to_contain_text('123 三角形')
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    shot('home')
    # An empty workspace and the demonstration use separate project stores.
    touch('#trial-create')
    expect(s('#fx-selection')).to_contain_text('0 顶点 / 0 孔')
    ctx.set_offline(True)
    expect(s('#fx-board')).to_be_visible()
    assert p.evaluate("localStorage.getItem('cae/plate/v1/offline')") is None
    touch('#fx-tools [data-tool=box]')
    touch('#fx-apply')
    expect(s('#fx-selection')).to_contain_text('4 顶点 / 0 孔')
    shot('model')
    touch('#fx-exit')
    touch('.mast a[href="#my-studies"]')
    expect(s('#my-studies')).to_be_in_viewport()
    card=s('#domainList article').first
    touch('#domainList article summary')
    card.locator('input').fill('自绘矩形')
    touch('#domainList article details button')
    expect(card.locator('b')).to_have_text('自绘矩形')
    expect(card.locator('.openDomain')).to_be_in_viewport()
    shot('studies')
    ctx.set_offline(False)
    p.reload()
    expect(s('#domainList .openDomain')).to_be_visible()
    expect(s('#my-studies')).to_be_in_viewport()
    touch('#domainList .openDomain')
    expect(s('#fx-selection')).to_contain_text('4 顶点 / 0 孔')
    touch('#fx-exit')
    touch('#trial-create')
    expect(s('#fx-selection')).to_contain_text('0 顶点 / 0 孔')
    touch('#fx-exit')
    expect(s('#domainList article')).to_have_count(2)
    drawing=p.evaluate("localStorage.getItem('cae.domain.v1')")
    assert drawing and '自绘矩形' in drawing
    touch('.copy a[href="#workstation"]')
    expect(s('#workstation')).to_be_in_viewport()
    expect(s('#workstation')).to_contain_text('不兼容')
    if w==1440:
        s('#workstation').screenshot(path=OUT/'workstation-guide.png')
    p.goto(DOMAIN+'pocket/?case=two-hole')
    expect(s('#replay')).to_be_in_viewport()
    for i,n in enumerate((123,307,731,1562)):
        touch(f'#trial-levels button:nth-child({i+1})')
        expect(s('#readSample')).to_contain_text(f'{n} 三角形')
    touch('#fieldReplay')
    expect(s('#readSample')).to_contain_text('单元 #')
    if w==393:
        s('#replay').screenshot(path=OUT/'two-hole-diagnostic.png')
    p.goto(DOMAIN+'#replay')
    expect(s('#readSample')).to_contain_text('731 三角形')
    expect(s('#replay')).to_be_in_viewport()
    ctx.set_offline(True)
    touch('#trial-plate')
    for name,value in [('length','300'),('width','100'),('thickness','1'),('diameter','20')]:
        expect(s(f'input[name="{name}"]')).to_have_value(value)
    expect(s('#free2')).not_to_be_visible()
    field=s('input[name="traction"]')
    expect(field).to_have_value('10')
    stresses=[]
    for value in (10,5):
        if value==5:
            if not field.is_visible():
                touch('#bar [data-tab="design"]')
            field.fill('5')
            expect(s('#save')).to_be_disabled()
        touch('#meshOpen')
        touch('#meshSteps [data-value="48"]')
        if value==10:
            shot('mesh')
        touch('#meshSolve')
        expect(s('#save')).to_be_enabled(timeout=30000)
        stresses.append(float(s('#stress').inner_text()))
        shot('s11-'+str(value))
        if value == 10 and w == 393:
            touch('#focus')
            touch('#wire')
            shot('bore-detail')
            touch('#wire')
            touch('#fit')
    assert abs(stresses[0]-31.529)<.002 and abs(stresses[1]*2-stresses[0])<.003
    saved=p.evaluate("localStorage['cae/plate/v1/offline']")
    assert saved
    ctx.set_offline(False)
    p.goto(DOMAIN+'pocket/#replay')
    expect(s('#replay')).to_be_in_viewport()
    assert p.evaluate("localStorage['cae/plate/v1/offline']") == saved
    p.goto(DOMAIN+'pocket/index.html')
    expect(s('#save')).to_be_enabled(timeout=30000)
    expect(s('#stress')).to_have_text(str(stresses[1]))
    touch('#homeButton')
    assert p.evaluate("localStorage.getItem('cae.domain.v1')")==drawing
    expect(s('#domainList article')).to_have_count(2)
    print('HOMEPAGE_OK',w,'blank, edit, rename, restore, separate plate, APK',flush=True)
    ctx.set_offline(True)
    touch('#trial-bar')
    touch('#sv-run')
    expect(s('#sv-summary')).to_contain_text('平衡与能量检查通过',timeout=30000)
    with p.expect_download() as event:
        touch('#sv-export')
    target=OUT/f'bar-{w}.json'
    event.value.save_as(target)
    result=json.loads(target.read_bytes())
    assert result['source']=='wasm' and result['assessment']['ok'] and len(result['levels'])==3
    for level in result['levels']:
        assert abs(level['tip'][0]-.003)<1e-8 and abs(level['reaction'][0]+2000)<.001
        assert abs(level['energy']-3)<1e-5 and all(abs(a[0]-10)<.0001 for a in level['S'])
    touch('#sv-cut')
    touch('#sl-view')
    expect(s('#sv-probe')).to_contain_text('10 MPa')
    shot('bar')
    assert not errors, errors
    print('HTTPS_OFFLINE_OK',w,h,stresses,'bar',result['levels'][-1]['tip'][0],flush=True)
    ctx.close()


def viewer(browser):
    ctx,p,errors=setup(browser,1440,900)
    for prefix in (DOMAIN,DOMAIN+'pocket/'):
        p.goto(prefix)
        p.locator('#trial a',has_text='预计算回放').click()
        p.wait_for_selector('body[data-ready=beam4]')
        assert p.url==DOMAIN+'viewer/index.html'
        p.locator('#feedback summary').click()
        with p.expect_popup() as event:
            p.locator('#feedback a[href="../index.html"]').click()
        page = event.value
        expect(page.locator('#trial-plate')).to_be_visible()
        assert page.url==DOMAIN+'index.html'
        page.close()
    for host in (DOMAIN,PROJECT):
        for case,ready in [('plate','plate6'),('beam','beam4'),('nonlinear','nl0'),('linear','linear0')]:
            p.goto(host+'?lang=en&case='+case+'&record=1&ignored=test')
            p.wait_for_selector('body[data-ready='+ready+']',timeout=30000)
            if host==DOMAIN:
                assert p.url==DOMAIN+'viewer/index.html?case='+case+'&lang=en&record=1'
        p.goto(host+'?guide=responses')
        p.wait_for_selector('body[data-ready=beam4]')
        expect(p.get_by_text('SOL 105',exact=True).first).to_be_visible()
    p.goto(PROJECT+'pocket/#replay')
    expect(p.locator('#replay')).to_be_in_viewport()
    p.evaluate("localStorage.setItem('cae/pocket/no-metrics/v1','1')")
    p.goto(DOMAIN+'?case=two-hole')
    expect(p.locator('#readSample')).to_contain_text('731 三角形')
    expect(p.locator('#replay')).to_be_in_viewport()
    assert p.evaluate("localStorage.getItem('cae/pocket/no-metrics/v1')") is None
    p.goto(PROJECT+'pocket/')
    assert p.evaluate("localStorage.getItem('cae/pocket/no-metrics/v1')")=='1'
    assert not errors,errors
    ctx.close()
    print('ROUTES_OK viewer links, four cases, both hosts, guide, storage isolation')


def reject_changes(files):
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)
        for name,content in files.items():
            path=dest/name
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(content)
        verify(dest,files)
        for name,data in [('test.apk',b'fixture'),('CNAME',b'example.invalid'),
                          ('index.html',files['index.html']+b'<script src="https://example.invalid/"></script>'),
                          ('viewer/plate6.js',None),(next(f for f in files if f.startswith('pocket/studio-')),None)]:
            path=dest/name
            if data is None:
                path.unlink()
            else:
                path.write_bytes(data)
            try:
                verify(dest,files)
            except ValueError:
                pass
            else:
                raise AssertionError('Unexpected site change accepted: '+name)
            if name in files:
                path.write_bytes(files[name])
            else:
                path.unlink()
        verify(dest,files)
    print('REJECT_OK unexpected APK, domain binding file, injected script, missing field')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--site',type=Path,default=DEFAULT)
    cli.add_argument('--project',type=Path,default=ROOT/'build/pages')
    args=cli.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    cn=layout(args.project)
    verify(args.site,cn)
    reject_changes(cn)
    files={DOMAIN+k:(args.site/k).read_bytes() for k in cn if k!='.nojekyll'}
    files.update({PROJECT+f.relative_to(args.project).as_posix():f.read_bytes()
                  for f in args.project.rglob('*') if f.is_file()})
    with local_https(files) as (flags,seen), sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=flags)
        print(browser.version,flush=True)
        for w,h in [(393,873),(360,800),(844,390),(1440,900)]:
            pocket(browser,w,h)
        viewer(browser)
        browser.close()
    assert DOMAIN+'index.html' in seen and PROJECT+'index.html' in seen
    print('LOOPBACK_TLS_OK',len(seen),'distinct resources requested')


if __name__=='__main__':
    main()
