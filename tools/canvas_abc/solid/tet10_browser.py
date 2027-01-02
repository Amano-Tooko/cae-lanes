"""Offline TET10: touch/edit/re-open, integration points, and result invalidation."""
import json
from pathlib import Path
import sys
import time

from playwright.sync_api import expect, sync_playwright

root = Path(__file__).resolve().parents[3] / 'build'
out = root/'tet-qa'
out.mkdir(parents=True, exist_ok=True)
url = Path(sys.argv[1]).resolve().as_uri()


def exercise(b, lang, width):
    p = b.new_page(viewport=dict(width=width,height=844),is_mobile=width<800,has_touch=True)
    p.context.set_offline(True)
    p.set_default_timeout(7000)
    errors = []
    p.on('pageerror',lambda e:errors.append(str(e)[:160]))
    p.on('request',lambda r:errors.append('network') if r.url.startswith('http') else None)
    s = lambda key:p.locator('#'+key)
    tap = lambda key:s(key).tap()
    def snap(stage):
        p.wait_for_timeout(220)
        p.screenshot(path=out/f'{lang}-{stage}.png')
        assert s('solidLab').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        assert not errors, errors
    def solve(stage):
        start=time.perf_counter()
        tap('sv-run')
        expect(s('sv-results')).to_be_visible(timeout=24000)
        print(lang,stage,round(1000*(time.perf_counter()-start)),s('sv-status').inner_text(),flush=True)
        with p.expect_download() as info:
            tap('sv-export')
        path=out/f'{lang}-{stage}.json'
        info.value.save_as(path)
        data=json.loads(path.read_bytes())
        assert data['schema']=='cae-mechanics-2' and data['assessment']['ok']
        assert data['element']=='TET10' and len(data['levels'])==3
        r=data['levels'][-1]
        assert len(r['S'])==4*len(r['T']) and r['resources']['free']==3240
        return r['probes'][0][2]
    try:
        p.goto(url+'?lang='+lang+'#trial-bar')
        s('sv-analysis').select_option('static')
        expect(s('sv-element')).to_have_value('TET4')
        tap('sv-bend')
        snap('setup')
        u=solve('full')
        assert abs(u+.021488304)<1e-8
        s('sv-field').select_option(index=5)
        snap('stress')
        tap('sv-cut')
        canvas=p.locator('#solidLab canvas').first.bounding_box()
        p.touchscreen.tap(canvas['x']+canvas['width']/2,canvas['y']+canvas['height']/2)
        expect(s('sv-query')).to_contain_text('IP4')
        s('sv-query').scroll_into_view_if_needed()
        snap('probe')
        tap('sl-back')
        p.goto(url+'?lang='+lang+'#my-studies')
        p.reload()
        if not s('cadFolder').evaluate('el=>el.open'):
            tap('cadCount')
        s('cadList button').first.tap()
        tap('sl-sim')
        expect(s('sv-summary')).to_contain_text('3240')
        tap('sv-edit')
        expect(s('sv-element')).to_have_value('TET10')
        row=s('sv-items .ax-condition').last
        row.locator('input').nth(2).fill('-50')
        expect(s('sv-view')).to_be_disabled()
        expect(s('sv-export')).to_be_disabled()
        assert abs(solve('half')-u/2)<1e-10
        snap('half')
        tap('sv-edit')
        s('sv-material').evaluate('e=>e.open=true')
        s('sv-n0').fill('.45')
        tap('sv-run')
        expect(s('sv-results')).to_be_visible(timeout=24000)
        expect(s('sv-status')).to_contain_text('仅诊断' if lang=='zh' else 'iagnostic')
        expect(s('sv-summary')).to_contain_text('应变能未收敛' if lang=='zh' else 'Energy not converged')
        expect(s('sv-source option').first).to_have_text('WASM · TET10')
        s('sv-summary').scroll_into_view_if_needed()
        snap('diagnostic')
        tap('sv-edit')
        for select,value in [('sv-joint','contact'),('sv-analysis','modal')]:
            if select=='sv-joint':
                s('sv-mate').evaluate('e=>e.open=true')
            s(select).select_option(value)
            tap('sv-run')
            expect(s('sv-status')).to_contain_text('TET4')
            expect(s('sv-view')).to_be_disabled()
            expect(s('sv-element')).to_have_value('TET10')
            if select=='sv-joint':
                s('sv-joint').select_option('none')
        s('sv-element').select_option('TET4')
        expect(s('sv-axial')).to_be_visible()
        print('TET10_OFFLINE_OK',lang,width)
    except Exception:
        print(errors,p.locator('#sv-status').all_text_contents())
        p.screenshot(path=out/'failure.png')
        raise
    finally:
        p.close()


with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome')
    for pair in [('zh',393),('en',1366)]:
        exercise(browser,*pair)
    browser.close()
