"""Run with optional Playwright Python and installed Chromium browsers."""

from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright

base = Path("viewer_demo")
out = Path("docs/viewer")
out.mkdir(exist_ok=True)
results = {}
with sync_playwright() as pw:
    for channel in sys.argv[1:] or ["chrome"]:
        browser = pw.chromium.launch(
            channel="chrome" if channel == "software" else channel,
            args=["--enable-precise-memory-info"]
            + (
                ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
                if channel == "software"
                else []
            ),
        )
        p = browser.new_page(viewport=dict(width=1450, height=920))
        errors = []
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.set_default_timeout(15000)
        p.goto((base / "index.html").resolve().as_uri())

        def ready(k):
            p.wait_for_selector('[data-ready="' + k + '"]')
            p.evaluate(
                "()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(true))))"
            )

        ready("beam4")
        info = results[channel] = dict(
            version=browser.version,
            first_ms=round(p.evaluate("performance.now()")),
            gpu=p.evaluate(
                "gl.getParameter(gl.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)"
            ),
        )

        def shot(s):
            if channel == "chrome":
                p.screenshot(path=out / (s + ".png"))

        def perf(key):
            info[key] = p.evaluate("""async()=>{
          let start=performance.now(),saved=az,n=0
          do{await new Promise(requestAnimationFrame);az+=.012;draw();n++}while(performance.now()-start<2000)
          const fps=n*1000/(performance.now()-start);az=saved;draw()
          return {fps:+fps.toFixed(1),heap_MB:+(performance.memory.usedJSHeapSize/1e6).toFixed(2)}
        }""")

        shot("beam")
        perf("beam")
        p.click('[data-i="5"]')
        shot("convergence")
        p.click('[data-j="1"]')
        ready("beam1")
        assert p.evaluate("!converged(1)&&!converged(2)&&converged(4)")
        p.evaluate(
            "()=>$('chart').dispatchEvent(new MouseEvent('click',{clientX:$('chart').getBoundingClientRect().left+chartPoints[4][0],clientY:$('chart').getBoundingClientRect().top+chartPoints[4][1]}))"
        )
        ready("beam4")
        p.click("#play")
        p.wait_for_timeout(180)
        p.click("#play")
        assert p.evaluate("!running && phase<1")
        p.evaluate("stop();draw()")
        p.evaluate("window.start=performance.now()")
        p.select_option("#case", "plate")
        ready("plate6")
        info["plate_ms"] = round(p.evaluate("performance.now()-window.start"))
        perf("plate")
        p.check("#full")
        p.click("#rim")
        p.uncheck("#bc")
        p.uncheck("#marks")
        shot("plate")
        assert p.evaluate("""()=>{
    const n=[5,1,2,3,4,5,6,7,8,9,10,11,12]
    return reflect(n,-1,1).join()==='5,-1,2,3,-4,5,6,7,8,9,-10,-11,12' &&
      reflect(n,1,-1).join()==='5,1,-2,3,4,-5,6,7,8,9,-10,11,-12' &&
      shape(data.faces[0].slice(1).map(id=>data.nodes.find(n=>n[0]===id)),.5,.5,0)[1]===data.nodes.find(n=>n[0]===data.faces[0][4])[1]
    }""")
        p.locator("#scene").click(position={"x": 430, "y": 210})
        p.click("#ip")
        p.wait_for_selector("#modal[open]")
        assert "MPa" in p.locator("#detail").text_content()
        p.click("#close")
        p.uncheck("#full")
        p.check("#wire")
        p.click("#fit")
        shot("mesh")
        for i in range(1, 8):
            with p.expect_download() as d:
                p.select_option("#export", index=i)
            assert d.value.path().stat().st_size > 100
        p.click("#lang")
        p.click("#theme")
        p.select_option("#field", index=10)
        p.check("#persp")
        p.click("#iso")
        p.click("#solo")
        p.keyboard.press("Escape")
        for k in ["linear", "nl"]:
            p.select_option("#case", k)
            ready(k + "0")
        p.select_option("#case", "plate")
        ready("plate6")
        cdp = p.context.new_cdp_session(p)
        cdp.send("HeapProfiler.collectGarbage")
        info["beforeSwitch_MB"] = round(
            cdp.send("Runtime.getHeapUsage")["usedSize"] / 1e6, 1
        )
        info["switch"] = p.evaluate("""async()=>{
      const t=performance.now(),a=[]
      for(let i=0;i<21;i++){
       await go(i%7);await new Promise(requestAnimationFrame)
       a.push(Math.round(performance.memory.usedJSHeapSize/1e6))
      }
      await Promise.all([go(0),go(4),go(6)])
      if(index!==6||cache.size>3||gl.getError())throw Error("resource state")
      return {ms:Math.round(performance.now()-t),maxHeap_MB:Math.max(...a),endHeap_MB:a.at(-1)}
    }""")
        cdp.send("HeapProfiler.collectGarbage")
        info["afterSwitch_MB"] = round(
            cdp.send("Runtime.getHeapUsage")["usedSize"] / 1e6, 1
        )
        assert p.evaluate("""async()=>{
        const loads=[]
        for(let i=0;i<32;i++)loads.push(switchCase(["beam","nl","linear","plate"][i%4]))
        await Promise.all(loads)
        if(!plate||data.nodes.length!==current.nodes||document.body.dataset.ready!=="plate6")return false
        const n=[1,0,0,0,1,2,3,6,4,2,1,2,3]
        field=10
        const vm=scalar(n)
        const nd=data.faces[0].slice(1).map(id=>data.nodes.find(n=>n[0]===id))
        if(Math.abs(vm-Math.sqrt(54))>1e-10||vm!==scalar(reflect(n,-1,1))) return false
        if(!shape(nd,0,.5,.5).slice(1).every((v,i)=>v===nd[4][i+1]))return false
        field=4;return true
        }""")
        box = p.locator("#scene").bounding_box()
        x = box["x"] + box["width"] / 2
        y = box["y"] + box["height"] / 2
        for _ in range(5):
            old = p.evaluate("[az,zoom]")
            p.mouse.move(x, y)
            p.mouse.down()
            p.mouse.move(x + 46, y + 21, steps=4)
            p.mouse.up()
            p.mouse.wheel(0, -125)
            p.wait_for_timeout(120)
            assert p.evaluate("az") != old[0] and p.evaluate("zoom") > old[1]
        p.click("#fit")
        for w, h in [(1280, 720), (960, 720), (390, 844)]:
            p.set_viewport_size(dict(width=w, height=h))
            p.wait_for_timeout(250)
            assert p.evaluate(
                "document.documentElement.scrollWidth<=innerWidth && canvas.clientHeight>=250"
            ), w
        assert not errors, errors
        print(info, flush=True)
        browser.close()
(out / "performance.json").write_text(json.dumps(results, indent=2))
