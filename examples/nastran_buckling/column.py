"""Pinned column benchmark for MSC Nastran SOL 105 (N, mm, MPa)."""
import argparse
import json
import math
from pathlib import Path

from cae_lanes import nastran

LEVELS = (4, 8, 16, 32, 64)
LENGTH = 1000.0
E = 210000.0
AREA = 150.0
I_Z = 1250.0  # bending in XY about Z
I_Y = 2812.5  # bending in XZ about Y
REFERENCE = 1000.0


def deck(n, load=REFERENCE):
    if n not in LEVELS or not math.isfinite(load) or load <= 0:
        raise ValueError("Expected benchmark mesh and positive compression magnitude")
    cards = [
        "SOL 105", "CEND", f"TITLE = PINNED COLUMN N{n}",
        "ECHO = NONE", "SPC = 1", "DISPLACEMENT = ALL",
        "SUBCASE 1", " LOAD = 2", " SPCFORCES = ALL",
        "SUBCASE 2", " METHOD = 3", " STATSUB(BUCKLE) = 1",
        "BEGIN BULK", "PARAM,GRDPNT,0",
        f"MAT1,1,{E},,0.3",
        f"PBAR,1,1,{AREA},{I_Z},{I_Y},2937.",
        "EIGRL,3,,,2",
        "SPC1,1,1234,1", f"SPC1,1,23,{n+1}",
        f"FORCE,2,{n+1},0,{load},-1.,0.,0.",
    ]
    for i in range(n+1):
        cards.append(f"GRID,{i+1},,{LENGTH*i/n},0.,0.")
    for i in range(1,n+1):
        cards.append(f"CBAR,{i},1,{i},{i+1},0.,1.,0.")
    return "\n".join(cards + ["ENDDATA", ""])


def require(condition, message):
    if not condition:
        raise ValueError(message)


def number(token):
    x = float(token.replace("D", "E"))
    require(math.isfinite(x), "Nonfinite F06 value")
    return x


def tables(text):
    """Read only the printed tables used by this two-subcase benchmark."""
    require(nastran.judge_f06(text)["verdict"] == "ok", "Fatal or incomplete F06")
    vectors = {"static": {}, "reaction": {}, 1: {}, 2: {}}
    factors, roots = {}, {}
    table = pending = None
    for line in text.splitlines():
        compact = "".join(line.split())
        if compact == "REALEIGENVALUES":
            table = "roots"
        elif compact == "DISPLACEMENTVECTOR":
            table = "static"
        elif compact == "FORCESOFSINGLE-POINTCONSTRAINT":
            table = "reaction"
        elif compact.startswith("EIGENVALUE="):
            pending = number(compact.split("=")[1])
        elif compact.startswith("REALEIGENVECTORNO."):
            table = int(compact.split(".")[-1])
            require(table in (1, 2) and pending is not None, "Unexpected eigenvector")
            require(factors.setdefault(table, pending) == pending, "Conflicting factors")
            pending = None
        elif table == "roots":
            fields = line.split()
            if len(fields) == 7 and fields[0].isdigit() and fields[1].isdigit():
                k = int(fields[0])
                require(k not in roots, "Duplicate eigenvalue row")
                roots[k] = number(fields[2])
        elif table is not None:
            fields = line.split()
            if len(fields) >= 2 and fields[0].isdigit() and fields[1] == "G":
                node = int(fields[0])
                require(len(fields) == 8 and node not in vectors[table], "Invalid GRID row")
                vectors[table][node] = tuple(map(number, fields[2:]))
    require(set(factors) == {1, 2} and 0 < factors[1] < factors[2], "Invalid buckling roots")
    require(roots.keys() == factors.keys() and all(
        math.isclose(roots[k], factors[k], rel_tol=1e-6) for k in roots
    ), "Root table and eigenvector labels disagree")
    return factors, vectors


def check(text, n, load):
    factors, vectors = tables(text)
    grids = set(range(1, n+2))
    for key in ("static", 1, 2):
        require(vectors[key].keys() == grids, f"Incomplete table {key}")
    displacement = vectors["static"][n+1][0]
    reaction = vectors["reaction"].get(1, (0.,))[0]
    require(math.isclose(reaction, load, rel_tol=1e-5), "Axial reaction mismatch")
    require(math.isclose(displacement, -load*LENGTH/(E*AREA), rel_tol=1e-5),
            "Axial shortening mismatch")
    modes = []
    for k, inertia in enumerate((I_Z, I_Y), 1):
        rows = [vectors[k][i] for i in sorted(grids)]
        # Full translation vector versus a pure half sine in the expected plane.
        shape = [math.sin(math.pi*i/n) for i in range(n+1)]
        norm = sum(x*x for row in rows for x in row[:3])
        require(norm > 0, "Zero translation mode")
        dot = sum(row[k]*s for row, s in zip(rows, shape))
        mac = dot**2 / (norm * sum(s*s for s in shape))
        require(mac >= 0.999, f"Unexpected mode shape {k}")
        require(all(abs(row[j]) <= 1e-6 * math.sqrt(norm)
                    for row in (rows[0], rows[-1]) for j in (1, 2)), "Support moved")
        critical = load * factors[k]
        euler = math.pi**2 * E * inertia / LENGTH**2
        error = abs(critical/euler - 1)
        require(error <= 0.001, f"Euler mismatch in mode {k}")
        modes.append(dict(factor=factors[k], critical_N=critical, euler_N=euler,
                          relative_error=error, mac=mac))
    return dict(elements=n, reference_N=load, reaction_N=reaction,
                shortening_mm=displacement, modes=modes)


def verify(results):
    require([r["elements"] for r in results] == list(LEVELS), "Missing mesh levels")
    for k in range(2):
        modes = [r["modes"][k] for r in results]
        for a, b in zip(modes, modes[1:]):
            b["change"] = abs(b["critical_N"]/a["critical_N"] - 1)
        require(all(m["change"] <= 1e-4 for m in modes[-2:]), "Mesh not converged")


def study(root, solve=False):
    if solve:
        root.mkdir(parents=True, exist_ok=False)

    def level(n, load):
        folder = root / f"col{n}_{load:g}"
        path = folder / "column.bdf"
        expected = deck(n, load)
        if solve:
            folder.mkdir()
            path.write_text(expected, encoding="ascii")
            result = nastran.execute(str(path), workdir=str(folder),
                                     extra_args=["batch=no", "scr=yes", "sdir=."])
            require(result["verdict"] == "ok", f"Inspect solver output in {folder.name}")
        require(path.read_text(encoding="ascii") == expected, "Unexpected input deck")
        text = path.with_suffix(".f06").read_text(encoding="utf8", errors="replace")
        return check(text, n, load)

    results = [level(n, REFERENCE) for n in LEVELS]
    verify(results)
    half = level(32, REFERENCE/2)
    for a, b in zip(results[LEVELS.index(32)]["modes"], half["modes"]):
        require(math.isclose(a["critical_N"], b["critical_N"], rel_tol=1e-5),
                "Critical load depends on reference magnitude")
    return {"levels": results, "half_load": half}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--solve", action="store_true", help="Run six licensed jobs in a new directory")
    args = parser.parse_args()
    print(json.dumps(study(args.directory.resolve(), args.solve), indent=2))
