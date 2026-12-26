"""Build one offline Orca frame from the two published CalculiX studies."""
import argparse
import base64
import gzip
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEMO = ROOT / "viewer_demo"
PLUGIN = ROOT / "plugins" / "orca-cae-lanes"


def packet(key):
    text = (DEMO / f"{key}.js").read_text("ascii").strip()
    match = re.fullmatch(r'packet\("' + key + r'","([a-zA-Z0-9+/=]+)"\)', text)
    if not match:
        raise ValueError(f"Unexpected demo packet: {key}")
    raw = gzip.decompress(base64.b64decode(match[1], validate=True))
    # Only field arrays and connectivity are allowed, never scripts or path values.
    if re.search(rb'[^0-9eE+\-.,:{}\[\]\s]', re.sub(rb'"(nodes|faces|cells|crown)":', b'', raw)):
        raise ValueError(f"Unexpected field: {key}")
    obj = json.loads(raw)
    if key.endswith("ip"):
        if not all(len(ip) == 9 and all(len(v) == 6 for v in ip) for ip in obj):
            raise ValueError(f"Bad integration points: {key}")
    return match[1], obj


def build():
    source = (DEMO / "catalog.js").read_text("utf-8").strip()
    catalog = json.loads(source.removeprefix("const cases=").removesuffix(";"))
    studies = {}
    blocks = []
    for study, count in (("beam", 5), ("plate", 7)):
        report = catalog[study]
        rows = report["levels"]
        if len(rows) != count or not report["passed"]:
            raise ValueError(f"Review the published {study} series")
        studies[study] = {k: report[k] for k in (
            ("initial", "change_tolerance", "levels") if study == "beam"
            else ("plate", "tolerance", "levels")
        )}
        for i, row in enumerate(rows):
            key = study + str(i)
            for name in ([key, key + "ip"] if study == "plate" else [key]):
                encoded, obj = packet(name)
                if name == key:
                    if len(obj["nodes"]) != row["nodes"] or len(obj.get("cells", obj["faces"])) != row["elements"]:
                        raise ValueError(f"Mesh mismatch: {name}")
                elif len(obj) != row["elements"]:
                    raise ValueError(f"Stress mismatch: {name}")
                blocks.append(f'<script type="application/octet-stream" id="{name}">{encoded}</script>')
    text = (HERE / "panel.html").read_text("utf-8")
    parts = {
        "STYLE": (HERE / "panel.css").read_text("utf-8"),
        "RENDER": (DEMO / "render.js").read_text("utf-8"),
        "CATALOG": json.dumps(studies, separators=(",", ":"), allow_nan=False),
        "APP": (HERE / "panel.js").read_text("utf-8"),
        "PACKETS": "\n".join(blocks),
    }
    for key, value in parts.items():
        marker = "<!-- " + key + " -->"
        if text.count(marker) != 1:
            raise ValueError(marker)
        text = text.replace(marker, value)
    if len(text.encode()) > 10 * 1024**2:
        raise ValueError("Panel exceeds the Orca entry limit")
    return text


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    target = PLUGIN / "index.html"
    html = build()
    if args.check:
        if target.read_text("utf-8") != html:
            raise SystemExit("Stale Orca panel. Run python tools/orca_cae/build.py")
    else:
        with target.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(html)
    print(f"{target.name}: {len(html.encode())} bytes, 12 meshes, 7 IP tables")
