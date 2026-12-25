"""Replay raw public jobs into isolated copies. Run after tools.viewer_build."""

from pathlib import Path
import contextlib, io, json, shutil, sys, tempfile
from cae_lanes.viewer.worker import run, stage, STEPS


from unittest.mock import patch


def exercise(raw, kind, n, fault="", success=False):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        src = raw / kind
        plate = kind == "plate"
        report = json.loads((src / "summary.json").read_text())
        params = report["plate" if plate else "initial"]
        for k in ("nx", "ny", "nz"):
            params.pop(k, None)
        job = dict(kind=kind, params=params, levels=n)
        (root / "input.json").write_text(json.dumps(job))
        out = root / "raw"
        out.mkdir()
        if plate:
            config = json.loads((src / "study.json").read_text())
            config["levels"] = n
            (out / "study.json").write_text(json.dumps(config))
        for i in range(n):
            key = f"arc-{6*2**i}" if plate else f"level-{i+1}"
            folder = out / key
            folder.mkdir()
            for f in ("solver.log", kind + ".inp", kind + ".dat", "mesh.json"):
                if (src / key / f).exists():
                    shutil.copyfile(src / key / f, folder / f)
        dat = folder / (kind + ".dat")
        if fault == "missing":
            dat.rename(folder / "missing")
        elif fault == "corrupt":
            dat.write_text("bad displacement row")
        elif fault == "incomplete":
            dat.write_text(dat.read_text().rstrip().rsplit("\n", 1)[0])
        elif fault in ("equilibrium", "clamp"):
            lines = dat.read_text().splitlines()
            j = (
                next(
                    i
                    for i, l in enumerate(lines)
                    if ("forces" if fault == "equilibrium" else "displacements") in l
                )
                + 2
            )
            a = lines[j].split()
            a[-1] = "1.0"
            lines[j] = " ".join(a)
            dat.write_text("\n".join(lines) + "\n")
        for step in STEPS[:2]:
            (root / (step + ".ok")).touch()
        log = io.StringIO()
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            if fault == "incomplete":
                with patch(
                    "cae_lanes.calculix.solver",
                    return_value=[
                        sys.executable,
                        "-c",
                        "import pathlib,sys;sys.stdout.buffer.write((pathlib.Path(sys.argv[1])/pathlib.Path.cwd().name/'solver.log').read_bytes())",
                        str(src.resolve()),
                    ],
                ):
                    run(root, ["solve"])
            else:
                (root / "solve.ok").touch()
            for step in STEPS[3:]:
                if fault == "summary" and step == "convergence":
                    path = out / "summary.json"
                    summary = json.loads(path.read_text())
                    summary["levels"][0]["nodes"] += 1
                    path.write_text(json.dumps(summary))
                try:
                    run(root, [step])
                except Exception:
                    break
        ok = (root / "report.ok").exists()
        assert ok == success and (root / "result.json").exists() == ok, log.getvalue()[
            -500:
        ]
        assert ("STAGE_OK_convergence" in log.getvalue()) == success
        if not ok:
            error = (root / "error.txt").read_text(encoding="utf8")
            assert step == (
                "read"
                if fault in ("missing", "corrupt", "incomplete")
                else "convergence"
            ), error
            diag = root / "diagnostic.json"
            if fault in ("", "equilibrium", "clamp"):
                result = json.loads(diag.read_text())
                assert not result["passed"] and not result["deliverable"]
                assert (
                    fault or ("ccx_converged" if plate else "mesh_converged")
                ) in result["failed"]
            else:
                assert not diag.exists()
            try:
                stage(root, "report")
            except Exception:
                pass
            else:
                raise AssertionError("report bypass")
            assert not (root / "result.json").exists()
        print(
            kind,
            n,
            fault or "unaltered",
            "DELIVERED" if ok else "BLOCKED " + step,
            flush=True,
        )


if __name__ == "__main__":
    raw = Path(sys.argv[1])
    for kind, n in [("beam", 5), ("plate", 7)]:
        exercise(raw, kind, n, success=True)
        exercise(raw, kind, 3)
    for fault in (
        "missing",
        "corrupt",
        "incomplete",
        "summary",
        "equilibrium",
        "clamp",
    ):
        exercise(raw, "beam", 5, fault)
