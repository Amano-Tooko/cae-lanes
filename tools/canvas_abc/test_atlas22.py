import unittest
import numpy as np
from mechanics22 import surface,rigid_row,evaluate
from atlas22 import budget,screen
import test_gravity29
from mixed_run29 import execution_lock,gravity_lock
import static29

class Guard22(unittest.TestCase):
    def setUp(self):
        f=test_gravity29.GravityGuard()
        f.setUp()
        self.s=f.state
        self.s['gravityCopy'].update(revision='v',source='mesh')

    def test_area(self):
        area,center=surface(np.array([[0,0,0],[4,0,0],[4,3,0],[0,3,0]],float))
        self.assertAlmostEqual(area,12)
        np.testing.assert_allclose(center,[2,1.5,0])

    def test_motion(self):
        p=[2,8,4]
        np.testing.assert_allclose(np.array([rigid_row(p,i) for i in [1,2,3]])@np.arange(6),
                                   np.arange(3)+np.cross([3,4,5],p))

    def test_missing_support(self):
        q=self.s['gravityCopy']['settings']
        groups=[(a,1,ids) for a,ids in static29.gravity_regions(self.s,q).items()]
        r=evaluate(self.s,groups,q['steps'])
        self.assertLess(r['rank'],r['columns'])

    def test_old(self):
        self.assertEqual(execution_lock(self.s),gravity_lock(self.s))

    def test_budget(self):
        budget(self.s)
        next(iter(self.s['meshes'].values()))['nodes']*=5000
        with self.assertRaises(ValueError):execution_lock(self.s)

    def test_wrong_version(self):
        self.s['gravityCopy']['source']='old'
        with self.assertRaisesRegex(ValueError,'stale'):screen(self.s)
