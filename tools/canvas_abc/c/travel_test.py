"""C travel ownership regression in the offline editor."""
import json


UNCHANGED = (
    "行程不变，把方管长度改成 80 mm",
    "行程不变，丝杆直径 12 mm",
    "四片挡板同步升降，方管长度改成 80 mm",
    "挡板一起升降，丝杠直径 12 毫米",
    "保留原行程，丝杆直径12mm",
    "保留原行程，挡板改为3片",
    "行程不变，电机移到上方",
    "行程保持不变",
    "挡板升降时电机轴径为 8 mm",
    "升降，改为 88 mm",
    "升降速度 20 mm/s",
    "丝杆向下移动 12 mm",
    "行程改成22mm的方管",
    "行程改为22 mm，挡板厚度 2 mm",
    "行程设为 3 cm",
    "行程改为 25 mm 或 30 mm",
    "行程改为 2 5 mm",
    "行程改为 60",
    "改为 80 mm",
    "42 mm",
)


def check_travel(page, ui, folder, initial):
    folder.mkdir(parents=True, exist_ok=True)
    page.set_viewport_size({"width":375, "height":812})
    ui.locator("#home [data-go=c]").tap()
    c = ui.frame_locator("#editor-c")
    results = []

    def draft():
        return c.locator("body").evaluate("()=>canvasABC.getDraft()")

    def facts():
        return [c.locator("#"+key).inner_text() for key in ("known","assumeLabel","assume","confirm")]

    def send(text):
        c.locator("#prompt").fill(text)
        c.locator("#send").tap()
        return draft()

    def start_empty():
        if draft()["messages"]:
            ui.locator("#files").tap()
            ui.get_by_text("重置当前画布", exact=True).tap()
            ui.get_by_text("确定替换", exact=True).tap()
        assert draft()["mechanism"] is None

    def confirm():
        c.locator("#confirm").tap()
        c.locator("#accept").tap()
        assert draft()["mechanism"]["confirmed"]

    def reject(text, screenshot=None):
        before, labels = draft(), facts()
        after = send(text)
        reply = after["messages"][-1]
        assert reply["text"] == text and "未改图" in reply["reply"], reply
        assert c.locator("#tip").is_visible() and c.locator("#tip").inner_text() == reply["reply"]
        # Reject the entire mixed request. Only the dialogue may have changed.
        assert after == {**before, "messages":[*before["messages"], reply]}, text
        assert labels == facts()
        if screenshot:
            page.screenshot(path=folder/screenshot)
        results.append({"prompt":text, "before":before["mechanism"],
                        "after":after["mechanism"], "reply":reply["reply"]})
        c.locator("#undo").tap()
        assert draft() == before, text

    start_empty()
    assert send(initial)["mechanism"]["travel"] == 50
    assert send("行程改为35毫米")["mechanism"]["travel"] == 35
    confirm()
    saved = draft()
    for i, text in enumerate(UNCHANGED):
        reject(text, f"phrase-{i}.png" if i<3 else None)
    next_state = send("行程改成 22.5 mm")
    assert next_state["mechanism"] == {**saved["mechanism"], "travel":22.5, "confirmed":False}
    c.locator("#undo").tap()
    assert draft() == saved
    c.locator("#redo").tap()
    assert draft() == next_state
    confirm()
    final = draft()
    ui.locator("#files").tap()
    with page.expect_download() as info:
        ui.get_by_text("导出 JSON", exact=True).tap()
    path = folder/"confirmed.json"
    info.value.save_as(path)
    ui.locator("#dismiss").tap()
    start_empty()
    ui.locator("#files").tap()
    ui.locator("#sheet").get_by_role("button", name="导入草稿", exact=True).tap()
    ui.locator("#pick").set_input_files(path)
    ui.locator("#sheet").wait_for(state="hidden")
    assert draft() == final
    assert c.locator("#confirm").is_disabled()
    ui.locator("#notice").wait_for(state="hidden", timeout=6000)
    page.screenshot(path=folder/"reopened.png")
    reject("保留原行程，把方管宽度改为 60 mm")
    m = send("电机改在上面，挡板改为3片")["mechanism"]
    assert (m["travel"],m["motor"],m["count"],m["confirmed"]) == (22.5,"top",3,False)
    start_empty()
    reject("固定方管带挡板一起升降，方管长 80 mm")
    initial_guess = send("方管固定，挡板一起升降")["mechanism"]
    assert "travel" not in initial_guess["known"] and "drive" not in initial_guess["known"]
    reject("升降装置，丝杆直径12毫米")
    reject("行程不变，丝杆直径12毫米")
    assert "travel" in send("行程改成 22.5 mm")["mechanism"]["known"]
    (folder/"phrases.json").write_text(json.dumps(results,indent=2,ensure_ascii=False), encoding="utf-8")
    print(f"CANVAS_C_TRAVEL_OK {folder.name} 375x812 · {len(results)} unchanged · 50/35/22.5, undo/redo, confirmed reopen")
