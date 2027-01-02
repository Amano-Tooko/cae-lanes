"""Isolated browser smoke test for assembly UI, no native work or submission."""
from pathlib import Path
import json
import sys
from playwright.sync_api import sync_playwright
from assembly28 import validate

def exercise(folder,out):
    out.mkdir(exist_ok=True,parents=True)
    files=[dict(name=n+'.cae',id=n,geo=json.loads((folder/n/'geometry.json').read_bytes()))
           for n in ('Panel','Rail','Tank','Fin') if (folder/n/'geometry.json').is_file()]
    parts={f['id']:f['geo'] for f in files}
    files[0]['poses']=[dict(seq=i+1,source=files[0]['id'],t=[i*80,0,0],
                           axis=[1,0,0],angle=30*i) for i in range(2)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='msedge')
        for w,h in ((390,844),(844,390),(1366,768)):
            p=browser.new_page(viewport=dict(width=w,height=h),has_touch=True)
            p.set_default_timeout(1800)
            p.on('pageerror',lambda e: print(e))
            p.on('dialog',lambda d:d.dismiss())
            p.set_content('<dialog id="mscDesk" open></dialog>')
            p.add_script_tag(path=str(Path(__file__).parent/'android'/'geo28.js'))
            p.evaluate("""files=>{
              window.state={version:'a',draft:{items:[],ties:[],couplings:[]}}
              window.start=()=>geo28Pane(document.querySelector('dialog'),(zh,en)=>zh,files,async q=>{
                if(q.draft){window.request=q;window.state={version:'b',draft:q.draft,pending:q.action==='mesh'}}
                return window.state
              },()=>{})
              start()
            }""",files)
            def tap(label):
                p.get_by_role('button',name=label,exact=True).tap()
            def shot(name):
                p.screenshot(path=out/(str(w)+name+'.png'))
            def sel(label,v):
                p.get_by_label(label,exact=True).select_option(v)
            tap('载入登记姿态 · 2');shot('review-placements');tap('取消')
            assert p.evaluate('!window.request')
            tap('载入登记姿态 · 2');p.keyboard.press('Escape')
            tap('载入登记姿态 · 2');tap('确认');tap('保存')
            saved=p.evaluate('state.draft')
            validate(parts,saved,'save')
            assert saved['items'][1]['angle']==30 and not any(saved['items'][0]['attrs'])
            tap('属性');sel('Section','lamina')
            edge=parts['Panel']['faces'][0]['edges'][0]
            sel('Ply reference edge',str(edge))
            tap('反向')
            shot('edge-axis')
            p.locator('details summary').filter(has_text='正交材料').first.tap()
            sel1=p.get_by_label('Elastic law').first
            sel1.select_option('full')
            for label,v in [('E3','8000'),('nu13','0.23'),('nu23','0.3')]:
                p.get_by_label(label,exact=True).first.fill(v)
            tap('赋予选区')
            p.locator('summary').filter(has_text='非结构质量').first.tap()
            p.get_by_label('本实例总量 kg').fill('2.2')
            p.get_by_role('checkbox').first.check()
            tap('应用分布');tap('保存')
            saved=p.evaluate('state.draft')
            validate(parts,saved,'save')
            assert saved['items'][0]['mass']==dict(kg=2.2,faces=[0])
            assert saved['items'][0]['attrs'][0]['plies'][0]['E3']==8000
            import numpy as np
            a,b=np.array(parts['Panel']['samples'][edge])
            np.testing.assert_allclose(saved['items'][0]['attrs'][0]['axis'],(a-b)/np.linalg.norm(a-b))
            assert 'mass' not in saved['items'][1]
            assert saved['items'][0]['attrs'][0]['edgeRef']['reverse'] is True
            p.evaluate('start()');shot('placements')
            tap('属性')
            assert p.get_by_label('Ply reference edge').input_value()==str(edge)
            shot('reopened-axis')
            p.get_by_text('离散方向 · 多边集',exact=True).tap()
            p.get_by_label('启用离散方向').check()
            p.get_by_label('边 1',exact=True).check()
            p.get_by_label('边 2',exact=True).check()
            p.get_by_label('反向主轴').check()
            shot('discrete')
            tap('赋予选区');tap('保存')
            saved=p.evaluate('state.draft')
            validate(parts,saved,'save')
            assert saved['items'][0]['attrs'][0]['discrete']['edges']==[0,1]
            p.evaluate('start()')
            tap('属性')
            assert p.get_by_label('启用离散方向').is_checked()
            assert p.get_by_label('反向主轴').is_checked()
            p.get_by_text('面法向组 · 多选',exact=True).tap()
            p.get_by_label('面 2',exact=True).check()
            p.get_by_label('边 5',exact=True).check()
            shot('group')
            tap('赋予选区');tap('确认');tap('保存')
            saved=p.evaluate('state.draft')
            validate(parts,saved,'save')
            for j,a in enumerate(saved['items'][0]['attrs']):
                assert a['discrete']['face']==j and a['discrete']['faces']==[0,1]
                assert a['discrete']['edges']==[0,1,4]
            p.evaluate('state={version:"a",draft:{items:[],ties:[],couplings:[]}};start()')
            if 'Fin' in parts:
                tap('+ Fin.cae');tap('属性');tap('填充未赋区')
                tap('梁线 1');sel('Beam elasticity','eng')
                for label,val in zip(['E1','E2','E3','nu12','nu13','nu23','G12','G13','G23','kg/m³'],
                                     [150000,9000,8000,.25,.23,.33,3400,3400,3100,1500]):
                    p.get_by_label(label,exact=True).fill(str(val))
                tap('赋予选区')
                sel('Region','1');tap('沿直边添加共节点梁')
                sel('Profile','BOX');tap('赋予选区');shot('box')
                tap('保存')
                draft=p.evaluate('state.draft')
                validate(parts,draft,'mesh')
                attrs=draft['items'][0]['attrs']
                assert [a.get('box') for a in attrs]==[None,None,[10,10,1,1,1,1]]
                assert attrs[1]['E3']==8000 and attrs[1]['G23']==3100
                assert attrs[0]['thickness']==2 and attrs[1]['radius']==2
                p.evaluate('state={version:"c",draft:{items:[],ties:[],couplings:[]}};start()')
            tap('+ Panel.cae');tap('属性');tap('填充未赋区')
            tap('装配');tap('+ Rail.cae');tap('属性');tap('赋予选区')
            tap('定位');p.get_by_label('平移 mm Y').fill('15');tap('应用位置')
            tap('连接');tap('从边 · 未选');sel('Instance','I1');tap('主面 · 未选')
            p.locator('summary').filter(has_text='主面组合').tap()
            sel('Tie side','SNEG')
            p.get_by_label('调整 · 求解器默认').check()
            tap('添加 Tie')
            tap('边');sel('Region','2')
            p.get_by_label('整实例球选').check()
            p.get_by_label('半径 mm',exact=True).fill('4.5')
            tap('创建 RP 耦合')
            shot('links')
            tap('网格');sel('Shell mesh','quad');sel('Region','0');tap('加密选边');tap('保存')
            saved=p.evaluate('state.draft')
            validate(parts,saved,'save')
            p.evaluate('start()')
            tap('网格');tap('划分并导出 INP');tap('取消')
            assert p.evaluate('request.action')=='save'
            tap('划分并导出 INP');shot('mesh-confirm');tap('确认')
            q=p.evaluate('request')
            assert saved['items'][0]['quad'] and saved['couplings'][0]['radius']==4.5
            assert saved['ties'][0]['adjust'] and saved['ties'][0]['side']=='SNEG'
            assert q['action']=='mesh' and q['draft']==saved
            validate(parts,saved,'mesh')
            print('OK',w)
            (out/'draft.json').write_text(json.dumps(saved))
            p.close()
        browser.close()

if __name__=='__main__':
    exercise(*map(Path,sys.argv[1:]))
