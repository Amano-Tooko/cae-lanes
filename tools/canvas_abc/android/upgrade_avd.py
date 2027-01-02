"""Exercise a real package replacement in an empty CAEUpgrade34 emulator."""
import hashlib
import re
import time
from pathlib import Path

from locale_avd import controls

OUT = Path(__file__).resolve().parents[3]/'build/upgrade-qa'
PKG = 'org.caelanes.pocket.beta'
RELEASE_081 = '5f1dfeadbf031386e5a84b1c4e00951aced13149081351634bb2df3190e29f0a'


def exercise(adb, env, previous, *, station=False):
    run, shell, start, shot, find, tap = controls(adb,env,PKG,OUT,'CAEUpgrade34')
    current = OUT.parent/'abc/android/CAE-Pocket-beta.apk'
    if hashlib.sha256(previous.read_bytes()).hexdigest()!=RELEASE_081:
        raise ValueError('Use the published v0.8.1 APK')
    if shell('pm','list','packages',PKG):
        raise RuntimeError('Expected a clean disposable profile')

    def install(path, code):
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        replaced = code!=13
        flags=['-r'] if replaced else []
        if b'Success' not in run('install',*flags,path):
            raise RuntimeError('Package manager refused the APK')
        meta=shell('dumpsys','package',PKG)
        assert 'versionCode='+str(code)+' ' in meta
        remote=shell('pm','path',PKG).split('package:')[1]
        assert shell('sha256sum',remote).split()[0]==digest
        first=re.search(r'firstInstallTime=([0-9 :-]+)',meta).group(1)
        uid=re.search(r'uid:(\d+)',shell('pm','list','packages','-U',PKG)).group(1)
        print('APK verified',code,'replace',replaced,digest,flush=True)
        return first,uid

    shell('cmd','connectivity','airplane-mode','enable')
    assert shell('cmd','connectivity','airplane-mode')=='enabled'
    print('Android',shell('getprop','ro.build.version.release'),'airplane mode',flush=True)
    shell('wm','dismiss-keyguard')
    identity=install(previous,13)
    start()
    if find('＋ 新工程','+ New project')=='+ New project':
        tap('切换为中文','中文')
    tap('三维轴拉校验*')
    tap('③ 三级求解')
    find('平衡与能量检查通过*')
    find('0.003 mm*')
    shot('081-bar')
    tap('‹ 返回')
    tap('模板与专项*')
    tap('新建长板示例*')
    tap('划分网格')
    tap('48')
    tap('孔边加密')
    tap('四级仿真')
    find('本机复核通过')
    find('31.528')
    shot('081-plate')
    shell('input','keyevent','HOME')
    time.sleep(1)
    shell('am','force-stop',PKG)
    if install(current,15)!=identity:
        raise RuntimeError('Install time or package UID changed')
    print('UPDATE_IN_PLACE_OK same UID and first install time',flush=True)
    start()
    if find('＋ 新工程','+ New project')=='＋ 新工程':
        tap('EN','English')
    find('3D geometry · 1 project')
    find('Examples & studies · 1 saved project')
    shot('090-catalog')
    tap('3D geometry*')
    find('3D results*')
    tap('Open')
    find('Open 3D analysis to review*')
    tap('3D analysis')
    find('Balance and energy checks passed*')
    find('0.003 mm*')
    shot('090-bar-restored')
    tap('‹ Back')
    shell('am','force-stop',PKG)
    start()
    find('+ New project')
    tap('Examples & studies*')
    find('31.528*')
    shot('090-history')
    tap('Open')
    tap('Results')
    find('31.528*')
    shot('090-plate-restored')
    tap('中文','切换为中文')
    find('本机复核通过')
    tap('设计')
    tap('划分网格')
    tap('48')
    tap('四级仿真')
    find('31.528')
    find('本机复核通过')
    shot('090-plate-resolved')
    shell('am','force-stop',PKG)
    start()
    find('＋ 新工程')
    tap('工作站连接*')
    find('需 v0.9.0 工作站*')
    shot('090-station')
    print('UPGRADE_OK 3D bar, refined plate, en/zh, restart, recalculate, station guide',flush=True)
    if station:
        from check_station import exercise as station_check
        def locate(label, *, contains=False):
            return find(label+'*' if contains else label,coords=True)
        shell('am','force-stop',PKG)
        shell('cmd','connectivity','airplane-mode','disable')
        start()
        station_check(shell,locate,tap,shot,run,start,PKG,False)
