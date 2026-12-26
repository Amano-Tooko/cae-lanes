"""Analytic fixtures only. No COMSOL license, logs or native results required."""
import http.client
import importlib.util
from pathlib import Path
import threading
import unittest

from cae_lanes.viewer.__main__ import Handler, ViewerServer


class VolumeGateway(unittest.TestCase):
    def test_on_demand_volume_is_private(self):
        with ViewerServer(("127.0.0.1", 0), Handler) as s:
            threading.Thread(target=s.serve_forever, daemon=True).start()
            url = "http://127.0.0.1:"+str(s.server_port)
            safe = {"Origin": url, "Content-Type": "application/json", "X-CAE": "viewer"}

            def get(method, path, headers):
                c = http.client.HTTPConnection(*s.server_address)
                try:
                    c.request(method, path, "{}", headers)
                    resp = c.getresponse()
                    return resp.status, resp.read()
                finally:
                    c.close()

            try:
                path = "/response-volume"
                self.assertEqual(get("POST", path, safe)[0], 404)
                s.responses = b'{"sbh":{"lazy":true}}'
                s.volume = b'{"xyz":[]}'
                self.assertEqual(get("POST", path, safe), (200, s.volume))
                self.assertEqual(get("POST", "/response-data", safe), (200, s.responses))
                for route in (path, "/volume.txt", "/Branch3D.mph", "/run.json"):
                    self.assertEqual(get("GET", route, safe)[0], 404)
                for bad in ({}, dict(safe, Origin="http://outside.invalid"),
                            dict(safe, **{"X-CAE": ""})):
                    self.assertEqual(get("POST", path, bad)[0], 403)
            finally:
                s.shutdown()


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Optional NumPy")
class SbhChecks(unittest.TestCase):
    def test_linear_tetrahedra(self):
        from examples.local_response import sbh
        text = """% Dimension: 3
% Nodes: 4
% Elements: 1
% Expressions: 2
% Length unit: m
% Coordinates
0 0 0
0 1 0
0 0 1
1 0 0
% Elements (tetrahedra)
1 2 3 4
% Data (real(acpr.p_t) (Pa) @ freq=200)
1
2
3
4
% Data (imag(acpr.p_t) (Pa) @ freq=200)
-1
-2
-3
-4
"""
        xyz, tet, values = sbh.read_volume(text, [200])
        self.assertEqual(values[0, 2], 3-3j)
        self.assertEqual(tet.tolist(), [[0, 1, 2, 3]])
        for old, new in (("1 2 3 4", "1 2 3 5"), ("imag", "real"), ("200", "210"),
                         ("tetrahedra", "triangles"), ("-4", "nan"), ("-4", ""),
                         ("Dimension: 3", "Dimension: 2")):
            with self.assertRaises(ValueError):
                sbh.read_volume(text.replace(old, new), [200])

    def test_boundary(self):
        from examples.local_response import sbh
        import numpy as np
        tet = np.array([[0, 1, 2, 3], [2, 1, 0, 4]])
        outside = sbh.exterior(tet).tolist()
        self.assertEqual(len(outside), 6)
        self.assertNotIn([0, 1, 2], outside)
        with self.assertRaises(ValueError):
            sbh.exterior(np.vstack((tet, tet[:1])))

    def test_design(self):
        from examples.local_response import sbh
        r, lengths = sbh.dimensions(False)
        self.assertEqual(r[1::2], sbh.BORES)
        self.assertAlmostEqual(sum(lengths), sbh.DEPTH)
        self.assertTrue(all(a > b for a, b in zip(sbh.BORES, sbh.BORES[1:])))
        self.assertEqual(sbh.dimensions(True), ([sbh.R], [sbh.DEPTH]))
        src = sbh.java(Path("."), 3, False, [240, 420])
        self.assertIn('create("g",3)', src)
        self.assertIn('"sectionwise"', src)
        self.assertNotIn("__", src)

    def test_wall_dissipation(self):
        from examples.local_response import sbh
        import numpy as np
        x = np.linspace(0, sbh.L, 150)
        xyz = np.column_stack((x, x*0, x*0))
        f = 400
        u = np.exp(-2j*np.pi*f*x/sbh.SPEED)
        inc = 1/(1+.3j)
        p = inc*np.where(x<sbh.L/2, u+.3j*u.conj(), .8*u)
        fraction = 1-.3**2-.8**2
        wall = abs(inc)**2*sbh.H*sbh.W*fraction/sbh.ADMIT
        checks, normalized = sbh.process(xyz, p[None], [f], [wall])
        self.assertAlmostEqual(checks[0, 0], -20*np.log10(.8))
        self.assertAlmostEqual(checks[3, 0], fraction)
        self.assertLess(checks[4:, 0].max(), 1e-10)
        self.assertLess(abs(normalized[0]-p/inc).max(), 1e-10)
        bad, _ = sbh.process(xyz, p[None], [f], [0.])
        self.assertAlmostEqual(bad[4, 0], fraction)
        with self.assertRaises(ValueError):
            sbh.process(xyz, 2*p[None], [f], [wall])
