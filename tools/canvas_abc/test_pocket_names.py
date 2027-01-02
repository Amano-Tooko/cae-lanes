"""Check generated titles in a fresh Edge profile, then upgrade synthetic user projects."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


OUT = Path(__file__).resolve().parents[2]/'build/en-qa'
CASES = {
    'create': ('#fx-projects option:checked', '#fx-board', '01 · 2D project', '01 · 二维工程'),
    'plate': ('#project option:checked', '#meshOpen', 'Reference plate 01', '参考长板 01'),
    'bar': ('#sl-title[data-name]', '#sv-run', '3D axial bar', '三维轴拉校验'),
}


def phone(browser, lang, offline=True):
    # The requested language must win over a conflicting system preference.
    page = browser.new_page(viewport={'width':390, 'height':844}, is_mobile=True,
                            has_touch=True, locale='zh-CN' if lang=='en' else 'en-US')
    page.set_default_timeout(8000)
    if offline:
        page.context.set_offline(True)
    return page


def titles(browser, url, mode):
    for case,(selector,control,en,zh) in CASES.items():
        for lang,expected in [('en',en),('zh',zh)]:
            page = phone(browser,lang,mode=='offline')
            page.goto(url+f'?lang={lang}#trial-{case}')
            expect(page.locator(control)).to_be_visible()
            expect(page.locator(selector)).to_have_text(expected)
            expect(page.locator('html')).to_have_attribute('lang','en' if lang=='en' else 'zh-CN')
            if lang=='en':
                expect(page.locator('.locale-btn:visible').first).to_have_text('中文')
            page.screenshot(path=OUT/f'{mode}-{lang}-{case}.png')
            page.close()
            print('TITLE_OK',mode,lang,case,expected,flush=True)


def upgrade(browser, old, new):
    # Only the temporary copy changes. Keep the same file origin and browser profile.
    with TemporaryDirectory() as tmp:
        doc = Path(tmp)/'offline.html'
        doc.write_bytes(old.read_bytes())
        p = phone(browser,'zh')
        s = p.locator
        # Names intentionally indistinguishable from *other* automatic labels.
        custom2 = '参考长板 01'
        custom_plate = '01 · 二维工程'
        p.goto(doc.as_uri()+'?lang=zh#trial-create')
        s('#fx-exit').tap()
        s('#domainList article summary').tap()
        s('#domainList input').fill(custom2)
        s('#domainList details button').tap()
        s('#trial-plate').tap()
        s('#homeButton').tap()
        s('#plateFolder summary').tap()
        s('#rename').fill(custom_plate)
        s('#nameIt').tap()
        s('#trial-bar').tap()
        s('#sv-run').tap()
        expect(s('#sv-summary')).to_contain_text('0.003',timeout=30000)
        s('#sl-back').tap()
        expect(s('#cadList article')).to_have_count(1)
        snapshot = '["cae.domain.v1","cae/plate/v1/offline"].map(k=>localStorage.getItem(k))'
        before = p.evaluate(snapshot)
        assert all(before)
        p.goto('about:blank')
        doc.write_bytes(new.read_bytes())
        p.goto(doc.as_uri()+'?lang=en#my-studies')
        expect(s('html')).to_have_attribute('lang','en')
        expect(s('#domainList article>b')).to_have_text(custom2)
        expect(s('#list article>b')).to_have_text(custom_plate)
        expect(s('#cadList article>b')).to_contain_text('三维轴拉校验')
        assert p.evaluate(snapshot)==before
        s('#domainList .openDomain').tap()
        expect(s(CASES['create'][0])).to_have_text(custom2)
        s('#free2 .locale-btn').tap()
        expect(s(CASES['create'][0])).to_have_text(custom2)
        s('#free2 .locale-btn').tap()
        s('#fx-new').tap()
        expect(s(CASES['create'][0])).to_have_text('02 · 2D project')
        s('#fx-exit').tap()
        s('#plateFolder summary').tap()
        s('#list article button').tap()
        expect(s(CASES['plate'][0])).to_have_text(custom_plate)
        s('#homeButton').tap()
        s('#cadFolder summary').tap()
        s('#cadList article button').tap()
        expect(s(CASES['bar'][0])).to_have_text('三维轴拉校验')
        p.close()
        print('NAME_GUARD_OK 2D, plate, saved 3D, language switch, new number',flush=True)


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--offline',type=Path,required=True)
    cli.add_argument('--previous',type=Path)
    cli.add_argument('--site',type=Path,help='Optional local split build without analytics')
    args = cli.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel='msedge',headless=True)
        titles(browser,args.offline.resolve().as_uri(),'offline')
        upgrade(browser,args.previous or args.offline,args.offline)
        browser.close()
        if args.site:
            from test_site_cn import DOMAIN, local_https
            files = {DOMAIN+'index.html':(args.site/'index.html').read_bytes()}
            assert b'umami' not in files[DOMAIN+'index.html']
            files.update({DOMAIN+'pocket/'+f.name:f.read_bytes() for f in (args.site/'pocket').glob('*.bin')})
            with local_https(files) as (flags,_):
                browser = pw.chromium.launch(channel='msedge',args=flags,headless=True)
                titles(browser,DOMAIN,'split')
                browser.close()
