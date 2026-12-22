"""Offline STEP round-trip checks for metre inputs and millimetre geometry."""
import math
import tempfile
import unittest
from importlib.util import find_spec

from cae_lanes import cad_build


@unittest.skipUnless(find_spec("build123d"), "requires cae-lanes[cad]")
class TestCadUnits(unittest.TestCase):
    def test_step_dimensions(self):
        from build123d import import_step
        cases = [
            (cad_build.plate_holes, dict(w=.12, h=.08, t=.003, nx=4, ny=3,
                                         margin=.012, hole_d=.006), (120, 3, 80)),
            (cad_build.flange_duct, {}, (120, 120, 300)),
            (cad_build.abh_duct, {}, (100, 100, 500)),
        ]
        with tempfile.TemporaryDirectory() as folder:
            for template, args, dims in cases:
                with self.subTest(template=template.__name__):
                    part = import_step(template(out_dir=folder, **args))
                    self.assertEqual(len(part.solids()), 1)
                    size = part.bounding_box().size
                    for actual, expected in zip((size.X, size.Y, size.Z), dims):
                        self.assertAlmostEqual(actual, expected, delta=.01)
                    if template is cad_build.plate_holes:
                        volume = (120 * 80 - 12 * math.pi * 3**2) * 3
                        self.assertAlmostEqual(part.volume, volume, delta=.01)
