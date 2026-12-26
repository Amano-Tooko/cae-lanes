"""Synthetic tables and closed-form responses only. Never invoke a solver."""
import importlib.util
import unittest
from unittest.mock import patch

from examples.nastran_dynamics import study as d

END = "1   * * * END OF JOB * * *"
MODES = """DUAL MASS M103 PAGE 1
CYCLES = 9.836316 R E A L   E I G E N V E C T O R   N O . 1
1 G 0 0 0 0 0 0
2 G -.5257311 0 0 0 0 0
3 G -.8506508 0 0 0 0 0
CYCLES = 25.75181 R E A L   E I G E N V E C T O R   N O . 2
1 G 0 0 0 0 0 0
2 G -.8506508 0 0 0 0 0
3 G .5257311 0 0 0 0 0
""" + END


class Tables(unittest.TestCase):
    def test_modal_and_fatal(self):
        self.assertLess(d.read(MODES, "m103")[0][1][0], 0)
        for bad in (MODES.replace(END, ""), MODES + "\n" + END,
                    "*** SYSTEM FATAL MESSAGE 1\n"+MODES,
                    MODES.replace("2 G", "9 G"), MODES.replace("M103", "F108")):
            with self.assertRaises(ValueError):
                d.read(bad, "m103")

    @patch.object(d, "grid", return_value=[4.])
    def test_complex(self, _):
        text = "DUAL MASS F108 PAGE 1\n(REAL/IMAGINARY)\n"
        for node in (1, 2, 3):
            text += f"POINT-ID = {node}\n0 4 G {node-1} 0 0 0 0 0\n{1-node} 0 0 0 0 0\n"
        text += END
        self.assertEqual(d.read(text, "f108"), [(1-1j, 2-2j)])
        for bad in (text.replace("4 G", "5 G"), text.replace("-2 0", "nan 0"),
                    text.replace("-2 0 0 0 0 0", ""), text.replace("REAL", "MAG")):
            with self.assertRaises(ValueError):
                d.read(bad, "f108")

    @patch.object(d, "grid", return_value=[0., .1])
    def test_time(self, _):
        text = "DUAL MASS T109 PAGE 1\n"
        for node in (1, 2, 3):
            text += f"POINT-ID = {node}\n0.0 G 0 0 0 0 0 0\n.1 G {node-1} 0 0 0 0 0\n"
        self.assertEqual(d.read(text+END, "t109")[1], (1., 2.))
        with self.assertRaises(ValueError):
            d.read(text.replace(".1 G 2", ".0 G 2")+END, "t109")

    def test_sequences(self):
        for job, seq in d.JOBS.items():
            deck = d.deck(job)
            self.assertTrue(deck.startswith(f"SOL {seq}\n"))
            self.assertEqual("METHOD=3" in deck, seq in (103, 111, 112))
            self.assertEqual(deck.count("CDAMP2,"), 0 if seq == 103 else 2)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "numerical examples need NumPy")
class Physics(unittest.TestCase):
    def test_static_limit_and_pulse(self):
        import numpy as np
        np.testing.assert_allclose(d.reference([0.], True), [[.001, .002]], atol=1e-14)
        np.testing.assert_allclose(d.reference([0., 20.], False), 0, atol=1e-10)

    def test_acceptance(self):
        data = {"m103": d.read(MODES, "m103")}
        for job in list(d.JOBS)[1:]:
            data[job] = d.reference(d.grid(job), job.startswith("f"))
        data["t109c"] *= 1.0005
        data["t109"] *= 1.00001
        self.assertGreater(d.verify(data)["modes"][0]["mac"], .99999)
        for key, bad in (("f108", data["f108"].conj()), ("t112", data["t112"]*.90),
                         ("m103", [(10, [0, 0]), data["m103"][1]]),
                         ("t109c", data["t109c"]/1.0005)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                d.verify({**data, key: bad})
