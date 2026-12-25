"""Run or recompute the two-load audit. Usage: python -m tools.beam_review DIR [--check]."""

import argparse
import json
from pathlib import Path

from cae_lanes import calculix as c


def review(root, check=False):
    results = {}
    for load in (1, 100):
        b = c.Beam(load=load)
        for nonlinear in (False, True):
            name = f"{load}N-" + ("nl" if nonlinear else "linear")
            d = root / name
            inp = "\n".join(c.deck(b)) + "\n"
            if nonlinear:
                inp = (
                    inp.replace(
                        "*STEP\n*STATIC",
                        "*STEP,NLGEOM,INC=200\n*STATIC\n0.05,1.,1.e-6,0.1",
                    )
                    .replace("*NODE PRINT,", "*NODE PRINT,FREQUENCY=9999,")
                    .replace("*NODE FILE", "*NODE FILE,FREQUENCY=9999")
                )
            if not check:
                d.mkdir(exist_ok=False, parents=True)
                (d / "beam.inp").write_text(inp, encoding="ascii")
                c.run_ccx(d, c.solver(strict=True), "beam")
            if (d / "beam.inp").read_text() != inp:
                raise ValueError("changed input")
            last = (d / "beam.sta").read_text().strip().splitlines()[-1].split()
            if len(last) != 7 or last[0] != "1" or float(last[5]) != 1.0:
                raise ValueError("incomplete static step")
            row, _ = c.analyze(b, d)
            u, _ = c.read_dat(d / "beam.dat", b)
            row["tip_mean_x_mm"] = sum(u[k][0] for k in b.face(b.nx)) / b.face_size
            row["tip_node_1011_mm"] = u[1011][2]
            if nonlinear:
                row.pop("theory_error")
                for key in ("nastran_mm", "nastran_error"):
                    row.pop(key, None)
            results[name] = row
            print(name, row["tip_mean_mm"], row["balance_error"], flush=True)
    for load in (1, 100):
        lin = results[f"{load}N-linear"]["tip_mean_mm"]
        nl = results[f"{load}N-nl"]["tip_mean_mm"]
        results[f"{load}N_reduction"] = 1 - nl / lin
    results["scaling_error"] = abs(
        results["100N-linear"]["tip_mean_mm"]
        / results["1N-linear"]["tip_mean_mm"]
        / 100
        - 1
    )
    if results["scaling_error"] > 1e-5 or any(
        v["balance_error"] > 0.001 or v["root_u_max_mm"] > 1e-9 or v["warnings"]
        for v in results.values()
        if isinstance(v, dict)
    ):
        raise ValueError("review equilibrium, warnings or scaling")
    path = root / "audit.json"
    if check:
        if json.loads(path.read_text()) != results:
            raise ValueError("audit mismatch")
    else:
        path.write_text(json.dumps(results, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    review(args.root, args.check)
