"""Test the installed APK from check_device.py's guarded QA device, without a camera."""
import json
import re
import tempfile
from pathlib import Path
import secrets
import sys
import time
import xml.etree.ElementTree as ET


def scan(shell, run, tap, locate, link):
    """Open only a generated temporary pairing image on the dedicated AVD."""
    import qrcode
    name = 'Pocket' + secrets.token_hex(3) + '.png'
    path = '/sdcard/Download/' + name
    ticket = link.control('issue')
    try:
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp)/name
            qrcode.make('CAE1:'+ticket['pair']).save(image)
            run('push', str(image), path)
        shell('am', 'broadcast', '-a', 'android.intent.action.MEDIA_SCANNER_SCAN_FILE', '-d', 'file://'+path)
        time.sleep(2)
        tap('从图片识别')
        time.sleep(1.5)
        doc='/data/local/tmp/cae-picker.xml'
        shell('uiautomator','dump',doc)
        picker=ET.fromstring(shell('cat',doc))
        item=next(a for a in picker.iter('node') if name in (a.get('text') or '')+' '+(a.get('content-desc') or ''))
        l,t,r,b=map(int,re.findall(r'\d+',item.get('bounds')))
        shell('input','tap',str((l+r)//2),str((t+b)//2))
        locate('识别到端口',contains=True)
        tap('确认配对')
        locate('已连接',contains=True)
        assert not link.code and link.control('status')['devices']==1
        print('APK_QR_IMAGE_OK',flush=True)
    finally:
        shell('rm','-f',path)


def exercise(shell, locate, tap, capture, run, start, package, recover):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import desktop
    from station import gateway

    root = desktop.OUT / 'android-station' / secrets.token_hex(8)
    root.mkdir(parents=True)
    print('QA_ROOT', root.relative_to(desktop.OUT), flush=True)
    with desktop.server(root, solids=True) as pc, gateway(pc, emulator=True) as link:
        assert all(link.engines[n]=='ready' for n in ('Gmsh','CalculiX'))
        shell('input', 'tap', *locate('工作站连接', contains=True))
        time.sleep(.8)
        doc = '/data/local/tmp/cae-station.xml'
        shell('uiautomator', 'dump', doc)
        field = next(a for a in ET.fromstring(shell('cat', doc)).iter('node')
                     if a.get('class') == 'android.widget.EditText' and a.get('password') == 'true')
        l,t,r,b = map(int,re.findall(r'\d+',field.get('bounds')))
        shell('input','tap', str((l+r)//2), str((t+b)//2))
        time.sleep(.8)
        ticket = link.control('issue')
        shell('input','text', ticket['pair'])
        time.sleep(.6)
        if 'mInputShown=true' in shell('dumpsys','input_method'):
            shell('input','keyevent','BACK')
        tap('确认配对')
        try:
            locate('已连接', contains=True)
            assert link.control('status')['devices']==1 and not link.code
            capture('connected')
            tap('工作站试算 · 三维轴拉')
            tap('③ 三级求解')
            if recover:
                for _ in range(500):
                    if list(root.glob('phones/*/solid/*/request.json')):
                        break
                    time.sleep(.04)
                assert len(list(root.glob('phones/*/solid/*/request.json')))==1
                shell('am','force-stop',package)
                link.control('revoke')
                start()
                shell('input','tap',*locate('工作站连接',contains=True))
                scan(shell,run,tap,locate,link)
                shell('input','tap',*locate('工作站连接',contains=True))
                shell('input','tap',*locate('三维几何 ·',contains=True))
                locate('待取回',contains=True)
                tap('打开')
                tap('三维仿真')
                capture('pending')
                tap('找回原任务')
            for _ in range(240):
                if list(root.glob('phones/*/solid/*/2/field.json')):
                    break
                time.sleep(.4)
            locate('平衡与能量检查通过',contains=True)
            locate('0.003 mm',contains=True)
            capture('remote')
            files=list(root.glob('phones/*/solid/*/request.json'))
            assert len(files)==1
            for i in range(3):
                row=json.loads((files[0].parent/str(i)/'field.json').read_bytes())
                assert abs(row['tip'][0]-.003)<1e-8 and abs(row['energy']-3)<1e-5
                assert abs(row['reaction'][0]+2000)<1e-3 and all(abs(s[0]-10)<1e-4 for s in row['S'])
                print('ANDROID_CCX',row['level'],len(row['T']),row['tip'][0],row['reaction'][0],row['energy'])
            tap('‹ 返回')
            if recover:
                shell('input','tap',*locate('工作站连接',contains=True))
            tap('解除配对')
            locate('已解除配对',contains=True)
            assert link.control('status')['devices']==0
            capture('removed')
            print('ANDROID_STATION_OK',files[0].parent.name)
        except Exception:
            link.control('revoke')
            capture('station-error')
            raise
