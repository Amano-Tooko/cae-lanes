"""Preview on CAE34 or run upgrade tests with a disposable AVD and a dedicated ADB server."""
from pathlib import Path
import argparse
import os
import socket
import subprocess
import time
from tempfile import TemporaryDirectory

parser = argparse.ArgumentParser()
parser.add_argument('lab', type=Path, help="Isolated SDK and CAE34 AVD directory")
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--upgrade-from', type=Path, help='Test a signed v0.8.1 to v0.9.0 update in a fresh AVD')
mode.add_argument('--locale-test', action='store_true', help='Test a disposable side-by-side APK in a read-only AVD')
mode.add_argument('--smoke', action='store_true', help="Check startup in a hidden emulator, then shut it down")
parser.add_argument('--station', action='store_true', help='After an upgrade also verify private workstation pairing and a bar solve')
args = parser.parse_args()
if args.station and not args.upgrade_from:
    parser.error('--station requires --upgrade-from')
lab = args.lab.resolve()
sdk, home = lab/'sdk', lab/'home'
adb = sdk/'platform-tools/adb.exe'
emu = sdk/'emulator/emulator.exe'
if not all(p.is_file() for p in [adb, emu, home/'avd/CAE34.ini']):
    raise SystemExit("Missing dedicated SDK or CAE34 AVD")
for port in (15073, 5588, 5589):
    with socket.socket() as s:
        if s.connect_ex(('127.0.0.1', port)) == 0:
            raise SystemExit("CAE34 ports in use. Close any previous preview before starting.")
env = dict(os.environ)
env.pop('ADB_SERVER_SOCKET', None)
env.update({k: str(v) for k, v in dict(
    ANDROID_HOME=sdk, ANDROID_SDK_ROOT=sdk, ANDROID_USER_HOME=home, ANDROID_EMULATOR_HOME=home,
    ANDROID_AVD_HOME=home/'avd', ANDROID_SDK_HOME=home, HOME=home, USERPROFILE=home, APPDATA=home/'AppData',
    LOCALAPPDATA=home/'Local', TMP=lab/'temp', TEMP=lab/'temp', ANDROID_ADB_SERVER_PORT=15073,
    ANDROID_SERIAL='emulator-5588', ADB_MDNS_AUTO_CONNECT=0, ANDROID_EMULATOR_USE_SYSTEM_LIBS=1).items()})


def cmd(*args):
    return subprocess.check_output([adb, '-P', '15073', *args], env=env, timeout=12).decode().strip()


def device(*args):
    return cmd('-s', 'emulator-5588', *args)


opts = '-avd CAE34 -no-metrics -no-snapshot -no-audio -no-boot-anim -gpu host -feature -Vulkan -cores 2 -accel on -ports 5588,5589 -no-sim'.split()
name = 'CAE34'
isolated = None
if args.upgrade_from:
    # Copy only the hardware profile. Never reuse the emulator's data, packages or snapshots.
    isolated = TemporaryDirectory(prefix='pocket-upgrade-', dir=lab/'temp', ignore_cleanup_errors=True)
    root = Path(isolated.name)
    name = 'CAEUpgrade34'
    dest = root/(name+'.avd')
    dest.mkdir()
    config = (home/'avd/CAE34.avd/config.ini').read_text('utf8')
    if 'AvdId = CAE34' not in config or 'disk.dataPartition.path' in config:
        raise SystemExit('Unexpected hardware profile')
    (dest/'config.ini').write_text(config.replace('AvdId = CAE34','AvdId = '+name),encoding='utf8')
    (root/(name+'.ini')).write_text(f'avd.ini.encoding=UTF-8\npath={dest}\ntarget=android-34\n',encoding='utf8')
    env['ANDROID_AVD_HOME']=str(root)
    opts[1]=name
    opts.append('-no-window')
elif args.locale_test:
    opts.extend(['-read-only','-no-window'])
elif args.smoke:
    opts.append('-no-window')
cmd('--one-device', 'CAE-NO-USB', 'start-server')
print('Starting isolated Android preview. Wait for CAE Studio, then close the emulator window to exit.', flush=True)
log_path = Path(__file__).resolve().parents[3]/'build/locale-avd.log' if args.locale_test else lab/'preview.log'
if args.upgrade_from:
    log_path = Path(__file__).resolve().parents[3]/'build/upgrade-avd.log'
with log_path.open('wb') as log:
    process = subprocess.Popen([emu, *opts], cwd=lab, env=env, stdout=log, stderr=subprocess.STDOUT)
    bound = False
    try:
        until = time.monotonic()+180
        while process.poll() is None and time.monotonic() < until:
            time.sleep(2)
            if 'emulator-5588\tdevice' not in cmd('devices'):
                continue
            if not bound:
                if device('emu', 'avd', 'name').splitlines()[0] != name:
                    raise SystemExit('Unexpected device')
                bound = True
            if device('shell', 'getprop', 'sys.boot_completed') != '1':
                continue
            if args.upgrade_from:
                from upgrade_avd import exercise
                exercise(adb, env, args.upgrade_from, station=args.station)
                break
            if args.locale_test:
                from locale_avd import check
                check(adb, env)
                break
            result = device('shell', 'am', 'start', '-W', '-n', 'org.caelanes.pocket.beta/.Studio')
            if 'Status: ok' not in result:
                raise SystemExit('CAE Studio could not start')
            print('CAE34 APP_STARTED', flush=True)
            if not args.smoke:
                process.wait()
            break
        else:
            raise SystemExit('AVD boot failed or timed out. See preview.log.')
    finally:
        if process.poll() is None and bound:
            device('emu', 'kill')
            process.wait(timeout=30)
        cmd('kill-server')
        if isolated and process.poll() is not None:
            isolated.cleanup()
