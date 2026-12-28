"""Exercise A on Chrome with desktop mouse and actual browser touch events, offline."""
import base64
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE.parents[2] / "build/abc/a"


def test_editor(browser, width, height, mobile):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        is_mobile=mobile, has_touch=mobile, device_scale_factor=1,
        offline=True,
    )
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith(("http:", "https:")) else None)
    cdp = context.new_cdp_session(page)
    name = f"{'touch' if mobile else 'mouse'}-{width}"
    page.goto((HERE / "index.html").as_uri())
    ev = page.evaluate

    def settle():
        ev("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve(1))))")

    def image(label):
        settle()
        page.screenshot(path=EVIDENCE / f"{name}-{label}.png")

    def click(selector):
        if mobile:
            page.tap(selector)
        else:
            page.click(selector)
        settle()

    def tap(x, y):
        if mobile:
            page.touchscreen.tap(x, y)
        else:
            page.mouse.click(x, y)
        settle()

    def touch(kind, *points):
        data = [{"x": x, "y": y, "id": i + 1} for i, (x, y) in enumerate(points)]
        cdp.send("Input.dispatchTouchEvent", {"type": "touch" + kind, "touchPoints": data})

    def stroke(*points):
        if mobile:
            touch("Start", points[0])
            for p in points[1:]:
                touch("Move", p)
            touch("End")
        else:
            page.mouse.move(*points[0])
            page.mouse.down()
            for p in points[1:]:
                page.mouse.move(*p, steps=5)
            page.mouse.up()
        settle()

    def tool(key):
        click(f'[data-tool="{key}"]')

    def draft():
        return ev("canvasABC.getDraft()")

    def submit(text):
        page.fill("#value", text)
        click("#confirm")

    def reject(changes):
        previous = draft()
        for statement in changes:
            # Exercise malformed structures without mutating the editor via internal state.
            assert ev("""() => {
                const d = canvasABC.getDraft();
                """ + statement + """
                try { canvasABC.loadDraft(d); return false } catch { return true }
            }"""), statement
        assert draft() == previous

    def png():
        result = ev("canvasABC.exportPNG()")
        assert result.startswith("data:image/png;base64,")
        data = base64.b64decode(result.split(",", 1)[1], validate=True)
        assert data[:8] == b"\x89PNG\r\n\x1a\n"
        return data

    def restore(original, filename):
        output = png()
        (EVIDENCE / f"{name}-{filename}.png").write_bytes(output)
        path = EVIDENCE / f"{name}-{filename}.json"
        path.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
        page.reload()
        assert not draft()["items"]
        ev("draft=>canvasABC.loadDraft(draft)", json.loads(path.read_text(encoding="utf-8")))
        settle()
        assert draft() == original
        assert output == png(), "PNG changed during re-import"

    assert draft() == {"version": 1, "items": []}
    assert ev("[...document.querySelectorAll('nav button')].every(b=>b.offsetWidth>=42 && b.offsetHeight>=42)")
    ev("window.events=0; window.addEventListener('abc-change',()=>window.events++)")
    image("blank")
    stroke((50, 165), (50, 96), (132, 96), (132, 166), (50, 165))
    first = draft()
    assert len(first["items"]) == 1 and first["items"][0]["type"] == "pen"
    click("#undo")
    assert not draft()["items"]
    click("#redo")
    assert first == draft() and ev("window.events") == 3

    tool("select")
    stroke((50, 97), (69, 112), (80, 117))
    moved = draft()
    assert 29 < moved["items"][0]["points"][0][0] - first["items"][0]["points"][0][0] < 31
    click("#done")
    tool("erase")
    stroke((55, 131), (93, 131))
    assert not draft()["items"]
    click("#undo")
    assert draft() == moved

    tool("arrow")
    stroke((202, 206), (202, 108))
    tool("text")
    tap(119, 254)
    submit("活动挡板 × 4")
    click("#edit")
    if mobile:
        # Force a short viewport while the virtual keyboard would be visible.
        page.set_viewport_size({"width": width, "height": 310})
        settle()
        pos = page.locator("#confirm").bounding_box()
        assert pos["y"] + pos["height"] <= 310
        submit("同步升降")
        page.set_viewport_size({"width": width, "height": height})
        settle()
    else:
        submit("同步升降")
    tool("dim")
    stroke((267, 108), (267, 270))
    submit("0")
    assert page.locator("#entry").is_visible()
    submit("50")
    assert [e["type"] for e in draft()["items"]] == ["pen", "arrow", "text", "dim"]
    click("#edit")
    submit("35")
    assert draft()["items"][-1]["value"] == "35"
    image("drawn")

    tool("pen")
    original = draft()
    if mobile:
        touch("Start", (91, 211))
        touch("Move", (90, 271))
        touch("Cancel")
        assert draft() == original
        old = page.inner_text("#zoom")
        touch("Start", (120, 247))
        touch("Move", (116, 247))
        touch("Start", (116, 247), (216, 247))
        touch("Move", (75, 267), (300, 267))
        touch("End")
        assert old != page.inner_text("#zoom") and draft() == original
        assert ev("window.scrollY") == 0
    else:
        page.mouse.move(110, 160)
        page.mouse.wheel(0, -210)
        page.wait_for_function("document.querySelector('#zoom').textContent!=='100%'")
        assert draft() == original
        for event, x in [("mousePressed", 128), ("mouseMoved", 230), ("mouseReleased", 230)]:
            cdp.send("Input.dispatchMouseEvent", {"type": event, "pointerType": "pen", "x": x, "y": 310,
                                                 "button": "left", "buttons": int(event != "mouseReleased")})
        assert len(draft()["items"]) == len(original["items"]) + 1
        page.keyboard.press("Control+z")
        assert draft() == original
    click("#fit")
    reject(["d.items[0].points[0][0]=Infinity", "d.items[2].value=''", "d.items[3].value='10 cm'",
            "d.items[3].src='file:///outside'", "d.items=[{type:'script'}]", "d.version=123"])
    # Annotate a locally generated background in a fresh draft.
    restore(draft(), "sketch")
    original_png = png()
    ev("canvasABC.reset()")
    page.set_input_files("#file", {"name": "generated.png", "mimeType": "image/png", "buffer": original_png})
    page.wait_for_function("canvasABC.getDraft().items[0]?.type==='image'")
    assert len(draft()["items"][0]["src"]) < 900000
    old_width = draft()["items"][0]["w"]
    click("#smaller")
    assert draft()["items"][0]["w"] < old_width
    tool("pen")
    click("#palette")
    click('[data-color="#c24f25"]')
    cx, cy = width // 2, height // 2
    stroke((cx - 78, cy - 44), (cx - 59, cy - 20), (cx - 35, cy - 72))
    assert len(draft()["items"]) == 2 and draft()["items"][-1]["color"] == "#c24f25"
    reject(["d.items[0].src='https://invalid.example'", "d.items[0].src=d.items[0].src.slice(0,-8)",
            "d.items[0].src='data:image/svg+xml;base64,AAAA'", "d.items[0].w=-1"])
    tool("text")
    tap(cx, cy + min(165, height // 4))
    submit("确认同步方向")
    restore(draft(), "photo")
    ev("canvasABC.reset()")
    assert draft()["items"] == []
    ev("canvasABC.example()")
    image("example")
    assert draft()["items"][-1]["value"] == "50"
    box = page.locator("canvas").bounding_box()
    scale = float(page.inner_text("#zoom").rstrip("%")) / 100
    tap(box["x"] + box["width"] / 2 + 122 * scale, box["y"] + box["height"] / 2 - 42 * scale)
    assert page.is_visible("#edit") and page.inner_text("#label") == "50 mm"
    click("#edit")
    submit("35")
    revised = draft()
    assert revised["items"][-1]["value"] == "35"
    image("revised")
    click("#undo")
    assert draft()["items"][-1]["value"] == "50"
    click("#redo")
    assert draft() == revised
    restore(revised, "reopened")
    if mobile:
        page.set_viewport_size({"width": height, "height": width})
        image("landscape")
        assert draft() == revised
        assert ev("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": width, "height": height})
        settle()
        assert draft() == revised
    assert not errors, errors
    print(name, "OK")
    context.close()


if __name__ == "__main__":
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        try:
            for config in [(360, 580, True), (393, 690, True), (1100, 720, False)]:
                test_editor(browser, *config)
        finally:
            browser.close()
    print("CANVAS_A_OK")
