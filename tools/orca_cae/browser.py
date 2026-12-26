"""Offline integration checks. Run directly with Python, Playwright and Chrome."""
import argparse
import json
from pathlib import Path
from time import monotonic

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[2]
PLUGIN = ROOT / "plugins" / "orca-cae-lanes"
OUT = ROOT / "build" / "orca-c1"
CATALOG = json.loads((ROOT / "viewer_demo/catalog.js").read_text("utf-8").strip()
                     .removeprefix("const cases=").removesuffix(";"))


def chart_label(row, is_plate):
    value = row["ccx"]["kt_gross"] if is_plate else row["tip_mean_mm"]
    return f"{value:.6f}" + ("" if is_plate else " mm")


def painted_pixels(scene):
    """Count model coverage in the preserved WebGL buffer, excluding the HTML overlay."""
    return scene.evaluate("""canvas => {
      const gl = canvas.getContext('webgl2');
      const pixels = new Uint8Array(canvas.width * canvas.height * 4);
      gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
      if (gl.getError() !== gl.NO_ERROR) throw Error("WebGL readback failed");
      let count = 0;
      for (let i = 3; i < pixels.length; i += 4) if (pixels[i]) count++;
      return count;
    }""")


def check_wheel_zoom(page, scene, rotated):
    # Probing can resize the stage. Hit-test the current canvas after releasing the drag.
    scene.hover()
    before = painted_pixels(scene)
    assert before > 400, "empty plate before zoom"
    scene.evaluate("""canvas => {
      canvas.addEventListener('wheel', event => {
        if (event.isTrusted && event.target === canvas && event.deltaY < 0)
          canvas.dataset.wheelIn = 'received';
      }, {once: true, passive: true});
    }""")
    page.mouse.wheel(0, -220)
    expect(scene).to_have_attribute("data-wheel-in", "received", timeout=5000)

    # Wheel dispatch can finish before the compositor presents the new frame.
    # This fitted plate has room to grow. A pan or overlay change alone must fail.
    deadline = monotonic() + 5
    while True:
        scene.evaluate("() => new Promise(resolve => requestAnimationFrame(resolve))")
        after = painted_pixels(scene)
        if after > before * 1.10 and scene.screenshot() != rotated:
            return {"before_pixels": before, "after_pixels": after}
        if monotonic() >= deadline:
            raise AssertionError(f"wheel received but zoom not rendered: {before} -> {after} pixels")


def exercise(browser):
    html = (PLUGIN / "index.html").read_text(encoding="utf-8")
    assert len(html.encode()) <= 10 * 1024**2
    assert html.count('type="application/octet-stream"') == 19
    assert not any(s in html for s in ("https://", "fetch(", "localStorage", "XMLHttpRequest", "WebSocket("))
    manifest = json.loads((PLUGIN / "orca-plugin.json").read_text(encoding="utf-8"))
    assert manifest["manifestVersion"] == 2 and manifest["execution"] == "sandboxed-ui"
    assert not manifest.get("capabilities") and "main" not in manifest
    assert manifest["contributes"]["panels"][0]["entry"] == "index.html"
    errors, requests, result = [], [], {"browser": browser.version, "levels": {}}
    ctx = browser.new_context(viewport={"width": 1080, "height": 780}, color_scheme="dark",
                              offline=True, service_workers="block")
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda e: errors.append(e.text[:200]) if e.type == "error" else None)
    # Give the parent a concrete site before Chromium isolates an opaque subframe.
    (OUT / "harness.html").write_text("<!doctype html><title>Panel test</title>", encoding="utf-8")
    page.goto((OUT / "harness.html").as_uri())
    ctx.on("request", lambda r: requests.append(r.url[:100]))
    page.set_default_timeout(14000)
    # Simulate the browser client's opaque sandbox. No localhost server or Orca instance.
    page.set_content('<style>*{margin:0;border:0}iframe{width:100vw;height:100vh;display:block}</style>'
                     '<iframe sandbox="allow-scripts"></iframe>')
    shell = """<!doctype html><html class="dark"><head>
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; connect-src 'none';
    script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; font-src data:;
    base-uri 'none'; form-action 'none'">
    <style>:root{--orca-background:#10161e;--orca-foreground:#e5edf6}</style>
    <script>window.orca=Object.freeze({on:(event,fn)=>{if(event==='theme')window.applyScheme=fn}})</script>"""
    started = monotonic()
    page.locator("iframe").evaluate("(frame,html)=>{frame.srcdoc=html}", shell + html)
    frame = page.frames[1]

    def ready(key):
        frame.wait_for_selector('body[data-ready="' + key + '"]')
        frame.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))")
        assert not errors, errors
        assert not requests, requests

    def fits():
        assert frame.evaluate("document.documentElement.scrollWidth <= innerWidth"), "panel overflow"

    def shot(name):
        fits()
        page.screenshot(path=OUT / (name + ".png"))

    ready("beam4")
    result["first_frame_seconds"] = round(monotonic()-started, 3)
    assert frame.evaluate("window.origin") == "null"
    assert frame.evaluate("document.documentElement.lang") == "en"
    scene = frame.locator("#scene")
    assert painted_pixels(scene) > 400
    shot("beam-en")
    frame.click("#target")
    assert "N" in frame.inner_text("#probe") and "mm" in frame.inner_text("#probe")
    frame.click("#play")
    expect(frame.locator("#scaleLabel")).not_to_have_text("110×")
    frame.click("#play")
    assert frame.inner_text("#scaleLabel") == "110×"
    frame.select_option("#field", "3")
    frame.select_option("#palette", index=1)
    assert "U3" in frame.inner_text("#probe")
    for key in ("beam", "plate"):
        plate = key == "plate"
        levels = CATALOG[key]["levels"]
        if plate:
            frame.click("#plateBtn")
            ready("plate6")
        for i, r in enumerate(levels):
            frame.locator("#steps button").nth(i).click()
            ready(key + str(i))
            value = frame.inner_text("#metric")
            assert value == chart_label(r, plate), (key, i, value)
            assert f"{r['nodes']:,}" in frame.inner_text("#nodeCount")
            assert f"{r['elements']:,}" in frame.inner_text("#elementCount")
            passed = "passed" in frame.inner_text("#verdict")
            assert passed == (i >= 4), (key, i, passed)
            assert not frame.inner_text("#probe").startswith("×")
            result["levels"][key + str(i)] = [value, passed]
        frame.locator(".point").nth(1).click()
        ready(key + "1")
        assert "Not converged" in frame.inner_text("#verdict")
        frame.locator(".point").last.click()
        ready(key + str(len(levels)-1))

    # Exercise actual canvas events rather than invoking the selection handler.
    box = scene.bounding_box()
    x, y = box["x"]+box["width"]*.63, box["y"]+box["height"]*.50
    page.mouse.click(x, y)
    assert "Element IP range" in frame.inner_text("#probe")
    before = scene.screenshot()
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x+65, y+45, steps=4)
    page.mouse.up()
    rotated = scene.screenshot()
    assert rotated != before, "rotation"
    result["zoom"] = check_wheel_zoom(page, scene, rotated)
    frame.click("#fit")
    frame.click("#full")
    assert frame.get_attribute("#full","aria-pressed") == "false"
    frame.click("#full")
    frame.select_option("#palette", index=0)
    frame.click("#rim")
    frame.click("#target")
    assert "31.594" in frame.inner_text("#probe")
    # The top-left sample remains in the plate after a probe changes panel height.
    assert frame.evaluate("""() => {
      const g = document.querySelector('#scene').getContext('webgl2');
      const px = new Uint8Array(4);
      g.readPixels(10, g.drawingBufferHeight - 10, 1, 1, g.RGBA, g.UNSIGNED_BYTE, px);
      return px[3] > 0;
    }""")
    shot("hole-en")
    frame.select_option("#field", "10")
    assert "von Mises" in frame.inner_text("#probe")
    frame.check("#wire")
    frame.click("#lang")
    assert "孔顶" in frame.inner_text("#metricLabel")
    frame.evaluate("""() => {
      const root=document.documentElement;
      root.className='light';
      root.style.setProperty('--orca-background','#f9fbfd');
      root.style.setProperty('--orca-foreground','#1c2a3b');
      applyScheme({colorScheme:'light'});
    }""")
    assert frame.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(249, 251, 253)"
    frame.locator("#steps button").nth(3).click()
    ready("plate3")
    frame.click("#rim")
    frame.click("#target")
    shot("mesh-zh")
    for width in (280, 320, 376, 520, 760, 960):
        page.set_viewport_size({"width": width, "height": 980})
        fits()
        frame.click("#lang")
        fits()
        frame.click("#lang")
    page.set_viewport_size({"width": 370, "height": 1120})
    frame.select_option("#field","4")
    frame.uncheck("#wire")
    frame.click("#rim")
    shot("sidebar-zh")
    frame.evaluate("""() => {
      for(let i=0;i<6;i++) {
        document.getElementById(i%2?'plateBtn':'beamBtn').click();
        document.getElementById('steps').children[i%4].click();
      }
      document.getElementById('beamBtn').click();
      document.getElementById('steps').children[2].click();
    }""")
    ready("beam2")
    page.wait_for_timeout(400)
    assert frame.inner_text("#metric") == chart_label(CATALOG["beam"]["levels"][2], False)
    assert "孔顶" not in frame.inner_text("#probe")
    frame.click("#target")
    shot("beam-zh")
    assert not requests and not errors, (requests,errors)
    # A substituted catalog entry must fail closed, without stale data.
    replaced = html.replace('"tip_mean_mm":-1.901859,', '"tip_mean_mm":-1.0,')
    assert replaced != html
    page.locator("iframe").evaluate("(frame,html)=>{frame.srcdoc=html}", shell + replaced)
    expect(frame.locator("#busy")).to_contain_text("inconsistent")
    assert frame.get_attribute("body","data-ready") is None
    assert frame.locator("#metric").is_hidden()
    assert len(errors) == 1 and "mismatch" in errors[0], errors
    assert not requests
    result.update(negative="altered report rejected", requests=len(requests))
    ctx.close()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", default="chrome", help="Installed Chromium channel")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel, args=[
            "--use-angle=swiftshader", "--enable-unsafe-swiftshader"
        ])
        result = exercise(browser)
        browser.close()
    print(json.dumps(result, indent=2))
    (OUT / "test.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
