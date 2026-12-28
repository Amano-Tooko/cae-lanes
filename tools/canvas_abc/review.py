"""End-to-end browser checks for the packaged offline editor."""
import json
from playwright.sync_api import sync_playwright
from build import OUT, PAGE

SIZES = [(360, 760), (393, 852), (1344, 820)]
TASK = "固定方管，下面电机和丝杆带四片挡板一起升降 50 mm"


def draw(page, bounds, touch=True):
    x = bounds["x"] + bounds["width"] * .22
    y = bounds["y"] + bounds["height"] * .32
    points = [(x, y), (x+32, y), (x+92, y+12), (x+73, y+60), (x+34, y+58)]
    if not touch:
        page.mouse.move(*points[0])
        page.mouse.down()
        for p in points[1:]:
            page.mouse.move(*p, steps=3)
        page.mouse.up()
        return
    client = page.context.new_cdp_session(page)
    try:
        for i, (a, b) in enumerate(points):
            client.send("Input.dispatchTouchEvent", {"type": "touchStart" if not i else "touchMove",
                                                        "touchPoints": [{"id": 1, "x": a, "y": b}]})
        client.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    finally:
        client.detach()


def interrupt(page, bounds):
    """Turn an in-progress stroke into a pinch; also cancel a second stroke."""
    client = page.context.new_cdp_session(page)
    def send(kind, *points):
        client.send("Input.dispatchTouchEvent", {"type": "touch"+kind, "touchPoints": [
            {"id": i+1, "x": bounds["x"]+bounds["width"]*u, "y": bounds["y"]+bounds["height"]*v}
            for i, (u, v) in enumerate(points)
        ]})
    try:
        send("Start", (.3,.5))
        send("Move", (.4,.5))
        send("Start", (.4,.5), (.6,.5))
        send("Move", (.27,.4), (.77,.5))
        send("End", (.27,.4))
        send("Move", (.32,.55))
        send("End")
        send("Start", (.3,.48))
        send("Move", (.4,.55))
        send("Cancel")
    finally:
        client.detach()


def press(target, touch):
    target.tap() if touch else target.click()


def travel(mode, data):
    if mode == "a":
        return int(data["items"][-1]["value"])
    if mode == "b":
        return data["items"][-1]["length"]
    return data["mechanism"]["travel"]


def exercise(page, ui, width, mode, folder, touch=True, downloads=True, go=False):
    def click(target):
        press(target, touch)
    def action(label):
        click(ui.locator("#sheet").get_by_role("button", name=label, exact=True))
    click(ui.locator('[data-go="' + mode + '"]:visible'))
    frame = (ui.locator if go else ui.frame_locator)("#editor-" + mode)
    board = frame.locator("canvas").first
    board.wait_for()
    page.wait_for_timeout(100)

    def read():
        if go:
            return page.evaluate("id => states[id].api.getDraft()", mode)
        return board.evaluate("() => window.canvasABC.getDraft()")

    def hit(sel):
        click(frame.locator(sel))

    blank = read()
    assert not blank.get("items") and not blank.get("marks")
    if mode == "b":
        hit('[data-tool="rect"]')
    if mode == "c":
        hit("#pen")
    if touch:
        interrupt(page, board.bounding_box())
        assert read() == blank, (mode, "pinch/cancel")
        assert ui.locator("#status").inner_text() == "空白"
    draw(page, board.bounding_box(), touch)
    page.wait_for_timeout(130)
    sketch = read()
    assert sketch != blank and len(sketch.get("items", sketch.get("marks"))) == 1, (mode, sketch)
    hit("#undo")
    assert read() == blank, (mode, "undo", read(), blank)
    hit("#redo")
    assert read() == sketch
    page.screenshot(path=folder/f"stroke-{mode}.png")
    hit("#undo")
    if mode == "c":
        frame.locator("#prompt").fill(TASK)
        hit("#send")
        assert read()["mechanism"]["count"] == 4
        assert "group" in read()["mechanism"]["known"]
    else:
        click(ui.locator('[data-action="example"]'))
        action("载入可编辑示例")
    page.wait_for_timeout(90)
    assert travel(mode, read()) == 50
    if mode == "a":
        box = board.bounding_box()
        scale = float(frame.locator("#zoom").inner_text().rstrip("%")) / 100
        (page.touchscreen.tap if touch else page.mouse.click)(
            box["x"]+box["width"]/2+122*scale, box["y"]+box["height"]/2-42*scale)
        hit("#edit")
        frame.locator("#value").fill("35")
        hit("#confirm")
    if mode == "b":
        frame.locator("#length").fill("35")
        hit("#apply")
    if mode == "c":
        frame.locator("#prompt").fill("行程改为 35 mm")
        hit("#send")
    changed = read()
    assert travel(mode, changed) == 35, mode
    hit("#undo")
    assert travel(mode, read()) == 50, mode
    hit("#redo")
    assert read() == changed, mode
    if mode == "c":
        hit("#confirm")
        hit("#accept")
        changed = read()
        assert changed["mechanism"]["confirmed"]
    assert ui.locator("#status").inner_text() == ("仅本次" if go else "已保存")
    page.wait_for_timeout(120)
    page.screenshot(path=folder/f"{mode}-35.png")
    assert ui.locator("body").evaluate("el=>el.scrollWidth<=innerWidth")
    assert board.evaluate("()=>document.body.scrollWidth<=innerWidth")
    if not downloads:
        return changed

    click(ui.locator("#files"))
    with page.expect_download() as info:
        action("导出 JSON")
    path = folder/f"{mode}.json"
    info.value.save_as(path)
    doc = json.loads(path.read_text("utf-8"))
    assert doc["data"] == changed and doc["mode"] == mode
    action("导出 PNG")
    with page.expect_download() as info:
        action("下载 PNG")
    png = folder/f"{mode}.png"
    info.value.save_as(png)
    assert png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    action("返回文件")
    action("重置当前画布")
    action("取消")
    assert read() == changed
    click(ui.locator("#files"))
    action("导入草稿")
    doc["data"]["version"] = 99
    ui.locator("#pick").set_input_files({"name":"bad.json", "mimeType":"application/json",
                                           "buffer":json.dumps(doc).encode()})
    action("确定替换")
    ui.locator("#issue").get_by_text("未替换原稿", exact=False).wait_for()
    assert read() == changed
    action("取消")
    click(ui.locator("#files"))
    action("重置当前画布")
    action("确定替换")
    assert read() == blank
    click(ui.locator("#files"))
    action("导入草稿")
    ui.locator("#pick").set_input_files(path)
    ui.locator("#sheet").wait_for(state="hidden")
    assert read() == changed
    print(f"{width} {mode} draw, 50/35, undo/redo, reject, reset, export, import OK", flush=True)
    return changed


def handoff(browser):
    # Simulate a file viewer that cannot persist localStorage or write downloads.
    ctx = browser.new_context(viewport={"width":360, "height":740}, has_touch=True,
                              is_mobile=True, accept_downloads=False, offline=True)
    ctx.add_init_script("""Object.defineProperty(window,'localStorage',{
        get(){throw new DOMException('storage disabled','SecurityError')}})""")
    p = ctx.new_page()
    p.set_default_timeout(3500)
    p.goto(PAGE.as_uri())
    p.locator('[data-action="import"]').tap()
    p.locator("#content textarea").fill('{"format":"cae-lanes/canvas-1","mode":"__proto__","time":0,"data":{}}')
    p.get_by_text("打开粘贴的草稿").tap()
    assert "格式" in p.locator("#issue").inner_text()
    doc = (OUT / "ui-393/b.json").read_text("utf-8")
    p.locator("#content textarea").fill(doc)
    p.get_by_text("打开粘贴的草稿").tap()
    p.locator("#sheet").wait_for(state="hidden")
    assert p.locator("#status").inner_text() == "需导出"
    p.locator("#files").tap()
    p.get_by_text("复制草稿文本").tap()
    assert json.loads(p.locator("#content textarea").input_value())["data"] == json.loads(doc)["data"]
    p.screenshot(path=OUT/"copy-360.png")
    ctx.close()

    # A separate browser profile opens all three downloaded drafts without prior local storage.
    ctx = browser.new_context(offline=True)
    p = ctx.new_page()
    p.set_default_timeout(3500)
    p.goto(PAGE.as_uri())
    for mode in "cab":
        path = OUT / f"ui-360/{mode}.json"
        p.locator('[data-action="import"]').click()
        p.locator("#pick").set_input_files(path)
        p.locator("#sheet").wait_for(state="hidden")
        d = p.frame_locator("#editor-"+mode).locator("body").evaluate("()=>canvasABC.getDraft()")
        assert d == json.loads(path.read_text("utf-8"))["data"] and travel(mode,d) == 35
        p.locator("#back").click()
    p.evaluate("localStorage.setItem('cae-lanes.canvas.v1.a','{bad')")
    p.reload()
    p.locator("#home [data-go=a]").click()
    p.get_by_text("取消", exact=True).click()
    assert p.evaluate("localStorage.getItem('cae-lanes.canvas.v1.a')") == "{bad"
    p.locator("#home [data-go=a]").click()
    p.get_by_text("确定替换").click()
    assert p.evaluate("localStorage.getItem('cae-lanes.canvas.v1.a')") is None
    assert p.evaluate("JSON.parse(localStorage.getItem('cae-lanes.canvas.v1.b')).data.items.at(-1).length") == 35
    ctx.close()
    print("Portable file, paste without storage/downloads, invalid file and damaged cache OK")


def review():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width, height in SIZES:
            mobile = width < 500
            ctx = browser.new_context(viewport={"width":width,"height":height},
                                      is_mobile=mobile, has_touch=mobile, locale="zh-CN", offline=True)
            page = ctx.new_page()
            page.set_default_timeout(4000)
            errors = []
            page.on("pageerror", lambda exc: errors.append(str(exc)))
            page.on("request", lambda req: errors.append(req.url[:50]) if req.url.startswith("http") else None)
            folder = OUT/f"ui-{width}"
            folder.mkdir(exist_ok=True)
            page.goto(PAGE.as_uri())
            page.screenshot(path=folder/"home.png")
            original = {}
            for mode in "abc":
                original[mode] = exercise(page,page,width,mode,folder,mobile)
            if mobile:
                page.set_viewport_size({"width":height,"height":width})
                page.wait_for_timeout(130)
                for mode in "abc":
                    page.locator(f'#studio [data-go="{mode}"]').tap()
                    page.screenshot(path=folder/f"wide-{mode}.png")
                page.set_viewport_size({"width":width,"height":height})
            page.reload()
            for mode in "abcabc":
                press(page.locator(f'[data-go="{mode}"]:visible'), mobile)
                frame=page.frame_locator("#editor-"+mode)
                assert frame.locator("body").evaluate("()=>canvasABC.getDraft()") == original[mode]
            assert not errors, errors
            print("Reload and six switches OK", width, browser.version)
            ctx.close()
        handoff(browser)
        from c.travel_test import check_travel
        phone = browser.new_page(viewport={"width":375,"height":812}, is_mobile=True,
                                 has_touch=True, locale="zh-CN", offline=True)
        phone.set_default_timeout(4000)
        phone.goto(PAGE.as_uri())
        check_travel(phone, phone, OUT/"r1/offline", TASK)
        phone.close()
        browser.close()
    print("CANVAS_ABC_OFFLINE_OK")


if __name__ == "__main__":
    review()
