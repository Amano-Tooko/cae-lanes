"""Negative controls use no commercial data, services or credentials."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from cae_lanes import calculix as c, plate


class TestFailures(unittest.TestCase):
    def test_missing_solver_and_permission(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "not-ccx"
            with patch.dict(os.environ, {"CAE_CCX_EXE": str(f)}):
                with self.assertRaisesRegex(RuntimeError, "ccx not found"):
                    c.run(Path(tmp) / "result", c.Beam(), charts=False)
                f.write_text("not executable")
                with patch("shutil.which", return_value=None), self.assertRaises(PermissionError):
                    c.solver(strict=True)

    def test_missing_extra(self):
        with (
            patch("importlib.util.find_spec", return_value=None),
            self.assertRaisesRegex(ImportError, "no-plot"),
        ):
            c.run(Path("unused"), c.Beam())
        with patch.dict("sys.modules", {"gmsh": None}), self.assertRaisesRegex(ImportError, "GLU"):
            plate.study(Path("unused"), plate.Plate())

    def test_zero_exit_but_unfinished(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("subprocess.run", return_value=SimpleNamespace(returncode=0)),
                self.assertRaisesRegex(RuntimeError, "Job finished"),
            ):
                c.run_ccx(Path(tmp), ["fake"], "beam")

    @unittest.skipUnless(c.solver(), "ccx required")
    def test_missing_or_corrupted_real_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "validation"
            c.run(out, c.Beam(), charts=False)
            report = json.loads((out / "summary.json").read_text())
            report["levels"][0]["theory_error"] = 0
            (out / "summary.json").write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "does not match"):
                c.check(out)
            dat = out / "level-1" / "beam.dat"
            dat.rename(dat.with_suffix(".hidden"))
            with self.assertRaises(FileNotFoundError):
                c.check(out)
            with self.assertRaises(FileExistsError):
                c.run(out, c.Beam(), charts=False)

    def test_false_convergence(self):
        rows = [
            {
                "tip_mean_mm": u,
                "root_u_max_mm": 0,
                "balance_error": 0,
                "theory_error": 0.005,
                "warnings": 0,
            }
            for u in [-188.1342, -188.5274, -189.429]
        ]
        checks = c.assess(rows, 0.003)
        self.assertLess(rows[1]["change"], 0.003)
        self.assertFalse(checks["mesh_converged"])
