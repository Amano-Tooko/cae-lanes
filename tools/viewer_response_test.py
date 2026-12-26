"""Exercise an explicitly enabled, local response viewer with Chrome/Edge."""
import argparse
import math
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8786)
parser.add_argument("--browser", default="chrome", choices=["chrome", "msedge"])
parser.add_argument("--out", type=Path, required=True)
args = parser.parse_args()
out = args.out
out.mkdir(parents=True, exist_ok=True)
base = f"http://127.0.0.1:{args.port}/"
errors = []


def ready(k):
    p.wait_for_selector(f"[data-ready='{k}']")
    p.wait_for_timeout(140)
    assert p.evaluate("gl.getError()===0 && document.documentElement.scrollWidth<=innerWidth")


def shot(k):
    p.wait_for_timeout(260)
    p.screenshot(path=out/(k+".png"))


def pick(k):
    p.select_option("#case", k)
    ready(k)


def locate(x):
    return p.evaluate("v=>chartArea.xpos(nearest(axis,v))", x)


def sample(x):
    p.locator("#chart").click(position={"x": locate(x), "y": 70})
    return p.evaluate("axis[index]")


def play():
    p.click("#play")
    initial = p.evaluate("[index,angle, sampleValue[probe],canvas.toDataURL().slice(-6000)]")
    p.wait_for_timeout(340)
    p.click("#play")
    after = p.evaluate("[index,angle, sampleValue[probe],canvas.toDataURL().slice(-6000)]")
    assert initial[:2] != after[:2] and initial[2] != after[2], (initial[:3], after[:3])
    assert initial[3] != after[3]
    assert p.evaluate("!running && gl.getError()===0")


def drag(t0, t1):
    box = p.locator("#chart").bounding_box()
    p.mouse.move(box["x"]+locate(t0), box["y"]+70)
    p.mouse.down()
    p.mouse.move(box["x"]+locate(t1), box["y"]+80, steps=16)
    p.mouse.up()
    assert abs(p.evaluate("axis[index]") - t1) < .003


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel=args.browser)
    p = browser.new_page(viewport=dict(width=1536, height=960))
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("request", lambda r: None if r.url.startswith((base, "blob:")) else errors.append(r.url))
    p.set_default_timeout(7000)
    p.goto(base)
    ready("beam4")
    p.locator("#tour + button").click()
    ready("buckling")
    assert p.evaluate("Math.abs(active.modes[0].critical_N-Math.PI**2*210000*1250/1e6)<.001 && mesh.points.length===260")
    shot("buckling")
    p.click('[data-choice="1"]')
    assert p.evaluate("Math.abs(active.modes[choice].factor-Math.PI**2*210000*2812.5/1e9)<1e-5 && Math.abs(deformation[32][2])>.99")
    p.select_option("#refine", "8")
    assert p.evaluate("level===8 && mesh.points.length===36 && active.modes[1].relative_error<.001")
    play()
    pick("modal")
    assert p.evaluate("Math.abs(book.metrics.modes[0].hz-100*Math.sqrt((3-Math.sqrt(5))/2)/TAU)<1e-5")
    p.click('[data-choice="1"]')
    assert p.evaluate("deformation[1][0]*deformation[2][0]<0 && Math.abs(book.metrics.modes[choice].hz-100*Math.sqrt((3+Math.sqrt(5))/2)/TAU)<1e-5")
    shot("modal")
    play()
    pick("sweep")
    shot("sweep")
    assert abs(sample(25.94)-25.94) <= .021
    p.click("#proof [data-index]:last-child")
    frequency = p.evaluate("axis[index]")
    assert abs(frequency-25.94) < .03
    w = math.tau*frequency
    k = 10000+5j*w
    a, b = 2*k-w**2, k-w**2
    expected = 10*a/(a*b-k*k)
    actual = complex(*p.evaluate("[dyn().real[index][1],dyn().imag[index][1]]"))
    assert abs(actual/expected-1)<1e-5
    p.click('[data-choice="1"]')
    assert p.evaluate("job==='f111' && axis[index]") == frequency
    p.click("#lang")
    p.click("#theme")
    shot("sweep-111")
    play()
    p.click("#theme")
    p.click("#lang")
    pick("pulse")
    assert p.evaluate("axis[index]===metric().peak_time_s && Math.abs(Math.abs(sampleValue[2])-1000*metric().peak_m)<1e-6")
    shot("pulse")
    drag(.05, .58)
    tick = p.evaluate("index")
    p.click('[data-choice="1"]')
    assert p.evaluate("job==='t112' && index===Number("+str(tick)+")")
    play()
    assert p.evaluate("deformation[2][0]===book.series.t112.real[index][1]")
    p.locator("#level").press("Home")
    assert p.evaluate("index===0 && sampleValue[1]===0")
    p.locator("#level").press("ArrowRight")
    assert p.evaluate("index===1 && axis[index]===0.00025")
    if p.evaluate("!!book.bar"):
        pick("bar")
        assert p.evaluate("active.cells.length===32 && mesh.tri.length===780 && deformation[probe][0]===active.u[index][probe]")
        shot("explicit")
        p.select_option("#metric","energy")
        assert p.evaluate("traces[0].values[index]===active.energy.ALLKE[index]")
        play()
        shot("energy")
    if p.evaluate("!!book.duct"):
        pick("duct")
        assert p.evaluate("active.xy.length>30 && axis[index]===750 && active.p[index][probe][0]===sampleValue[probe]")
        p.click("#theme")
        shot("duct")
        play()
        p.check("#wire")
        sample(500)
        assert p.evaluate("Math.abs(axis[index]-500)<26 && gl.getError()===0")
    for key in ["model","plot","csv"]:
        with p.expect_download() as grab:
            p.select_option("#export", key)
        content = grab.value.path().read_bytes()
        assert len(content)>100 and (key=="csv" or content.startswith(b"\x89PNG"))
    pick("modal")
    point = p.evaluate("()=>project([2,...nodePositions[1],...deformation[1]])")
    p.locator("#scene").click(position=dict(x=point[0],y=point[1]))
    assert p.evaluate("probe===1")
    box = p.locator("#scene").bounding_box()
    before = p.evaluate("[az,zoom]")
    p.mouse.move(box["x"]+250,box["y"]+210)
    p.mouse.down()
    p.mouse.move(box["x"]+330,box["y"]+240,steps=8)
    p.mouse.up()
    p.mouse.wheel(0,-100)
    p.wait_for_timeout(180)
    assert p.evaluate("az")!=before[0] and p.evaluate("zoom")>before[1]
    for k in ["sweep","buckling","pulse","modal"]*3:
        p.select_option("#case",k)
    ready("modal")
    p.click("#solo")
    assert p.evaluate("document.body.classList.contains('focus')")
    p.keyboard.press("Escape")
    pick("sweep")
    p.set_viewport_size(dict(width=390,height=844))
    ready("sweep")
    shot("mobile")
    p.click("#studies a")
    ready("beam4")
    assert not errors, errors
    print("RESPONSE_VIEWER_OK", args.browser)
    browser.close()
