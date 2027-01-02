import unittest
from copy import deepcopy
from assembly28 import remesh_axes
import numpy as np


class AxisReview(unittest.TestCase):
    def setUp(self):
        self.g=dict(edges=[[0,1],[1,2]],samples=[[[0,0,0],[3,0,0]],[[3,0,0],[3,2,0]]],
                    faces=[dict(edges=[0]),dict(edges=[1])])
        self.item=dict(source='Bent',attrs=[dict(axis=[1,0,0],edgeRef=dict(source='Bent',edge=0,face=0,
            ends=deepcopy(self.g['samples'][0]),reverse=False))])
        self.m=dict(nodes=[[1,0,0,0],[2,3,0,0],[3,3,2,0],[4,0,2,0]],elements=[[8,1,2,3,4]],regions=[[8]])

    def test_new_members_and_tilt(self):
        old=remesh_axes(self.g,self.item,self.m)
        self.assertEqual(old[0][8],[[1.,0.,0.]]*2)
        self.m.update(nodes=self.m['nodes']+[[17,1.5,1,.4]],elements=[
            [71,1,2,17],[10,2,3,17],[9,3,4,17],[12,4,1,17]],regions=[[71,10,9,12]])
        new=remesh_axes(self.g,self.item,self.m)[0]
        self.assertEqual(set(new),{71,10,9,12})
        self.assertNotEqual(new[10],old[0][8][:1])
        np.testing.assert_allclose(np.dot(new[10][0],[.4,0,1.5]),0,atol=1e-12)

    def test_bad_binding(self):
        for change in [dict(edge=1),dict(source='Other'),dict(reverse=True),dict(face=1),dict(ends=[])]:
            x=deepcopy(self.item)
            x['attrs'][0]['edgeRef'].update(change)
            with self.assertRaises(ValueError):
                remesh_axes(self.g,x,self.m)
        self.g['samples'][0].append([5,0,0])
        with self.assertRaises(ValueError):
            remesh_axes(self.g,self.item,self.m)

    def test_normal_on_new_facet(self):
        self.m.update(nodes=self.m['nodes']+[[10,3,2,2]],elements=[[47,2,3,10]],regions=[[47]])
        with self.assertRaisesRegex(ValueError,'normal'):
            remesh_axes(self.g,self.item,self.m)
