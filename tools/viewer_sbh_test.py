"""Browser acceptance for a verified local 3D branch. No solver or external access."""
import argparse
import math
from pathlib import Path

from playwright.sync_api import sync_playwright, expect


def run(browser, base, folder):
    page = browser.new_page(viewport={"width": 1600, "height": 1020})
    page.set_default_timeout(20000)
    errors, requests = [], []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("request", lambda r: requests.append(r.url))
    folder.mkdir(parents=True, exist_ok=True)

    def ready(case):
        page.wait_for_selector(f"body[data-ready='{case}']")
        assert page.evaluate("gl.getError()===0 && document.documentElement.scrollWidth===innerWidth")

    def check_marks(expected, ratio=1):
        # Inspect the actual HUD draw calls in CSS pixels, including the opaque
        # background of the selected probe. No test instrumentation in the app.
        boxes = page.evaluate("""ratio => {
            const ctx = document.getElementById("hud").getContext("2d");
            const labels = [], fill = ctx.fillText, rect = ctx.fillRect;
            let box;
            ctx.fillRect = function(x,y,w,h) {
              box = [x,y,x+w,y+h];
              return rect.apply(this,arguments);
            };
            ctx.fillText = function(str,x,y) {
              if (str.includes("Ø")) {
                const w=this.measureText(str).width;
                const l=this.textAlign==="right" ? x-w : x;
                labels.push([str,[l-4,y-13,l+w+4,y+5]]);
              } else if (str.endsWith(" Pa") && str.startsWith(volumeLabel(probe)+" · ")) {
                labels.push(["probe",box]);
              }
              return fill.apply(this,arguments);
            };
            try { draw(ratio); } finally { ctx.fillText=fill; ctx.fillRect=rect; }
            return Object.fromEntries(labels);
        }""", ratio)
        assert set(boxes) == {"probe", *expected}, boxes
        left, top, right, bottom = boxes["probe"]
        for label in expected:
            x0, y0, x1, y1 = boxes[label]
            assert right <= x0 or left >= x1 or bottom <= y0 or top >= y1, boxes

    def shot(name):
        page.wait_for_timeout(160)
        page.screenshot(path=folder/(name+".png"), full_page=True)

    def position(mm):
        page.eval_on_selector("#cutDepth", """(s,z)=>{
            s.value=z;s.dispatchEvent(new Event('input',{bubbles:true}))}""", mm)
        expect(page.locator("#depthLabel")).to_have_text(f"Z · {mm} mm")
        assert page.evaluate("part.visible.length>10")

    page.goto(base+"response?case=sbh")
    ready("sbh")
    assert page.evaluate("""active.values.length===2*axis.length*active.xyz.length &&
        part.slices>100 && axis.length===151 && active.peaks.length>=3 &&
        active.tet.every(t=>t.length===4) && active.skin.every(t=>t.length===3) &&
        Math.abs(sampleValue[probe]-Math.hypot(...volumePressure(active,part,index,probe)))<1e-6""")
    shot("sbh")
    page.click("#detail")
    assert page.evaluate("closeup && sectionMode==='open'")
    shot("baffles")
    page.click("#detail")
    page.select_option("#sectionMode","full")
    assert page.evaluate("!closeup && mesh.tri.length===active.skin.length*3 && !part.slices")
    page.check("#wire")
    shot("tetrahedra")
    page.uncheck("#wire")
    page.select_option("#sectionMode","plane")
    page.click("#xy")
    vertices = []
    for mm in [-35, -19, 0, 7, 18, 25, 35]:
        position(mm)
        assert page.evaluate("""part.visible.every(id=>Math.abs(nodePositions[id][2]-cutDepth/1000)<1e-9)
            && part.slices===part.faces.length && gl.getError()===0""")
        vertices.append(page.evaluate("part.slices"))
    assert len(set(vertices))>4
    for mm in (-26, -25, -7, -6, -5, 0, 5, 6, 7, 25, 26):
        position(mm)
        prefix = "名义 " if mm else ""
        check_marks([prefix+f"Ø{r*2} mm" for r in (26, 6) if abs(mm)<r])
    position(7)
    page.click("#lang")
    check_marks(["Nom. Ø52 mm"])
    page.click("#lang")
    assert page.evaluate("""part.blends.slice(0,300).every(([a,b,w],j)=>{
      const i=active.xyz.length+j;
      const re=volumePressure(active,part,index,i);
      const x=volumePressure(active,part,index,a),y=volumePressure(active,part,index,b);
      return re.every((v,k)=>Math.abs(v-x[k]*(1-w)-y[k]*w)<1e-7) &&
        Math.abs(Math.hypot(...re)-sampleValue[i])<1e-6;})""")
    # Aim inside a chamber, away from the sub-pixel rim of the cut.
    at = page.evaluate("project([1,active.length/2,-.078,.007,0,0,0])")
    page.locator("#scene").click(position=dict(x=at[0], y=at[1]))
    assert page.evaluate("""Math.abs(nodePositions[probe][2]-.007)<1e-9
        && Math.abs(nodePositions[probe][1]+.078)<.005 && Math.abs(nodePositions[probe][0]-.27)<.005""")
    page.select_option("#metric", "plain")
    page.click("#theme")
    shot("comparison")
    page.click("#proof button")
    assert page.evaluate("index===active.peaks[0] && traces[1].values[index]===active.plainTL[index]")
    pos = page.evaluate("chartArea.xpos(active.peaks[2])")
    page.locator("#chart").click(position={"x":pos,"y":65})
    assert page.evaluate("index===active.peaks[2]")
    page.select_option("#metric", "power")
    assert page.evaluate("""traces.length===3 && axis.every((v,i)=>
      Math.abs(traces.reduce((acc,tr)=>acc+tr.values[i],0)-1)<.002)""")
    shot("power")
    page.select_option("#metric","both")
    page.click("#play")
    page.wait_for_timeout(280)
    page.click("#play")
    assert page.evaluate("""!running && !choice && Math.abs(
        sampleValue[probe]-signal(...volumePressure(active,part,index,probe)))<1e-6""")
    shot("phase")
    page.select_option("#metric","compare")
    page.select_option("#sectionMode","cut")
    position(0)
    page.click("#lang")
    page.click("#iso")
    page.click("#proof button:last-child")
    assert page.evaluate("index===active.peaks.at(-1) && traces[1].values[index]===active.midTL[index]")
    # ISO / 1400 Hz on the reference mesh used to cover Ø12 with S23029.
    dimensions = ["Ø52 mm", "Ø12 mm"]
    check_marks(dimensions)
    shot("refinement")
    check_marks(dimensions, ratio=2)
    page.click("#lang")
    check_marks(dimensions)
    scene = page.locator("#scene").bounding_box()
    x, y = scene["x"]+300, scene["y"]+320
    page.mouse.move(x, y)
    page.mouse.down()
    for dx, dy in [(24, 42), (-32, 34), (-74, 8), (60, 16)]:
        page.mouse.move(x+dx, y+dy, steps=4)
        check_marks(dimensions)
    page.mouse.up()
    page.click("#lang")
    check_marks(dimensions)
    page.click("#iso")
    page.select_option("#metric","tl")
    for key in ("model","plot","csv"):
        with page.expect_download() as capture:
            page.select_option("#export",key)
        path=folder/(key+(".csv" if key=="csv" else ".png"))
        capture.value.save_as(path)
        if key=="csv":
            lines=path.read_text(encoding="utf8").splitlines()[1:]
            assert len(lines)==151
            for row, expected in zip(lines,page.evaluate("active.tl")):
                assert math.isclose(float(row.split(",")[1]),expected,abs_tol=1e-10)
        else:
            assert path.read_bytes().startswith(b"\x89PNG")
    page.click("#lang")
    page.click("#theme")
    if page.evaluate("!!book.muffler"):
        for k in ["muffler","sbh"]*3:
            page.select_option("#case",k)
            ready(k)
    assert requests.count(base+"response-volume")==1
    page.set_viewport_size({"width":390,"height":844})
    page.wait_for_timeout(500)
    ready("sbh")
    shot("mobile")
    assert all(url.startswith((base, "blob:")) for url in requests)
    assert not errors, errors
    print("3D SBH OK",page.evaluate("[active.tet.length, active.xyz.length, part.slices, axis[index]]"))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=18973)
    parser.add_argument("--browser",choices=["chrome","msedge"],default="chrome")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel=args.browser)
        try:
            run(browser,f"http://127.0.0.1:{args.port}/",args.out)
        finally:
            browser.close()
