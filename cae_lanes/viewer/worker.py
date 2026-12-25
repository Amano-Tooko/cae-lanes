"""Seven fixed stages shared by direct execution and the isolated Quest plan."""

import json
import math
import sys
import traceback
from dataclasses import asdict
from pathlib import Path
from .. import calculix as c, plate as p
from .pack import study, dump

STEPS = ("model", "mesh", "solve", "read", "recheck", "convergence", "report")
TOL = 0.003


def validate(job):
    kind, n, params = job["kind"], job["levels"], job["params"]
    if (
        kind not in ("beam", "plate")
        or type(n) is not int
        or not 3 <= n <= (5 if kind == "beam" else 7)
    ):
        raise ValueError("Invalid study or level count")
    keys = set(asdict(c.Beam() if kind == "beam" else p.Plate())) - {"nx", "ny", "nz"}
    if (
        not isinstance(params, dict)
        or type(job.get("quest", False)) is not bool
        or set(job) - {"kind", "params", "levels", "quest"}
    ):
        raise ValueError("Invalid study fields")
    if set(params) != keys or not all(
        type(x) in (int, float) and math.isfinite(x) and abs(x) <= 1e8
        for x in params.values()
    ):
        raise ValueError("Finite numeric parameters required")
    if any(v < 0.001 for k, v in params.items() if k != "poisson"):
        raise ValueError("Minimum dimension, load and modulus 0.001")
    if kind == "beam":
        model = c.Beam(**params, nx=10, ny=1, nz=1)
        c.validate(model, n, TOL)
    else:
        model = p.Plate(**params)
        p.validate(model, 6, n, TOL)
    return model


def stage(root, step):
    job = json.loads((root / "input.json").read_text())
    m = validate(job)
    plate = isinstance(m, p.Plate)
    n = job["levels"]
    out = root / "raw"
    levels = []
    for i in range(n):
        level = 6 * 2 ** i if plate else (levels[-1][0].refine() if i else m)
        levels.append((level, out / (f"arc-{level}" if plate else f"level-{i+1}")))
    kind = job["kind"]
    if step == "model":
        if not c.solver():
            raise RuntimeError(
                "CalculiX ccx unavailable. Install ccx or configure CAE_CCX_EXE. Offline demos still work."
            )
        if plate:
            from importlib.util import find_spec

            if not all(find_spec(k) for k in ("build123d", "gmsh")):
                raise RuntimeError(
                    "Gmsh / build123d unavailable. Install cae-lanes[plate]."
                )
        out.mkdir()
        if plate:
            m.model(out)
            (out / "study.json").write_text(
                dump(dict(plate=asdict(m), initial=6, levels=n, tol=TOL))
            )
    elif step == "mesh":
        for level, d in levels:
            d.mkdir()
            if plate:
                grid = p.mesh(m, next(out.glob("*.stp")), d, level)
                (d / "mesh.json").write_text(dump(grid))
                lines = p.deck(m, grid)
            else:
                lines = c.deck(level)
            (d / (kind + ".inp")).write_text("\n".join(lines) + "\n", encoding="ascii")
    elif step == "solve":
        cmd = c.solver(strict=True)
        if not cmd:
            raise RuntimeError("ccx missing / CAE_CCX_EXE")
        for _, d in levels:
            c.run_ccx(d, cmd, kind)
    elif step == "read":
        rows = [
            p.measure(m, d)[0] if plate else c.analyze(level, d)[0]
            for level, d in levels
        ]
        (root / "rows.json").write_text(dump(rows))
    elif step in ("recheck", "convergence", "report"):
        rows = json.loads((root / "rows.json").read_text())
        if len(rows) != n:
            raise ValueError("Incomplete level sequence")
        if plate:
            expected = p.assess(m, rows, TOL)
        else:
            checks = c.assess(rows, TOL)
            expected = dict(
                initial=asdict(m),
                change_tolerance=TOL,
                levels=rows,
                checks=checks,
                passed=all(checks.values()),
            )
        summary = out / "summary.json"
        if step == "recheck" and not summary.exists():
            summary.write_text(dump(expected))
        actual = p.summarize(out, verify=True) if plate else c.check(out)
        if actual != expected:
            raise ValueError("Inputs, rows or tolerance disagree with verified summary")
        if step == "recheck":
            return
        failed = [k for k, v in actual["checks"].items() if v is not True]
        if failed or actual["passed"] is not True:
            if step == "convergence":
                diag = study(out, root, "job" + root.name + "_")
                if diag != actual:
                    raise ValueError("Study changed before diagnostic export")
                diag.update(deliverable=False, failed=failed, diagnostic=True)
                (root / "diagnostic.json").write_text(dump(diag))
            raise ValueError("Numerical acceptance failed: " + ", ".join(failed))
        if step == "report":
            if (
                not (root / "convergence.ok").exists()
                or (root / "diagnostic.json").exists()
            ):
                raise ValueError("Missing clean acceptance receipt")
            result = study(out, root, "job" + root.name + "_")
            if result != actual:
                raise ValueError("Study changed before delivery")
            result["deliverable"] = True
            (root / "result.json").write_text(dump(result))
    else:
        raise ValueError(step)


def run(root, steps):
    for step in steps:
        pos = STEPS.index(step)
        if pos and not (root / (STEPS[pos - 1] + ".ok")).exists():
            raise ValueError("Predecessor did not pass")
        with (root / (step + ".start")).open("x"):
            pass
        try:
            stage(root, step)
        except Exception as exc:
            (root / "error.txt").write_text(
                f"{step}: {type(exc).__name__}: {exc}", encoding="utf8"
            )
            (root / (step + ".failed")).touch()
            traceback.print_exc()
            raise
        (root / (step + ".ok")).touch()
        print("STAGE_OK_" + step, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]), STEPS)
