"""Playwright review. Use --live for one anonymous public GitHub API read.
Serve the candidate from disk under the Pages origin. Never write to GitHub.
"""
import argparse
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright

args = argparse.ArgumentParser()
args.add_argument("--live", action="store_true")
args.add_argument("--local")
options = args.parse_args()
site = "https://amano-tooko.github.io/cae-lanes/"
repo = "https://github.com/Amano-Tooko/cae-lanes"
api = "https://api.github.com/repos/Amano-Tooko/cae-lanes"
out = Path("build/support")
out.mkdir(parents=True, exist_ok=True)
errors, calls = [], []
mode = "live" if options.live else "limit"
cache = "cae-lanes:stars:v1"


def serve(route):
    url = route.request.url
    if url.startswith(site):
        name = urlsplit(url).path[len("/cae-lanes/"):] or "index.html"
        assert Path(name).name == name
        route.fulfill(path=Path("viewer_demo") / name)
    elif url == api:
        assert "authorization" not in route.request.all_headers()
        assert "cookie" not in route.request.all_headers()
        assert "referer" not in route.request.all_headers()
        calls.append(mode)
        if mode == "live":
            route.continue_()
        elif mode == "limit":
            route.fulfill(status=403, headers={"Access-Control-Allow-Origin": "*",
                                               "X-RateLimit-Remaining": "0"})
        else:
            route.abort("internetdisconnected")
    elif url.startswith(repo):
        route.fulfill(body="Link test only")
    else:
        errors.append(url)
        route.abort()


def ready(k):
    p.wait_for_selector('[data-ready="' + k + '"]')
    p.wait_for_timeout(300)


def shot(name):
    p.screenshot(path=out / (name + ".png"))


def check_page(page):
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(10000)


with sync_playwright() as pw:
    b = pw.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport=dict(width=1536, height=960))
    ctx.route("**/*", serve)
    p = ctx.new_page()
    check_page(p)
    p.goto(site + "?case=beam&lang=zh")
    ready("beam4")
    p.wait_for_function("k=>localStorage.getItem(k)", arg=cache)
    assert len(calls) == 1
    if options.live:
        p.wait_for_selector("#starCount")
        print("Public count", p.inner_text("#starCount"), flush=True)
    for device, width, height in [("desktop", 1536, 960), ("mobile", 390, 844)]:
        p.set_viewport_size(dict(width=width, height=height))
        for lang, case in [("zh","beam"), ("en","beam"), ("zh","plate"), ("en","plate")]:
            p.goto(site + "?case=" + case + "&lang=" + lang + "&record=1")
            ready("beam4" if case == "beam" else "plate6")
            if case == "plate":
                p.click("#theme")
                p.check("#full")
                p.click("#rim")
            p.wait_for_timeout(320)
            assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
            assert p.evaluate("document.querySelectorAll('#studies button').length===3")
            assert p.evaluate("Array.from(document.querySelectorAll('#studies button')).every(e=>e.scrollWidth<=e.clientWidth)")
            shot(device + "-" + case + "-" + lang)
            if case == "plate" and lang == "en":
                p.click("#feedback summary")
                shot(device + "-menu")
                p.keyboard.press("Escape")
    assert len(calls) == 1
    for w in (320, 360, 430, 561, 760, 761, 800, 940, 980, 1024, 1280, 1366):
        p.set_viewport_size(dict(width=w, height=850))
        assert p.evaluate("document.documentElement.scrollWidth<=innerWidth"), w
        assert p.evaluate("Array.from(document.querySelectorAll('#studies button')).every(e=>e.scrollWidth<=e.clientWidth)"), w
    print("Layout and cache OK", flush=True)
    p.set_viewport_size(dict(width=1536, height=960))
    p.goto(site)
    ready("beam4")
    p.wait_for_timeout(1100)
    p.click("#plateEntry")
    ready("plate6")
    p.wait_for_selector("#support")
    shot("support-zh")
    p.click("#lang")
    assert "Found this demo useful?" in p.inner_text("#support")
    p.click("#solo")
    assert not p.is_visible("#support")
    p.keyboard.press("Escape")
    assert p.is_visible("#support")
    with p.expect_download() as dl:
        p.select_option("#export", index=1)
    dl.value.save_as(out/"model.png")
    assert (out/"model.png").read_bytes().startswith(b"\x89PNG")
    p.click("#dismiss")
    assert not p.is_visible("#support")
    p.reload()
    ready("beam4")
    p.click("#play")
    p.wait_for_timeout(6350)
    assert p.evaluate("running && phase !== 1") and not p.is_visible("#support")
    p.click("#play")
    print("Dismiss, reload, focus, PNG and playback OK", flush=True)
    for link in ("bug","feature","manual","repository","star"):
        if link != "star":
            p.click("#feedback summary")
        target = p.locator("#"+link)
        href = target.get_attribute("href")
        if link in ("bug","feature"):
            params = parse_qs(urlsplit(href).query)
            assert params["template"][0] == ("bug_report.md" if link=="bug" else "feature_request.md")
            assert set(params) == {"template","title"}
        elif link == "manual":
            assert href == repo + "/blob/main/docs/viewer/README.md"
        else:
            assert href == repo
        with ctx.expect_page() as tab:
            target.click()
        tab.value.wait_for_url(href)
        assert tab.value.evaluate("window.opener === null")
        tab.value.close()
    print("All five external links OK", flush=True)
    for mode in ("limit","offline"):
        p.evaluate("k=>localStorage.setItem(k,JSON.stringify({at:Date.now()-21600001,count:0}))",cache)
        before = len(calls)
        p.reload()
        ready("beam4")
        p.wait_for_function("k=>JSON.parse(localStorage.getItem(k)).count===null",arg=cache)
        assert len(calls) == before+1 and not p.is_visible("#starCount")
        assert p.is_visible("#star")
        p.reload()
        ready("beam4")
        p.wait_for_timeout(800)
        assert len(calls) == before+1
    print("Expiry, 403, disconnected and backoff OK", flush=True)
    # Offline browser, including the data packets; no network grants.
    ctx.close()
    offline = b.new_context(offline=True, viewport=dict(width=1440, height=900))
    p = offline.new_page()
    check_page(p)
    p.on("request", lambda r: None if r.url.startswith("file:") else errors.append(r.url))
    file_url = Path("viewer_demo/index.html").resolve().as_uri()
    p.goto(file_url + "?record=1")
    ready("beam4")
    p.click("#play")
    p.wait_for_timeout(6350)
    assert not p.is_visible("#support")
    p.click("#play")
    p.click("#feedback summary")
    p.uncheck("#record")
    for i in range(5):
        p.evaluate("i=>{ $('level').value=i; $('level').dispatchEvent(new Event('input')); }",i)
        ready("beam"+str(i))
        if i < 4:
            assert not p.is_visible("#support")
    p.wait_for_selector("#support")
    p.click("#feedback summary")
    p.check("#record")
    assert not p.is_visible("#support")
    p.evaluate("localStorage.clear()")
    p.goto(file_url)
    ready("beam4")
    p.click("#play")
    p.wait_for_timeout(2900)
    assert not p.is_visible("#support")
    p.wait_for_selector("#support")
    assert p.evaluate("running")
    offline.close()
    print("Offline file, recording, refinement and animation trigger OK", flush=True)

    if options.local:
        # Only use a dedicated test server. This submits a real three-level beam.
        assert urlsplit(options.local).hostname == "127.0.0.1"
        p = b.new_page(viewport=dict(width=1536,height=960))
        check_page(p)
        origin = options.local.rstrip("/") + "/"
        p.on("request",lambda r: None if r.url.startswith(origin) else errors.append(r.url))
        p.goto(origin)
        ready("beam4")
        assert not p.is_visible("#starCount")
        shot("local")
        p.click("#edit")
        p.fill("#count","3")
        p.click("#submit")
        p.wait_for_selector("#close:enabled",timeout=90000)
        assert "mesh_converged" in p.inner_text("#estimate"),p.inner_text("#estimate")
        assert "已阻断" in p.inner_text("#progress")
        p.click("#close")
        p.wait_for_selector("[data-ready^=job]")
        p.wait_for_selector("#support")
        shot("local-result")
        p.click("#feedback summary")
        for link in ("#bug","#feature"):
            href = p.get_attribute(link, "href")
            assert "本地查看器" in parse_qs(urlsplit(href).query)["title"][0]
            assert p.evaluate("nameKey") not in href
        print("Local diagnostic, no outbound requests and private title OK",flush=True)
    assert not errors,errors
    b.close()
    print("SUPPORT_OK")
