"""Recheck raw jobs before producing deterministic, path-free offline packets."""

import base64
import gzip
import json
import math
from dataclasses import asdict
from pathlib import Path
from shutil import copyfile

from .. import calculix as cc, plate

WEB = Path(__file__).with_name("web")
FACES = (
    (0, 1, 2, 3),
    (4, 5, 6, 7),
    (0, 1, 5, 4),
    (1, 2, 6, 5),
    (2, 3, 7, 6),
    (3, 0, 4, 7),
)


def skin(cells):
    faces = {}
    for eid, cell in enumerate(cells, 1):
        for pattern in FACES:
            face = [cell[i] for i in pattern]
            key = tuple(sorted(face))
            if key in faces:
                del faces[key]
            else:
                faces[key] = [eid, *face]
    return list(faces.values())


def solid(folder, beam, row):
    u, _ = cc.read_dat(folder / "beam.dat", beam)
    nodes = [[i, x, y, z, *u[i]] for i, x, y, z in beam.nodes()]
    cells = list(beam.elements())
    assert_close(
        math.fsum(nodes[i - 1][6] for i in beam.face(beam.nx)) / beam.face_size,
        row["tip_mean_mm"],
    )
    return dict(nodes=nodes, faces=skin(cells), cells=cells)


def assert_close(a, b):
    if not math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-12):
        raise ValueError(f"field mismatch {a} vs {b}")


def plane(folder, row):
    g = plate.read_grid(folder)
    raw = plate.parse((folder / "plate.dat").read_text(), g)
    accum, faces, points = {}, [], []
    for eid, conn in g["tri"].items():
        ip = [raw["S"][eid, j + 1] for j in range(9)]
        points.append(ip)
        s = [
            [(a * 5 + b * 8 + c * 5) / 18 for a, b, c in zip(*ip[i::3])]
            for i in range(3)
        ]
        mean = [sum(col) / 3 for col in zip(*s)]
        corners = [[2 * x - y for x, y in zip(v, mean)] for v in s]
        mids = [
            [(x + y) / 2 for x, y in zip(corners[i], corners[(i + 1) % 3])]
            for i in range(3)
        ]
        for n, v in zip(conn, corners + mids):
            accum.setdefault(n, []).append(v)
        faces.append([eid, *conn])
    nodes = [
        [n, x, y, 0, *raw["U"][n], *(sum(c) / len(c) for c in zip(*accum[n]))]
        for n, (x, y) in g["xy"].items()
    ]
    crown = next(n for edge in g["rim"] for n in edge[:2] if abs(g["xy"][n][0]) < 1e-7)
    assert_close(
        next(n[7] for n in nodes if n[0] == crown), row["ccx"]["crown_s11_MPa"]
    )
    assert_close(max(v[0] for v in raw["S"].values()), row["ccx"]["peak_ip_s11_MPa"])
    return dict(nodes=nodes, faces=faces, crown=crown), points


def dump(obj):
    return json.dumps(obj, allow_nan=False, separators=(",", ":"))


def packet(out, key, data):
    body = base64.b64encode(
        gzip.compress(dump(data).encode(), compresslevel=5, mtime=0)
    ).decode()
    (out / (key + ".js")).write_text(f'packet("{key}","{body}")', encoding="ascii")


def study(root, out, name):
    is_plate = (root / "study.json").exists()
    report = plate.summarize(root, verify=True) if is_plate else cc.check(root)
    if not is_plate:
        b = cc.Beam(**report["initial"])
        if any("abaqus_mm" in r or "nastran_mm" in r for r in report["levels"]):
            raise ValueError("open solver studies only")
    for i, r in enumerate(report["levels"]):
        key = name + str(i)
        if is_plate:
            data, ip = plane(root / f'arc-{r["arc"]}', r)
            packet(out, key + "ip", ip)
        else:
            data = solid(root / f"level-{i+1}", b, r)
            b = b.refine()
        packet(out, key, data)
    return report


def build(root, out):
    from .audit import review

    out.mkdir(parents=True, exist_ok=True)
    for file in WEB.iterdir():
        if file.name != "local.js" and file.suffix in (".html", ".js", ".css", ".svg"):
            copyfile(file, out / file.name)
    reports = {k: study(root / k, out, k) for k in ("beam", "plate")}
    wide = plate.summarize(root / "wide", verify=True)
    if (
        wide["plate"] != asdict(plate.Plate(length=1200, width=400))
        or not wide["passed"]
    ):
        raise ValueError("Invalid width control")
    reports["plate"]["width_control"] = {
        "plate": wide["plate"],
        "finite_gross": wide["finite_gross"],
        "gross_by_arc": {str(r["arc"]): r["ccx"]["kt_gross"] for r in wide["levels"]},
    }
    review(root / "audit", True)
    audit = json.loads((root / "audit" / "audit.json").read_text())
    b = cc.Beam()
    for key in ("linear", "nl"):
        r = audit["100N-" + key]
        reports[key] = dict(
            initial=asdict(b),
            levels=[r],
            checks={
                "equilibrium": r["balance_error"] <= 0.001,
                "clamp": r["root_u_max_mm"] <= 1e-9,
                "warnings": not r["warnings"],
            },
        )
        reports[key]["passed"] = all(reports[key]["checks"].values())
        packet(out, key + "0", solid(root / "audit" / ("100N-" + key), b, r))
    (out / "catalog.js").write_text("const cases=" + dump(reports), encoding="ascii")


if __name__ == "__main__":
    import sys

    build(*map(Path, sys.argv[1:]))
