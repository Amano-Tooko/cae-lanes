"""Regression checks for the quarter plate. No commercial solver required."""

import json
import subprocess
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

from cae_lanes import plate
from cae_lanes.mcp_server import handle_tool_call


class TestPlate(unittest.TestCase):
    def test_reference_and_consistent_traction(self):
        p = plate.Plate()
        self.assertAlmostEqual(p.finite_kt, 3.13308)
        grid = {'xy': {1: (150, 0), 2: (150, 50), 3: (150, 25)}, 'end': [[1, 2, 3]]}
        f = plate.loads(p, grid)
        self.assertAlmostEqual(f[1], 500 / 6)
        self.assertAlmostEqual(f[3], 500 * 4 / 6)
        self.assertAlmostEqual(sum(f.values()), 500)
        with self.assertRaises(ValueError):
            plate.Plate(diameter=100)
        with self.assertRaises(ValueError):
            plate.validate(p, 6, 2, 0.003)

    def test_unequal_traction_edges_preserve_force_and_moment(self):
        p = plate.Plate()
        grid = {
            'xy': {
                1: (150, 0), 2: (150, 10), 3: (150, 50),
                4: (150, 5), 5: (150, 30),
            },
            'end': [[1, 2, 4], [2, 3, 5]],
        }
        forces = plate.loads(p, grid)

        # 10 MPa * 1 mm thickness gives 100 N and 400 N on the two spans.
        # Each quadratic edge contributes 1/6 of its force at the shared endpoint.
        self.assertAlmostEqual(forces[2], 500 / 6, delta=1e-9)
        self.assertAlmostEqual(sum(forces.values()), 500, delta=1e-9)

        # +x traction gives negative Mz about (150, 0). Equal 250 N loads
        # at y=5 and y=30 would preserve 500 N but give only -8750 N mm.
        moment = -sum(grid['xy'][n][1] * fx for n, fx in forces.items())
        self.assertAlmostEqual(moment, -12500, delta=1e-8)

    def test_linear_stress_recovery(self):
        grid = {'tri': {42: [1, 2, 3, 4, 5, 6]}}
        # Linear values [1, 4, 7] give [2.5, 4, 5.5] at the three Gauss points.
        stress = {(42, j + 1): [x, 0.0, 0.0] for j, x in enumerate([2.5, 4, 5.5])}
        abaqus = plate.recover(grid, stress, True)
        self.assertEqual([v[0] for v in abaqus.values()], [1, 4, 7])
        ccx = {
            (42, j + 3 * k): [v[0] + k - 1, 0.0, 0.0, 0.0, 0.0, 0.0]
            for (_, j), v in stress.items()
            for k in range(3)
        }
        for n, v in plate.recover(grid, ccx, False).items():
            self.assertAlmostEqual(abaqus[n][0], v[0])

    def test_nonlinear_through_thickness_stress_recovery(self):
        grid = {'tri': {42: [1, 2, 3, 4, 5, 6]}}
        # Three in-plane points per layer; S11 in MPa, all other components zero.
        # Weighted reference: (5 * 0 + 8 * 9 + 5 * 0) / 18 = 4 MPa.
        # An unweighted mean would return 3 MPa instead.
        stress = {
            (42, 3 * k + j + 1): [s11, 0.0, 0.0, 0.0, 0.0, 0.0]
            for k, s11 in enumerate((0.0, 9.0, 0.0))
            for j in range(3)
        }
        corners = plate.recover(grid, stress, False)
        self.assertEqual(set(corners), {1, 2, 3})
        for n in (1, 2, 3):
            with self.subTest(node=n):
                self.assertAlmostEqual(corners[n][0], 4.0, delta=1e-12)
                self.assertEqual(corners[n][1:], (0.0, 0.0))

    def test_bad_tables(self):
        grid = {'xy': {1: (0, 10)}, 'tri': {2: []}}
        text = 'displacements for set ALLN and time 1\n1 0 0 0\nforces for set XSYM and time 1\n1 -500 0 0\nstresses for set PLATE and time 1\n'
        rows = [f'2 {i} 31 0 0 0 0 0' for i in range(1, 10)]
        self.assertEqual(len(plate.parse(text + '\n'.join(rows), grid)['S']), 9)
        for damaged in [rows[:-1], rows + [rows[0]], [rows[0].replace('31', 'nan')] + rows[1:]]:
            with self.assertRaises(ValueError):
                plate.parse(text + '\n'.join(damaged), grid)
        with self.assertRaises(ValueError):
            plate.parse('', grid, True)

    @unittest.skipUnless(
        all(find_spec(pkg) for pkg in ('build123d', 'gmsh', 'matplotlib'))
        and plate.calculix.solver(),
        'install plate extra and ccx',
    )
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / 'plate study'
            args = {'out': str(folder)}
            spec = json.loads(handle_tool_call('plate_cmd', args))
            self.assertFalse(folder.exists())
            proc = subprocess.run(
                spec['argv'], capture_output=True, text=True, timeout=180, check=False
            )
            self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout[-500:])
            self.assertIn(spec['success_keyword'], proc.stdout)
            report = json.loads(handle_tool_call('plate_check', args))
            self.assertTrue(report['passed'])
            self.assertEqual([r['arc'] for r in report['levels']], [6, 12, 24, 48, 96])
            self.assertTrue((folder / 'field.png').stat().st_size > 1000)
            self.assertTrue((folder / 'convergence.png').stat().st_size > 1000)
            self.assertFalse(plate.assess(plate.Plate(), report['levels'][:3], 0.003)['passed'])
            fake = Path(tmp) / 'abq' / 'arc-6'
            fake.mkdir(parents=True)
            (fake / 'plate.inp').write_text('*HEADING\nother')
            with self.assertRaisesRegex(ValueError, 'identical decks'):
                plate.measure(plate.Plate(), folder / 'arc-6', fake.parent)
            (folder / 'arc-6' / 'plate.dat').write_text('')
            with self.assertRaises(ValueError):
                handle_tool_call('plate_check', args)
