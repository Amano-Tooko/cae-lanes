"""Capture the actual offline WebGL canvas and controls. Only standard studies."""

from io import BytesIO
from pathlib import Path
import math
from PIL import Image
from playwright.sync_api import sync_playwright

out = Path("docs/viewer/media")
out.mkdir(parents=True, exist_ok=True)
source = Path("viewer_demo/index.html").resolve().as_uri()


def animate(name, shots):
    frames = [Image.open(BytesIO(raw)).convert("RGB") for raw, delay in shots]
    frames[0].save(
        out / (name + ".gif"),
        save_all=True,
        append_images=frames[1:],
        duration=[delay for raw, delay in shots],
        loop=0,
        disposal=1,
        optimize=True,
    )


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome")
    errors = []

    def open_page(scale):
        p = browser.new_page(
            viewport={"width": 1360, "height": 880},
            device_scale_factor=scale,
            reduced_motion="reduce",
        )
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.goto(source)
        p.wait_for_selector("[data-ready=beam4]")
        return p

    p = open_page(2)
    p.screenshot(path=out / "beam-dark.png")
    p.click("#theme")
    p.click("#plateEntry")
    p.wait_for_selector("[data-ready=plate6]")
    p.check("#full")
    p.uncheck("#bc")
    p.uncheck("#marks")
    p.evaluate(
        "center=[0,0,0];panX=panY=0;zoom=canvas.clientHeight*params.length/36;draw()"
    )
    p.screenshot(path=out / "stress-light.png")
    p.check("#wire")
    p.evaluate("go(3)")
    p.screenshot(path=out / "refinement-light.png")
    p.close()
    p = open_page(0.8)

    def frame(ms=110):
        return p.screenshot(), ms

    beam = [frame(900)]
    p.uncheck("#marks")
    p.uncheck("#wire")
    for j in range(40):
        angle = math.sin(2 * math.pi * j / 40)
        p.evaluate(
            "a=>{az=.59+a*.5;el=.47+.14*a;phase=.5+.5*Math.cos(a*3.14);draw()}", angle
        )
        beam.append(frame())
    p.evaluate("phase=1;fit([.59,.47])")
    beam.append(frame(750))
    animate("beam-3d", beam)
    p.click("#plateEntry")
    p.wait_for_selector("[data-ready=plate6]")
    p.click("#theme")
    p.check("#full")
    p.uncheck("#bc")
    p.uncheck("#marks")
    p.check("#wire")
    p.evaluate("go(0)")
    mesh = [frame(1100)]
    for i in range(1, 13):
        p.evaluate("i=>{zoom*=1.174;draw()}", i)
        mesh.append(frame())
    for i in range(7):
        p.evaluate("i=>go(i)", i)
        mesh.append(frame(680))
    p.uncheck("#wire")
    mesh.append(frame(1400))
    animate("bore-mesh", mesh)
    p.click("#theme")
    p.select_option("#metric", index=1)
    p.evaluate(
        "center=[0,0,0];panX=panY=0;zoom=canvas.clientHeight*params.length/34;draw()"
    )
    stress = []
    for i in range(7):
        p.evaluate("i=>go(i)", i)
        p.evaluate("low=-1;high=32;$('lo').value=low;$('hi').value=high;draw()")
        stress.append(frame(850))
    p.fill("#num", str(p.evaluate("data.crown")))
    p.locator("#num").press("Enter")
    stress.append(frame(1600))
    animate("stress-convergence", stress)
    animate("readme", beam[:1] + beam[1:40:2] + mesh[::2] + stress)
    assert not errors, errors
    browser.close()
