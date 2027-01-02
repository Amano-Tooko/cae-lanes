"""Read/write and mismatch tests on an unrelated planar assembly. No solver."""
import unittest
from copy import deepcopy
from test_deck28 import sample
from assembly28 import check_props
from deck28 import generate, audit


class Lamina(unittest.TestCase):
    def setUp(self):
        self.draft,self.meshes=sample()
        layer=dict(E1=113000,E2=8100,nu12=.24,G12=3800,G13=2900,G23=1650,density=1615)
        self.section=dict(plies=[dict(layer,angle=-35,thickness=.42),
                                dict(layer,angle=57,thickness=.7,E2=7900)],axis=[.6,.8,0])
        self.draft['items'][0]['attrs'][1]=self.section

    def test_exact_fields(self):
        check_props(dict(kind='shell'),1,self.section)
        data=generate(self.draft,self.meshes)
        self.assertEqual(audit(data,self.draft,self.meshes)['plies'],2)
        for a,b in [(b'113000',b'113100'),(b'1650',b'1560'),(b'.42',b'.43'),
                    (b'-35.',b'35.'),(b'0.6, 0.8',b'0.8, 0.6'),
                    (b'orientation=DIR1',b'orientation=DIR2'),
                    (b'LAMINA',b'ISOTROPIC')]:
            with self.subTest(a=a):
                self.assertIn(a,data)
                with self.assertRaises(ValueError):
                    audit(data.replace(a,b,1),self.draft,self.meshes)

    def test_directional_stiffness(self):
        from audit_lamina28 import transformed_modulus
        constants=[142000,9000,.28,5000,4500,3300]
        q=lambda angle: transformed_modulus(constants,angle)
        self.assertAlmostEqual(q(0)/q(90),142000/9000)
        self.assertAlmostEqual(q(60),q(-60))
        self.assertGreater(q(0),q(60))
        self.assertGreater(q(60),q(90))
        iso=[70000,70000,.32,70000/2.64,26515,26515]
        self.assertAlmostEqual(transformed_modulus(iso,0),transformed_modulus(iso,60))

    def test_bad_lamina(self):
        for change in [dict(nu12=5),dict(G23=0),dict(E1=-8),dict(G12=float('inf')),dict(E=10)]:
            s=deepcopy(self.section)
            s['plies'][0].update(change)
            with self.assertRaises(ValueError):
                check_props(dict(kind='shell'),1,s)

    def test_normal_reference(self):
        self.section['axis']=[0,0,1]
        with self.assertRaisesRegex(ValueError,'normal'):
            generate(self.draft,self.meshes)
