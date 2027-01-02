"""Check split delivery, local-only failure recovery and optional production-format counts."""
import argparse
import gzip
from hashlib import sha256
from pathlib import Path
from time import monotonic
from urllib.parse import urlsplit

from measure_load import Files, OUT
from pocket_metrics import ENDPOINT, REPO
from test_site_cn import DOMAIN, expect, local_https, sync_playwright


def context(browser, network='fast', locale='zh-CN'):
    ctx=browser.new_context(viewport={'width':393,'height':852},has_touch=True,is_mobile=True,
                            service_workers='block',locale=locale)
    ctx.set_default_timeout(10000)
    ctx.add_init_script("""Object.defineProperty(navigator,'connection',{value:{
       effectiveType:'4g',downlink:10,rtt:50,saveData:%s}})""" % ('true' if network=='save' else 'false'))
    events,errors=[],[]
    def guard(route):
        r=route.request
        if r.url==ENDPOINT:
            if r.method=='POST':
                info=r.post_data_json['payload']
                assert set(info)<=set('name url title website hostname'.split())
                assert info['hostname']=='caepocket.cn' and 'referer' not in r.headers
                assert info['url'] in ('/?utm_source=zhihu','/pocket/?utm_source=zhihu')
                events.append(info.get('name'))
            route.fulfill(status=200,headers={'Access-Control-Allow-Origin':'*',
                'Access-Control-Allow-Headers':'content-type','Access-Control-Allow-Methods':'POST'},json={})
        elif r.url.startswith(DOMAIN):
            route.continue_()
        elif r.url.startswith(REPO):
            route.fulfill(status=204)
        else:
            errors.append(r.url)
            route.abort()
    ctx.route('**/*',guard)
    p=ctx.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)))
    return ctx,p,p.locator,events,errors


def cache_and_stream(browser,files):
    key,=[k for k in files if '/studio-' in k]
    good=files.get(key)
    ctx,p,s,events,errors=context(browser,'save','en-US')
    p.goto(DOMAIN+'?utm_source=zhihu&ignored=secret')
    p.wait_for_timeout(2200)
    assert not [x for x in files.requests if x[0].endswith('.bin')],files.requests
    files[key]=good[:1200]
    s('#trial-create').tap()
    expect(s('#lite-status')).to_contain_text('Version mismatch')
    files[key]=good[:-1]+bytes([good[-1]^1])
    s('#lite-retry').tap()
    expect(s('#lite-refresh')).to_be_visible()
    assert not p.evaluate("localStorage.getItem('cae.domain.v1')")
    ctx.set_offline(True)
    s('#lite-retry').tap()
    expect(s('#lite-status')).to_contain_text('Could not load')
    ctx.set_offline(False)
    files[key]=good
    s('#lite-retry').tap()
    expect(s('#fx-board')).to_be_visible()
    assert events==[None,'model_click'],events
    poison="""async url=>{
      const cache=await caches.open('cae-pocket-public-v1')
      const data=new Uint8Array(await (await cache.match(url)).arrayBuffer())
      data[0]^=1
      await cache.put(url,new Response(data))
    }"""
    p.evaluate(poison,key)
    files.requests.clear()
    p.reload()
    s('#trial-create').tap()
    expect(s('#fx-board')).to_be_visible()
    assert files.requests.count((urlsplit(key).path[1:],len(good)))==1
    files.requests.clear()
    p.reload()
    ctx.set_offline(True)
    s('#trial-create').tap()
    expect(s('#fx-board')).to_be_visible()
    s('#fx-examples summary').tap()
    s('#fx-load').tap()
    s('[data-page=grid]').tap()
    s('#fx-run').tap()
    expect(s('#fx-output')).to_be_visible(timeout=30000)
    assert not any(k.endswith('.bin') for k,n in files.requests)
    assert not errors, errors
    ctx.close()
    print('INTEGRITY_OK save data, truncated, same-size corruption, offline, poisoned cache, cached offline solve',flush=True)

    ctx,p,s,events,errors=context(browser)
    held=[]
    ctx.route('**/studio-*.bin',lambda route:held.append(route))
    p.goto(DOMAIN+'?utm_source=zhihu')
    start=monotonic()
    while not held:
        assert monotonic()-start<6,'idle prefetch missing'
        p.wait_for_timeout(100)
    s('#trial-create').tap()
    expect(s('#lite-status')).to_contain_text('网络较慢',timeout=8500)
    p.screenshot(path=OUT/'slow.png')
    assert len(held)==1
    held.pop().abort('connectionreset')
    expect(s('#lite-retry')).to_be_visible()
    ctx.unroute('**/studio-*.bin')
    s('#lite-retry').tap()
    expect(s('#fx-board')).to_be_visible()
    assert events==[None,'model_click'] and not errors,(events,errors)
    ctx.close()
    print('INFLIGHT_OK one warm request, slow notice, connection reset, manual retry, single click',flush=True)


def manual(browser,files):
    ctx,p,s,events,errors=context(browser,'save')
    seen=[]
    p.on('request',lambda r:seen.append(r.url) if r.url.endswith('.bin') else None)
    p.goto(DOMAIN+'?utm_source=zhihu&private=redacted')
    s('#trial-plate').tap()
    s('#standard').tap()
    s('#solve').tap()
    expect(s('#stress')).to_have_text('31.529',timeout=25000)
    s('#homeButton').tap()
    assert len(seen)==1 and '/studio-' in seen[0],seen
    s('#trial-create').tap()
    s('#fx-examples summary').tap()
    s('#fx-sample').select_option('offset')
    s('#fx-load').tap()
    s('[data-page=grid]').tap()
    s('#fx-run').tap()
    expect(s('#fx-output')).to_contain_text('仅诊断',timeout=30000)
    s('#fx-exit').tap()
    assert len(seen)==1
    s('#trial-levels button').nth(1).tap()
    expect(s('#readSample')).to_contain_text('731 三角形')
    assert len(seen)==2 and '/replay-' in seen[1]
    key,=[k for k in files if 'cad-ui-' in k]
    original=files.get(key)
    files[key]=original[::-1]
    s('#trial-bar').tap()
    expect(s('.cad-loading .part-progress')).to_contain_text('版本不一致')
    files[key]=original
    s('.cad-loading .part-progress button').tap()
    expect(s('#sv-run')).to_be_visible()
    ctx.set_offline(True)
    s('#sv-run').tap()
    expect(s('#sl-study .part-progress button')).to_be_visible()
    ctx.set_offline(False)
    s('#sl-study .part-progress button').tap()
    expect(s('#sv-summary')).to_contain_text('0.003',timeout=30000)
    p.screenshot(path=OUT/'bar.png')
    s('#sl-back').tap()
    expect(s('#cadCount')).to_contain_text('1')
    before=p.evaluate("localStorage['cae.domain.v1']")
    p.wait_for_timeout(300)
    assert events==[None,'example_click','plate_start','plate_complete','model_click',
                    'free_start','free_complete','example_click','solid_start','solid_complete'],events
    p.goto(DOMAIN+'?utm_source=zhihu#my-studies')
    expect(s('#cadCount')).to_contain_text('1')
    assert before==p.evaluate("localStorage['cae.domain.v1']")
    ctx.set_offline(True)
    s('#cadFolder summary').tap()
    s('#cadList button').first.tap()
    expect(s('#sl-sim')).to_be_enabled()
    s('#sl-sim').tap()
    expect(s('#sv-summary')).to_contain_text('0.003')
    assert not errors,errors
    ctx.close()
    print('SPLIT_OK 31.529 MPa, diagnostic, replay, corrupt CAD + offline solve retry, 0.003 mm, projects',flush=True)

def cad(browser):
    ctx,p,s,events,errors=context(browser,'save')
    p.goto(DOMAIN+'?utm_source=zhihu#trial-create')
    s('#fx-tools [data-tool=box]').tap()
    s('#fx-apply').tap()
    s('#fx-lift').tap()
    s('#sl-apply').tap()
    expect(s('#sl-sim')).to_be_enabled()
    with p.expect_download() as ex:
        s('#sl-save').tap()
    path=OUT/'extrude.stl'
    ex.value.save_as(path)
    draft=p.evaluate("localStorage['cae.domain.v1']")
    # Reload while the original 2D editor is still open behind the 3D view.
    p.goto(DOMAIN+'?utm_source=zhihu&lang=en#my-studies')
    expect(s('#cadImport')).to_be_visible()
    expect(s('#free2')).not_to_be_visible()
    assert draft==p.evaluate("localStorage['cae.domain.v1']")
    with p.expect_file_chooser() as ex:
        s('#cadImport').tap()
    ex.value.set_files(path)
    expect(s('#sl-details')).to_contain_text('9600 mm³',timeout=15000)
    assert s('.sl-camera button').evaluate_all("""bs=>bs.every(b=>{
      const r=b.getBoundingClientRect()
      return r.left>=0 && r.right<=innerWidth && b.scrollWidth<=b.clientWidth+1 &&
             getComputedStyle(b).whiteSpace==='nowrap'
    })""")
    expect(s('#sl-sim')).to_be_enabled()
    p.screenshot(path=OUT/'import.png')
    print('LAZY_STL_OK',s('#sl-details').inner_text(),flush=True)
    p.goto(DOMAIN+'?utm_source=zhihu&lang=zh#my-studies')
    s('#cadCreate').tap()
    s('#sl-apply').tap()
    expect(s('#sl-details')).to_contain_text('38400')
    expect(s('#sl-sim')).to_be_enabled()
    print('CAD_CREATE_OK',s('#sl-details').inner_text(),flush=True)
    assert not errors,errors
    ctx.close()


def metrics(browser):
    for mode in ('off','doNotTrack','globalPrivacyControl','links','early','full'):
        ctx,p,s,events,errors=context(browser,'save')
        if mode in ('doNotTrack','globalPrivacyControl'):
            ctx.add_init_script("Object.defineProperty(navigator,'"+mode+"',{value:"+
                                ("'1'" if mode=='doNotTrack' else 'true')+"})")
        link=DOMAIN+('pocket/' if mode=='full' else '')+'?utm_source=zhihu&extra=secret'
        if mode=='early':
            session=ctx.new_cdp_session(p)
            session.send('Network.enable')
            session.send('Network.emulateNetworkConditions',dict(offline=False,latency=30,
                         downloadThroughput=13000, uploadThroughput=13000))
            p.goto(link,wait_until='commit')
            s('#trial-create').tap()
            assert p.evaluate("document.readyState==='loading'")
            expect(s('#fx-board')).to_be_visible(timeout=30000)
            expected=[None,'model_click']
        elif mode=='links':
            p.set_viewport_size({'width':1366,'height':800})
            p.goto(link)
            s('#trial a[href="'+REPO+'"]').first.tap()
            s('#trial a[href$=".apk"]').first.tap()
            expected=[None,'repo_click','apk_click']
        else:
            p.goto(link)
            if mode=='off':
                s('#trial-privacy summary').tap()
                s('#trial-opt').uncheck()
                p.reload()
            s('#trial-create').tap()
            expect(s('#fx-board')).to_be_visible()
            expected=[None,'model_click'] if mode=='full' else []
        p.wait_for_timeout(1700)
        assert events==expected and not errors,(mode,events,errors)
        ctx.close()
        print('PRIVACY_OK',mode,events,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site',type=Path,required=True,help='Standalone build with opt-in analytics')
    args=parser.parse_args()
    files=Files(args.site)
    offline=files.get(DOMAIN+'pocket/offline.html')
    assert offline and b'umami' not in offline and b'connect-src' not in offline
    for name,body in files.items():
        if name.endswith('.bin'):
            assert sha256(body).hexdigest()[:24] in name
            assert gzip.decompress(body)
    OUT.mkdir(parents=True,exist_ok=True)
    with local_https(files) as (flags,_),sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome',args=flags)
        cache_and_stream(b,files)
        manual(b,files)
        cad(b)
        metrics(b)
        b.close()
