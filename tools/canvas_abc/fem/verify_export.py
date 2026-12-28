"""Cross-check an Android plate export against an independent raw CalculiX study."""
from pathlib import Path
import argparse
import json
import math
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fem.workstation import LEVELS, parameters, refinement, verify


def check(export, directory):
    data = json.loads(export.read_bytes())
    p = parameters(data["p"])
    plan = refinement(data["refine"])
    raw = verify(p, directory, plan)
    load = data["load"]
    control = load["kind"]
    if control not in ("force", "traction"):
        raise ValueError("Unknown load control")
    force = control == "force"
    if (load["unit"] != ("N" if force else "MPa") or load["direction"] != "±X"
            or load["edges"] != "left/right" or load["symmetry"] != "Ux(0,y)=Uy(x,0)=0"
            or not math.isclose(load["value"], 2*p.force if force else p.traction, rel_tol=1e-10)):
        raise ValueError("Inconsistent load")
    rows = data["rows"]
    if len(rows) != len(LEVELS):
        raise ValueError("Incomplete series")
    checks = []
    for n, a, b in zip(LEVELS, rows, raw["levels"]):
        if (a["n"], a["nn"], a["ne"], a["refine"]) != (n, b["nodes"], b["elements"], plan):
            raise ValueError("Mesh mismatch")
        values = [a[k] for k in ("crownStress", "kt", "edge", "reaction", "clamp", "residual", "force", "minJac", "minGaussJac")]
        if (not all(type(x) in (int, float) and math.isfinite(x) for x in values)
                or min(a["kt"], a["edge"], a["minJac"], a["minGaussJac"]) <= 0
                or not math.isclose(a["kt"]*p.traction, a["crownStress"], rel_tol=1e-10)
                or not math.isclose(a["force"], p.force, rel_tol=1e-10)):
            raise ValueError("Inconsistent mobile data")
        desktop = b["ccx"]["crown_s11_MPa"]
        delta = abs(a["crownStress"]/desktop-1)
        checks.append(delta <= .005 and abs(a["reaction"]/p.force+1) < .001
                      and 0 <= a["clamp"] < 1e-8 and 0 <= a["residual"] < 1e-8)
        print(f'{n:2d}  {a["nn"]:5d} nodes  {a["ne"]:4d} elements   '
              f'S11 {a["crownStress"]:.6f} vs {desktop:.6f} MPa   {delta:.5%}')
    last = rows[-1]
    checks.append(raw["passed"] and raw["finite_gross"] is not None
                  and abs(last["kt"]/raw["finite_gross"]-1) <= .015)
    checks.append(p.diameter/p.width > .05 or abs(last["kt"]/3-1) <= .01)
    checks.append(abs(last["crownStress"]/last["edge"]-1) <= .005)
    for i in (-1, -2):
        checks.append(abs(rows[i-1]["kt"]/rows[i]["kt"]-1) <= .003)
    if not all(checks):
        raise ValueError("Acceptance failed or theory inapplicable")
    print("MOBILE_CCX_MATCH")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("export", type=Path)
    cli.add_argument("directory", type=Path)
    args = cli.parse_args()
    check(args.export, args.directory)
