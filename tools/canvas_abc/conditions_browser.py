"""Offline Edge exercise via the shared generalPane and a local Project.page transport."""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json
import shutil

from playwright.sync_api import sync_playwright
from test_conditions19 import SAMPLE, project
from sol101 import digest

HERE=Path(__file__).resolve().parent


class Browser:
    def __init__(self,browser,folder,out,zh=True,w=390,h=844,native=False):
        self.out=out
        out.mkdir(exist_ok=False,parents=True)
        self.zh=zh
        self.proj=project(folder)
        self.native=native
        if native:
            from test_registered_analysis import fixture
            from native_review09 import key
            session=fixture(folder)
            self.proj.review=session
            self.proj.draft['native']=dict(id=session.rev)
            def action(task,value):
                session.page('isolated-browser',dict(native=session.rev,editor=key(session.inputs),
                                                       task=task,value=value))
            for i in range(2):
                action('add',i)
                action('create',i)
            action('position',[0,0])
            action('draft',session.defaults)
        self.page=p=browser.new_page(viewport=dict(width=w,height=h),has_touch=True)
        p.set_default_timeout(14000)
        self.errors=[]
        self.count=0
        p.on('pageerror',lambda err:self.errors.append(str(err)))
        p.route('**/*',lambda r:r.fulfill(status=200,content_type='text/html',body='<meta charset=utf-8><dialog open id="mscDesk"></dialog>'))
        p.goto('https://offline.invalid/')
        def send(data):
            assert data['op'] in ('survey','page')
            r=self.proj.page('isolated-browser',data)
            self.count+=1
            if 'conditions' in data.get('source',{}):
                req=data['source']['conditions']
                if req['action']!='open':
                    (self.out/'request.json').write_text(json.dumps(req,indent=2),encoding='utf8')
                    (self.out/'response.json').write_text(json.dumps(r,indent=2),encoding='utf8')
            return r
        p.expose_function('request19',send)
        for n in ['fem/style.css','android/phone.css']:
            p.add_style_tag(path=HERE/n)
        for n in ['assembly','review','conditions','general']:
            p.add_script_tag(path=HERE/('android/'+n+'.js'))
        self.open()

    def L(self,a,b):
        return a if self.zh else b

    def open(self):
        p=self.page
        p.evaluate("""([host,zh])=>generalPane(document.getElementById('mscDesk'),(a,b)=>zh?a:b,host,
          ()=>{},(...args)=>generalTransfer(async(path,data)=>new Response(JSON.stringify(await request19(data))),
          host.geometry,...args),()=>{throw Error('no execution')})""",
          [dict(geometry=self.proj.geometry,draft=self.proj.draft),self.zh])
        if self.native:
            self.tap('原生几何 · 工作副本','Native CAE · copy')
            self.tap('载荷','Loads')
            self.tap('新建条件','New study')
        else:
            p.get_by_role('button',name=self.L('新建条件 ·','New study ·')).first.tap()
        p.locator('.cond19 canvas').wait_for()
    def tap(self,a,b=None):
        self.page.get_by_role('button',name=self.L(a,b or a),exact=True).first.tap()
    def select(self,label,en,value):
        self.page.locator('select[aria-label="'+self.L(label,en)+'"]').select_option(str(value))
    def fill(self,label,en,value):
        self.page.locator('input[aria-label="'+self.L(label,en)+'"]').fill(str(value))
    def step(self,name):
        self.fill('步名','Step name',name);self.tap('＋ 静力步','+ Static')
    def line(self,name):
        self.fill('名称','Name',name)
    def region(self,ref):
        if 'rp' in ref:
            self.select('拾取','Pick','rp')
            self.select('RP','RP',ref['rp'])
        else:
            self.select('实例','Instance',ref['instance'])
            self.select('拾取','Pick',ref['kind'])
            self.select('集合','Set',ref['ids'])
    def save(self):self.tap('应用','Apply')
    def snap(self,name):
        p=self.page
        p.locator('.cond19 canvas').wait_for()
        p.wait_for_function("document.querySelector('.cond19 canvas').width>0")
        assert p.evaluate("""()=>['.cond19','.head','.tools','.nav','.sheet'].every(s=>{
          const n=document.querySelector('.cond19 '+s)||document.querySelector(s);
          return n.scrollWidth<=n.clientWidth+2&&n.getBoundingClientRect().bottom<=innerHeight+1})"""), name
        assert not self.errors,self.errors
        p.screenshot(path=self.out/(name+'.png'))
    def restore(self):
        self.tap('保存','Save')
        self.tap('返回','Back')
        self.open()
        self.tap('恢复草稿','Restore')
    def export(self):
        self.tap('预览导出','Export')
        self.tap('检查并预览','Check & preview')
        self.tap('导出 INP 到电脑','Export INP to PC')
        self.page.get_by_text(self.L('已写入电脑副本','Exported on PC'),exact=True).wait_for()
        self.snap('export')
        resp=json.loads((self.out/'response.json').read_bytes())
        f=self.proj.catalog.root/'condition-copies'/resp['exported']
        assert not resp['eligible'] and digest(f.read_bytes())==resp['proof']
        shutil.copyfile(f,self.out/'unapproved-static.inp')
        print(self.out.name,self.count,resp['proof'],resp['readback'],flush=True)


def demo(browser,folder,out,w,h,zh,study=False):
    ui=Browser(browser,folder,out,zh,w,h)
    p=ui.page
    ui.tap('从空白条件开始','Start blank')
    ui.step('Breeze')
    ui.step('Reserve')
    ui.tap('↑');ui.tap('×')
    ui.tap('连接','Links')
    p.locator('.cond19 summary').tap()
    ui.fill('RP','RP','PostEnd')
    for k,n in zip('XYZ',[20,15,32]):ui.fill(k,k,n)
    ui.tap('添加 RP','Add RP')
    def region(who,k,tag):ui.region(dict(instance=who,kind=k,ids='part/'+tag))
    ui.tap('⋈ Tie')
    ui.line('Bond')
    # Manually pick two distinct triangles, clear once, rotate and refit.
    ui.tap('多选','Multi')
    def hit(x,y,z):
        import math
        box=p.locator('.cond19 canvas').bounding_box()
        w,h=box['width'],box['height']
        cx,cy,cz=x-20,y-15,z-18
        u=cx*math.cos(-.65)+cz*math.sin(-.65)
        v=cy*math.cos(.48)-(cz*math.cos(-.65)-cx*math.sin(-.65))*math.sin(.48)
        scale=.9*min(w/58,h/62)
        p.touchscreen.tap(box['x']+w/2+u*scale,box['y']+h/2-v*scale)
    hit(20,4,0)
    ui.tap('清选','Clear')
    hit(20,4,0)
    hit(36,15,0)
    ui.snap('face-pick')
    ui.tap('从属','Secondary')
    region('POLE','nodeSet','SEAT')
    ui.save()
    ui.tap('◎ 耦合','◎ Couple')
    ui.line('Guide')
    ui.region(dict(rp='POSTEND'))
    ui.tap('区域','Region')
    ui.select('拾取','Pick','edge')
    hit(20,15,30)
    ui.tap('UR3')
    ui.save()
    ui.snap('links')
    ui.tap('载荷支承','Loads / BC')
    ui.tap('▨ 固定','▨ Fix')
    ui.line('Base')
    ui.tap('多选','Multi')
    hit(1.3,1.3,0)
    hit(1.3,28.7,0)
    ui.save()
    ui.tap('↗ 集中力','↗ Force')
    ui.line('Head')
    ui.region(dict(rp='POSTEND'))
    ui.fill('Z N','Z N',42)
    ui.save()
    ui.tap('⇊ 面压','⇊ Pressure')
    ui.line('Wind')
    region('LEAF','faceSet','SKIN')
    ui.fill('MPa','MPa',.5)
    ui.snap('pressure')
    ui.save()
    ui.tap('↓ 重力','↓ Gravity')
    ui.line('Body')
    ui.save()
    ui.snap('loads')
    ui.tap('编辑','Edit')
    ui.line('FixedEnd')
    ui.save()
    ui.tap('隐藏','Hide');ui.tap('全显','All')
    box=p.locator('.cond19 canvas').bounding_box()
    p.mouse.move(box['x']+30,box['y']+50);p.mouse.down()
    p.mouse.move(box['x']+120,box['y']+110,steps=6);p.mouse.up()
    ui.snap('rotated');ui.tap('适配','Fit')
    ui.tap('⇥ 位移','⇥ Displace')
    ui.line('Conflict')
    region('LEAF','nodeSet','RAIL')
    ui.fill('mm','mm',.1)
    ui.save()
    ui.tap('预览导出','Export')
    ui.tap('检查并预览','Check & preview')
    p.get_by_role('button',name='FIXEDEND × CONFLICT').first.tap()
    ui.snap('conflict')
    assert p.get_by_role('button',name=ui.L('导出 INP 到电脑','Export INP to PC')).count()==0
    ui.tap('载荷支承','Loads / BC')
    p.get_by_role('button',name=ui.L('删除','Delete'),exact=True).last.tap()
    ui.restore()
    ui.snap('restore')
    if study:
        ui.tap('预览导出','Export')
        ui.tap('配置分析与输出','Analysis & output')
        ui.select('频率阶数','Modes',4)
        ui.snap('frequency')
        ui.restore()
    ui.export()
    if study:
        v=json.loads((out/'response.json').read_bytes())
        assert v['readback']['modes']==4 and not v['requestable']
        assert p.get_by_role('button',name=ui.L('申请电脑逐单批准','Request PC approval')).count()==0
    request=json.loads((out/'request.json').read_bytes())
    rows=request['state']['rows']
    assert rows[0]['main']['ids']==[10,33] and rows[1]['region']['ids']==[[122,0]]
    assert set(rows[2]['region']['ids'])=={3,27}
    assert not ui.errors
    p.close()


def inspect_copy(pw,source,out,english=False,headless=False):
    """Open a caller-provided isolated INP in the same pane, without a listening server."""
    if source.suffix.lower()!='.inp' or source.is_symlink() or not source.is_file() or source.stat().st_size>8000000:
        raise ValueError('Choose a standalone local INP of at most 8 MB.')
    out.mkdir(exist_ok=False,parents=True)
    folder=out/'library'
    folder.mkdir()
    dest=folder/'Assembly.inp'
    shutil.copyfile(source,dest)
    if not project(folder).draft['decks']:
        raise ValueError('No supported assembly. Check the mesh, sections, identifiers and file format.')
    browser=pw.chromium.launch(channel='msedge',headless=headless)
    try:
        ui=Browser(browser,folder,out/'screen',not english)
        ui.snap('start')
        if not headless:
            input('Inspect in Edge. Return here and press Enter after exporting. ')
            if not ui.page.is_closed():ui.snap('last')
        assert not ui.errors
        assert dest.read_bytes()==source.read_bytes()
    finally:browser.close()


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('output',type=Path)
    arg.add_argument('--study',action='store_true',help='exercise frequency output with requests disabled')
    arg.add_argument('--inspect',type=Path,help='interactive review of a copy of a standalone INP')
    arg.add_argument('--english',action='store_true',help='English interactive review')
    args=arg.parse_args()
    if args.inspect:
        with sync_playwright() as pw:
            inspect_copy(pw,args.inspect,args.output,args.english)
        raise SystemExit(0)
    with TemporaryDirectory() as td,sync_playwright() as pw:
        folder=Path(td)
        shutil.copy(SAMPLE,folder)
        browser=pw.chromium.launch(channel='msedge')
        for w,h,zh in [(360,812,True),(844,390,False),(1260,800,True)]:
            demo(browser,folder,args.output/str(w),w,h,zh,args.study)
        with TemporaryDirectory() as native:
            ui=Browser(browser,Path(native),args.output/'native',native=True)
            ui.snap('new-study')
            ui.tap('从空白条件开始')
            ui.step('Independent')
            ui.snap('fresh-step')
            ui.page.close()
        browser.close()
