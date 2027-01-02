"""Isolated Chrome upgrade and cold start checks. --previous is the unmodified site directory."""
import argparse
import gzip
import json
from pathlib import Path
from time import monotonic

from test_site_cn import DOMAIN, ROOT, expect, local_https, sync_playwright

OUT = ROOT/'build/next-qa'
LAND = DOMAIN+'index.html'
FULL = DOMAIN+'pocket/index.html'
TWO = 'cae.domain.v1'
PLATE = 'cae/plate/v1/offline'


def phone(browser, width=360, locale='en-US'):
    ctx=browser.new_context(viewport={'width':width,'height':800 if width<900 else 900}, locale=locale,
                            has_touch=True, is_mobile=width<900, service_workers='block')
    ctx.set_default_timeout(9000)
    p=ctx.new_page()
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    return ctx,p,errors


def cold(browser,files,old,new):
    rows=[]
    for name,body in [('new',new),('previous',old)]:
        files[LAND]=body
        ctx,p,errors=phone(browser)
        session=ctx.new_cdp_session(p)
        session.send('Network.enable')
        session.send('Network.setCacheDisabled',{'cacheDisabled':True})
        session.send('Network.emulateNetworkConditions',dict(offline=False,latency=100,
                     downloadThroughput=40000,uploadThroughput=40000))
        start=monotonic()
        p.goto(DOMAIN,wait_until='commit')
        p.wait_for_selector('#trial a[href$=".apk"]',timeout=60000)
        link=monotonic()-start
        while not p.evaluate("!!document.getElementById('trial-plate')?.onclick"):
            assert monotonic()-start<65
            p.wait_for_timeout(20)
        t=monotonic()-start
        p.wait_for_load_state()
        measured=p.evaluate("performance.getEntriesByType('navigation')[0].encodedBodySize")
        p.locator('#trial-plate').tap()
        p.wait_for_selector('input[name="traction"]',timeout=60000)
        opened=monotonic()-start
        interactive=p.evaluate("performance.getEntriesByType('resource').filter(x=>x.name.includes('/pocket/')).reduce((sum,x)=>sum+x.encodedBodySize,0)")
        rows.append(dict(build=name,bytes=measured,extra_bytes=interactive,download_visible_s=round(link,3),button_ready_s=round(t,3),
                         plate_open_s=round(opened,3)))
        print('COLD',rows[-1],flush=True)
        assert measured==len(body) and not errors,errors
        ctx.close()
    assert len(new)<len(old)*.1 and rows[0]['button_ready_s']<rows[1]['button_ready_s']
    files[LAND]=new
    (OUT/'cold.json').write_text(json.dumps(rows,indent=2),'utf8')


def launch(browser,files,old):
    new=files[FULL]
    packed, = [key for key in files if '/pocket/studio-' in key]
    original=files[packed]
    for w in (360,1440):
        ctx,p,errors=phone(browser,w,'zh-CN' if w>900 else 'en-US')
        s=p.locator
        if w==1440:
            ctx.add_init_script("Object.defineProperty(window,'DecompressionStream',{value:undefined})")
        p.goto(DOMAIN+('?lang=en' if w>900 else ''))
        expect(s('html')).to_have_attribute('lang','en')
        expect(s('#trial-create')).to_have_text('Start modeling')
        expect(s('#trial-plate')).to_have_text('Try a simulation')
        expect(s('#workstation')).to_contain_text('cannot use this protocol')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert p.evaluate("performance.getEntriesByType('resource').every(e=>!e.name.includes('/pocket/'))")
        p.screenshot(path=OUT/f'home-{w}.png')
        files[packed]=gzip.compress(old,mtime=0)
        files[FULL]=old
        s('#trial-create').tap()
        expect(s('#lite-status')).to_contain_text('Version mismatch')
        expect(s('#lite-retry')).to_be_visible()
        assert p.evaluate('!localStorage.getItem("cae.domain.v1")')
        files[FULL]=new
        files[packed]=original
        ctx.set_offline(True)
        s('#lite-retry').tap()
        expect(s('#lite-status')).to_contain_text('Could not load')
        ctx.set_offline(False)
        s('#lite-retry').tap()
        expect(s('#fx-board')).to_be_visible()
        ctx.set_offline(True)
        s('#fx-check').tap()
        assert not any('\u4e00'<=char<='\u9fff' for char in s('#fx-tips').inner_text()),s('#fx-tips').inner_text()
        s('#fx-tools [data-tool=box]').tap()
        field=s('#free2 input:visible').first
        field.fill('137')
        s('#free2 .locale-btn').tap()
        expect(field).to_have_value('137')
        expect(s('html')).to_have_attribute('lang','zh-CN')
        s('#fx-apply').tap()
        expect(s('#fx-selection')).to_contain_text('4 顶点')
        s('#free2 .locale-btn').tap()
        assert '137' in p.evaluate("localStorage.getItem('cae.domain.v1')")
        s('[data-page=bound]').tap()
        expect(s('[data-page=bound]')).to_contain_text('Boundary')
        p.set_viewport_size({'width':844,'height':390})
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        p.screenshot(path=OUT/f'boundary-landscape-{w}.png')
        p.set_viewport_size({'width':w,'height':800})
        s('#fx-exit').tap()
        s('#trial-plate').tap()
        field=s('input[name=traction]')
        field.fill('5')
        for value in [5,10]:
            if value==10:
                if not field.is_visible():
                    s('#bar [data-tab=design]').tap()
                field.fill('10')
                expect(s('#save')).to_be_disabled()
            s('#meshOpen').tap()
            s('#meshSteps [data-value="48"]').tap()
            s('#meshSolve').tap()
            expect(s('#save')).to_be_enabled(timeout=30000)
            expect(s('#stress')).to_have_text('15.765' if value==5 else '31.529')
        p.screenshot(path=OUT/f'plate-{w}.png')
        ctx.set_offline(False)
        p.goto(DOMAIN+'?return=1')
        s('#my-studies').scroll_into_view_if_needed()
        expect(s('#draft-counts')).to_contain_text('2D × 1')
        s('#load-my-studies').tap()
        expect(s('#domainList .openDomain')).to_be_visible()
        expect(s('html')).to_have_attribute('lang','en')
        assert not errors,errors
        ctx.close()
        print('LOCALE_RETRY_OFFLINE_OK',w,flush=True)


def upgrade(browser,files,old):
    ctx,p,errors=phone(browser,393,'zh-CN')
    s=p.locator
    click=lambda sel:s(sel).tap()
    def stored(key):
        return p.evaluate('k=>localStorage.getItem(k)',key)
    new=files[FULL]
    files[FULL]=old
    p.goto(FULL+'#my-studies')
    click('#create')
    click('#fx-examples summary')
    s('#fx-sample').select_option('arc')
    click('#fx-load')
    click('#fx-examples summary')
    s('#fx-sample').select_option('offset')
    click('#fx-load')
    click('[data-page=grid]')
    click('#fx-run')
    expect(s('#fx-output')).to_be_visible(timeout=30000)
    click('#fx-exit')
    card=s('#domainList article').first
    card.locator('summary').tap()
    name='孔径 工程 A/Δ'
    card.locator('input').fill(name)
    card.locator('details button').tap()
    expect(card.locator('b')).to_have_text(name)
    click('#trial-bar')
    click('#sv-run')
    expect(s('#sv-summary')).to_contain_text('0.003',timeout=30000)
    click('#sl-back')
    expect(s('#cadCount')).to_contain_text('1')
    click('#trial-plate')
    click('#meshOpen')
    click('#meshSteps [data-value="48"]')
    click('#meshSolve')
    expect(s('#stress')).to_have_text('31.529',timeout=30000)
    click('#homeButton')
    orig={k:stored(k) for k in [TWO,PLATE]}
    files[FULL]=new
    expect(s('.locale-btn')).to_have_count(0)
    print('PREVIOUS_SAVED',list(map(len,orig.values())),flush=True)
    for mode in ['upgrade','rollback']:
        en=mode=='upgrade'
        files[FULL]=new if en else old
        p.goto(FULL+('?lang=en' if en else '?back=1')+'#my-studies')
        # Older builds resume the last plate before honoring the list anchor.
        if not en and s('#homeButton').is_visible():
            click('#homeButton')
        expect(card.locator('b')).to_have_text(name)
        expect(s('#cadCount')).to_contain_text('1')
        if en:
            expect(s('#journal-warning')).to_be_hidden()
            assert orig=={k:stored(k) for k in orig}
            with p.expect_download() as dl:
                click('.journal-tools button')
            data=json.loads(dl.value.path().read_bytes())
            assert data['journals']==orig and not data['unavailable']
            first={entry['key']:entry['value'] for entry in data['original']}
            assert all(first[k]==orig[k] for k in orig)
            assert first['models'][0]['study']['fields']==data['solids'][0]['study']['fields']
        card.locator('.openDomain').tap()
        expect(s('#fx-output')).to_be_visible(timeout=30000)
        expect(s('#fx-output')).to_contain_text('Mesh not converged' if en else '网格未收敛')
        p.screenshot(path=OUT/f'{mode}-diagnostic.png')
        click('#fx-exit')
        if not s('#cadFolder').evaluate('el=>el.open'):
            click('#cadFolder summary')
        click('#cadList button')
        expect(s('#sl-sim')).to_be_enabled(timeout=15000)
        click('#sl-sim')
        expect(s('#sv-summary')).to_contain_text('0.003',timeout=15000)
        p.screenshot(path=OUT/f'{mode}-bar.png')
        if en:
            click('#sv-edit')
            click('#sv-run')
            expect(s('#sv-summary')).to_contain_text('0.003',timeout=30000)
        click('#sl-back')
        if not s('#plateFolder').evaluate('el=>el.open'):
            click('#plateFolder summary')
        click('#list article button')
        expect(s('#stress')).to_have_text('31.529',timeout=30000)
        book=json.loads(stored(TWO))
        assert book['items'][-1]['history']==json.loads(orig[TWO])['items'][-1]['history']
        assert book['items'][-1]['history'] and book['items'][-2]['m']['pts'][2]==[120,40,18]
        assert json.loads(stored(PLATE))['projects'][0]['records']==json.loads(orig[PLATE])['projects'][0]['records']
        print(mode,'history, plate, bar, diagnostic OK',flush=True)
    assert not errors,errors
    files[FULL]=new
    ctx.close()


def storage(browser):
    for mode in ['invalid','unavailable','other-tab','unknown-solid']:
        ctx,p,errors=phone(browser)
        s=p.locator
        if mode=='unavailable':
            ctx.add_init_script("""Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}})""")
        p.goto(FULL+'#my-studies')
        if mode=='unknown-solid':
            expect(s('.journal-tools')).to_be_visible()
            p.evaluate("""()=>new Promise((ok,fail)=>{
              const db=indexedDB.open('cae-solids-v1',1)
              db.onsuccess=()=>{
                const tx=db.result.transaction('models','readwrite')
                tx.objectStore('models').put({id:'future',schema:8,name:'Unrecognized',ops:[],date:3})
                tx.oncomplete=()=>{db.result.close();ok()}
                tx.onabort=()=>fail()
              }
            })""")
            p.reload()
            expect(s('#journal-warning')).to_contain_text('Legacy or damaged archive')
            with p.expect_download() as dl:
                s('.journal-tools button').tap()
            saved=json.loads(dl.value.path().read_bytes())
            assert saved['solids'][0]['schema']==8 and not errors
            ctx.close()
            print('GUARD_OK',mode,flush=True)
            continue
        if mode!='unavailable':
            p.evaluate("""()=>{localStorage.setItem('cae.domain.v1','{');localStorage.setItem('cae/plate/v1/offline','{"schema":42,"projects":[]}')}""")
            if mode=='invalid':
                p.reload()
        s('#trial-create').tap()
        s('#fx-exit').tap()
        expect(s('#journal-warning')).to_contain_text('Saving paused')
        if mode!='unavailable':
            with p.expect_download() as dl:
                s('.journal-tools button').tap()
            data=json.loads(dl.value.path().read_bytes())
            assert data['journals'][TWO]=='{' and json.loads(data['journals'][PLATE])['schema']==42
        assert not errors,errors
        ctx.close()
        print('GUARD_OK',mode,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--site',type=Path,required=True)
    parser.add_argument('--previous',type=Path,required=True)
    parser.add_argument('--only',choices=['cold','launch','upgrade','storage'])
    args=parser.parse_args()
    def read(root):
        return {LAND:(root/'index.html').read_bytes(), FULL:(root/'pocket/index.html').read_bytes()}
    files,previous=read(args.site),read(args.previous)
    files.update({DOMAIN+'pocket/'+f.name:f.read_bytes() for f in (args.site/'pocket').glob('*.bin')})
    packed, = [key for key in files if '/pocket/studio-' in key]
    source = gzip.decompress(files[packed])
    assert b'id="fx-board"' in source and b'id="cad-core"' not in source
    OUT.mkdir(parents=True,exist_ok=True)
    with local_https(files) as (flags,_),sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',args=flags)
        if args.only in [None,'launch']:
            launch(browser,files,previous[FULL])
        if args.only in [None,'upgrade']:
            upgrade(browser,files,previous[FULL])
        if args.only in [None,'storage']:
            storage(browser)
        if args.only in [None,'cold']:
            cold(browser,files,previous[LAND],files[LAND])
        browser.close()
