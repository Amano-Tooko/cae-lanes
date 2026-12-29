"""Shared controls for disposable emulator QA and a locale test on the CAE34 overlay."""
from pathlib import Path
import re
import subprocess
import time
from xml.etree import ElementTree as ET

OUT = Path(__file__).resolve().parents[3]/'build/locale-avd'
PACKAGE = 'org.caelanes.pocket.nextqa'


def controls(adb, env, package, out, name):
    def run(*args):
        return subprocess.check_output([adb, '-P','15073','-s','emulator-5588',*args], env=env, timeout=45)

    def shell(*args):
        return run('shell',*args).decode().strip()

    def start():
        status = shell('am','start','-W','-n',package+'/org.caelanes.pocket.beta.Studio')
        assert 'Status: ok' in status, status
        time.sleep(2)

    def shot(name):
        img = run('exec-out','screencap','-p')
        assert img.startswith(b'\x89PNG')
        (out/(name+'.png')).write_bytes(img)

    def find(*texts, tap=False, coords=False):
        labels = []
        for _ in range(4):
            time.sleep(.55)
            raw = run('exec-out','uiautomator','dump','/dev/tty')
            if b'</hierarchy>' not in raw:
                continue
            labels = []
            for n in ET.fromstring(raw.split(b'</hierarchy>')[0]+b'</hierarchy>').iter('node'):
                if n.get('package') != package:
                    continue
                label = n.get('text') or n.get('content-desc','')
                if not label:
                    continue
                labels.append(label)
                if any(t == label or t.endswith('*') and t[:-1] in label for t in texts):
                    l,t,r,b = map(int,re.findall(r'\d+',n.get('bounds')))
                    if l<r and t<b:
                        if coords:
                            return str((l+r)//2),str((t+b)//2)
                        if tap:
                            shell('input','tap',str((l+r)//2),str((t+b)//2))
                        print('AVD',label[:90],flush=True)
                        return label
        shot('failure')
        raise AssertionError((texts,labels[:45]))

    def tap(*texts):
        return find(*texts,tap=True)

    assert run('emu','avd','name').decode().splitlines()[0]==name
    assert shell('getprop','ro.kernel.qemu')=='1'
    out.mkdir(parents=True, exist_ok=True)
    return run, shell, start, shot, find, tap


def check(adb, env):
    run, shell, start, shot, find, tap = controls(adb,env,PACKAGE,OUT,'CAE34')
    apk=OUT.parent/'abc/android-test/test-only.apk'
    assert b'Success' in run('install',apk)
    print(shell('getprop','ro.build.version.release'),shell('cmd','connectivity','airplane-mode'),flush=True)
    start()
    if find('+ New project','＋ 新工程')=='＋ 新工程':
        tap('EN','English')
    find('+ New project')
    shot('home-en')
    tap('中文','切换为中文')
    tap('三维轴拉校验*')
    tap('③ 三级求解')
    find('0.003 mm*')
    shot('solid-zh')
    tap('EN','English')
    find('Balance and energy checks passed*')
    find('0.003 mm*')
    shot('solid-en')
    tap('‹ Back','‹ Return')
    tap('Examples & studies*')
    tap('Long plate*')
    find('300 × 100 × 1 mm*')
    shot('plate-en')
    tap('Mesh')
    tap('48')
    shot('grid-en')
    tap('Solve 4 levels')
    find('31.529')
    shot('result-en')
    tap('中文','切换为中文')
    find('本机复核通过')
    find('31.529')
    shot('result-zh')
    shell('am','force-stop',PACKAGE)
    start()
    find('＋ 新工程')
    tap('模板与专项*')
    tap('打开')
    tap('结果')
    find('31.529*')
    shot('restore-zh')
    print('AVD_LOCALE_RESTORE_OK',flush=True)
