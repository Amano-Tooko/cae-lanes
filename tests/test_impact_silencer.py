"""Solver-free checks for the two optional local response templates."""
import gzip
import http.client
import importlib.util
import threading
import unittest
from unittest.mock import patch

from cae_lanes.viewer.__main__ import Handler, ViewerServer


class ViewerTransport(unittest.TestCase):
    def test_port_and_encoding(self):
        with ViewerServer(("127.0.0.1", 0), Handler) as server:
            with self.assertRaises(OSError):
                with ViewerServer(server.server_address, Handler):
                    pass
            server.responses = b'{"impact":{},"muffler":{}}'
            server.packed_response = gzip.compress(server.responses)
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                for enc in ("gzip, deflate", "identity", "gzip;q=0"):
                    c = http.client.HTTPConnection(*server.server_address, timeout=4)
                    try:
                        headers = {"Origin": f"http://127.0.0.1:{server.server_port}",
                                   "X-CAE": "viewer", "Content-Type": "application/json",
                                   "Accept-Encoding": enc}
                        c.request("POST", "/response-data", "{}", headers)
                        r = c.getresponse()
                        self.assertEqual(r.status, 200)
                        self.assertEqual(r.getheader("Cache-Control"), "no-store")
                        if enc.startswith("gzip,"):
                            self.assertEqual(r.getheader("Content-Encoding"), "gzip")
                            self.assertEqual(gzip.decompress(r.read()), server.responses)
                        else:
                            self.assertIsNone(r.getheader("Content-Encoding"))
                            self.assertEqual(r.read(), server.responses)
                    finally:
                        c.close()
            finally:
                server.shutdown()


@unittest.skipUnless(importlib.util.find_spec("numpy"), "Optional NumPy")
class Benchmarks(unittest.TestCase):
    def test_two_bodies(self):
        from examples.local_response import impact
        for n in impact.LEVELS:
            nodes, cells = impact.geometry(n)
            self.assertTrue(set(cells[n-1][1:]).isdisjoint(cells[n][1:]))
            self.assertAlmostEqual(nodes[4*(n+1)][1]-nodes[4*n][1], impact.GAP)
            inp = impact.deck(n)
            self.assertIn(f"{n},S2", inp)
            self.assertIn(f"{n+1},S1", inp)
            self.assertIn("*CONTACT PAIR", inp)
            self.assertNotIn("*INCLUDE", inp)
            self.assertNotIn("*TIE", inp)
            self.assertNotIn("MASS SCALING", inp)
        self.assertAlmostEqual(impact.MASS, 2.56)
        self.assertAlmostEqual(impact.ONSET, .002)

    def test_both_sides_of_contact(self):
        from examples.local_response import impact
        frame = {}
        for name, start, sign in (("LEFT/RIGHT", 5, -1), ("RIGHT/LEFT", 9, 1)):
            frame["CNORMF  "+name] = [[start+i, sign*4.] for i in range(4)]
            frame["CPRESS  "+name] = [[start+i, 16/impact.SIDE**2] for i in range(4)]
        self.assertEqual(impact.contact([frame], 8, 1)[0], 16.)
        for key in frame:
            frame[key][0][1] *= 2
            with self.assertRaises(ValueError):
                impact.contact([frame], 8, 1)
            frame[key][0][1] /= 2
        with self.assertRaises(ValueError):
            impact.contact([frame], 8, 2)
        frame["CNORMF  RIGHT/LEFT"][0][0] = 99
        with self.assertRaises(ValueError):
            impact.contact([frame], 8, 1)

    def test_kinetic_energy(self):
        from examples.local_response import impact
        import numpy as np
        t = np.array([0, .001, .002])
        h = {key: [[s, 64. if key in ("ETOTAL", "ALLKE") else 0.] for s in t]
             for key in ("ETOTAL", "ALLKE", "ALLIE", "ALLAE", "ALLVD", "ALLWK")}
        self.assertEqual(impact.energy_check(h, t, np.full(3, 64.))[0], 0.)
        with self.assertRaises(ValueError):
            impact.energy_check(h, t, np.full(3, 60.))
        h["ETOTAL"][1][1] += 1
        with self.assertRaises(ValueError):
            impact.energy_check(h, t, np.full(3, 64.))

    def test_wave_power_and_normalization(self):
        from examples.local_response import silencer as s
        import numpy as np
        x = np.linspace(0, 1, 141)
        f = 420
        forward = np.exp(-2j*np.pi*f*x/s.C)
        drive = .67+.14j
        a = np.where(x < .5, forward + .6j*forward.conj(), .8*forward)
        inc, r, tr, error, residual = s.decompose(x, drive*a, f)
        self.assertAlmostEqual(inc, drive)
        self.assertAlmostEqual(r, .6)
        self.assertAlmostEqual(tr, .8)
        self.assertAlmostEqual(error+residual, 0.)
        self.assertAlmostEqual(s.two_probe_tl(x, np.full_like(x, s.H), drive*a, f),
                               -20*np.log10(.8))
        with self.assertRaises(ValueError):
            s.decompose(x, np.where(x < .5, a, .5*a), f)
        with self.assertRaises(ValueError):
            s.decompose(x, np.where(x < .5, a, a+.01*forward.conj()), f)
        with self.assertRaises(ValueError):
            s.decompose(x[:7], a[:7], f)

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "Optional triangulation")
    def test_junction(self):
        from examples.local_response import silencer as s
        import numpy as np
        xy = np.array([(x, y) for x in (0, s.A, s.B, s.L) for y in (0, s.H)] +
                      [(s.A, -s.DEPTH), (s.B, -s.DEPTH)])
        tris = s.triangulate(xy)
        self.assertEqual(len(tris), 8)
        with self.assertRaises(ValueError):
            s.triangulate(xy[:-1])

    def test_refinement_cannot_be_skipped(self):
        from examples.local_response import silencer as s, impact
        from pathlib import Path
        with patch.object(s, "sample", return_value={"elements": 10}):
            with self.assertRaisesRegex(ValueError, "refinement"):
                s.verify(Path())
        with patch.object(impact, "sample", return_value={"impulseError": .01}):
            with self.assertRaisesRegex(ValueError, "refinement"):
                impact.verify(Path())
