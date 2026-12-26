"""Build one offline Orca frame from the two published CalculiX studies."""
import argparse
import base64
import gzip
import json
import re
import struct
import sys
from io import BytesIO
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


def byte_planes(values, width):
    """Group bytes of the same significance together before DEFLATE."""
    raw = b"".join(v.to_bytes(width, "little") for v in values)
    return b"".join(raw[i::width] for i in range(width))


def decimal_word(value):
    # CCX writes seven significant decimal digits. Reject extra precision
    # rather than rounding it away. The sign bit also preserves negative zero.
    text = format(value, ".6e")
    mantissa, exponent = text.lstrip("-").split("e")
    power = int(exponent) + 64
    if not 0 <= power < 128 or float(text) != value:
        raise ValueError(f"Cannot exactly encode CCX value {value}")
    return (int(text.startswith("-")) << 31) | (power << 24) | int(mantissa.replace(".", ""))


def displacements(nodes):
    return b"".join(byte_planes((decimal_word(n[j]) for n in nodes), 4) for j in (4, 5, 6))


def beam_data(obj, params, row):
    # Use the repository's own topology and skin rules to prove the mesh
    # can be reconstructed before dropping the repeated indices/coordinates.
    from cae_lanes.cantilever import Beam
    from cae_lanes.viewer.pack import skin

    beam = Beam(**{**params, **dict(zip(("nx", "ny", "nz"), row["mesh"]))})
    nodes, cells = obj["nodes"], obj["cells"]
    if ([n[:4] for n in nodes] != list(map(list, beam.nodes()))
            or cells != list(map(list, beam.elements())) or obj["faces"] != skin(cells)):
        raise ValueError("Unexpected beam topology")
    return displacements(nodes)


def bits(x):
    return struct.unpack("<Q", struct.pack("<d", x))[0]


def plate_data(obj):
    nodes, faces = obj["nodes"], obj["faces"]
    if not all(n[0] == i and n[3] == 0 for i, n in enumerate(nodes, 1)):
        raise ValueError("Unexpected plate node sequence")
    first = faces[0][0]
    if not all(f[0] == i and len(f) == 7 for i, f in enumerate(faces, first)):
        raise ValueError("Unexpected CPS6 connectivity")
    out = bytearray(struct.pack("<HH", first, obj["crown"]))
    for j in range(1, 7):
        out.extend(byte_planes((f[j] for f in faces), 2))

    # Only predict mid-edge coordinates. XOR retains every binary64 bit,
    # including curved edges and small deviations from exact midpoints.
    mids = {f[4+j]: (f[1+j], f[1+(j+1) % 3]) for f in faces for j in range(3)}
    for j in (1, 2):
        residuals = []
        for n in nodes:
            word = bits(n[j])
            if n[0] in mids:
                a, b = mids[n[0]]
                if max(a, b) >= n[0]:
                    raise ValueError("Midpoint must follow both corners")
                word ^= bits((nodes[a-1][j] + nodes[b-1][j]) / 2)
            residuals.append(word)
        out.extend(byte_planes(residuals, 8))
    return bytes(out) + displacements(nodes)


def stresses(table):
    # Preserve all 9 x 6 values per element. Similar layers compress well as
    # XOR against layer 0. The middle-layer transverse shears are independent.
    out = bytearray()
    for j in range(6):
        for layer in range(3):
            words = [decimal_word(point[j]) for ip in table for point in ip[3*layer:3*layer+3]]
            if layer == 0:
                base = words
            elif layer == 2 or j < 4:
                words = [x ^ y for x, y in zip(words, base)]
            out.extend(byte_planes(words, 4))
    return out


def encode(raw):
    buf = BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=9, mtime=0) as stream:
        stream.write(raw)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def build():
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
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
                _, obj = packet(name)
                if name == key:
                    if len(obj["nodes"]) != row["nodes"] or len(obj.get("cells", obj["faces"])) != row["elements"]:
                        raise ValueError(f"Mesh mismatch: {name}")
                    raw = beam_data(obj, report["initial"], row) if study == "beam" else plate_data(obj)
                else:
                    if len(obj) != row["elements"]:
                        raise ValueError(f"Stress mismatch: {name}")
                    raw = stresses(obj)
                encoded = encode(raw)
                blocks.append(f'<script type="application/octet-stream" id="{name}">{encoded}</script>')
    text = (HERE / "panel.html").read_text("utf-8")
    parts = {
        "STYLE": (HERE / "panel.css").read_text("utf-8"),
        "RENDER": (DEMO / "render.js").read_text("utf-8"),
        "CATALOG": json.dumps(studies, separators=(",", ":"), allow_nan=False),
        "CODEC": (HERE / "codec.js").read_text("utf-8"),
        "APP": (HERE / "panel.js").read_text("utf-8"),
        "PACKETS": "\n".join(blocks),
    }
    for key, value in parts.items():
        marker = "<!-- " + key + " -->"
        if text.count(marker) != 1:
            raise ValueError(marker)
        text = text.replace(marker, value)
    if len(text.encode()) >= 7 * 1024**2 // 2:
        raise ValueError("Panel exceeds the 3.5 MiB distribution target")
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
