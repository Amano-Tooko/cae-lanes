from pathlib import Path
from playwright.sync_api import sync_playwright
import json
import sys
h=Path(sys.argv[1])
out=Path(sys.argv[2]);out.mkdir(exist_ok=True)
seen=set()
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 for d in (h/'R/phone/station').glob('*/*/preview.json'):
    model=json.loads(d.read_bytes())
    field=list((d.parent/'u0.bin').read_bytes())
    page=b.new_page(viewport=dict(width=390,height=844))
    page.set_default_timeout(3000)
    page.route('**/*',lambda r:r.fulfill(body='<html><meta charset="utf-8"><dialog open id="mscDesk"></dialog></html>',content_type='text/html'))
    page.goto('https://local.invalid/')
    for name in ('assembly','review'):
        page.add_script_tag(path='android/'+name+'.js')
    page.evaluate("""([initial,field])=>reviewStudio({root:document.querySelector('dialog'),initial,L:(a,b)=>a,rows:[],back:()=>{},fetchField:async()=>new Uint8Array(field).buffer})""",[model,field])
    page.get_by_text('读取位移',exact=True).click()
    label=model['objects'][0]['name']
    seen.add(label)
    page.get_by_text(label+' · N',exact=False).first.wait_for()
    page.screenshot(path=out/('label-'+label+'.png'))
    print(model['steps'],label)
    page.close()
 b.close()

assert {'I1','I2'}<=seen
