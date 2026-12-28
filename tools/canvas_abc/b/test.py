"""Offline Chrome checks. Run with python -B tools/canvas_abc/b/test.py."""
import base64
import copy
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "build" / "abc" / "b"
PAGE = (HERE / "index.html").as_uri()


def run(browser, width, height, touch):
    page = browser.new_page(viewport={"width": width, "height": height},
                            is_mobile=touch, has_touch=touch)
    page.set_default_timeout(3500)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda r: errors.append(r.url) if r.url.startswith("http") else None)
    page.route("http**://**/*", lambda route: route.abort())
    page.goto(PAGE)
    page.evaluate("window.edits = 0; addEventListener('abc-change',()=>edits++)")
    dom = page.locator
    cdp = page.context.new_cdp_session(page)

    def settle():
        page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r())))")

    def shot(name):
        settle()
        page.screenshot(path=OUT / f"{name}{width}.png")

    def press(sel):
        if touch:
            dom(sel).tap()
            settle()
        else:
            dom(sel).click()

    def fill(key, text):
        dom("#" + key).fill(str(text))

    def draft():
        return page.evaluate("canvasABC.getDraft()")

    def items():
        return draft()["items"]

    def screen(x, y, sel="#board"):
        b = dom(sel).bounding_box()
        return (b["x"] + x * b["width"], b["y"] + y * b["height"])

    def finger(event, *pts):
        cdp.send("Input.dispatchTouchEvent", {
            "type": "touch" + event,
            "touchPoints": [{"id": i, "x": x, "y": y} for i, (x, y) in enumerate(pts)]
        })

    def drag(a, b):
        if touch:
            finger("Start", a)
            finger("Move", ((a[0]+b[0])/2, (a[1]+b[1])/2))
            finger("Move", b)
            finger("End")
        else:
            page.mouse.move(*a)
            page.mouse.down()
            page.mouse.move(*b, steps=5)
            page.mouse.up()
        settle()

    def component(kind, target=None):
        if dom("#parts").is_visible():
            press("#parts")
        sel = "[data-part=" + kind + "]"
        if target:
            drag(screen(.5, .5, sel), screen(*target))
        else:
            press(sel)
        assert items()[-1]["kind"] == kind

    def position(x, y, role=None):
        press("#more")
        fill("x", x)
        fill("y", y)
        if role is not None:
            dom("#role").select_option(role)
        press("#apply")
        settle()
        assert (items()[-1]["x"], items()[-1]["y"]) == (x, y)
        if role is not None:
            assert items()[-1]["role"] == role

    def text(label, x, y, role="plain"):
        press("[data-tool=text]")
        settle()
        tap = page.touchscreen.tap if touch else page.mouse.click
        tap(*screen(.5, .5))
        fill("text", label)
        position(x, y, role)
        assert items()[-1]["text"] == label

    assert not items()
    shot("blank")
    assert page.evaluate("document.body.scrollWidth<=innerWidth")
    for tool in ("select", "rect", "free", "text"):
        b = dom(f"[data-tool={tool}]").bounding_box()
        assert min(b["width"], b["height"]) >= 41
    press("[data-tool=rect]")
    drag(screen(.3, .35), screen(.7, .65))
    first, = items()
    assert first["kind"] == "rect" and first["w"] % 5 == first["h"] % 5 == 0
    fill("w", "0")
    press("#apply")
    assert dom("#notice").is_visible() and items() == [first]
    fill("w", "84.25")
    dom("#w").press("Enter")
    assert items()[0]["w"] == 84.25
    shot("draw")
    start = screen(.5, .5)
    drag(start, screen(.65, .6))
    moved = items()[0]
    assert moved["x"] != first["x"] and moved["y"] != first["y"]
    press("#undo")
    assert items()[0]["x"] == first["x"]
    press("#redo")
    assert items() == [moved]
    press("#copy")
    assert len(items()) == 2 and items()[1]["x"] == moved["x"]+15
    press("#remove")
    assert items() == [moved]
    assert page.evaluate("edits") == 7

    if touch:
        press("[data-tool=free]")
        settle()
        before = draft()
        scale = dom("#scale").text_content()
        finger("Start", screen(.3, .5))
        finger("Move", screen(.4, .5))
        finger("Start", screen(.4, .5), screen(.6, .5))
        finger("Move", screen(.3, .6), screen(.82, .7))
        finger("End", screen(.3, .6))
        finger("Move", screen(.4, .4))
        finger("End")
        assert dom("#scale").text_content() != scale and draft() == before
        finger("Start", screen(.4, .5))
        finger("Move", screen(.5, .5))
        finger("Cancel")
        assert draft() == before and page.evaluate("edits") == 7
        press("#fit")

    # The moved rectangle is centred by Fit. A line starting 3 pixels away
    # from its centre must snap to the object, even with pen input.
    press("[data-tool=line]")
    press("#fit")
    settle()
    x, y = screen(.5, .5)
    for event, dx in [("mousePressed", 3), ("mouseMoved", 45), ("mouseReleased", 45)]:
        cdp.send("Input.dispatchMouseEvent", {
            "type": event, "x": x + dx, "y": y + 3,
            "pointerType": "pen", "button": "left",
            "buttons": 0 if event == "mouseReleased" else 1,
        })
    settle()
    assert items()[-1]["kind"] == "line"
    assert (items()[-1]["x"], items()[-1]["y"]) == (moved["x"], moved["y"])
    page.evaluate("canvasABC.reset()")
    settle()
    for kind in ("line", "circle", "arrow", "dim", "free"):
        press("[data-tool=" + kind + "]")
        settle()
        drag(screen(.35, .4), screen(.63, .64))
        assert items()[-1]["kind"] == kind
    text('<svg onload=alert(1)> 标注', 0, 45)
    assert page.evaluate("document.querySelectorAll('svg[onload]').length")==0
    custom = draft()
    page.evaluate("canvasABC.loadDraft({ ...canvasABC.getDraft() })")
    assert draft() == custom
    for corrupt in ({"pts": [[1, 2], [3, None]]}, {"pts": [[0, 1]]}):
        bad = copy.deepcopy(custom)
        bad["items"][-2].update(corrupt)
        assert page.evaluate("d=>{try{canvasABC.loadDraft(d)}catch{return true}}", bad)
        assert draft() == custom

    # Build the actual exercise from an empty sheet, using only editor controls.
    page.evaluate("canvasABC.reset()")
    settle()
    component("tube", (.45, .18))
    assert items()[0]["y"] < 0
    position(0, -92)
    component("motor")
    assert len(items()) == 2
    position(0, 92)
    component("guide", (.5, .5))
    position(0, -5)
    component("screw")
    position(0, -4)
    component("plate", (.46, .31))
    position(0, -50)
    press("#array")
    fill("pitch", 30)
    fill("count", 4)
    shot("array")
    press("#generate")
    plates = [s for s in items() if s["kind"] == "plate"]
    assert [s["y"] for s in plates] == [-50, -20, 10, 40]
    assert all(s["role"] == "moving" for s in plates)
    text("固定方管", 0, -92, "fixed")
    text("活动挡板 ×4", 108, 17, "moving")
    text("同步升降", 108, 35, "moving")
    text("电机", 0, 101, "fixed")
    text("丝杆", 20, 61, "fixed")
    component("travel", (.8, .35))
    position(80, -50)
    press("#fit")
    assert items()[-1]["length"] == 50
    shot("manual50")
    fill("length", 35)
    press("#apply")
    assert items()[-1]["length"] == 35
    press("#undo")
    assert items()[-1]["length"] == 50
    press("#redo")
    assert items()[-1]["length"] == 35
    shot("manual35")
    saved = draft()
    path = OUT / f"manual{width}.json"
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=2), encoding="utf-8")
    encoded = page.evaluate("canvasABC.exportPNG()")
    png = base64.b64decode(encoded.split(",")[1])
    assert png.startswith(b"\x89PNG") and len(png)>10000
    (OUT / f"export{width}.png").write_bytes(png)
    page.reload()
    assert not items()
    page.evaluate("d=>canvasABC.loadDraft(d)", json.loads(path.read_text("utf-8")))
    settle()
    assert draft() == saved and page.evaluate("canvasABC.exportPNG()") == encoded
    shot("reopen")
    for patch in ({"length": 0}, {"kind": "image"}, {"role": "unknown"}, {"url": "invalid"},
                  {"angle": 400}, {"x": 10001}, {"x": "50"}):
        bad = copy.deepcopy(saved)
        bad["items"][-1].update(patch)
        assert page.evaluate("d=>{try{canvasABC.loadDraft(d)}catch{return true}}", bad)
        assert draft() == saved

    page.evaluate("canvasABC.example()")
    shot("example")
    fill("length", 35)
    press("#apply")
    assert items()[-1]["length"] == 35
    press("#undo")
    assert items()[-1]["length"] == 50
    press("#redo")
    assert items()[-1]["length"] == 35
    if touch:
        page.set_viewport_size({"width": 710, "height": 330})
        shot("landscape")
        assert page.evaluate("document.body.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": width, "height": height})
        settle()
        assert items()[-1]["length"] == 35
    assert not errors, errors
    print(f"{width}x{height} {'CDP touch' if touch else 'mouse'} drawing, array, edit, undo, restore, PNG, validation OK")
    page.close()


def touch_iframe(browser):
    """Desktop touch embed. A quick drag must not swallow a subsequent Undo tap."""
    page = browser.new_page(viewport={"width": 1360, "height": 840}, has_touch=True)
    page.set_default_timeout(2500)
    page.set_content('<iframe width="1220" height="755" srcdoc="<iframe width=1100 height=670></iframe>"></iframe>')
    child = page.frame_locator("iframe").frame_locator("iframe")
    page.frames[-1].set_content((HERE / "index.html").read_text("utf-8"))
    board = child.locator("#board")
    board.wait_for()
    rect = board.bounding_box()
    cdp = page.context.new_cdp_session(page)
    x, y = rect["x"] + rect["width"]*.22, rect["y"] + rect["height"]*.32
    for _ in range(3):
        child.locator("[data-tool=rect]").tap()
        for i, (dx, dy) in enumerate([(0, 0), (32, 0), (92, 12), (73, 60), (34, 58)]):
            cdp.send("Input.dispatchTouchEvent", {
                "type": "touchStart" if i==0 else "touchMove",
                "touchPoints": [{"id": 1, "x": x+dx, "y": y+dy}]
            })
        cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        page.wait_for_timeout(130)
        assert board.evaluate("canvasABC.getDraft().items.length") == 1
        child.locator("#undo").tap()
        assert board.evaluate("canvasABC.getDraft().items.length") == 0
        child.locator("#redo").tap()
        assert board.evaluate("canvasABC.getDraft().items.length") == 1
        child.locator("#undo").tap()
    page.close()
    print("1360x840 desktop touch iframe, rapid undo + redo OK")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(channel="chrome", headless=True)
        touch_iframe(chrome)
        for size in [(360, 580, True), (393, 680, True), (1280, 700, False)]:
            run(chrome, *size)
        chrome.close()
    print("CANVAS_B_OK")
