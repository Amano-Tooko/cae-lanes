"""Analytic fixtures only. No MSC installation or commercial logs required."""
import math
import unittest

from examples.nastran_buckling import column as c


def report(n, load=1000.):
    lines = ["DISPLACEMENT VECTOR"]
    for i in range(n+1):
        lines.append(f"{i+1} G {-load*i/n/31500} 0 0 0 0 0")
    lines += ["FORCES OF SINGLE-POINT CONSTRAINT", f"1 G {load} 0 0 0 0 0"]
    lines += ["REAL EIGENVALUES", f"1 1 {2590.771155/load} 0 0 0 0",
              f"2 2 {5829.235099/load} 0 0 0 0"]
    for k, force in enumerate((2590.771155, 5829.235099), 1):
        lines += [f"EIGENVALUE = {force/load}", f"REAL EIGENVECTOR NO. {k}"]
        for i in range(n+1):
            u = [0., 0., 0.]
            u[k] = -3 * math.sin(math.pi*i/n)
            lines.append(f"{i+1} G 0 {u[1]} {u[2]} 0 0 0")
    return "\n".join(lines + ["* * * END OF JOB * * *"])


class BucklingTests(unittest.TestCase):
    def test_deck(self):
        for n in c.LEVELS:
            bdf = c.deck(n)
            self.assertEqual(bdf.count("CBAR,"), n)
            self.assertEqual(bdf.count("GRID,"), n+1)
            self.assertIn("SPC1,1,1234,1\n", bdf)
            self.assertIn(f"SPC1,1,23,{n+1}\n", bdf)
            self.assertIn(f"FORCE,2,{n+1},0,1000.0,-1.,0.,0.", bdf)
            self.assertIn("STATSUB(BUCKLE) = 1", bdf)
        with self.assertRaises(ValueError):
            c.deck(4, -1.)

    def test_modes_and_scaling(self):
        runs = [c.check(report(4, f), 4, f) for f in (1000., 500.)]
        for run in runs:
            for mode in run["modes"]:
                self.assertAlmostEqual(mode["mac"], 1.)
                self.assertAlmostEqual(mode["critical_N"], mode["euler_N"], places=5)
        self.assertAlmostEqual(runs[1]["modes"][0]["factor"], 2*runs[0]["modes"][0]["factor"])

    def test_bad_evidence(self):
        good = report(4)
        for bad in [
            "*** USER FATAL MESSAGE 7\n" + good,
            good.split("* * * END")[0],
            good.replace("1 G 1000.0", "1 G -1000.0"),
            good.replace("EIGENVALUE = ", "EIGENVALUE = -", 1),
            good.replace("3 G 0 -3.0", "3 G 0 0.0"),
            good.replace("3 G 0 -3.0", "3 G 0 nan"),
            good.replace("3 G 0 -3.0", "99 G 0 -3.0"),
            good.replace("1 1 2.59077", "1 1 2.39077"),
            good.replace("2.59077", "2.89077"),
        ]:
            with self.subTest(bad=bad[:20]), self.assertRaises(ValueError):
                c.check(bad, 4, 1000.)

    def test_series_requires_two_small_changes(self):
        rows = [c.check(report(n), n, 1000.) for n in c.LEVELS]
        c.verify(rows)
        with self.assertRaises(ValueError):
            c.verify(rows[:-1])
        rows[-3]["modes"][1]["critical_N"] *= 1.0005
        with self.assertRaises(ValueError):
            c.verify(rows)

    def test_solve_never_reuses_directory(self):
        with self.assertRaises(FileExistsError):
            c.study(c.Path.cwd(), solve=True)
