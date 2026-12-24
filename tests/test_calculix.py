"""Public cantilever regression tests; only the integration test needs ccx."""

import json
import runpy
import os
from unittest.mock import patch
import subprocess
import tempfile
import unittest
from pathlib import Path

from cae_lanes import calculix as ccx
from cae_lanes.cantilever import Beam
from cae_lanes.mcp_server import handle_tool_call

EXAMPLE = Path(__file__).resolve().parents[1] / 'examples' / 'nastran_cantilever'


class TestBeam(unittest.TestCase):
    def test_shared_mesh_and_reference(self):
        b = Beam()
        generated, nelem = runpy.run_path(str(EXAMPLE / 'make_beam.py'))['build']()
        self.assertEqual(generated, (EXAMPLE / 'beam.bdf').read_text())
        self.assertEqual(nelem, 640)
        self.assertEqual(b.gid(40, 2, 0), 1011)
        self.assertAlmostEqual(b.theory, -190.47619047619)
        self.assertIn('TIP,3,-4', list(ccx.deck(b)))
        self.assertIn('ROOT,1,3', list(ccx.deck(b)))
        self.assertEqual(next(b.elements()), (1, 26, 31, 6, 2, 27, 32, 7))
        self.assertEqual(Beam(load=50).theory, b.theory / 2)
        self.assertEqual(Beam(height=20).theory, b.theory / 8)

    def test_invalid_inputs(self):
        for options in ({'nx': 0}, {'load': float('nan')}, {'poisson': 0.5}, {'width': -1}):
            with self.assertRaises(ValueError):
                Beam(**options)
        with self.assertRaises(ValueError):
            ccx.validate(Beam(), 5, 0.003)

    def test_incomplete_nonfinite_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'beam.dat'
            for data in ('1 0 0 0', '1 0 0 nan', '1 0 0 0\n1 0 0 0'):
                path.write_text('displacements (vx,vy,vz) for set ALLN and time 1\n' + data)
                with self.assertRaises(ValueError):
                    ccx.read_dat(path, Beam())

    def test_convergence_needs_two_changes(self):
        rows = [
            {
                'tip_mean_mm': v,
                'root_u_max_mm': 0,
                'balance_error': 0,
                'theory_error': 0.005,
                'warnings': 0,
            }
            for v in (-188.0, -189.0, -189.2, -189.3)
        ]
        self.assertFalse(ccx.assess(rows[:3], 0.003)['mesh_converged'])
        self.assertTrue(ccx.assess(rows, 0.003)['mesh_converged'])
        rows[0]['balance_error'] = 0.1
        self.assertFalse(ccx.assess(rows, 0.003)['equilibrium'])

    @unittest.skipUnless(ccx.solver(), 'install calculix-ccx for real integration')
    def test_mcp_real_ccx(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'beam space'
            args = {'out': str(out), 'charts': False}
            spec = json.loads(handle_tool_call('calculix_cmd', args))
            self.assertFalse(out.exists())
            result = subprocess.run(
                spec['argv'], capture_output=True, text=True, check=False, timeout=90
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(spec['success_keyword'], result.stdout)
            report = json.loads(handle_tool_call('calculix_check', {'out': str(out)}))
            self.assertTrue(report['checks']['equilibrium'])
            synthetic = Path(tmp) / 'reference.json'
            synthetic.write_text(json.dumps({'op2_displacement': {'node_1011_xyz_mm': [0, 0, -189.4]}}))
            with patch.dict(os.environ, {'CAE_NASTRAN_REFERENCE': str(synthetic)}):
                ccx.run(Path(tmp) / 'matched', Beam(), charts=False)
            self.assertTrue(ccx.check(Path(tmp) / 'matched')['checks']['nastran_error'])
            with self.assertRaises(FileExistsError):
                ccx.run(out, Beam(), charts=False)
            (out / 'level-1' / 'solver.log').write_text('*ERROR\nJob finished')
            with self.assertRaises(ValueError):
                ccx.check(out)
            args.update(out=str(Path(tmp) / 'coarse'), study=True, levels=3)
            bad = json.loads(handle_tool_call('calculix_cmd', args))
            result = subprocess.run(
                bad['argv'], capture_output=True, text=True, check=False, timeout=90
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn(spec['success_keyword'], result.stdout)
            self.assertFalse(ccx.check(args['out'])['checks']['mesh_converged'])
