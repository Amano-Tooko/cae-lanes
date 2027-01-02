"""Purely offline multi-instance study authoring."""
import unittest
from test_six29 import six
import deck28
import static29
from sol101 import digest


class GravityPreview(unittest.TestCase):
    def setUp(self):
        d,m=six()
        self.raw=deck28.generate(d,m)
        self.state=dict(version='new',proof=digest(self.raw),draft=d,meshes=m)
        self.s=dict(supports=[['I10','edge',0],['I12','edge',0]],
                    steps=[[9810,0,0,-1],[9810,1,0,0]],modes=20)

    def test_preserve(self):
        data=static29.gravity_input(self.raw,self.state,self.s)
        record=static29.inspect_gravity(data,self.raw,self.state,self.s)
        self.assertFalse(record['eligible'])
        self.assertEqual(record['clamped'],4)
        for corrupt in (data.replace(b'9810.',b'9800.'),data.replace(b'1, 6, 0.',b'1, 5, 0.'),
                        data.replace(b'LANCZOS',b'OTHER'),data.replace(b'LINK1',b'LINK7')):
            with self.assertRaises(ValueError):
                static29.inspect_gravity(corrupt,self.raw,self.state,self.s)

    def test_block(self):
        for delta in (dict(modes=21),dict(modes=True),dict(supports=[]),
                      dict(supports=[['I10','edge',2]]),dict(supports=self.s['supports']*2),
                      dict(supports=[['I25','edge',0]]),dict(supports=[['I90','edge',0]]),
                      dict(steps=[[9810,0,0,1.002],[1,0,1,0]]),dict(steps=[[1,1,0,0]])):
            with self.subTest(delta=delta),self.assertRaises(ValueError):
                static29.gravity_input(self.raw,self.state,dict(self.s,**delta))
        with self.assertRaises(ValueError):
            static29.gravity_input(self.raw+b' ',self.state,self.s)
