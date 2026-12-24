"""Run in a fresh sandbox workspace. Each stage has an independent success marker."""

import json
import sys
from pathlib import Path

from cae_lanes import plate as m

step = sys.argv[1]
p = m.Plate()
out = Path("results")
counts = (24, 48, 96)
folders = [out / f"arc-{n}" for n in counts]
if step == "doctor":
    import build123d, gmsh, matplotlib

    if not m.calculix.solver(strict=True):
        raise RuntimeError("ccx unavailable")
elif step == "cad":
    out.mkdir(exist_ok=False)
    p.model(out)
    (out / "study.json").write_text(
        json.dumps({"plate": m.asdict(p), "initial": 24, "levels": 3, "tol": 0.003})
    )
elif step == "mesh":
    (stp,) = out.glob("*.stp")
    for n, folder in zip(counts, folders):
        folder.mkdir()
        grid = m.mesh(p, stp, folder, n)
        (folder / "mesh.json").write_text(json.dumps(grid, allow_nan=False))
        (folder / "plate.inp").write_text("\n".join(m.deck(p, grid)) + "\n", encoding="ascii")
elif step == "solve":
    for folder in folders:
        # Negative control intentionally omits the final result in a fresh workspace.
        if "--omit-last" in sys.argv and folder == folders[-1]:
            continue
        m.calculix.run_ccx(folder, m.calculix.solver(strict=True), "plate")
elif step == "recheck":
    rows = [m.measure(p, folder)[0] for folder in folders]
    (out / "rows.json").write_text(json.dumps(rows, allow_nan=False))
elif step == "convergence":
    report = m.assess(p, json.loads((out / "rows.json").read_text()), 0.003)
    if not report["passed"]:
        raise RuntimeError(report["checks"])
elif step == "report":
    if not m.summarize(out)["passed"] or not m.summarize(out, verify=True)["passed"]:
        raise RuntimeError("report failed")
else:
    raise ValueError("unknown stage")
print("STAGE_OK_" + step)
