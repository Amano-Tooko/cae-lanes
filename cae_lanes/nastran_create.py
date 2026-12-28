"""Generate a structural deck from dimensions or explicit connectivity, without a seed BDF."""

import math
import tempfile
from pathlib import Path

from .nastran_bdf import _free_field_card


def positive(x):
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) or x <= 0:
        raise ValueError("Expected a finite positive number")
    return x


def integer(x):
    if type(x) is not int or not 1 <= x <= 99999999:
        raise ValueError("Expected a positive integer of up to eight digits")
    return x


def real(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("Expected a finite real number")
    for digits in range(8, 0, -1):
        token = format(x, f".{digits}g").upper()
        if "." not in token and "E" not in token:
            token += "."
        if len(token) <= 8 and math.isclose(float(token), x, rel_tol=1e-5):
            return token
    raise ValueError(f"{x} loses precision in an 8-column field. Rescale model units.")


def plate(length, width, nx, ny):
    positive(length)
    positive(width)
    stride = integer(nx) + 1
    if stride * (integer(ny) + 1) > 1_000_000:
        raise ValueError("Requested mesh exceeds one million nodes")
    nodes, faces = [], []
    for j in range(ny + 1):
        for i in range(stride):
            n = j * stride + i + 1
            nodes.append([n, length * i / nx, width * j / ny, 0])
            if i < nx and j < ny:
                faces.append([100 + j * nx + i, n, n + 1, n + stride + 1, n + stride])
    return nodes, faces, list(range(1, len(nodes) + 1, stride))


def create(model, output, options=None):
    """Create a structural model, then use the normal case conversion pipeline."""
    from .nastran_cases import preprocess

    if not isinstance(model, dict):
        raise ValueError("Expected a model object")
    try:
        if "plate" in model or "mesh" in model:
            lines, xyz, locked = shell(model)
        else:
            from .nastran_mesh import assembly, parametric

            lines, xyz, locked = assembly(**parametric(model))
        if isinstance(options, dict) and options.get("target") == "Static":
            return static(lines[4:], xyz, locked, options, output)
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError(f"Invalid model or reference: {exc}") from exc
    if options is None:
        options = dict(
            target="Modal", method=103, modes=10, low=0, high="", spc_ids=[2], mpc_ids=[]
        )
    if not isinstance(options, dict):
        raise ValueError("Options must be a JSON object")
    if options.get("spc_ids") != [2] or options.get("mpc_ids") != []:
        raise ValueError("Generated models use SPC 2 and no MPC")
    with tempfile.TemporaryDirectory() as tmp:
        seed = Path(tmp) / "seed.bdf"
        seed.write_text("\n".join(lines + ["ENDDATA", ""]), encoding="ascii")
        return preprocess(seed, options, output)


def static(bulk, xyz, locked, options, output):
    path = Path(output)
    if path.suffix.lower() != ".bdf" or set(options) != {"target", "loads"} or not options["loads"]:
        raise ValueError("Static requires loads and a .bdf output")
    lines = [
        "SOL 101",
        "CEND",
        "ECHO = NONE",
        "SUBCASE 1",
        "SPC = 2",
        "LOAD = 1",
        "DISPLACEMENT(PLOT) = ALL",
        "STRESS(PLOT) = ALL",
        "SPCFORCES(PLOT) = ALL",
        "BEGIN BULK",
        "MDLPRM,HDF5,2",
        "PARAM,POST,-2",
        *bulk,
    ]
    for kind, grid, x, y, z in options["loads"]:
        if kind not in ("FORCE", "MOMENT") or integer(grid) not in xyz or not any((x, y, z)):
            raise ValueError("Expected FORCE or MOMENT, a known GRID and nonzero components")
        start = 1 if kind == "FORCE" else 4
        if any(v and (grid, d) in locked for d, v in enumerate((x, y, z), start)):
            raise ValueError("Load applied to constrained DOF")
        lines.append(f"{kind},1,{grid},0,1.," + ",".join(map(real, (x, y, z))))
    with path.open("x", encoding="ascii") as f:
        f.write("\n".join(lines + ["ENDDATA", ""]))
    return dict(bdf=str(path.resolve()), report="SOL 101")


def shell(model):
    if set(model) - {"plate", "mesh", "fixed", "material", "thickness"}:
        raise ValueError("Invalid model fields")
    if ("plate" in model) == ("mesh" in model):
        raise ValueError("Specify exactly one of plate or mesh")
    try:
        mat = model["material"]
        if set(mat) != {"E", "nu", "rho"} or not -1 < mat["nu"] < 0.5:
            raise ValueError("Expected E, rho and -1 < nu < 0.5")
        e, nu, rho = real(positive(mat["E"])), real(mat["nu"]), real(positive(mat["rho"]))
        if not -1 < float(nu) < 0.5:
            raise ValueError("Invalid rounded Poisson ratio")
        t = real(positive(model["thickness"]))
        if "plate" in model:
            nodes, faces, fixed = plate(**model["plate"])
        else:
            mesh = model["mesh"]
            nodes, faces, fixed = mesh["nodes"], mesh["elements"], None
        fixed = model.get("fixed", fixed)
        if not fixed or not faces or not nodes:
            raise ValueError("Expected nodes, elements and fixed GRID ids")
        lines = [
            "SOL 103",
            "CEND",
            "SPC = 2",
            "BEGIN BULK",
            f"MAT1,1,{e},,{nu},{rho}",
            f"PSHELL,10,1,{t},1,,1",
        ]
        xyz, eids, used = {}, set(), set()
        for nid, x, y, z in nodes:
            if integer(nid) in xyz:
                raise ValueError(f"Duplicate GRID {nid}")
            fields = [real(v) for v in (x, y, z)]
            xyz[nid] = tuple(map(float, fields))
            lines.append(f"GRID,{nid},," + ",".join(fields))
        for eid, *ids in faces:
            if integer(eid) in eids or len(ids) not in (3, 4) or len(set(ids)) != len(ids):
                raise ValueError(f"Invalid or duplicate shell {eid}")
            pts = [xyz[integer(n)] for n in ids]
            normal = None
            for j in range(1, len(pts) - 1):
                a, b = [[p[k] - pts[0][k] for k in range(3)] for p in pts[j : j + 2]]
                cross = [a[k - 2] * b[k - 1] - a[k - 1] * b[k - 2] for k in range(3)]
                if sum(u * v for u, v in zip(cross, normal or cross)) <= 0:
                    raise ValueError(f"Degenerate or folded shell {eid}")
                normal = cross
            used.update(ids)
            eids.add(eid)
            kind = "CTRIA3" if len(ids) == 3 else "CQUAD4"
            lines.append(f"{kind},{eid},10," + ",".join(map(str, ids)))
        fixed = sorted({integer(n) for n in fixed})
        if used != xyz.keys() or not set(fixed) < used:
            raise ValueError("Check unused nodes and fixed GRID ids; leave free nodes")
        lines.extend(_free_field_card("SPC1", ["2", "123456", *map(str, fixed)]))
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid model field or missing GRID: {exc}") from exc
    return lines, xyz, {(n, d) for n in fixed for d in range(1, 7)}
