"""Test the static site in a subdirectory and optionally check a dedicated local worker."""
import argparse
import shutil
import tempfile
import threading
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from playwright.sync_api import sync_playwright

parser=argparse.ArgumentParser()
parser.add_argument("--local",help="Explicit test server URL. Runs one real three-level beam.")
args=parser.parse_args()
with tempfile.TemporaryDirectory() as tmp,sync_playwright() as pw:
    shutil.copytree("viewer_demo",Path(tmp)/"cae-lanes")
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=tmp))
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(channel="chrome")
    errors=[]
    pages=[]
    for k in ("beam","plate"):
        page=browser.new_page()
        pages.append(page)
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.on("request",lambda r:errors.append(r.url) if not r.url.startswith("http://127.0.0.1:") else None)
        page.goto(f"http://127.0.0.1:{server.server_port}/cae-lanes/")
        page.wait_for_selector("[data-ready=beam4]")
        assert not page.is_visible("#edit")
        page.click("#"+k+"Entry")
        page.click("#tour")
        page.wait_for_selector("#caption:not([hidden])")
    if args.local:
        page=browser.new_page()
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(args.local)
        page.wait_for_selector("[data-ready=beam4]")
        page.click("#edit")
        page.fill("#count","3")
        page.click("#submit")
        page.wait_for_selector("#close:enabled",timeout=90000)
        assert "mesh_converged" in page.locator("#estimate").text_content(),page.locator("#estimate").text_content()
        assert "已阻断" in page.locator("#progress").text_content()
        page.click("#close")
        page.wait_for_selector("[data-ready^=job]")
        with page.expect_download() as file:
            page.select_option("#export",index=7)
        assert "禁止交付" in file.value.path().read_text(encoding="utf8")
        print("DIAGNOSTIC_OK")
    for i,page in enumerate(pages):
        page.wait_for_selector("#caption[hidden]",state="attached",timeout=30000)
        assert page.evaluate("index===rows.length-1 && $('metric').selectedIndex===1 && report.passed")
        if i:assert page.evaluate("selected.n[0]===data.crown")
    assert not errors,errors
    browser.close()
    server.shutdown()
    print("TOURS_OK")
