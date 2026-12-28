"""Destructive only to app process state on the dedicated offline CAE34 test AVD.
Start with CAE Studio open on My Projects or any Free 2D tab. No install or reset.
"""
from pathlib import Path
from xml.etree import ElementTree
import hashlib
import json
import os
import re
import subprocess
import time
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'build/abc/free'
OUT.mkdir(exist_ok=True)
PACKAGE='org.caelanes.pocket.beta'
adb=Path(os.environ['ANDROID_HOME'])/'platform-tools/adb.exe'
assert os.environ.get('ANDROID_ADB_SERVER_PORT')=='15073' and not os.environ.get('ADB_SERVER_SOCKET')
token=uuid4().hex[:8]


def call(*args):
    return subprocess.check_output([str(adb),'-P','15073','-s','emulator-5588',*args],timeout=25)


def shell(*args):
    return call('shell',*args).decode('utf8').strip()


def wait(label,package=PACKAGE):
    for i in range(5):
        time.sleep(.45)
        path=f'/data/local/tmp/domain-{token}-{time.monotonic_ns()}.xml'
        try:
            shell('uiautomator','dump',path)
            root=ElementTree.fromstring(call('exec-out','cat',path))
        except (ElementTree.ParseError,subprocess.CalledProcessError):
            continue
        finally:
            shell('rm','-f',path)
        for node in root.iter('node'):
            if label=='cae-domain.json' and not node.get('class','').endswith('EditText'):
                continue
            if label in node.get('text','') and package in node.get('package',''):
                a,b,c,d=map(int,re.findall(r'\d+',node.get('bounds')))
                return (a+c)//2,(b+d)//2
    raise AssertionError(label)


def tap(*steps):
    for step in steps:
        if isinstance(step,str):
            step=wait(step)
        shell('input','tap' if len(step)==2 else 'swipe',*map(str,step))
        time.sleep(.38)


def shot(name):
    (OUT/('avd-'+name+'.png')).write_bytes(call('exec-out','screencap','-p'))


def export(name):
    tap('导出 JSON')
    wait('SAVE','documentsui')
    # Use a unique name even if the isolated profile already has previous exports.
    x,y=wait('cae-domain.json','documentsui')
    tap((x,y))
    shell('input','keycombination','KEYCODE_CTRL_LEFT','KEYCODE_A')
    stem='case'+name+token
    shell('input','text',stem+'.json')
    if 'mInputShown=true' in shell('dumpsys','input_method'):
        shell('input','keyevent','BACK')
    tap(wait('SAVE','documentsui'))
    time.sleep(1)
    filename=shell('ls','/sdcard/Download/'+stem+'*')
    assert re.fullmatch('/sdcard/Download/'+stem+r'(\.json){1,2}',filename),filename
    path=OUT/('avd-'+name+'.json')
    call('pull',filename,str(path))
    subprocess.run(['node',str(Path(__file__).with_name('verify.cjs')),str(path)],check=True)
    return json.loads(path.read_bytes())


def main():
    assert call('emu','avd','name').splitlines()[0]==b'CAE34'
    assert shell('getprop','sys.boot_completed')=='1'
    assert shell('cmd','connectivity','airplane-mode')=='enabled'
    assert shell('wm','size').endswith('1080x2400') and shell('wm','density').endswith('440')
    apk=shell('pm','path',PACKAGE).split('package:')[1]
    digest=hashlib.sha256((OUT.parent/'android/CAE-Pocket-beta.apk').read_bytes()).hexdigest()
    assert shell('sha256sum',apk).split()[0]==digest
    print('CAE34',shell('getprop','ro.build.version.release'),'airplane mode',digest,flush=True)
    try:
        wait('＋ 空白')
    except AssertionError:
        tap('＋ 新工程')
    else:
        tap('＋ 空白')
    tap((451,1280),(110,870,970,585,600))
    wait('轮廓有效')
    tap((398,2258),(110,728),(258,1990))
    wait('已应用')
    tap((540,1320),(108,870),(366,1580),(404,640),(250,1810))
    wait('V0 · 约束 Uy')
    tap((191,1300),(970,730),(290,1570),(378,1730),(236,2151))
    wait('E1 · 面力')
    shot('bc')
    tap((663,2256),'生成网格')
    wait('96 三角形')
    tap('全域仿真')
    wait('网格收敛')
    shot('strip')
    shell('am','force-stop',PACKAGE)
    shell('am','start','-W','-n',PACKAGE+'/.Studio')
    wait('网格收敛')
    shot('restore')
    data=export('strip')
    assert data['model']['pts']==[[0,0],[120,0],[120,40],[0,40]]
    r=data['results'][-1]
    assert abs(r['probe'][0]-.006)<1e-8 and abs(r['reaction'][0]+800)<1e-5
    print('STRIP_OK',r['probe'],r['reaction'],flush=True)
    tap((121,2251),(793,1281),(399,727))
    shot('hole')
    tap((916,2248))
    wait('尚无当前版本')
    shot('invalidated')
    tap((676,2256),(182,1681),(403,726,511,726,470),(927,1813))
    shot('grid')
    # Reveal the bottom action above the sticky tabs after mesh statistics expand.
    tap((855,1980,855,1570,380))
    tap('全域仿真')
    wait('本机检查通过')
    shot('updated')
    update=export('refined')
    assert update['model']['zone'] and len(update['model']['holes'])==1
    assert update['results'][-1]['X']!=r['X']
    tap((143,2250),(904,2020,888,1377,445))
    tap('新建教学算例')
    tap((320,1850))
    tap('双孔偏心')
    tap('新建算例')
    tap((395,2250))
    wait('20%')
    shot('partial')
    tap((655,2250),'全域仿真')
    wait('网格未收敛')
    shot('offset')
    data=export('offset')
    assert data['review']['checks'] and not data['review']['mesh']
    tap((309,777))
    wait('最近节点 N')
    shot('query')
    print('AVD_OFFLINE_OK',data['results'][-1]['probe'],flush=True)


if __name__=='__main__':
    main()
