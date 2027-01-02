"""Touch the actual offline editor and Gmsh station with a synthetic bar."""
from pathlib import Path
import json
import sys
import threading
import uuid

from playwright.sync_api import sync_playwright, expect

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import desktop

out=desktop.OUT.parent/'mech-qa'
out.mkdir(parents=True,exist_ok=True)
offline=desktop.OUT/'cad04/CAE工程台.html'


def exercise(browser,url,width=393,remote=False,lang='zh',workbench=False):
    p=browser.new_page(viewport=dict(width=width,height=844),is_mobile=width<800,has_touch=True)
    p.set_default_timeout(5000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)[:190]))
    if not remote:
        p.context.set_offline(True)
        p.on('request',lambda r:errors.append('network') if r.url.startswith('http') else None)
    s=lambda key:p.locator('#'+key)
    tap=lambda key:s(key).tap()
    def snap(key):
        p.wait_for_timeout(280)
        p.screenshot(path=out/f'{key}-{lang}-{width}.png')
        assert not errors,errors
        assert s('solidLab').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    def solve():
        tap('sv-run')
        expect(s('sv-results')).to_be_visible(timeout=35000 if remote else 8000)
        print(s('sv-status').inner_text(),flush=True)
    def export(label):
        with p.expect_download() as info:
            tap('sv-export')
        target=out/f'{label}-{lang}-{width}.json'
        info.value.save_as(target)
        return json.loads(target.read_bytes())
    try:
        p.goto(url if remote else url+'?lang='+lang+('#trial-bar' if workbench else ''))
        if not workbench:
            tap('sv-example')
        s('sv-analysis').select_option('static')
        tap('sv-compress')
        if remote:
            s('sv-backend').select_option('grid')
        snap('setup')
        solve()
        snap('pressure')
        s('sv-field').select_option(index=11)
        snap('interface')
        canvas=p.locator('#solidLab canvas').first
        box=canvas.bounding_box()
        p.touchscreen.tap(box['x']+box['width']/2,box['y']+box['height']/2)
        expect(s('sv-probe')).to_contain_text('MPa')
        snap('probe')
        report=export('compression')
        assert report['schema']=='cae-mechanics-1'
        for r in report['levels']:
            assert abs(r['joint']['normal']-2000)<1e-4
            if not remote:
                assert abs(r['energy']-6)<1e-7
        if not remote:
            tap('sl-back')
            p.goto(url+'?lang='+lang+'#my-studies')
            p.reload()
            if not s('cadFolder').evaluate('el=>el.open'):
                tap('cadCount')
            s('cadList button').first.tap()
            tap('sl-sim')
            expect(s('sv-summary')).to_contain_text('2000')
            tap('sv-edit')
            tap('sv-addbc')
            row=s('sv-items .ax-condition').last
            face=row.locator('select').last
            opt=face.locator('option').filter(has_text='−Y').last
            face.select_option(opt.get_attribute('value'))
            row.locator('input').nth(1).fill('400')
            expect(s('sv-view')).to_be_disabled()
            solve()
            s('sv-field').select_option(index=11)
            snap('lift')
            lift=export('partial')
            j=lift['levels'][-1]['joint']
            assert 0<j['closed']<len(j['contact']) and not lift['assessment']['ok']
        tap('sv-edit')
        s('sv-analysis').select_option('modal')
        expect(s('sv-view')).to_be_disabled()
        tap('sv-axial')
        solve()
        snap('modes')
        tap('sv-play')
        p.wait_for_timeout(330)
        assert 'φ' in s('sv-amp').inner_text()
        tap('sv-play')
        s('sv-modes button').nth(1).tap()
        tap('sv-cut')
        snap('second')
        mode=export('modal')
        assert all(len(r['modes'])==4 for r in mode['levels'])
        assert abs(mode['levels'][-1]['modes'][0]['hz']/21031.8-1)<.01
        tap('sv-edit')
        if not s('sv-material').get_attribute('open')=='':
            s('sv-material summary').tap()
        s('sv-r0').fill('')
        tap('sv-run')
        expect(s('sv-results')).to_be_hidden()
        expect(s('sv-view')).to_be_disabled()
        if not remote and not workbench:
            # Make a second solid of different length. Pick it from this device,
            # bond it, add the end pressure by hand, then restore its snapshot.
            tap('sl-back')
            tap('cadCreate')
            for k,v in [('l','30'),('w','20'),('h','10')]:
                s('sl-'+k).fill(v)
            tap('sl-apply')
            expect(s('sl-details')).to_contain_text('6000 mm³')
            tap('sl-back')
            tap('sv-example')
            s('sv-analysis').select_option('static')
            tap('sv-compress')
            s('sv-joint').select_option('bond')
            other=s('sv-second option').filter(has_text='长方体').first
            s('sv-second').select_option(other.get_attribute('value'))
            expect(s('sv-status')).to_contain_text('已更新零件 B')
            expect(s('sv-items .ax-condition')).to_have_count(1)
            tap('sv-addbc')
            row=s('sv-items .ax-condition').last
            row.locator('select').first.select_option('pressure')
            face=row.locator('select').last
            face.select_option(face.locator('option').filter(has_text='+X').last.get_attribute('value'))
            row.locator('input').fill('10')
            solve()
            snap('bond')
            pair=export('bonded')
            assert pair['params']['bodies'][1]['volume']==6000
            assert abs(pair['levels'][-1]['joint']['normal']-2000)<1e-5
            tap('sl-back')
            p.reload()
            tap('cadCount')
            s('cadList button').first.tap()
            tap('sl-sim')
            expect(s('sv-summary')).to_contain_text('2000')
            tap('sv-edit')
            expect(s('sv-second')).to_have_value('stored')
            s('sv-offset1').fill('3')
            tap('sv-run')
            expect(s('sv-status')).to_contain_text('完全落在')
            expect(s('sv-view')).to_be_disabled()
        assert not errors,errors
        print('MECH_UI_OK',width,lang,'grid' if remote else 'offline',flush=True)
    except Exception:
        print('FAIL',errors,p.locator('#sv-status').all_text_contents(),flush=True)
        p.screenshot(path=out/'failure.png')
        raise
    finally:
        p.close()


if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        if '--web' in sys.argv:
            web=Path(sys.argv[sys.argv.index('--web')+1]).resolve().as_uri()
            exercise(b,web,390,lang='en',workbench=True)
        else:
            exercise(b,offline.as_uri())
        if '--quick' not in sys.argv:
            folder=out/uuid.uuid4().hex
            folder.mkdir()
            with desktop.server(folder,solids=True) as server:
                threading.Thread(target=server.serve_forever,daemon=True).start()
                try:
                    exercise(b,'http://'+server.host+'/solid',1366,True)
                finally:
                    server.shutdown()
        b.close()
