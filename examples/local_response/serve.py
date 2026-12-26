"""Validate local benchmarks and serve numeric results only on the loopback viewer."""
import argparse
import json
import math
import re
from importlib.util import find_spec
from pathlib import Path

from cae_lanes.viewer.__main__ import main as viewer

from ..nastran_buckling import column
from ..nastran_dynamics import study
from .templates import BAR_N, FREQ, H, L, LOSS, PERIOD, RHO, SPEED, bar


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def nastran(column_root, dynamics_root):
    import numpy as np

    # The study readers verify source decks, log status, tables and convergence.
    report = column.study(column_root)
    for row in report["levels"]:
        n = row["elements"]
        path = column_root / f"col{n}_1000" / "column.f06"
        _, vectors = column.tables(path.read_text(encoding="utf8", errors="replace"))
        for i, mode in enumerate(row["modes"], 1):
            mode["shape"] = [vectors[i][j][:3] for j in range(1, n+2)]
    arrays = {j: study.load(dynamics_root, j) for j in study.JOBS}
    metrics = study.verify(arrays)
    series = {}
    for j in ("f108", "f111", "t109", "t112"):
        values = np.asarray(arrays[j])
        series[j] = dict(x=study.grid(j), real=values.real.tolist(),
                         imag=values.imag.tolist() if j.startswith("f") else None)
    return dict(column=report, metrics=metrics, series=series)


def acoustic(root):
    import numpy as np

    from cae_lanes.comsol import read_comsol_csv
    from matplotlib.tri import Triangulation

    def sample(size):
        paths = list((root / f"duct{size}").glob("StraightDuct_*.csv"))
        require(len(paths) == 1, "Expected one generated duct table per mesh")
        result = read_comsol_csv(str(paths[0]))
        header = paths[0].read_text(encoding="utf8", errors="replace")
        count = re.search(r"(?m)^% Nodes,(\d+)", header)
        require(count and result.rows == int(count[1]), "Duct point count mismatch")
        require(result.freqs == FREQ and result._width == 4 and
                all(len(row) == 2+4*len(FREQ) for row in result._A), "Duct table mismatch")
        data, errors = [], []
        for i, f in enumerate(FREQ):
            rows = sorted(result.field(f), key=lambda p: (p[0], p[1]))
            pos = np.array([r[:2] for r in rows])
            if i == 0:
                xy = pos
                require(len(xy) > 30 and np.allclose(xy.min(0), [0, 0]) and
                        np.allclose(xy.max(0), [L, H]), "Duct geometry mismatch")
            require(np.array_equal(pos, xy), "Acoustic sample positions changed")
            z = np.array([r[2] for r in rows])
            theory = np.exp(-2j*np.pi*f*xy[:, 0]/(SPEED*(1+1j*LOSS)))
            errors.append(float(np.max(abs(z-theory))))
            data.append(np.column_stack((z.real, z.imag)).tolist())
        require(np.isfinite(errors).all() and max(errors) < .002, "Duct plane wave mismatch")
        triangles = Triangulation(xy[:, 0], xy[:, 1]).triangles
        return dict(xy=xy.tolist(), triangles=triangles.tolist(), p=data, errors=errors,
                    exit=int(np.argmin((xy[:, 0]-L)**2 + (xy[:, 1]-H/2)**2)))

    coarse, fine = sample(3), sample(2)
    require(len(fine["xy"]) > len(coarse["xy"]) and max(fine["errors"]) <
            max(coarse["errors"]), "Duct refinement failed")
    return dict(x=FREQ, coarseError=max(coarse["errors"]), **fine)



def explicit(root):
    import numpy as np

    def sample(n):
        folder = root / f"bar{n}"
        require((folder/"bar.inp").read_text(encoding="ascii") == bar(n), "Bar deck mismatch")
        require("THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in
                (folder/"bar.sta").read_text(errors="replace"), "Explicit job incomplete")
        fields = json.loads((folder/"fields.json").read_text())
        nodes = np.array(fields["nodes"], dtype=float)
        cells = np.array(fields["cells"], dtype=float)
        expected = [[4*i+j+1, i/n, y, z] for i in range(n+1)
                    for j, (y, z) in enumerate(((0, 0), (.06, 0), (.06, .06), (0, .06)))]
        require(nodes.shape == (len(expected), 4) and np.allclose(nodes, expected) and np.array_equal(
            cells, [[i+1, *range(4*i+1, 4*i+9)] for i in range(n)]), "Bar geometry mismatch")
        t, u, v = map(np.array, zip(*fields["samples"]))
        w = 2*math.pi/PERIOD
        require(len(t) > 100 and t[0] == 0 and abs(t[-1]/PERIOD-2) < 1e-5 and
                np.all(np.diff(t) > 0) and max(np.diff(t)) < PERIOD/30 and u.shape == v.shape == (len(t), len(nodes)),
                "Incomplete bar history")
        spatial = np.sin(nodes[:, 1]*np.pi/2)
        error = np.max(abs(w*u - np.outer(np.sin(t*w), spatial)))
        velocity = np.max(abs(v - np.outer(np.cos(t*w), spatial)))
        require(error < .01 and velocity < .01, "Bar response mismatch")
        initial = RHO*.06**2/4
        energy = {}
        for key in ("ALLKE", "ALLIE", "ALLAE", "ETOTAL"):
            a = np.asarray(fields["energy"][key], dtype=float)
            require(np.isfinite(a).all() and len(a) >= 100 and
                    np.all(np.diff(a[:, 0]) > 0) and a[0, 0] == 0 and
                    abs(a[-1, 0]/PERIOD-2) < 1e-5, "Missing energy history")
            if key == "ETOTAL":
                require(max(abs(a[:, 1]/initial-1)) < .005, "Raw energy drift")
            energy[key] = np.interp(t, a[:, 0], a[:, 1])
        drift = np.max(abs(energy["ETOTAL"]/initial-1))
        require(np.max(abs(energy["ALLKE"]/initial-np.cos(w*t)**2)) < .05,
                "Kinetic energy does not track axial motion")
        require(drift < .005 and np.max(abs(energy["ALLAE"]))/initial < .005 and
                np.max(abs((energy["ALLKE"]+energy["ALLIE"])/initial-1)) < .005,
                "Bar energy imbalance")
        return dict(n=n, nodes=nodes[:, 1:].tolist(), cells=(cells[:, 1:].astype(int)-1).tolist(),
                    x=t.tolist(), u=u.tolist(), v=v.tolist(), error=float(error),
                    velocity=float(velocity), drift=float(drift), period=PERIOD,
                    energy={k: y.tolist() for k, y in energy.items()})

    coarse, fine = map(sample, BAR_N)
    require(fine["error"] < coarse["error"], "Bar refinement failed")
    return dict(coarseError=coarse["error"], **fine)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--port", type=int, default=8786, help="Loopback port (default 8786)")
    parser.add_argument("--column", type=Path, help="SOL 105 study, paired with --dynamics")
    parser.add_argument("--dynamics", type=Path, help="SOL 103, 108/111 and 109/112 study")
    parser.add_argument("--explicit", type=Path, help="Axial vibration")
    parser.add_argument("--duct", type=Path, help="Plane wave in a straight duct")
    parser.add_argument("--impact", type=Path, help="Rod contact")
    parser.add_argument("--muffler", type=Path, help="2D side branch")
    parser.add_argument("--sbh", type=Path, help="3D sonic black hole branch")
    args, rest = parser.parse_known_args()
    if bool(args.column) != bool(args.dynamics):
        parser.error("Provide both --column and --dynamics for Nastran")
    if not any((args.column, args.explicit, args.duct, args.impact, args.muffler, args.sbh)):
        parser.error("Provide at least one local result folder")
    if not 0 <= args.port <= 65535:
        parser.error("Invalid loopback port")
    for path in (args.column, args.dynamics, args.explicit, args.duct, args.impact, args.muffler, args.sbh):
        if path is not None and not path.is_dir():
            parser.error(f"Missing local result directory: {path}")
    if not find_spec("numpy") or ((args.duct or args.muffler) and not find_spec("matplotlib")):
        parser.error('Install response dependencies with python -m pip install "cae-lanes[responses]"')
    try:
        payload = load_results(args)
    except (ValueError, OSError, KeyError, IndexError, RuntimeError, TypeError, ArithmeticError) as exc:
        parser.error(f"Local result check failed: {exc}")
    viewer(["--port", str(args.port), *rest], responses=payload)


def load_results(args):
    payload = nastran(args.column, args.dynamics) if args.column else {}
    if args.explicit:
        payload["bar"] = explicit(args.explicit)
    if args.duct:
        payload["duct"] = acoustic(args.duct)
    if args.impact:
        from .impact import verify
        payload["impact"] = verify(args.impact)
    if args.muffler:
        from .silencer import verify
        payload["muffler"] = verify(args.muffler)
    if args.sbh:
        from .sbh import verify
        payload["sbh"] = verify(args.sbh)
    return payload


if __name__ == "__main__":
    main()
