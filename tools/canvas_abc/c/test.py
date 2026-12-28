"""Offline C editor interaction checks. Run with Python and Playwright + local Chrome."""
import base64
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[2] / "build" / "abc" / "c"
TASK = "固定方管、下面电机丝杆带四片挡板一起升降 50 mm"


def snapshot(page, name):
    page.screenshot(path=str(OUT / f"{name}.png"))


def current(page):
    return page.evaluate("window.canvasABC.getDraft()")


def png(page, name):
    url = page.evaluate("window.canvasABC.exportPNG()")
    assert url.startswith("data:image/png;base64,")
    raw = base64.b64decode(url.split(",")[1], validate=True)
    assert raw.startswith(b"\x89PNG") and int.from_bytes(raw[16:20], "big") >= 1060
    (OUT / f"{name}.png").write_bytes(raw)


def fits(page):
    assert page.evaluate("""() => {
      const b = document.querySelector('#board').getBoundingClientRect();
      return b.width > 200 && b.height > 100 &&
        [...document.querySelectorAll('nav button,#send,#photo')].every(el => {
          const r=el.getBoundingClientRect();
          return r.width>=41 && r.height>=41 && r.left>=0 && r.right<=innerWidth && r.bottom<=innerHeight
        }) && document.documentElement.scrollWidth<=innerWidth;
    }""")


def start(browser, width, height, touch):
    page = browser.new_page(viewport={"width": width, "height": height},
                            is_mobile=touch, has_touch=touch)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda req: errors.append(req.url)
            if not req.url.startswith(("file:", "data:")) else None)
    page.goto((HERE / "index.html").as_uri())
    page.evaluate("""() => {
      window.changes=0;
      window.addEventListener('abc-change', () => changes++);
    }""")
    fits(page)
    return page, errors


def submit(page, text):
    page.locator("#prompt").fill(text)
    page.locator("#send").click()


def model(page):
    return current(page)["mechanism"]


def desktop(browser):
    page, errors = start(browser, 1280, 760, False)
    assert model(page) is None
    submit(page, TASK)
    m = model(page)
    assert m["travel"] == 50 and m["count"] == 4 and not m["confirmed"]
    assert set(m["known"]) == {"travel", "count", "group", "motor", "fixed", "drive"}
    page.click("#confirm")
    page.click("#accept")
    assert model(page)["confirmed"]
    submit(page, "行程改为 35 mm")
    assert model(page)["travel"] == 35 and not model(page)["confirmed"]
    page.click("#undo")
    assert model(page) == {**m, "confirmed": True}
    page.click("#redo")
    assert model(page)["travel"] == 35
    snapshot(page, "desktop-35")
    page.click("#edit")
    page.fill("#travel", "-4")
    page.click("#save")
    assert model(page)["travel"] == 35 and page.is_visible("#error")
    page.fill("#travel", "42")
    page.fill("#count", "5")
    page.select_option("#motor", "top")
    page.click("#save")
    assert model(page)["count"] == 5 and model(page)["motor"] == "top"
    assert model(page)["travel"] == 42
    for text in ["行程改成 30 cm", "行程 20 mm 或者 30 mm", "行程改为 50", "行程改为 -1 mm"]:
        before = model(page)
        submit(page, text)
        assert before == model(page), text
    page.evaluate("canvasABC.reset()")
    submit(page, "方管固定，挡板一起升降")
    assert len(model(page)["known"]) < 6
    assert "count" not in model(page)["known"]
    assert "4 片挡板" in page.locator("#assume").inner_text()
    assert "50 mm" in page.locator("#assume").inner_text()
    page.evaluate("canvasABC.example()")
    assert model(page) == m
    page.click("#move")
    box = page.locator("#board").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 60, y - 40, steps=10)
    page.mouse.up()
    assert model(page)["x"] < m["x"] and model(page)["y"] < m["y"]
    page.click("#undo")
    assert model(page) == m
    page.click("#redo")
    assert model(page)["x"] < m["x"]
    changed = page.evaluate("window.changes")
    assert changed >= 15 and not errors, errors
    page.close()
    return {"desktop_changes": changed}


def touch_flow(browser, width, height):
    page, errors = start(browser, width, height, True)
    session = page.context.new_cdp_session(page)

    def touch(kind, *points):
        session.send("Input.dispatchTouchEvent", {
            "type": "touch" + kind,
            "touchPoints": [{"id": i + 1, "x": x, "y": y}
                            for i, (x, y) in enumerate(points)],
        })
        page.wait_for_timeout(30)

    def drag(start, end):
        x, y = start
        u, v = end
        touch("Start", start)
        for step in range(1, 6):
            touch("Move", (x + (u - x) * step / 5, y + (v - y) * step / 5))
        touch("End")

    def tap(key):
        button = page.locator("#" + key)
        button.evaluate("""el => {
            el.removeAttribute('data-tapped');
            el.addEventListener('click',()=>el.dataset.tapped='yes',{once:true});
        }""")
        button.tap()
        expect(button).to_have_attribute("data-tapped", "yes", timeout=2000)

    name = f"phone-{width}"
    snapshot(page, name + "-empty")
    tap("prefill")
    tap("send")
    assert model(page)["travel"] == 50
    snapshot(page, name + "-50")
    tap("edit")
    page.fill("#travel", "35")
    tap("save")
    assert model(page)["travel"] == 35
    tap("confirm")
    tap("accept")
    snapshot(page, name + "-35")
    fits(page)
    tap("undo")
    tap("undo")
    assert model(page)["travel"] == 50
    tap("redo")
    tap("redo")
    assert model(page)["confirmed"] and model(page)["travel"] == 35
    tap("pen")
    before = current(page)
    touch("Start", (60, 120))
    touch("Move", (80, 145))
    touch("Cancel")
    assert current(page) == before
    scale = page.evaluate("view.k")
    touch("Start", (90, 149))
    touch("Move", (110, 160))
    touch("Start", (110, 160), (215, 160))
    touch("Move", (65, 146), (285, 160))
    touch("End")
    assert current(page) == before
    assert page.evaluate("view.k") > scale * 1.5
    tap("fit")
    drag((56, 111), (92, 174))
    mark = current(page)["marks"][0]
    assert mark["kind"] == "pen" and len(mark["points"]) > 2
    tap("move")
    drag((75, 143), (128, 193))
    moved = current(page)["marks"][0]
    assert moved["points"][0][0] > mark["points"][0][0]
    tap("undo")
    assert current(page)["marks"][0] == mark
    tap("redo")
    assert current(page)["marks"][0] == moved
    snapshot(page, name + "-moved")
    png(page, name + "-plot")
    raw = current(page)
    saved = OUT / f"{name}.json"
    saved.write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")
    page.reload()
    assert model(page) is None
    page.evaluate("d=>canvasABC.loadDraft(d)", json.loads(saved.read_text("utf-8")))
    assert current(page) == raw
    page.set_viewport_size({"width": 740, "height": 343})
    page.wait_for_timeout(90)
    fits(page)
    snapshot(page, name + "-landscape")
    assert current(page) == raw
    page.set_viewport_size({"width": width, "height": height})
    page.evaluate("canvasABC.reset()")
    tap("photo")
    assert page.get_attribute("#camera", "capture") == "environment"
    with page.expect_file_chooser() as chooser:
        tap("pick")
    chooser.value.set_files(str(OUT / f"{name}-plot.png"))
    expect(page.locator("#tip")).to_contain_text("已放入参考图", timeout=3000)
    assert current(page)["photo"]["data"].startswith("data:image/jpeg;base64,")
    tap("circle")
    drag((96, 145), (244, 250))
    assert current(page)["marks"][0]["kind"] == "circle"
    page.fill("#prompt", "此处检查丝杆连接")
    tap("send")
    assert current(page)["marks"][0]["note"] == "此处检查丝杆连接"
    assert model(page) is None
    snapshot(page, name + "-photo")
    png(page, name + "-annotation")
    photo = current(page)
    page.evaluate("canvasABC.reset()")
    page.evaluate("d=>canvasABC.loadDraft(d)", photo)
    assert current(page) == photo
    submit(page, TASK)
    assert model(page)["travel"] == 50 and current(page)["photo"] == photo["photo"]
    submit(page, "<img src=x onerror='alert(1)'>")
    tap("records")
    assert page.locator("#log img").count() == 0
    assert "<img" in page.locator("#log").inner_text()
    page.locator("#messages .close").tap()
    before = current(page)
    for expr in [
        "d.photo.data='https://invalid.example/secret'",
        "d.photo.data=d.photo.data.slice(0,-4)",
        "d.marks[0].kind='html'",
        "d.mechanism.travel=-5",
        "d.mechanism.confirmed=1",
        "d.messages.push({text:'oops'})",
        "d.marks.push({kind:'pen',points:[[Infinity,20]]})",
        "d.unknown=true",
    ]:
        assert page.evaluate("""() => {
          const d=canvasABC.getDraft();
          """ + expr + """;
          try {canvasABC.loadDraft(d);return false} catch {return true}
        }"""), expr
        assert current(page) == before
    assert not errors, errors
    page.close()
    return {"width": width, "stroke_samples": len(mark["points"]),
            "travel_mm": 35, "malformed_rejected": 8}


def run():
    OUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome", headless=True)
        checks = [desktop(browser), touch_flow(browser, 360, 580), touch_flow(browser, 393, 704)]
        browser.close()
    print(json.dumps(checks))
    print("CANVAS_C_OK")


if __name__ == "__main__":
    run()
