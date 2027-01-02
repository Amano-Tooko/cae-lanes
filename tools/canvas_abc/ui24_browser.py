"""Offline touch QA. Direct picks on adjacent instanced quads with identical labels."""
import argparse
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

from conditions_browser import Browser, sync_playwright

RIM = 'OUTER_COVER_INSPECTION_SURFACE_AT_THE_AFT_MOUNT_42'
SHEET = f"""*Heading
Adjacent shells in mm
*Part,name=Kite
*Node
50,0,0,0
57,6,0,0
61,6,4,0
84,0,4,0
*Element,type=S4R,elset={RIM}
214,50,57,61,84
*Shell Section,elset={RIM},material=Foam
0.35,5
*End Part
*Assembly,name=Study
*Instance,name=Keel,part=Kite
*End Instance
*Instance,name=Aileron,part=Kite
6,0,0
*End Instance
*End Assembly
*Material,name=Foam
*Density
1e-9
*Elastic
6800,0.31
"""


def status_cards(browser,out):
    """UI fixtures only: complete, failed despite exit zero, failed check, incomplete."""
    p=browser.new_page(viewport=dict(width=360,height=800),has_touch=True)
    p.set_default_timeout(3500)
    p.route('**/*',lambda r:r.fulfill(content_type='text/html',body='<meta charset=utf-8><button id=mscOpen></button>'))
    p.goto('https://offline.invalid/')
    base=Path(__file__).parent
    for name in ['fem/style.css','android/phone.css']:
        p.add_style_tag(path=base/name)
    p.add_script_tag(content="""const $=id=>document.getElementById(id)
    const fixture={engine:'abaqus',mode:'native-axial',projectId:'rib-panel',caseId:'study',
      revision:5,jobId:'fixture',created:1,requestId:'fixture',digest:'grid',proof:'fixture',
      state:'completed',exitCode:0,artifacts:'complete',verdict:'passed',summary:{
        registered:true,inp:'fixture',warnings:0,angles:0,results:[{name:'Example',peak:.05,err:0,balance:true}],modes:[]}}
    async function nativeRequest(path,q){
      if(path!='/sol101'||!['get','list'].includes(q.op))throw Error()
      return {ok:true,json:async()=>q.op==='list'?{mode:fixture.mode,jobs:[fixture],cases:[]}:fixture}
    }""")
    for name in ['review','licensed']:
        p.add_script_tag(path=base/'android'/(name+'.js'))
    p.evaluate("""()=>{document.documentElement.lang='zh';licensed.install();licensed.sync({options:{sol101:'native-axial'}},false)}""")
    for label,script,marker,visible in [
        ('normal','','诊断 · 通过',True),
        ('diagnostic','fixture.summary.results[0].balance=false;fixture.verdict="failed";fixture.summary.warnings=7','诊断 · 未通过',True),
        ('incomplete','fixture.artifacts="invalid"','结果未核实',False),
        ('fatal','fixture.state="failed";fixture.reason="fatal";fixture.summary=null','致命日志',False)]:
        if script:p.evaluate(script)
        p.locator('#mscOpen').tap()
        p.locator('#mscDesk button').filter(has_text='新建研究').tap()
        p.locator('#mscDesk strong').filter(has_text='新建研究').wait_for()
        text=p.locator('#mscDesk').inner_text()
        assert marker in text and ('结果完整' in text)==visible and ('查看本轮结果' in text)==visible,text
        if label=='diagnostic':assert '7 条警告' in text
        p.screenshot(path=out/('synthetic-'+label+'.png'))
        p.get_by_role('button',name='返回工作站').tap()
    p.close()


def exercise(browser, out, w=360, h=800, zh=True):
    with TemporaryDirectory() as td:
        src=Path(td)/'Wing.inp'
        src.write_bytes(SHEET.encode())
        u=Browser(browser,src.parent,out,zh,w,h)
        p=u.page
        p.set_default_timeout(5000)

        def hit(x,y):
            box=p.locator('.cond19 canvas').bounding_box()
            width,height=box['width'],box['height']
            scale=.9*min(width/(12*1.45),height/(12*1.55))
            dx=(x-6)*math.cos(-.65)
            dy=(y-2)*math.cos(.48)+(x-6)*math.sin(-.65)*math.sin(.48)
            p.touchscreen.tap(box['x']+width/2+scale*dx,box['y']+height/2-scale*dy)

        def anchor(name, x):
            p.locator('.cond19 summary').tap()
            u.fill('RP','RP',name)
            u.fill('X','X',x)
            u.fill('Y','Y',2)
            u.tap('添加 RP','Add RP')

        u.tap('从空白条件开始','Start blank')
        u.step('Lateral')
        u.tap('载荷支承','Loads / BC')
        u.tap('▨ 固定','▨ Fix')
        u.line('Root')
        u.tap('多选','Multi')
        hit(.15,.15)
        hit(.15,3.85)
        assert '× 2' in p.locator('.target').inner_text()
        u.tap('UR2')
        u.snap('nodes')
        u.save()
        u.tap('⇊ 面压','⇊ Pressure')
        u.line('Load')
        hit(8,3)
        u.fill('MPa','MPa',-.25)
        u.snap('face')
        u.save()
        u.tap('↗ 集中力','↗ Force')
        u.line('Trial')
        hit(8,3)
        u.fill('Y N','Y N',18)
        u.snap('vector')
        u.save()
        card=p.locator('.sheet .item').filter(has_text='Trial')
        card.get_by_role('button',name=u.L('编辑','Edit')).tap()
        u.line('Push')
        u.fill('X N','X N',16)
        u.save()
        card=p.locator('.sheet .item').filter(has_text='Push')
        assert '16, 18, 0' in card.inner_text()
        card.get_by_role('button',name=u.L('删除','Delete')).tap()
        assert card.count()==0
        u.tap('连接','Links')
        p.locator('.cond19 summary').tap()
        u.fill('RP','RP','Tmp')
        u.tap('拾取节点坐标','Pick coordinates')
        hit(11.9,3.9)
        assert [p.get_by_label(k,exact=True).input_value() for k in 'XYZ']==['12','4','0']
        u.snap('point-coordinates')
        u.tap('添加 RP','Add RP')
        u.tap('×')
        anchor('ToMove',10)
        u.tap('⋈ Tie')
        u.line('Seam')
        hit(3,2)
        u.tap('从属','Secondary')
        u.select('拾取','Pick','edge')
        hit(6.12,2)
        assert 'AILERON' in p.locator('.target.red').inner_text()
        u.snap('tie')
        u.save()
        u.tap('◎ 耦合','◎ Couple')
        u.line('EndGuide')
        u.select('RP','RP','TOMOVE')
        u.tap('区域','Region')
        u.select('拾取','Pick','edge')
        hit(11.85,2)
        u.tap('UR3')
        u.snap('edge')
        u.save()
        u.tap('编辑 RP','Edit RP')
        u.fill('X','X',12)
        u.fill('RP','RP','EndRef')
        u.tap('更新 RP','Update RP')
        assert 'ENDREF' in p.locator('.item').last.inner_text()
        u.tap('×')
        assert p.locator('.note').inner_text()==u.L('先移除引用','Remove dependent conditions first')
        u.restore()
        u.tap('⇊ 面压','⇊ Pressure')
        u.region(dict(instance='AILERON',kind='faceSet',ids='part/'+RIM))
        assert RIM in p.locator('.target').inner_text()
        u.snap('long-name')
        u.tap('取消','Cancel')
        u.tap('连接','Links')
        u.snap('restored')
        u.export()
        state=json.loads((out/'request.json').read_bytes())['state']
        assert state['points']==[dict(name='ENDREF',xyz=[12,2,0])]
        fix,pressure,tie,couple=state['rows']
        assert fix['region']['ids']==[50,84] and fix['dofs']==[1,2,3,5]
        assert pressure['region']['ids']==[214] and pressure['region']['instance']=='AILERON'
        assert tie['main']['instance']=='KEEL' and tie['secondary']['ids']==[[214,3]]
        assert couple['anchor']['rp']=='ENDREF' and couple['region']['ids']==[[214,1]]
        assert couple['dofs']==[1,2,3,6] and src.read_bytes()==SHEET.encode()
        p.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output',type=Path)
    folder=parser.parse_args().output
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w,h,zh in ((360,800,True),(844,390,False),(1260,800,True)):
            exercise(browser,folder/str(w),w,h,zh)
        status_cards(browser,folder)
        browser.close()
