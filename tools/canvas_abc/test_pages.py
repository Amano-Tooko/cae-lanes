"""Exercise only the staged public HTML, including touch, WebGL and offline calculation."""
import argparse
import json
import math
from pathlib import Path

from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'build'/'pocket-check'
URL='https://amano-tooko.github.io/cae-lanes/pocket/'


def exercise(browser,site,width,height,movie):
    p=browser.new_page(locale='zh-CN',viewport={'width':width,'height':height},is_mobile=width<800,has_touch=width<800)
    errors=[]
    requests=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    def local(r):
        requests.append(r.request.url)
        if r.request.url==URL:r.fulfill(path=site/'pocket/index.html',content_type='text/html; charset=utf-8')
        else:r.abort()
    p.route('https://**/*',local)
    p.goto(URL)
    p.context.set_offline(True)
    sel=p.locator
    def tap(k):
        (sel(k).tap if width<800 else sel(k).click)()
    expect(sel('#trial-bar')).to_be_visible()
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    p.screenshot(path=OUT/f'start-{width}.png')
    expect(sel('#trial a[href="../"]')).to_have_count(1)
    expect(sel('#trial a[href$="/v0.8.0/CAE-Pocket-beta.apk"]')).to_have_count(1)
    assert not sel('#cad-occBin').count() and not sel('#cp-open').is_visible()
    tap('#trial-bar')
    expect(sel('#sv-status')).to_contain_text('理论')
    tap('#sv-run')
    expect(sel('#sv-summary')).to_contain_text('平衡与能量检查通过',timeout=30000)
    with p.expect_download() as dl:tap('#sv-export')
    path=OUT/f'bar-{width}.json'
    dl.value.save_as(path)
    result=json.loads(path.read_bytes())
    assert result['source']=='wasm' and result['assessment']['ok'] and len(result['levels'])==3
    for row in result['levels']:
        assert abs(row['tip'][0]-.003)<1e-8 and abs(row['energy']-3)<1e-5
        assert abs(row['reaction'][0]+2000)<1e-3 and all(abs(s[0]-10)<1e-4 for s in row['S'])
    tap('#sv-cut')
    tap('#sl-view')
    expect(sel('#sv-probe')).to_contain_text('10 MPa')
    p.screenshot(path=OUT/f'bar-{width}.png')
    tap('#sv-cut')
    tap('#sv-edit')
    sel('#sv-x').fill('0')
    expect(sel('#sv-export')).to_be_disabled()
    sel('#sv-z').fill('-400')
    tap('#sv-run')
    expect(sel('#sv-results')).to_be_visible(timeout=30000)
    expect(sel('#sv-summary')).to_contain_text('平衡与能量检查通过')
    expect(sel('#sv-status')).to_contain_text('网格未收敛 · 仅诊断')
    tap('#sv-play')
    p.wait_for_timeout(350)
    expect(sel('#sv-play')).to_have_text('暂停')
    tap('#sv-play')
    if width==393 and movie:
        frames=OUT/'frames'
        frames.mkdir(exist_ok=True)
        for i in range(40):
            # Record the same displacement slider as a user, at uniform phase intervals.
            scale=round(160*(1-math.cos(i*math.pi/20))/2)
            sel('#sv-scale').evaluate("(s,v)=>{s.value=v;s.dispatchEvent(new Event('input'))}",scale)
            expect(sel('#sv-amp')).to_contain_text('×'+str(scale)+' ')
            p.screenshot(path=frames/f'f{i:02}.png')
        print('Bending Fz = -400 N',sel('#sv-summary').inner_text()[:190])
    tap('#sl-back')
    tap('#trial-plate')
    tap('#standard')
    tap('#solve')
    expect(sel('#save')).to_be_enabled(timeout=30000)
    stress=float(sel('#stress').inner_text())
    assert abs(stress-31.529)<.002
    p.screenshot(path=OUT/f'plate-{width}.png')
    assert requests==[URL] and not errors,(requests,errors)
    print('POCKET_PAGES_OK',width,height,stress,len(result['levels'][-1]['T']),flush=True)
    p.close()


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--site',type=Path,default=ROOT/'build/pages')
    cli.add_argument('--frames',action='store_true')
    args=cli.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        for w,h in [(393,852),(360,800),(1366,850)]:
            exercise(browser,args.site,w,h,args.frames)
        local=browser.new_page(locale='zh-CN')
        local.context.set_offline(True)
        local.goto((args.site/'index.html').resolve().as_uri()+'?lang=en')
        local.wait_for_selector('body[data-ready=beam4]')
        local.locator('#feedback summary').click()
        expect(local.locator('#feedback a[href="'+URL+'"]')).to_have_text('Pocket · Android Beta')
        local.goto((args.site/'pocket/index.html').resolve().as_uri())
        local.locator('#trial-bar').click()
        local.locator('#sv-run').click()
        expect(local.locator('#sv-summary')).to_contain_text('平衡与能量检查通过',timeout=30000)
        print('OFFLINE_FILE_OK viewer link, local Pocket solve')
        browser.close()
