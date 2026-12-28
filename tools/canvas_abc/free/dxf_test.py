"""Drive the offline single file through the real picker and touch controls."""
from pathlib import Path
import json
import subprocess
from playwright.sync_api import sync_playwright, expect

OUT=Path(__file__).resolve().parents[3]/'build/abc/cad04'


def run(browser,width,height):
    page=browser.new_page(viewport=dict(width=width,height=height),has_touch=True,is_mobile=width<1000)
    page.set_default_timeout(7000)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)[:120]))
    page.on('request',lambda r:errors.append(r.url[:120]) if r.url.startswith('http') else None)
    page.context.set_offline(True)
    page.goto((OUT/'CAE工程台.html').as_uri())

    def el(k):
        return page.locator('#fx-'+k)

    def tap(k):
        el(k).tap()

    def tab(k):
        page.locator('[data-page='+k+']').tap()

    def start(name):
        with page.expect_file_chooser() as file:
            page.locator('#openDXF').tap()
        file.value.set_files(OUT/(name+'.dxf'))
        expect(el('import')).to_be_visible()

    def export(name):
        with page.expect_download() as file:
            tap('export')
        path=OUT/f'dxf-{name}-{width}.json'
        file.value.save_as(path)
        return json.loads(path.read_bytes())

    def point(x,y):
        b=el('board').bounding_box()
        k=min((b['width']-80)/55,(b['height']-88)/45)
        page.touchscreen.tap(b['x']+b['width']/2+(x-62.5)*k,b['y']+b['height']/2+(22.5-y)*k)

    start('branch')
    expect(el('diagnosis')).to_contain_text('分叉')
    assert el('acceptDXF').is_disabled()
    tap('cancelDXF')
    start('plain')
    expect(el('diagnosis')).to_contain_text('原图单位')
    assert el('acceptDXF').is_disabled()
    el('unit').select_option('4')
    expect(el('diagnosis')).to_contain_text('120 × 40 mm')
    tap('cancelDXF')
    expect(page.locator('#domainList article')).to_have_count(0)
    for case in ['plate','repair']:
        start(case)
        if case=='repair':
            expect(el('diagnosis')).to_contain_text('断口')
            assert el('acceptDXF').is_disabled()
            el('gap').select_option('0.01')
            expect(el('diagnosis')).to_contain_text('0.006 mm')
            page.screenshot(path=OUT/f'dxf-repair-{width}.png')
        tap('acceptDXF')
        expect(el('selection')).to_contain_text('4 顶点 / 2 孔')
        tab('bound')
        el('kind').select_option('fix')
        point(58,45)
        tap('put')
        el('kind').select_option('total')
        point(62.5,2.5)
        el('a').fill('0')
        el('b').fill('500')
        tap('put')
        tap('audit')
        expect(el('tips')).to_contain_text('(0, 500) N')
        tab('grid')
        el('E').fill('200000')
        if case=='repair':
            tap('spot')
            point(60,20)
        el('levels').get_by_text('48',exact=True).tap()
        expect(el('counts')).to_contain_text('最低质量')
        tap('run')
        expect(el('report')).to_contain_text('网格未收敛 · 仅诊断')
        data=export(case)
        r=data['results'][-1]
        assert data['review']['checks'] and not data['review']['mesh']
        assert data['model']['sourceDXF']['repairs']==int(case=='repair')
        assert abs(r['reaction'][1]+500)<1e-5 and r['quality']>.45
        if case=='plate':
            assert len(r['tri'])==2963 and abs(r['energy']-.410590178)<1e-7
        else:
            assert r['added']>500 and len(r['tri'])>4000
        tab('grid')
        el('t').fill('4')
        tab('result')
        expect(el('output')).to_be_hidden()
        expect(el('history')).to_contain_text('历史')
        tab('grid')
        tap('run')
        expect(el('output')).to_be_visible()
        new=export(case+'-thick')
        assert abs(new['results'][-1]['energy']/r['energy']-.5)<1e-8
        tab('sketch')
        page.locator('[data-tool=pick]').tap()
        point(65,30)
        el('r').fill('6')
        tap('apply')
        tab('result')
        expect(el('output')).to_be_hidden()
        page.reload()
        expect(el('empty')).to_be_visible()
        expect(el('output')).to_be_hidden()
        tap('exit')
    assert not errors,errors
    page.close()
    print('DXF_SOLVE_REVIEW_OK',width,height,flush=True)


if __name__=='__main__':
    subprocess.run(['node',str(Path(__file__).with_suffix('.cjs'))],check=True)
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='chrome')
        for size in [(393,844),(360,800),(820,1040),(1366,820)]:
            run(b,*size)
        b.close()
