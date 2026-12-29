"""Smoke test the installed standalone app on an explicitly selected disposable Android AVD."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import time
import xml.etree.ElementTree as ET

OUT = Path(__file__).resolve().parents[3] / "build/abc/fem"
PACKAGE = "org.caelanes.pocket.beta"
cli = argparse.ArgumentParser()
cli.add_argument("serial", help="Explicit emulator-NNNN serial on a dedicated ADB server")
cli.add_argument("--avd", required=True)
cli.add_argument("--recover", action="store_true", help="With --station, kill the client during a job and re-pair using a QR image")
cli.add_argument("--station", action="store_true", help="Test the private emulator-to-host gateway instead")
cli.add_argument("--solid",action="store_true",help="Also run the three-grid bar before the plate")
cli.add_argument("--refine", action="store_true", help="Preview, refine the hole and solve all four levels")
args = cli.parse_args()
if not re.fullmatch(r"emulator-\d+", args.serial):
    cli.error("An isolated emulator is required")
port = int(os.environ["ANDROID_ADB_SERVER_PORT"])
if port == 5037 or os.environ.get("ADB_SERVER_SOCKET"):
    cli.error("Set a dedicated ANDROID_ADB_SERVER_PORT")
adb = Path(os.environ["ANDROID_HOME"]) / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")


def run(*parts):
    return subprocess.check_output([str(adb), "-P", str(port), "-s", args.serial, *parts], timeout=20)


def shell(*parts):
    return run("shell", *parts).decode("utf-8").strip()


def locate(label, *, contains=False):
    for attempt in range(6):
        time.sleep(.6)
        try:
            path = "/data/local/tmp/cae-check.xml"
            shell("rm", "-f", path)
            shell("uiautomator", "dump", path)
            xml = ET.fromstring(run("exec-out", "cat", path))
        except (ET.ParseError, subprocess.CalledProcessError):
            # The dump process can exit at the WebView accessibility handoff.
            # Never consume a stale dump or repeat a tap.
            continue
        for node in xml.iter("node"):
            a = node.attrib
            if a.get("package") == PACKAGE and (label in [a.get("text"), a.get("content-desc")] or
                    contains and label in a.get("text","") or
                    label == "模板与专项" and a.get("text","").startswith(label)):
                x, y, r, b = map(int, re.findall(r"\d+", a["bounds"]))
                if x < r and y < b:
                    return str((x+r)//2), str((y+b)//2)
    raise RuntimeError("Expected app control " + label)


def tap(label):
    shell("input", "tap", *locate(label))


def capture(name):
    img = run("exec-out", "screencap", "-p")
    assert img.startswith(b"\x89PNG")
    (OUT / ("apk-" + name + ".png")).write_bytes(img)


def start():
    shell("am", "start", "-W", "-n", PACKAGE + "/.Studio")
    time.sleep(2)


if run("emu", "avd", "name").decode().splitlines()[0] != args.avd or shell("getprop", "ro.kernel.qemu") != "1":
    raise SystemExit("Only the named emulator can be tested")
OUT.mkdir(parents=True, exist_ok=True)
apk=OUT.parent/'android'/'CAE-Pocket-beta.apk'
installed=shell("pm","path",PACKAGE).split("package:")[1]
if shell("sha256sum",installed).split()[0]!=hashlib.sha256(apk.read_bytes()).hexdigest():
    raise RuntimeError("Installed APK does not match output")
shell("am","force-stop",PACKAGE)
start()
try:
    locate("＋ 新工程")
except RuntimeError:
    tap("切换为中文")
    locate("＋ 新工程")
if args.station:
    from check_station import exercise
    exercise(shell, locate, tap, capture, run, start, PACKAGE, args.recover)
    raise SystemExit(0)
if args.solid:
    tap("三维轴拉校验 · 试算三档网格")
    tap("③ 三级求解")
    locate("平衡与能量检查通过",contains=True)
    locate("0.003 mm",contains=True)
    capture("solid")
    button=locate("静力演示")
    shell("input","tap",*button)
    time.sleep(1)
    capture("motion")
    # A changing WebView does not reliably enter the idle state for UIAutomator.
    shell("input","tap",*button)
    locate("静力演示")
    tap("Z 半剖")
    time.sleep(.6)
    capture("cut")
    print("APK_SOLID_OK",flush=True)
    tap("‹ 返回")
tap("模板与专项")
tap("新建长板示例 · 300 × 100 mm")
locate("300 × 100 × 1 mm")
capture("mesh-design" if args.refine else "design")
if args.refine:
    tap("划分网格")
    locate("143")
    capture("mesh-coarse")
    tap("加密一级")
    locate("475")
    tap("48")
    locate("7,081")
    tap("孔边加密")
    locate("8,245")
    tap("扩大加密")
    locate("9,409")
    locate("4,608")
    capture("mesh-ring")
    tap("四级仿真")
else:
    tap("确认设计并计算")
locate("本机复核通过")
stress = "31.528" if args.refine else "31.529"
locate(stress)
capture("mesh-local" if args.refine else "local")
tap("网格")
tap("看孔边")
tap("12")
locate("625 节点 · 288 单元 · ¼" if args.refine else "475 节点 · 216 单元 · ¼")
tap("48")
locate(stress)
shell("input", "keyevent", "HOME")
time.sleep(.8)
shell("am", "force-stop", PACKAGE)
start()
# Android always opens the catalogue. Its first plate is the newest study.
tap("模板与专项")
tap("打开")
tap("结果")
locate("本机复核通过")
locate("孔顶 S11　31.528 MPa　 ·　Kt 3.1528" if args.refine else "孔顶 S11　31.529 MPa　 ·　Kt 3.1529")
locate("外推 · 节点平均　2.8× 视野")
capture("mesh-restore" if args.refine else "restore")
print("APK_REOPEN_OK", args.avd, shell("getprop", "ro.build.version.release"),
      "S11", stress, "MPa", "airplane", shell("cmd", "connectivity", "airplane-mode"))
