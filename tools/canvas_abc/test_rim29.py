import unittest
import numpy as np
from rim29 import on_drawing, rim_sensitivity


class Drawing(unittest.TestCase):
    def setUp(self):
        self.points={9:[0.,0.,0.],17:[3.,0.,0.],3:[3.,2.,0.],26:[0.,2.,0.]}
        self.edges=[[self.points[i],self.points[j]] for i,j in ((9,17),(17,3),(3,26),(26,9))]
        self.cells={57:[9,17,3],2:[9,3,26]}

    def test_same_frame_different_topology(self):
        moved=dict(self.points)
        moved[17]=[3.00002,0.,0.]
        axes={j:(1,0,0,0,1,0) for j in self.cells}
        result,flags,dx,dy=rim_sensitivity((self.points,self.cells),
            (moved,{111:[9,17,3,26]}),self.edges,axes,[0,0,1])
        self.assertEqual(result,{111:axes[57]})
        self.assertEqual(flags,[])
        self.assertEqual(dx,0)
        self.assertAlmostEqual(dy,.00002)
        self.assertEqual(moved[17][0],3.00002)

    def test_real_transition_retained(self):
        axes={57:(1,0,0,0,1,0),2:(0,1,0,-1,0,0)}
        with self.assertRaisesRegex(ValueError,'ambiguous'):
            rim_sensitivity((self.points,self.cells),(self.points,{6:[9,17,3,26]}),
                            self.edges,axes,[0,0,1])
        result,flags,_,_=rim_sensitivity((self.points,self.cells),(self.points,self.cells),
                                         self.edges,axes,[0,0,1])
        self.assertEqual(result,axes)
        self.assertFalse(flags)

    def test_duplicate_segment_and_missing_region(self):
        for edges in [self.edges*2,self.edges[:-1]]:
            with self.assertRaises(ValueError):
                on_drawing(self.points,self.cells,edges)
