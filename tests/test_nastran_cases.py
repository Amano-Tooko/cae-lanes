"""Public, license-free coverage for the Nastran deck and result APIs."""

import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cae_lanes import nastran
from cae_lanes import nastran_cases as cases
from cae_lanes.mcp_server import handle_tool_call

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "bdf_cases"
SAMPLE = EXAMPLES / "sample.bdf"


def options(name):
    return json.loads((EXAMPLES / (name + ".json")).read_text(encoding="utf-8"))


class DeckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_inspect_and_round_trip(self):
        data = json.loads(handle_tool_call("nastran_bdf_inspect", dict(bdf=str(SAMPLE))))
        self.assertEqual(data["nodes"], 65)
        self.assertEqual(data["constraints"]["SPC"]["active"], 2)
        dynamic, modal = self.root / "dynamic.bdf", self.root / "modal.bdf"
        handle_tool_call(
            "nastran_bdf_convert",
            dict(bdf=str(SAMPLE), options=options("dynamic"), output=str(dynamic)),
        )
        text = dynamic.read_text(encoding="utf-8")
        for line in [
            "SOL 400",
            "ANALYSIS = NLTRAN",
            "SPC = 2",
            "TLOAD1,",
            "MDLPRM,HDF5,2",
            "PARAM,POST,-2",
        ]:
            self.assertIn(line, text)
        cases.preprocess(dynamic, options("modal"), modal)
        text = modal.read_text(encoding="utf-8")
        self.assertIn("SOL 103", text)
        self.assertIn("EIGRL,103", text)
        self.assertNotIn("TLOAD1,", text)
        self.assertEqual(text.count("CQUAD4,"), 48)
        self.assertEqual(text.count("PARAM,POST,"), 1)

    def test_pressure_and_prescribed_motion(self):
        opts = options("dynamic")
        opts["loads"] = [
            {"type": "PRESSURE", "elements": "100", "curve": "0,0;2.5,1", "magnitude": 2},
            {"type": "DISPLACEMENT", "grid": 1, "component": 3,
             "curve": "0,0;2.5,1", "magnitude": 0.5},
        ]
        output = self.root / "pressure.bdf"
        cases.preprocess(SAMPLE, opts, output)
        deck = output.read_text(encoding="utf-8")
        self.assertIn("PLOAD4,", deck)
        self.assertIn("SPCD,", deck)
        with self.assertRaises(ValueError):
            cases.preprocess(SAMPLE, dict(opts, dt="inf"), self.root / "invalid.bdf")

    def test_protect_files(self):
        new = self.root / "existing.bdf"
        new.write_text("sentinel")
        with self.assertRaises(FileExistsError):
            cases.preprocess(SAMPLE, options("modal"), new)
        self.assertEqual(new.read_text(), "sentinel")
        with self.assertRaises(ValueError):
            cases.preprocess(SAMPLE, options("modal"), SAMPLE)
        new.write_bytes(b"INCLUDE 'part.bdf'\n" + SAMPLE.read_bytes())
        with self.assertRaises(ValueError):
            cases.preprocess(new)
        with self.assertRaises(ValueError):
            cases.prepare(new.read_bytes(), self.root)

    def test_profiles_and_invalid_settings(self):
        data = SAMPLE.read_text().replace(
            "BEGIN BULK", "BEGIN BULK\nMDLPRM,HDF5,0,OFFDEF,LROFF\nPARAM,POST,1"
        )
        source = self.root / "in.bdf"
        source.write_text(data)
        output = self.root / "out.bdf"
        for kw in [dict(modes=0), dict(spc_ids=[999]), dict(low="nan"), dict(misspelled=True)]:
            with self.assertRaises(ValueError):
                cases.preprocess(source, dict(options("modal"), **kw), output)
        cases.preprocess(source, dict(options("modal"), output_profile="OP2"), output)
        result = output.read_text(encoding="utf8")
        self.assertIn("MDLPRM,OFFDEF,LROFF", result)
        self.assertEqual(result.count("HDF5,"), 1)
        self.assertIn("MDLPRM,HDF5,0", result)

    def test_fatal_and_stale_files(self):
        folder = cases.prepare(SAMPLE.read_bytes(), self.root)
        self.assertNotEqual(folder, cases.prepare(SAMPLE.read_bytes(), self.root))
        completed = SimpleNamespace(returncode=0, stdout=b"", stderr=b"")

        def fatal(*args, **kwargs):
            (folder / "model.f06").write_text("*** USER FATAL MESSAGE 12\nbad\nEND OF JOB")
            (folder / "model.op2").write_bytes(b"invalid")
            return completed

        with (
            patch.object(nastran.subprocess, "run", fatal),
            patch.object(cases, "results") as reader,
        ):
            state, _, report = cases.solve(folder, SAMPLE)
            reader.assert_not_called()
            self.assertIn("bad", report)
            self.assertEqual(state["verdict"], "failed")
            with self.assertRaises(ValueError):
                cases.solve(folder, SAMPLE)
        with patch.object(nastran.subprocess, "run", return_value=completed):
            data = nastran.execute(str(folder / "model.bdf"), nastran_exe=str(SAMPLE))
            self.assertEqual(data["verdict"], "unknown")
            self.assertFalse(data["artifacts"])

    def test_nonzero_status_overrides_normal_end(self):
        for rc, log_exit, expected in ((1, 0, "failed"), (0, -2, "failed"), (0, 0, "ok")):
            with self.subTest(rc=rc, log_exit=log_exit):
                folder = cases.prepare(SAMPLE.read_bytes(), self.root)

                def finished(*args, **kwargs):
                    (folder / "model.f06").write_text("END OF JOB")
                    (folder / "model.log").write_text(f"NSEXIT: EXIT({log_exit})")
                    return SimpleNamespace(returncode=rc, stdout=b"", stderr=b"")

                with patch.object(nastran.subprocess, "run", finished):
                    result = nastran.execute(str(folder / "model.bdf"), nastran_exe=str(SAMPLE))
                self.assertEqual(result["f06"]["verdict"], "ok")
                self.assertEqual(result["verdict"], expected)

    def test_static_to_transient_to_modes(self):
        from cae_lanes.nastran_create import create
        static, dynamic, modal = (self.root / name for name in ("s.bdf", "d.bdf", "m.bdf"))
        create(options("plate"), static, {"target": "Static", "loads": [["FORCE", 39, 0, 0, -1000]]})
        original = static.read_bytes()
        self.assertIn(b"SOL 101", original)
        cases.preprocess(static, options("dynamic"), dynamic)
        self.assertEqual(static.read_bytes(), original)
        transient = dynamic.read_text(encoding="utf8")
        self.assertIn("SOL 400", transient)
        self.assertIn("ANALYSIS = NLTRAN", transient)
        self.assertIn("TLOAD1,", transient)
        self.assertNotIn("FORCE,1,39,0,1.,0.,0.,-1000.", transient)
        cases.preprocess(dynamic, options("modal"), modal)
        modes = modal.read_text(encoding="utf8")
        self.assertIn("SOL 103", modes)
        for card in ("TLOAD1,", "DLOAD,", "FORCE,", "NLSTEP,"):
            self.assertNotIn(card, modes)
        for deck in (static, dynamic, modal):
            self.assertEqual(cases.preprocess(deck)["nodes"], 65)
            self.assertEqual(deck.read_text(encoding="utf8").count("CQUAD4,"), 48)

    def test_late_peaks(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("numpy is optional")
        from cae_lanes.nastran_results import summarize

        disp = SimpleNamespace(
            node_ids=np.array([20, 21]),
            analysis_code=6,
            _times=[0, 0.2, 0.4],
            data=np.zeros((3, 2, 6)),
        )
        disp.data[1, 1, 0:2] = [3.0, 4.0]
        disp.data[2, 0, 1] = -4.5
        stress = SimpleNamespace(
            data=np.array([[[1000, 0]], [[1000, 3]], [[1000, 7]]]),
            element=np.array([90]),
            headers=["fiber_distance", "von_mises"],
            analysis_code=6,
            _times=[0, 0.2, 0.4],
        )
        fake = SimpleNamespace(displacements={1: disp}, cquad4_stress={1: stress})
        res = summarize(fake, 20, nastran._grid_ids, nastran._iter_stress_arrays)
        u = res["displacements"][0]
        self.assertEqual(
            (u["max_translation_node"], u["time"], u["max_translation"]), (21, 0.2, 5.0)
        )
        self.assertEqual(u["history"][-1]["node"]["translation"], 4.5)
        t = res["stresses"][0]
        self.assertEqual((t["peak_eid"], t["time"], t["peak"]), (90, 0.4, 7))

    def test_eigenvector_only(self):
        try:
            import h5py
            import numpy as np
            from PIL import Image
        except ImportError:
            self.skipTest("nastran extras are optional")
        path = self.root / "shapes.h5"
        with h5py.File(path, "w") as f:
            f[nastran.DOMAINS_KEY] = np.array(
                [(11, 1, 2, 3, 100.0)],
                dtype=[
                    ("ID", "i4"),
                    ("SUBCASE", "i4"),
                    ("ANALYSIS", "i4"),
                    ("MODE", "i4"),
                    ("TIME_FREQ_EIGR", "f8"),
                ],
            )
            f[nastran.EIGENVECTOR_KEY] = np.array(
                [(i, 0.0, 0.0, i / 65.0, 11) for i in range(1, 66)],
                dtype=[("ID", "i4"), ("X", "f8"), ("Y", "f8"), ("Z", "f8"), ("DOMAIN_ID", "i4")],
            )
        data = cases.results(path)
        self.assertFalse(data["displacements"])
        self.assertEqual(data["modes"][0]["mode"], 3)
        gif = self.root / "m.gif"
        nastran.run_gif(str(SAMPLE), str(path), str(gif), mode=3, frames=8)
        with Image.open(gif) as picture:
            self.assertEqual(picture.n_frames, 8)
