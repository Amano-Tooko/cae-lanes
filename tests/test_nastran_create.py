import json
import tempfile
import unittest
from pathlib import Path

from cae_lanes.mcp_server import handle_tool_call
from cae_lanes.nastran_bdf import _block_data_fields, card_fields
from cae_lanes.nastran_cards import inventory
from cae_lanes.nastran_cases import preprocess
from cae_lanes.nastran_create import create

DATA = Path(__file__).resolve().parents[1] / "examples" / "bdf_cases"


class TestBuilder(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name) / "generated.bdf"
        self.model = json.loads((DATA / "plate.json").read_text())

    def test_mcp_create(self):
        for case, sol in (("modal", "103"), ("dynamic", "400")):
            opts = json.loads((DATA / (case + ".json")).read_text())
            path = self.out.with_name(case + ".bdf")
            handle_tool_call("nastran_bdf_create", dict(model=self.model, output=str(path), options=opts))
            result = preprocess(path)
            self.assertEqual(result["sol"], sol)
            self.assertEqual(result["nodes"], 65)
            self.assertEqual(result["cardCounts"]["CQUAD4"], 48)
            self.assertFalse(result["issues"] or result["missingReferences"] or result["unclassified"])

    def test_custom_mesh(self):
        self.model.pop("plate")
        self.model.update(mesh=dict(nodes=[[1,0,0,0],[2,1,0,0],[3,0,1,0]],
                                    elements=[[5,1,2,3]]), fixed=[1,2])
        create(self.model, self.out)
        self.assertEqual(preprocess(self.out)["cardCounts"]["CTRIA3"], 1)
        with self.assertRaises(FileExistsError):
            create(self.model, self.out)

    def test_invalid(self):
        for change in [dict(plate=dict(nx=0, ny=1, length=1, width=1)),
                       dict(thickness=float("nan")), dict(fixed=[9999]),
                       dict(material=dict(E=1, nu=0.5, rho=1))]:
            with self.assertRaises(ValueError):
                create(dict(self.model, **change), self.out)
        self.assertFalse(self.out.exists())

    def test_formats(self):
        large = f"{'GRID*':8}{12345678:16}{'':16}{'1.25':>16}{'2.5':>16}*ABC"
        self.assertEqual(card_fields(large)[1], "12345678")
        self.assertEqual(_block_data_fields([large, "$note", f"{'*ABC':8}{3.0:16}"]),
                         ["12345678", "", "1.25", "2.5", "3.0"])
        small = "CHEXA   " + "".join(f"{i:8}" for i in range(1,9)) + "+X"
        self.assertEqual(_block_data_fields([small, f"{'+X':8}{9:8}{10:8}"]),
                         list(map(str, range(1,11))))
        self.assertEqual(_block_data_fields(["GRID*,1,,1.,2.,", "*,3."]),
                         ["1", "", "1.", "2.", "3."])

    def test_diagnostics(self):
        r = inventory(["GRID,1,,0.,0.,0.", "GRID,1,,1.,0.,0.", "CROD,10,15,1,2",
                       "PSHELL,20,99,1.", "CUSTOM,1", "ENDDATA"])
        self.assertEqual(r["unclassified"], ["CUSTOM"])
        self.assertEqual(r["missingReferences"], {"GRID":["2"],"properties":["15"],"materials":["99"]})
        self.assertTrue(r["issues"])
