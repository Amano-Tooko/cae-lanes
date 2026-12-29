"""Offline Chrome regression. Route every request locally, including Umami and GitHub."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from check_release import APK_URL, URL, check_site
from pages import stage
from pocket_metrics import ENDPOINT, REPO, instrument

FAKE = '10000000-0000-4000-8000-000000000001'
PATH = urlsplit(URL).path
OUT = Path(__file__).resolve().parents[2] / 'build/pocket-check'
PREF = 'cae/pocket/no-metrics/v1'


class LocalSite:
    def __init__(self, browser, html, width=393, extra=''):
        self.html = html
        self.ctx = browser.new_context(locale='zh-CN',service_workers='block', is_mobile=width < 800,
                                       has_touch=True, viewport={'width':width, 'height':852})
        self.ctx.set_default_timeout(6000)
        self.ctx.route('**/*', self.receive)
        if extra:
            self.ctx.add_init_script(extra)
        self.pg = self.ctx.new_page()
        self.errors, self.events, self.links, self.leaks = [], [], [], []
        self.pg.on('pageerror', lambda e:self.errors.append(str(e)))
        self.mode = 'ok'
        self.stalled = []

    def receive(self, route):
        r = route.request
        if r.url.split('?')[0] == URL:
            route.fulfill(body=self.html, content_type='text/html; charset=utf-8')
        elif r.url == ENDPOINT:
            headers = {'Access-Control-Allow-Origin':'*',
                       'Access-Control-Allow-Headers':'content-type',
                       'Access-Control-Allow-Methods':'POST'}
            if r.method == 'OPTIONS':
                route.fulfill(status=204, headers=headers)
                return
            self.events.append((r.method, r.all_headers(), r.post_data_json))
            if self.mode == 'stall':
                self.stalled.append(route)
                return  # Keep this route pending until the client aborts.
            if self.mode == 'blocked':
                route.abort('blockedbyclient')
            elif self.mode == 'redirect':
                route.fulfill(status=307,headers={**headers,'Location':ENDPOINT+'?redirect'})
            else:
                route.fulfill(status=429 if self.mode == 'limited' else 200,
                              headers=headers, json={'sessionId':'NEVER_FORWARD'})
        elif r.url.startswith(REPO):
            self.links.append(r.url)
            if r.url == APK_URL:
                route.fulfill(body='fixture',headers={'Content-Disposition':'attachment; filename=test.apk'})
            else:
                route.fulfill(body='local link target')
        else:
            self.leaks.append(r.url)
            route.abort()

    def open(self, suffix='', referer=None):
        self.pg.goto(URL+suffix, referer=referer)
        return self.pg.locator

    def verify(self, names, source=''):
        self.pg.wait_for_timeout(160)
        expected_url = PATH + (('?utm_source='+source) if source else '')
        assert len(self.events) == len(names), [body for _,_,body in self.events]
        for (method, headers, body), name in zip(self.events, names):
            assert method == 'POST' and not {'cookie','authorization','referer'} & headers.keys()
            assert headers['content-type'] == 'application/json'
            payload = dict(website=FAKE, hostname='amano-tooko.github.io',
                           url=expected_url, title='CAE Pocket')
            if name:
                payload['name'] = name
            assert body == {'type':'event','payload':payload}, body
        assert not self.leaks and not self.errors, (self.leaks,self.errors)

    def close(self):
        for route in self.stalled:
            route.abort()
        self.ctx.close()


def plate(sel):
    sel('#trial-plate').tap()
    sel('#standard').tap()
    sel('#solve').tap()
    expect(sel('#save')).to_be_enabled(timeout=25000)
    assert abs(float(sel('#stress').inner_text())-31.529) < .002


def cases(browser, html, original):
    s = LocalSite(browser, original)
    # Upgrade in the middle of an existing visit: the open document stays offline.
    sel = s.open()
    s.html = html
    plate(sel)
    s.verify([])
    p = s.pg
    state = p.evaluate("JSON.parse(localStorage['cae/plate/v1/offline'])")
    p.reload()
    expect(sel('#save')).to_be_enabled(timeout=25000)
    assert abs(float(sel('#stress').inner_text())-31.529) < .002
    saved = p.evaluate("JSON.parse(localStorage['cae/plate/v1/offline'])")
    assert state['active'] == saved['active']
    assert state['projects'][0]['records'] == saved['projects'][0]['records']
    p.wait_for_timeout(1650)
    s.verify([None])  # restore must never count as a newly submitted solve
    s.close()
    print('UPGRADE_OK old document, project, history, stress, no duplicate solve',flush=True)

    s = LocalSite(browser,html)
    sel = s.open('?utm_source=douyin&label=SECRET&token=private#test',
                 'https://www.bilibili.com/fake?token=secret')
    p = s.pg
    p.screenshot(path=OUT/'trial-393.png')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    p.wait_for_timeout(1700)
    s.verify([None],'douyin')
    sel('#trial-bar').tap()
    sel('#sv-run').tap()
    expect(sel('#sv-summary')).to_contain_text('平衡与能量检查通过',timeout=20000)
    sel('#sv-edit').tap()
    sel('#sv-x').fill('0')
    sel('#sv-z').fill('-400')
    sel('#sv-run').tap()
    expect(sel('#sv-status')).to_contain_text('网格未收敛 · 仅诊断',timeout=20000)
    sel('#sl-back').tap()
    sel('#create').tap()
    sel('#fx-examples summary').tap()
    sel('#fx-load').tap()
    sel('[data-page=grid]').tap()
    sel('#fx-run').tap()
    expect(sel('#fx-output')).to_be_visible(timeout=20000)
    sel('#fx-exit').tap()
    sel('#domainList article').first.locator('.openDomain').tap()
    expect(sel('#fx-output')).to_be_visible(timeout=20000)
    sel('#fx-exit').tap()
    plate(sel)
    names = [None]+['solid_start','solid_complete']*2+['free_start','free_complete',
                                                       'plate_start','plate_complete']
    s.verify(names,'douyin')
    p.reload()
    expect(sel('#save')).to_be_enabled(timeout=20000)
    p.wait_for_timeout(1700)
    s.verify(names+[None],'douyin')
    s.close()
    print('SOLVES_OK real WASM bar, bending diagnosis, free, plate, reopen, source allowlist',flush=True)


def privacy(browser,html):
    s=LocalSite(browser,html,360)
    sel=s.open('?utm_source=unknown%40email.invalid#secret','https://evilbilibili.com/profile')
    p=s.pg
    sel('#trial-privacy summary').tap()
    sel('#trial-opt').uncheck()
    expect(sel('#trial-pref')).to_have_text('已关闭')
    p.screenshot(path=OUT/'privacy-360.png')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    p.reload()
    p.wait_for_timeout(1700)
    s.verify([])
    sel('#trial-privacy summary').tap()
    sel('#trial-opt').check()
    sel('#trial-opt').uncheck()
    sel('#trial-opt').check()
    s.verify([None])
    # Abort an accepted start in the same JS turn, before any worker can finish.
    sel('#trial-plate').tap()
    p.evaluate("""() => {
        document.getElementById('solve').click()
        document.getElementById('solve').click()
        document.getElementById('stop').click()
    }""")
    expect(sel('#save')).to_be_disabled()
    s.verify([None,'plate_start'])
    s.close()
    s=LocalSite(browser,html)
    sel=s.open()
    s.pg.context.set_offline(True)
    plate(sel)
    s.pg.wait_for_timeout(1600)
    s.pg.context.set_offline(False)
    s.verify([])  # A solve that ran offline must not be replayed later.
    s.close()
    for extra in [
        "Object.defineProperty(navigator,'doNotTrack',{value:'1'})",
        "Object.defineProperty(navigator,'globalPrivacyControl',{value:true})",
        "Object.defineProperty(window,'localStorage',{get(){throw Error('blocked')}})",
    ]:
        s=LocalSite(browser,html,extra=extra)
        sel=s.open()
        expect(sel('#trial-opt')).to_be_disabled()
        plate(sel)
        s.pg.wait_for_timeout(1600)
        s.verify([])
        s.close()
    print('PRIVACY_OK opt-out, repeat visit, disable storage, DNT/GPC, cancel, repeat click',flush=True)


def failures(browser,html):
    for mode in ('blocked','limited','redirect','stall','throws'):
        extra=''
        if mode=='throws':
            extra="window.fetch=()=>{throw Error('simulated blocker')}"
        s=LocalSite(browser,html,extra=extra)
        s.mode=mode
        p=s.pg
        failed=[]
        p.on('requestfailed',lambda r: failed.append(r.url))
        sel=s.open('?utm_source=unknown','https://m.xiaohongshu.com/profile/private?project=secret')
        plate(sel)
        if mode=='stall':
            p.wait_for_timeout(2800)
            assert failed.count(ENDPOINT)==3,failed
        s.verify([] if extra else [None,'plate_start','plate_complete'],'xiaohongshu')
        s.close()
        print('FAIL_OPEN_OK',mode,flush=True)


def links(browser,html):
    s=LocalSite(browser,html,1366)
    s.ctx.add_cookies([dict(name='fake',value='DO_NOT_SEND',url=ENDPOINT,secure=True,sameSite='None')])
    sel=s.open('?utm_source=github')
    p=s.pg
    p.screenshot(path=OUT/'trial-1366.png')
    for query in ['#trial-repo','#trial-feedback']:
        with p.expect_popup() as opened:
            sel(query).click()
        opened.value.close()
    with p.expect_download() as dl:
        sel('#trial a[href$=".apk"]').click()
    assert dl.value.suggested_filename == 'test.apk'
    assert s.links == [REPO, REPO+'/issues/new/choose', APK_URL],s.links
    s.verify([None,'repo_click','feedback_click','apk_click'],'github')
    s.close()
    print('LINKS_OK destinations, counts, no external navigation in fixture',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',type=Path,help='Optional local copy of the previous Pocket HTML')
    args=parser.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=OUT) as tmp:
        base=Path(tmp)/'offline'
        site=Path(tmp)/'metrics'
        stage(base)
        stage(site,FAKE)
        check_site(base)
        check_site(site,base,FAKE)
        original=(base/'pocket/index.html').read_text('utf8')
        html=(site/'pocket/index.html').read_text('utf8')
        if args.previous:
            original=args.previous.read_text('utf8')
        # The release checker must keep rejecting telemetry by default and
        # reject a second outbound URL even with the explicit ID.
        for params in [(),(base,FAKE)]:
            if params:
                (site/'pocket/index.html').write_bytes(html.replace(
                    'connect-src ', 'connect-src https://unexpected.invalid ').encode())
            try:
                check_site(site,*params)
            except ValueError:
                pass
            else:
                raise AssertionError('Unexpected CSP accepted')
        for bad in ('', 'api_key', '00000000-0000-0000-0000-000000000000', FAKE+"';alert(1)"):
            try:
                instrument(original,bad)
            except ValueError:
                continue
            raise AssertionError('invalid ID accepted')
        for path in [base/'pocket/index.html',OUT.parent/'abc/fem/开孔板离线.html']:
            src=path.read_bytes()
            assert b'umami' not in src and b'connect-src' not in src and b'pocket:free_start' not in src
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome')
            cases(browser,html,original)
            privacy(browser,html)
            failures(browser,html)
            links(browser,html)
            browser.close()


if __name__=='__main__':
    main()
