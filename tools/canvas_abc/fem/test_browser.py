"""Browser end-to-end regression. Only the supplied batch and a disposable model are used."""
from pathlib import Path
import json
import sys
import tempfile
import threading
from playwright.sync_api import sync_playwright, expect
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from desktop import server
from fem.demo import create
from fem.workstation import OUT
from build import PAGE


def offline(browser, width):
    tab=browser.new_page(viewport={'width':width,'height':844},is_mobile=width<1000,has_touch=True)
    tab.set_default_timeout(5000)
    errors=[]
    tab.on('pageerror',lambda e:errors.append(str(e)))
    tab.on('request',lambda req:errors.append(req.url) if req.url.startswith('http') else None)
    tab.context.set_offline(True)
    tab.goto((OUT/'开孔板离线.html').as_uri())
    loc=tab.locator
    def tap(s):loc(s).tap()
    def submit():
        tap('#solve')
        expect(loc('#save')).to_be_enabled()
        return loc('#stress').inner_text()
    def prompt(text):
        tap('button[data-tab=talk]')
        loc('#say').fill(text)
        tap('#local')
        expect(loc('#suggest')).to_be_visible()
    tap('#plateFolder summary')
    tap('#sample')
    tap('#standard')
    s1=float(submit())
    if width==393:
        for msg,terms in [
          ('孔径改为 15 mm，改成铝',['铝','材料']),
          ('孔径改为 15 mm，把左端固定',['左端固定','边界']),
          ('加厚到 2 mm，保持总力，孔往右移一点',['往右移','孔位']),
          ('孔径15mm，改成铝，固定左侧，孔心向右',['铝','固定左侧','孔心向右']),
          ('厚度改成2mm同时换成神秘材质',['材质']),
          ('孔径改为15mm，换成泡沫',['泡沫']),
          ('孔径改为15mm，顺便倒角',['倒角']),
          ('加厚 2 mm，保持总力',['现厚 1','增加后为 3']),
          ('加厚到 2 mm，改成不锈钢',['不锈钢']),
          ('孔径不改为10mm',['未处理'])]:
            prompt(msg)
            assert all(t in loc('#suggest').inner_text() for t in terms),msg
            assert loc('#apply').is_hidden()
            tap('button[data-tab=design]')
            tap('#solve')
            expect(loc('#suggest')).to_be_visible()
            assert loc('[name=diameter]').input_value()=='20' and loc('[name=thickness]').input_value()=='1'
            assert float(loc('#stress').inner_text())==s1
            if '铝，固定' in msg:
                tab.screenshot(path=str(OUT/'blocked-intent.png'))
                tab.reload()
                expect(loc('#save')).to_be_enabled()
                assert loc('#apply').is_hidden()
            tap('#discard')
        for msg,term in [('板厚增加 2 mm，保持总力','板厚 3 mm'),
                         ('板厚增加到 2 mm，保持总力','板厚 2 mm'),
                         ('板厚翻倍，保持拉应力','板厚 2 mm')]:
            prompt(msg)
            assert term in loc('#suggest').inner_text(),msg
            tap('#discard')
        print('INTENTS_OK blocked 10, target/delta/factor 3')
    prompt('加厚一倍，载荷不变')
    assert '请明确' in loc('#suggest').inner_text()
    tap('#discard')
    prompt('加厚到2 mm，保持总力')
    tap('#apply')
    assert loc('#control').input_value()=='force'
    assert loc('#half').inner_text()=='500 N' and loc('#nominal').inner_text()=='5 MPa'
    assert loc('#kt').text_content()=='—'
    s2=float(submit())
    assert abs(s2/s1-.5)<.0001
    tap('button[data-tab=design]')
    tap('#standard')
    prompt('厚度改成2 mm，保持拉应力')
    tap('#apply')
    assert loc('#control').input_value()=='traction'
    assert loc('#load').inner_text()=='2000 N' and loc('#half').inner_text()=='1000 N'
    s3=float(submit())
    assert s3==s1
    tab.screenshot(path=str(OUT/f'stress-{width}.png'))
    tap('#focus')
    tap('#wire')
    tap('#steps button:nth-child(2)')
    assert '12 ' in loc('#note').text_content()
    tap('#view')
    tap('#play')
    tab.wait_for_timeout(480)
    assert int(loc('#scale').input_value())>0
    tap('#play')
    tap('#steps button:nth-child(4)')
    with tab.expect_download() as info:tap('#save')
    data=json.loads(info.value.path().read_bytes())
    assert data['load']['kind']=='traction' and data['p']['traction']==10
    tab.reload()
    expect(loc('#save')).to_be_enabled()
    assert loc('#control').input_value()=='traction' and float(loc('#stress').inner_text())==s3
    tap('button[data-tab=design]')
    loc('[name=diameter]').fill('15')
    assert loc('#save').is_disabled()
    assert float(submit())!=s3
    tap('button[data-tab=design]')
    loc('[name=diameter]').fill('90')
    tap('#solve')
    assert loc('#save').is_disabled() and loc('#error').inner_text()
    tap('#new')
    assert not loc('[name=diameter]').input_value()
    prompt('双孔板，直径20')
    assert '仅支持' in loc('#suggest').inner_text()
    tap('#discard')
    prompt('300 × 100 × 2 mm，孔径20 mm，单端合力1,000 N')
    assert '1000 N' in loc('#suggest').inner_text()
    tab.reload()
    prompt('弹性模量210000 MPa')
    assert '泊松比' in loc('#suggest').inner_text() and '1000 N' in loc('#suggest').inner_text()
    prompt('泊松比0.3')
    tap('#apply')
    assert loc('#control').input_value()=='force' and loc('#half').inner_text()=='500 N'
    assert float(submit())==s2
    # Enter only geometry on a new project. Preview is legal, solving is not.
    tap('#new')
    for name,value in [('length','300'),('width','100'),('diameter','20')]:
        loc(f'[name={name}]').fill(value)
    tap('#meshOpen')
    expect(loc('#meshNodes')).to_have_text('143')
    tap('#meshSolve')
    assert loc('#mesher').is_visible() and loc('#save').is_disabled()
    tap('#meshNext')
    expect(loc('#meshNodes')).to_have_text('475')
    tap('#meshRings button:last-child')
    expect(loc('#meshNodes')).to_have_text('625')
    tap('#meshKeep')
    for name,value in [('thickness','1'),('young','210000'),('poisson','0.3'),('traction','10')]:
        loc(f'[name={name}]').fill(value)
    tap('#meshOpen')
    expect(loc('#meshNodes')).to_have_text('625')
    tap('#meshSolve')
    expect(loc('#save')).to_be_enabled()
    assert '12 段' in loc('#note').text_content()
    tap('#steps button:last-child')
    expect(loc('#stress')).to_have_text('31.528')
    expect(loc('#stats')).to_contain_text('4,608')
    with tab.expect_download() as info:tap('#save')
    data=json.loads(info.value.path().read_bytes())
    assert data['refine']==2 and data['rows'][-1]['nn']==9409 and data['rows'][1]['ne']==288
    assert data['audit']['complete'] and all(data['audit']['checks'].values())
    tab.reload()
    expect(loc('#save')).to_be_enabled()
    expect(loc('#stress')).to_have_text('31.528')
    tap('button[data-tab=design]')
    tap('#meshOpen')
    tap('#meshSteps button:last-child')
    tap('#meshRings button:nth-child(2)')
    expect(loc('#meshNodes')).to_have_text('8,245')
    tab.screenshot(path=str(OUT/f'preview-{width}.png'))
    tap('#meshBack')
    assert loc('#save').is_enabled()
    tap('#meshOpen')
    tap('#meshRings button:first-child')
    tap('#meshKeep')
    assert loc('#save').is_disabled() and loc('#stress').text_content()=='—'
    tap('#undo')
    assert '扩大加密' in loc('#meshHint').text_content()
    assert float(submit())==31.528
    assert not errors,errors
    if width==393:
        tap('button[data-tab=design]')
        tap('#reset')
        submit()
        tap('button[data-tab=design]')
        tap('#standard')
        submit()
        tap('button[data-tab=history]')
        expect(loc('#records article').nth(0)).to_contain_text('本机复核通过')
        expect(loc('#records article').nth(1)).to_contain_text('仅诊断')
        tab.screenshot(path=str(OUT/'history-review.png'))
        tab.reload()
        expect(loc('#records article').nth(1)).to_contain_text('仅诊断')
    print('OFFLINE',width,s1,s2,s3,flush=True)
    tab.close()

def checkpoint_fallback(browser):
    # Browser fault injection only. Separately exercise the Android private file on the AVD.
    tab=browser.new_page(viewport={'width':393,'height':850},has_touch=True)
    tab.add_init_script("""window.Device={
        readBook:()=>sessionStorage.getItem('archive'),
        checkpoint:data=>{sessionStorage.setItem('archive',data);return true}
    }""")
    tab.goto((OUT/'开孔板离线.html').as_uri())
    tab.tap('#plateFolder summary')
    tab.tap('#sample')
    tab.tap('#standard')
    tab.tap('#solve')
    expect(tab.locator('#save')).to_be_enabled()
    assert tab.evaluate("JSON.parse(sessionStorage.archive).projects[0].records[0].rows.length")==4
    # Start another page in the same tab and simulate a lost WebView cache.
    tab.goto((OUT/'开孔板离线.html').as_uri()+'?checkpoint')
    tab.add_init_script("localStorage.clear()")
    tab.reload()
    expect(tab.locator('#save')).to_be_enabled()
    expect(tab.locator('#stress')).to_have_text('31.529')
    tab.close()
    print('CHECKPOINT_FALLBACK_OK simulated cache loss',flush=True)


def desktop(browser, library):
    with tempfile.TemporaryDirectory(dir=OUT) as d:
        root=Path(d)
        create(root)
        with server(root,library=library) as srv:
            threading.Thread(target=srv.serve_forever,daemon=True).start()
            tab=browser.new_page(viewport={'width':1390,'height':910})
            tab.set_default_timeout(7000)
            try:
                origin='http://'+srv.host
                tab.goto(origin+'/#solve-a')
                tab.frame_locator('#analysis').locator('#solve:enabled').wait_for()
                f=next(a for a in tab.frames if a.url.endswith('/analysis'))
                assert 'STEP' in f.locator('#origin').inner_text()
                f.click('#solve')
                expect(f.locator('#save')).to_be_enabled()
                if library:
                    f.click('#saved')
                    expect(f.locator('#state')).to_have_text('对照未通过')
                    f.click('#focus');f.click('#wire')
                    tab.screenshot(path=str(OUT/'square-check.png'))
                    f.click('#standard')
                    f.click('#solve')
                    f.click('#saved')
                    expect(f.locator('#state')).to_have_text('双重复核通过')
                    tab.screenshot(path=str(OUT/'reference-check.png'))
                    f.click('button[data-tab=history]')
                    expect(f.locator('#records article').nth(0)).to_contain_text('双重复核通过')
                    expect(f.locator('#records article').nth(1)).to_contain_text('对照未通过')
                    tab.screenshot(path=str(OUT/'history-ccx.png'))
                    f.click('button[data-tab=design]')
                f.click('#standard')
                f.select_option('#control','force')
                f.fill('[name=thickness]','2')
                f.click('#solve')
                expect(f.locator('#save')).to_be_enabled()
                assert f.locator('#nominal').inner_text()=='5 MPa'
                f.click('#ccx')
                f.fill('[name=diameter]','19')
                expect(f.locator('#save')).to_be_disabled()
                expect(f.locator('#jobs article').first).to_contain_text('最细 Kt',timeout=60000)
                assert f.locator('#kt').inner_text()=='—' and not f.locator('#remote').inner_text()
                f.click('button[data-tab=history]')
                assert '已归档' in f.locator('#jobs').inner_text()
                assert tab.request.post(origin+'/ccx',data={}).status==403
                f.click('button[data-tab=design]')
                f.click('#standard')
                f.click('#meshOpen')
                f.click('#meshSteps button:last-child')
                f.click('#meshRings button:last-child')
                f.click('#meshSolve')
                expect(f.locator('#save')).to_be_enabled()
                expect(f.locator('#saved')).to_be_hidden()
                f.click('#ccx')
                expect(f.locator('#state')).to_have_text('双重复核通过',timeout=60000)
                expect(f.locator('#remote')).to_contain_text('3.1596')
                tab.screenshot(path=str(OUT/'desktop-rings.png'))
                print('DESKTOP_INTEGRATION_OK stale result archived, unauthorized rejected, actual refined CCX match',flush=True)
            finally:
                tab.close();srv.shutdown()


if __name__=='__main__':
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        for w in (360,393,820,1366):offline(b,w)
        checkpoint_fallback(b)
        if '--browser-only' not in sys.argv:
            desktop(b,Path(sys.argv[1]) if len(sys.argv)>1 else None)
        b.close()
