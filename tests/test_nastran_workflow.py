import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cae_lanes.mcp_server import handle_tool_call
from cae_lanes.nastran_cases import preprocess
from cae_lanes.nastran_create import create
from cae_lanes.nastran_workflow import analyze, describe, workflow

DATA = Path(__file__).resolve().parents[1] / "examples" / "bdf_cases"
BEAM = (DATA / "beam.txt").read_text(encoding="utf-8")
ROD = "钢杆长1000mm，面积100mm²，5个单元，末端拉力1000N"


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_mcp(self):
        with (
            patch.object(Path, "home", return_value=self.root),
            patch("cae_lanes.nastran_workflow.solve") as solve,
        ):
            result = json.loads(handle_tool_call("nastran_model", dict(description=BEAM)))
            solve.assert_not_called()
            self.assertEqual(result["verdict"], "ready")
            text = Path(result["bdf"]).read_text()
            self.assertEqual(text.count("CBAR,"), 20)
            self.assertIn("FORCE,1,21,0,1.,0.,0.,-1000.", text)
            solve.return_value = (
                {"verdict": "ok"},
                dict(displacements=[dict(history=[{}], max_translation=1 / 21)]),
                "",
            )
            result = json.loads(
                handle_tool_call("nastran_model", dict(description=ROD, execute=True))
            )
            self.assertAlmostEqual(result["analysis"]["check"]["relative_error"], 0)
            self.assertTrue((Path(result["folder"]) / "analysis.json").exists())
        for args in [
            dict(description=ROD, exe="other"),
            dict(description=ROD, execute="false"),
            dict(description=BEAM + "还有一个载荷"),
            dict(description=BEAM, node=99),
        ]:
            with self.assertRaises((ValueError, TypeError)):
                handle_tool_call("nastran_model", args)

    def test_missing_results(self):
        for status in ("ok", "failed"):
            with patch(
                "cae_lanes.nastran_workflow.solve",
                return_value=({"verdict": status}, None, "no data"),
            ):
                r = workflow(description=BEAM, execute=True, root=self.root)
                self.assertFalse(r["analysis"]["complete"])
                self.assertEqual(r["diagnostic"], "no data")

    def test_oscillator(self):
        m, o, _ = describe("弹簧质量系统，质量1kg，刚度100N/mm，求固有频率")
        m["oscillator"]["c"] = 0.01
        deck = self.root / "spring.bdf"
        create(m, deck)
        for card in ("CONM2", "CDAMP2", "CELAS2"):
            self.assertIn(card, deck.read_text())
        report = analyze(dict(modes=[dict(history=[dict(frequency=50.329212)])]), m, o)
        self.assertLess(report["check"]["relative_error"], 1e-6)

    def test_mixed(self):
        m = json.loads((DATA / "assembly.json").read_text())
        o = json.loads((DATA / "static.json").read_text())
        out = self.root / "mixed.bdf"
        create(m, out, o)
        self.assertEqual(preprocess(out)["cardCounts"]["MAT1"], 2)
        with self.assertRaises(FileExistsError):
            create(m, out, o)
        for params in [[1, 2, 1, 2, 1, 0, 0], [1, 1, 1, 9, 0, 0, 1], [1, 1, 1, 2, 1, 0, 0]]:
            m["assembly"]["elements"][0] = ["CBAR", *params]
            with self.assertRaises(ValueError):
                create(m, self.root / "bad.bdf", o)

    def test_loads(self):
        m, o, _ = describe(ROD)
        for row in [
            ["FORCE", 7, 1, 0, 0],
            ["FORCE", 6, 0, 0, 1],
            ["FORCE", 1, 1, 0, 0],
            ["FORCE", 6, 0, 0, 0],
            ["BAD", 6, 1, 0, 0],
            ["FORCE", 6, float("inf"), 0, 0],
        ]:
            with self.assertRaises(ValueError):
                create(m, self.root / "bad.bdf", dict(o, loads=[row]))

    def test_solids(self):
        for kind, count in [("CHEXA", 1), ("CTETRA", 6), ("CPENTA", 2)]:
            p = dict(length=10, width=2, height=2, nx=2, ny=1, nz=1, element=kind)
            m = dict(solid=p, material=dict(E=210000, nu=0.3, rho=7.85e-9))
            path = self.root / (kind + ".bdf")
            create(m, path, dict(target="Static", loads=[["FORCE", 12, 1, 0, 0]]))
            result = preprocess(path)
            self.assertEqual(result["cardCounts"][kind], 2 * count)
            self.assertEqual(result["nodes"], 12)

    def test_hdf_stress(self):
        try:
            import h5py
            import numpy as np
        except ImportError:
            self.skipTest("HDF5 reader not installed")
        from cae_lanes.nastran import DOMAINS_KEY
        from cae_lanes.nastran_results import read_h5

        path = self.root / "results.h5"
        with h5py.File(path, "w") as f:
            f[DOMAINS_KEY] = np.array([(1, 1)], dtype=[("ID", "i8"), ("SUBCASE", "i8")])
            for name, cols, data in [
                ("BAR", "MAXA MAXB MINA MINB", [1, 2, -3, -4]),
                ("ROD", "A", [-12]),
                ("HEXA", "X Y Z TXY TYZ TZX", [1, 1, 1, 2, 0, 0]),
            ]:
                dtype = [("DOMAIN_ID", "i8"), ("EID", "i8")] + [(k, "f8") for k in cols.split()]
                f["NASTRAN/RESULT/ELEMENTAL/STRESS/" + name] = np.array(
                    [(1, 42, *data)], dtype=dtype
                )
        tables = {t["name"]: t for t in read_h5(path)["stresses"]}
        self.assertEqual(tables["BAR"]["peak"], 4)
        self.assertEqual(tables["ROD"]["peak"], 12)
        self.assertEqual(tables["HEXA"]["peak_eid"], 42)
        self.assertAlmostEqual(tables["HEXA"]["peak"], 12**0.5)
