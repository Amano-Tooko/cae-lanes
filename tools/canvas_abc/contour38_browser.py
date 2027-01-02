"""Offline depth, scalar and same-job viewer regression. No workstation needed."""
from pathlib import Path
from playwright.sync_api import sync_playwright


def check():
    src=(Path(__file__).parent/'android/licensed.js').read_text('utf8')
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',args=['--enable-unsafe-swiftshader'])
        for fallback in (False,True):
            p=b.new_page()
            p.set_content('<canvas width="552" height="552"></canvas>')
            if fallback:
                p.evaluate("""()=>{
                  const get=HTMLCanvasElement.prototype.getContext
                  HTMLCanvasElement.prototype.getContext=function(k,...args){
                    return k==='webgl'?null:get.call(this,k,...args)
                  }
                }""")
            p.add_script_tag(content=src.replace('return {sync,install}','return {contourRenderer}'))
            result=p.evaluate("""()=>{
              const canvas=document.querySelector('canvas'),c=canvas.getContext('2d')
              const r=licensed.contourRenderer(canvas,c)
              const pt=(a,b,d)=>({a,b,d})
              const tri={vertices:[pt(120,60,0),pt(600,60,0),pt(360,492,0)],scalars:[0,1,.5]}
              const beam={vertices:[pt(200,200,-1),pt(520,200,1)],scalars:[1,1]}
              const pixel=x=>Array.from(c.getImageData(x-84,200,1,1).data)
              function sample(bands){
                r.render([beam,tri],1,bands)
                return [pixel(300),pixel(420),pixel(360)]
              }
              const first=sample(false),bands=sample(true)
              beam.vertices.forEach(v=>v.d=-v.d)
              const second=sample(false)
              r.render([tri],1,false)
              const center=pixel(360)
              r.dispose()
              return [canvas.dataset.renderer,first,bands,second,center]
            }""")
            print(result)
            mode,first,bands,second,center=result
            assert mode==('cpu' if fallback else 'webgl')
            assert first[0][0]<3 and first[1][:3]==[237,18,0]
            assert second[0][:3]==first[1][:3] and second[1][0]<140
            assert first[0]!=bands[0] and bands[1]==first[1]
            assert center[0]<4 and center[1]>200 and 75<center[2]<85
            p.close()
        b.close()


if __name__=='__main__':
    check()


