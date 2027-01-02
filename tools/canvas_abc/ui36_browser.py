"""Offline UI fixtures only. No client authorization, solver, or network access."""
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

def exercise(out):
    out.mkdir(parents=True,exist_ok=True)
    here=Path(__file__).parent/'android'
    def read(name):return (here/name).read_text('utf8')
    phone=read('phone.js')
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w,h,lang in [(320,640,'zh'),(390,844,'en'),(844,390,'zh')]:
            p=browser.new_page(viewport={'width':w,'height':h},has_touch=True)
            p.set_default_timeout(2500)
            errors=[]
            p.on('pageerror',lambda e:errors.append(str(e)))
            p.set_content(f'<html lang="{lang}"><button id="mscOpen"></button><dialog id="root"></dialog></html>')
            p.add_style_tag(path=str(here.parent/'fem/style.css'))
            p.add_style_tag(path=str(here/'phone.css'))
            p.add_script_tag(content='const $=id=>document.getElementById(id);'+phone[phone.index('function phoneBack'):phone.index('function phoneBoot')])
            p.add_script_tag(content=read('geo28.js').replace('  send()\n}',"""  window.question=askRun;window.change=()=>state.version++;send()
}"""))
            p.evaluate("""()=>{
              $('root').showModal()
              window.sent=0
              window.check=async()=>{if(await question('review · 804 DOF\\nSHA256 '+'c'.repeat(64)))sent++}
              geo28Pane($('root'),(a,b)=>document.documentElement.lang==='en'?b:a,[],async()=>({version:1,draft:{items:[],ties:[],couplings:[]}}),()=>{})
            }""")
            p.evaluate('void check()')
            p.screenshot(path=out/f'{w}-request.png')
            assert p.locator('.geo-confirm').inner_text().count('c'*64)==1
            assert p.evaluate('phoneBack()')
            p.wait_for_selector('.geo-confirm',state='detached')
            p.evaluate('void check()')
            p.evaluate('change()')
            p.locator('.geo-confirm .on').tap()
            assert p.evaluate('sent')==0
            p.evaluate('void check();void check()')
            p.evaluate("const ok=document.querySelector('.geo-confirm .on');ok.click();ok.click()")
            assert p.evaluate('sent')==1
            p.evaluate("$('root').close()")
            p.add_script_tag(content=read('licensed.js').replace('return {sync,install}',"""return {show(j,fetch){install();desk.showModal();atlasData=fetch;cloudView(j,epoch)}}"""))
            p.evaluate("""()=>{
              const zones25={'S3@I1.R0':[2,5,8,11,14,17,20,23,26],'B31@I2.R1':[1]}
              const mesh={I1:{nodes:[[1,0,0,0],[2,10,0,0],[3,5,0,10]],cells:[[1,1,2,3]],zones:{R0:[1]}},I2:{nodes:[[1,0,0,1],[2,9,0,0]],cells:[[1,1,2]],zones:{R1:[1]}}}
              window.keys=[]
              licensed.show({summary:{steps:[{name:'Load A'},{name:'Load B'}],freq:[37],zones25,strain27:false,four26:true}},async(j,k)=>{
                keys.push(k)
                if(k==='mesh')return {data:mesh}
                if(window.broken && k==='M/1/1')return {data:[1,2]}
                if(k.endsWith('/14'))throw Error()
                return {data:k.includes('/S/')?[7]:[1,2,3,4,5]}
              })
            }""")
            p.wait_for_selector('.atlas-view canvas')
            group,var,inst,zone,layer=p.locator('.atlas-view select').all()
            def select(el,key):
                label=el.locator('option').evaluate_all('(opts,k)=>opts.find(o=>o.value===k).text',key)
                el.locator('xpath=following-sibling::button[1]').tap()
                popup=p.locator('.atlas-options[open]')
                assert popup.bounding_box()['height']<=h*.49
                popup.get_by_text(label,exact=True).tap()
                p.wait_for_selector('.atlas-options',state='detached')
            assert group.locator('xpath=following-sibling::button[1]').bounding_box()['height']<=45
            assert 'E11' not in var.inner_text()
            var.locator('xpath=following-sibling::button[1]').tap()
            assert p.evaluate('phoneBack()')
            p.wait_for_selector('.atlas-options',state='detached')
            assert p.evaluate('keys')==['mesh','0/U/0','0/U/1','0/U/2']
            assert p.evaluate("document.querySelector('.atlas-view').scrollWidth<=innerWidth")
            select(var,'S')
            select(layer,'S/S3@I1.R0/14')
            assert p.locator('.atlas-view>p').filter(has_text='cleared' if lang=='en' else '已清空').count()
            assert p.locator('.atlas-view span').count()==0
            select(layer,'S/S3@I1.R0/26')
            p.locator('.atlas-view button').filter(has_text='Peak' if lang=='en' else '绝对峰值').tap()
            p.locator('.atlas-view button').filter(has_text='Fit' if lang=='en' else '全貌').tap()
            p.screenshot(path=out/f'{w}-field.png')
            p.locator('.atlas-view button').filter(has_text='Model |U|' if lang=='en' else '整模 |U|').tap()
            assert p.evaluate('keys.at(-1)')=='0/U/2'
            select(var,'S')
            select(inst,'I2')
            assert p.evaluate('keys.at(-1)')=='0/S/B31@I2.R1/1'
            select(group,'1')
            assert p.evaluate('keys.at(-1)')=='1/S/B31@I2.R1/1'
            select(group,'M/1')
            assert p.evaluate('keys.at(-1)')=='M/1/2'
            assert not layer.locator('xpath=following-sibling::button[1]').is_visible() and not errors,errors
            assert '|U|' in var.locator('xpath=following-sibling::button[1]').inner_text()
            assert p.locator('.atlas-view span').all_text_contents()==['0','1']
            select(var,'0')
            assert p.evaluate('keys.at(-1)')=='M/1/0'
            p.evaluate('window.broken=true')
            select(var,'mag')
            assert p.locator('.atlas-view span').count()==0
            assert p.locator('.atlas-view canvas').evaluate('el=>!el.getContext("2d").getImageData(0,0,el.width,el.height).data.some(Boolean)')
            print('OK',w,h,lang)
            p.close()
        browser.close()

if __name__=='__main__':exercise(Path(sys.argv[1]))
