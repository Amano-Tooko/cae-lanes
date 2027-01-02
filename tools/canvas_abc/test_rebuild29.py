import unittest
import numpy as np
from assembly28 import check_props
from audit_lamina28 import check_orientation_field
from rebuild29 import transfer, coordinate_frame, unique_section, material_table


def rect(lo,hi):
    return [[lo,0,0],[hi,0,0],[hi,1,0],[lo,1,0]]


class Reconstruction(unittest.TestCase):
    def setUp(self):
        self.old={51:rect(0,1),8:rect(1,2)}
        self.a=(.8,.6,0,-.6,.8,0)
        self.b=(.80000003,.6,0,-.6,.8,0)
        self.axes={51:self.a,8:self.b}

    def assign(self,coords):
        return transfer(self.old,coords,self.axes,[0,0,1])

    def test_boundary(self):
        result,warnings=self.assign({100:rect(0,1.2),13:rect(1.2,2)})
        self.assertEqual(result,{100:self.a,13:self.b})
        flag,=warnings
        self.assertEqual(flag['element'],100)
        self.assertEqual(len(flag['areas']),2)
        self.assertAlmostEqual(flag['uncovered'],0)
        self.assertFalse(np.array_equal(coordinate_frame(self.a),coordinate_frame(self.b)))
        self.assertEqual(self.assign({14:rect(1,2),2:rect(0,1)})[1],[])

    def test_reject(self):
        for coords in (rect(0,2),rect(4,5),rect(1,1)):
            with self.assertRaises(ValueError):self.assign({2:coords})
        with self.assertRaises(ValueError):coordinate_frame([1,0,0,1,0,0])
        self.axes.pop(51)
        with self.assertRaises(ValueError):self.assign({2:rect(0,1)})
        with self.assertRaises(ValueError):unique_section({1:'A',2:'B'},[1,2])
        with self.assertRaises(ValueError):unique_section({1:'A'},[1,2])

    def test_readback(self):
        check_orientation_field([([8,51],self.b+self.a)],self.axes)
        for labels,values in [([8,51],self.a+self.b),([8,8],self.b+self.a),
                              ([8,51],self.b+self.b),([9,51],self.b+self.a)]:
            with self.assertRaises(AssertionError):check_orientation_field([(labels,values)],self.axes)

    def test_beam(self):
        cards=[('MATERIAL',{'NAME':'Y'},[]),('DENSITY',{},[['1e-9']]),
               ('ELASTIC',{'TYPE':'ENGINEERING CONSTANTS'},
                [['200000','9000','8500','.3','.2','.35','3000','3000'],['3100']])]
        beam=dict(material_table(cards)['Y'],radius=3.,axis=[0,1,0])
        geometry=dict(kind='wire',samples=[[[0,0,0],[3,0,0]]])
        check_props(geometry,0,beam)
        for bad in [dict(E3=0),dict(nu23=2),dict(axis=[1,0,0]),dict(G23=-2)]:
            with self.assertRaises(ValueError):check_props(geometry,0,dict(beam,**bad))
