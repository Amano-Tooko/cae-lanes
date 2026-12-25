"""Offline viewer packet and boundary regression tests, no solver required."""

import base64
import gzip
import json
import math
import unittest
from pathlib import Path

from cae_lanes.viewer import pack, worker
from cae_lanes.cantilever import Beam

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "viewer_demo"
REVIEW = ROOT / "docs/review"


def payload(key):
    script = (DEMO / (key + ".js")).read_text(encoding="ascii")
    name, encoded = json.loads("[" + script[7:-1] + "]")
    assert name == key
    return json.loads(gzip.decompress(base64.b64decode(encoded)))


class ViewerTests(unittest.TestCase):
    def test_skin(self):
        b = Beam(nx=2, ny=1, nz=1)
        self.assertEqual(len(pack.skin(b.elements())), 10)

    def test_packets(self):
        catalog = json.loads((DEMO / "catalog.js").read_text().split("=", 1)[1])
        for case, file in (("beam", "beam-1N"), ("plate", "comparison")):
            original = json.loads((REVIEW / (file + ".json")).read_text())
            for i, row in enumerate(original["levels"]):
                d = payload(case + str(i))
                self.assertEqual(len(d["nodes"]), row["nodes"])
                result = catalog[case]["levels"][i]
                if case == "beam":
                    self.assertEqual(row, result)
                    self.assertEqual(len(d["cells"]), row["elements"])
                    a, b, c = row["mesh"]
                    self.assertEqual(len(d["faces"]), 2 * (a * b + b * c + c * a))
                    end = [
                        n[6]
                        for n in d["nodes"]
                        if n[1] == original["initial"]["length"]
                    ]
                    self.assertAlmostEqual(
                        math.fsum(end) / len(end), row["tip_mean_mm"], 12
                    )
                else:
                    self.assertEqual(row["ccx"], result["ccx"])
                    self.assertEqual(len(d["faces"]), row["elements"])
                    crown = next(n for n in d["nodes"] if n[0] == d["crown"])
                    self.assertAlmostEqual(
                        crown[7] / original["plate"]["traction"],
                        row["ccx"]["kt_gross"],
                        12,
                    )
                    ip = payload(case + str(i) + "ip")
                    self.assertEqual(len(ip), len(d["faces"]))
                    self.assertEqual(
                        max(v[0] for pts in ip for v in pts),
                        row["ccx"]["peak_ip_s11_MPa"],
                    )
        wide = json.loads((ROOT / "examples/plate_hole/wide.json").read_text())
        for r in wide["levels"]:
            self.assertAlmostEqual(
                catalog["plate"]["width_control"]["gross_by_arc"][str(r["arc"])],
                r["ccx"]["kt_gross"],
                10,
            )
        audit = json.loads((REVIEW / "audit.json").read_text())
        for key in ("linear", "nl"):
            self.assertEqual(catalog[key]["levels"][0], audit["100N-" + key])
            d = payload(key + "0")
            tip = [n[6] for n in d["nodes"] if n[1] == 1000]
            self.assertAlmostEqual(
                math.fsum(tip) / len(tip), audit["100N-" + key]["tip_mean_mm"], 12
            )

    def test_bounds(self):
        for job in (
            dict(kind="plate", levels=8, params={}),
            dict(kind="beam", levels=3, params={"path": "x"}),
        ):
            with self.assertRaises(ValueError):
                worker.validate(job)

    def test_static(self):
        self.assertFalse((DEMO / "local.js").exists())
        for f in pack.WEB.iterdir():
            if f.name != "local.js":
                self.assertEqual(
                    (DEMO / f.name).read_text(encoding="utf8"),
                    f.read_text(encoding="utf8"),
                )
        for f in DEMO.iterdir():
            self.assertIn(f.suffix, (".js", ".html", ".css", ".svg"))
            self.assertNotRegex(
                f.read_text(encoding="utf8")
                .replace("https://github.com/Amano-Tooko/cae-lanes","")
                .replace("https://api.github.com/repos/Amano-Tooko/cae-lanes","")
                .replace("https://pypi.org/project/cae-lanes/","")
                .replace("http://www.w3.org/2000/svg","")
                .replace("https://amano-tooko.github.io/cae-lanes/","")
                .replace("https://raw.githubusercontent.com/Amano-Tooko/cae-lanes/main/docs/viewer/plate.png",""),
                r"(?i)(?:[a-z]:[\\/]|/users/|/home/|abaqus|nastran|https?://)",
            )


class ServerTests(unittest.TestCase):
    def test_loopback_boundary(self):
        import http.client
        import threading
        import tempfile
        from cae_lanes.viewer.__main__ import Handler, Jobs, ThreadingHTTPServer

        with (
            tempfile.TemporaryDirectory() as tmp,
            ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server,
        ):
            server.demo = DEMO
            server.jobs = Jobs(Path(tmp), None)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            addr = f"127.0.0.1:{server.server_port}"

            def status(path, headers=None, body=None):
                conn = http.client.HTTPConnection(addr, timeout=3)
                conn.request("POST" if body else "GET", path, body, headers or {})
                reply = conn.getresponse()
                reply.read()
                conn.close()
                return reply.status

            try:
                self.assertEqual(status("/"), 200)
                self.assertEqual(status("/../pyproject.toml"), 404)
                self.assertEqual(status("/", {"Host": "example.org"}), 403)
                self.assertEqual(status("/", {"Origin": "https://example.org"}), 403)
                self.assertEqual(status("/run", {}, "{}"), 403)
                safe = {
                    "Origin": "http://" + addr,
                    "Content-Type": "application/json",
                    "X-CAE": "viewer",
                }
                self.assertEqual(
                    status("/run", safe, '{"kind":"beam","levels":9,"params":{}}'), 400
                )
                self.assertFalse(server.jobs.items)
            finally:
                server.shutdown()


class AcceptanceGate(unittest.TestCase):
    def test_real_three_level_rejection(self):
        import contextlib, io, tempfile, zipfile
        from cae_lanes.viewer.__main__ import Jobs
        from types import SimpleNamespace

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "a123"
            raw = root / "raw"
            raw.mkdir(parents=True)
            with zipfile.ZipFile(ROOT / "tests/beam_three.zip") as z:
                for i in range(1, 4):
                    folder = raw / f"level-{i}"
                    folder.mkdir()
                    for name in ("beam.inp", "beam.dat", "solver.log"):
                        (folder / name).write_bytes(z.read(f"{folder.name}/{name}"))
            params = json.loads((REVIEW / "beam-1N.json").read_text())["initial"]
            for k in ("nx", "ny", "nz"):
                params.pop(k)
            (root / "input.json").write_text(
                json.dumps(dict(kind="beam", levels=3, params=params))
            )
            (root / "solve.ok").touch()
            log = io.StringIO()
            with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                with self.assertRaisesRegex(ValueError, "mesh_converged"):
                    worker.run(root, worker.STEPS[3:])
            self.assertIn("STAGE_OK_recheck", log.getvalue())
            self.assertNotIn("STAGE_OK_convergence", log.getvalue())
            self.assertFalse((root / "convergence.ok").exists())
            self.assertFalse((root / "result.json").exists())
            jobs = Jobs(Path(tmp), None)
            jobs.items[root.name] = SimpleNamespace(poll=lambda: 1)
            result = jobs.status(root.name, False)
            self.assertEqual(result["state"]["report"], "blocked")
            self.assertTrue(result["diagnostic"])
            self.assertFalse(result["result"]["passed"])
            self.assertFalse(result["result"]["deliverable"])
            with self.assertRaises(ValueError):
                worker.run(root, ["report"])
