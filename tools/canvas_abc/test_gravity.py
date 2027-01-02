"""Independent checks for printed mass resolution and direction ambiguity."""
import unittest
from registered_results import gravity_check


class DirectionAudit(unittest.TestCase):
    def test_unit_and_reversed(self):
        for sign in (-1,1):
            data=gravity_check('2.000000E+00',[9810,.6*sign,0,.8],[ -11772*sign,0,-15696])
            self.assertTrue(data['balance'])
            self.assertAlmostEqual(data['gravityCheck']['roundingN'],.004905)
            self.assertAlmostEqual(data['gravityCheck']['unitErr'],0,places=9)

    def test_disagreement_blocks_both_ways(self):
        for measured in (20000,20000.02):
            data=gravity_check('2.000000',[10000,0,-1.000001,0],[0,measured,0])
            self.assertFalse(data['balance'])
            self.assertTrue(data['gravityCheck']['disagreement'])
            self.assertAlmostEqual(data['err'],abs(measured-20000.02))
            self.assertAlmostEqual(data['gravityCheck']['unitErr'],abs(measured-20000))

    def test_rounding_never_lowers_bar(self):
        for mass in ('2','2.0','2.000000000'):
            data=gravity_check(mass,[10000,0,1,0],[.01,-20000,0])
            self.assertEqual(data['gravityCheck']['thresholdN'],.01)
            self.assertFalse(data['balance'])
            self.assertFalse(data['gravityCheck']['disagreement'])

    def test_no_missing_or_invalid_data(self):
        for mass,g,rf in [('0',[1,1,0,0],[0,0,0]),('1',[1,0,0,0],[1,0,0]),
                          ('1',[1,1.01,0,0],[-1,0,0]),('1',[1,1,0,0],[float('nan'),0,0]),
                          ('1',[1,1,0,0],[0]),('1',[0,1,0,0],[0,0,0])]:
            with self.assertRaises(ValueError):
                gravity_check(mass,g,rf)
