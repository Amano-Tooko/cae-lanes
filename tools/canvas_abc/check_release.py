"""Offline content checks. Use apksigner separately to verify the actual signature."""
import argparse
import base64
import gzip
import hashlib
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[2]
URL = "https://amano-tooko.github.io/cae-lanes/pocket/"
APK_URL = "https://github.com/Amano-Tooko/cae-lanes/releases/download/v0.9.0/CAE-Pocket-beta.apk"
PARTS = {"core", "three", "orbit", "man", "manBin", "local3", "band3", "worker", "licenses"}
ASSETS = {"LICENSE", "OrbitControls.js", "a.html", "b.html", "index.html", "solid.js",
          "three.core.min.js", "three.module.min.js"}


def require(test, reason):
    if not test:
        raise ValueError(reason)


def inspect(data, name):
    for pat in [rb"(?i)\b[A-Z]:[\\/](?:users|temp|home|work)[\\/]", rb"/(?:home|Users)/[\w.-]+/",
                rb"-----BEGIN [\w ]*PRIVATE KEY-----", rb"github_pat_[A-Za-z0-9_]{30,}",
                rb"gh[pousr]_[A-Za-z0-9]{30,}", rb"window\.volumeSession="]:
        require(not re.search(pat, data), "Review potentially private content in " + name)


def unpack(html):
    inspect(html, "index.html")
    require(b"default-src 'none'" in html and b"connect-src" not in html, "Unexpected client CSP")
    require(not re.search(rb"<script[^>]+\bsrc\s*=", html, re.I), "External script")
    parts = re.findall(rb'id="cad-(\w+)">([A-Za-z0-9+/=]+)</script>', html)
    require(len(parts) == len(PARTS) and {k.decode() for k, _ in parts} == PARTS, "Unexpected CAD bundle")
    decoded = {}
    for key, value in parts:
        file = key.decode()
        decoded[file] = gzip.decompress(base64.b64decode(value, validate=True))
        inspect(decoded[file], file)
    for marker in (b"cae-lanes | MIT", b"Three.js (MIT)", b"Manifold 4.0.0", b"Apache License"):
        require(marker in decoded["licenses"], "Review notices")
    return decoded


def check_site(site, metrics_base=None, umami_id=None):
    viewer = ROOT / "viewer_demo"
    expected = {p.name for p in viewer.iterdir()} | {"pocket/index.html"}
    actual = {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}
    require(actual == expected and not any(p.is_symlink() for p in site.rglob("*")), "Unexpected site tree")
    for f in viewer.iterdir():
        require((site / f.name).read_bytes() == f.read_bytes(), "Replay mismatch " + f.name)
    require(URL in (site / "index.html").read_text("utf8"), "Missing Pocket link")
    trial = (site / "pocket/index.html").read_bytes()
    for link in (APK_URL, APK_URL + ".sha256", "../",
                 "https://github.com/Amano-Tooko/cae-lanes/blob/v0.8.0/docs/pocket/README.md"):
        require(f'href="{link}"'.encode() in trial, "Missing Pocket link " + link)
    for readme in ("README.md", "README.zh.md"):
        doc = (ROOT / readme).read_text("utf8")
        require(APK_URL in doc and URL in doc, "Missing entry in " + readme)
    print("Site", len(actual), "files, trial", len(trial), "bytes")
    if metrics_base is not None or umami_id is not None:
        from pocket_metrics import instrument
        require(metrics_base is not None and umami_id is not None,
                "Supply both a vanilla Pages build and the public Umami website ID")
        original = (metrics_base / "pocket/index.html").read_bytes()
        require(instrument(original.decode("utf8"), umami_id).encode() == trial,
                "Unexpected changes to the instrumented Pocket page")
        inspect(trial, "instrumented Pocket page")
        require(not re.search(rb"<script[^>]+\bsrc\s*=", trial, re.I), "External script")
        trial = original
    return unpack(trial)


def check_apk(apk, parts):
    digest = hashlib.sha256(apk.read_bytes()).hexdigest()
    require(apk.with_suffix(".apk.sha256").read_text("ascii").split() == [digest, apk.name],
            "Invalid APK sidecar")
    expected = {"AndroidManifest.xml", "classes.dex", "resources.arsc",
                "res/drawable/mark.xml", "res/xml/network.xml"} | {"assets/" + s for s in ASSETS}
    with zipfile.ZipFile(apk) as z:
        files = z.namelist()
        require(len(files) == len(set(files)), "Duplicate APK entry")
        for f in files:
            if re.fullmatch(r"META-INF/(MANIFEST\.MF|[A-Za-z0-9_-]+\.(SF|RSA|DSA|EC))", f):
                continue
            require(f in expected, "Unexpected APK entry " + f)
            expected.remove(f)
            inspect(z.read(f), f)
        require(not expected, "Incomplete APK")
        app = z.read("assets/index.html")
        require(b"Device.pair" in app and b"phoneBoot()" in app, "Missing native integration")
        require(unpack(app) == parts, "APK and Pages components differ")
        for key, name in (("orbit", "OrbitControls.js"), ("core", "three.core.min.js"),
                          ("three", "three.module.min.js")):
            require(z.read("assets/" + name) == parts[key], "Renderer mismatch")
    print("APK contents OK", digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, default=ROOT / "build/pages")
    parser.add_argument("--apk", type=Path)
    parser.add_argument("--metrics-base", type=Path, help="Unmodified offline Pages build for comparison")
    parser.add_argument("--umami-id", help="Expected public Umami Cloud website UUID")
    args = parser.parse_args()
    parts = check_site(args.site, args.metrics_base, args.umami_id)
    if args.apk:
        check_apk(args.apk, parts)
    print("POCKET_BUNDLE_OK")
