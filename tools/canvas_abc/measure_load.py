"""Measure local TLS transfers in a fresh browser profile. No external host is reachable."""
import argparse
import json
from pathlib import Path
from time import monotonic

from test_site_cn import DOMAIN, local_https, sync_playwright, ROOT

OUT = ROOT / 'build/load-qa'


class Files(dict):
    """Count bytes served independently of navigation timing and JS progress."""
    def __init__(self, site):
        super().__init__((DOMAIN + path.relative_to(site).as_posix(), path.read_bytes())
                         for path in site.rglob('*') if path.is_file())
        self.requests = []

    def __getitem__(self, key):
        data = super().__getitem__(key)
        self.requests.append((key[len(DOMAIN):], len(data)))
        return data


def profile(browser, files, rate, variant):
    ctx = browser.new_context(locale='zh-CN', viewport={'width': 390, 'height': 844},
                              has_touch=True, is_mobile=True, service_workers='block')
    # Neither real analytics nor a live site is contacted.
    ctx.add_init_script("Object.defineProperty(navigator,'doNotTrack',{value:'1'})")
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(270000)
    cdp = ctx.new_cdp_session(page)
    cdp.send('Network.enable')
    if rate:
        cdp.send('Network.emulateNetworkConditions', dict(offline=False, latency=100,
                 downloadThroughput=rate, uploadThroughput=rate))
    rows = []
    for mode in ['cold', 'warm']:
        files.requests.clear()
        t = monotonic()
        page.goto(DOMAIN, wait_until='commit')
        while not page.evaluate("!!document.getElementById('trial-create')?.onclick"):
            assert monotonic()-t < 60
            page.wait_for_timeout(20)
        ready = monotonic()
        page.wait_for_load_state()
        t1 = monotonic()
        page.locator('#trial-create').tap()
        page.wait_for_selector('#fx-board')
        t2 = monotonic()
        page.locator('#fx-tools [data-tool=box]').tap()
        page.locator('#fx-apply').tap()
        page.locator('#fx-selection').filter(has_text='4 顶点').wait_for(timeout=3000)
        row = dict(build=variant, profile=mode, Bps=rate, button_s=round(ready-t,3),
                   home_s=round(t1-t,3), tap_to_board_s=round(t2-t1,3),
                   rectangle_s=round(monotonic()-t1,3), transfers=files.requests.copy(),
                   app_bytes=sum(n for key,n in files.requests if key.startswith('pocket/')))
        print(json.dumps(row),flush=True)
        assert not errors, errors
        if variant=='new':
            assert not any('cad-' in path or 'replay-' in path for path,_ in files.requests)
            assert row['app_bytes'] < 160000 if mode=='cold' else row['app_bytes']==0
        rows.append(row)
        page.screenshot(path=OUT/f'{variant}-{rate}-{mode}.png')
        if variant=='old' and rate==3000:
            break  # the old no-store warm transfer is measured at 40 kB/s
    ctx.close()
    return rows


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--site',type=Path,required=True)
    cli.add_argument('--build', choices=('old','new'),default='new')
    cli.add_argument('--rates',nargs='+',type=int,default=[0,40000,3000])
    args=cli.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    assets=Files(args.site)
    with local_https(assets) as (flags,_), sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge',args=flags)
        print('Loopback Edge',browser.version,flush=True)
        for rate in args.rates:
            rows=profile(browser,assets,rate,args.build)
            (OUT/f'{args.build}-{rate}.json').write_text(json.dumps(rows,indent=2),'utf8')
        browser.close()
