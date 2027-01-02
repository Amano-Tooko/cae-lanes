"""No solver. Joints, rotation release, graph and stale references."""
from pathlib import Path
import unittest
import tempfile
import numpy as np
from general import inspect
from general_geometry import Catalog
from assembly_cases import setup,specimen


class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)/'test'
        specimen(self.folder)
        self.cat=Catalog(self.folder)
        self.s=setup(self.cat,'weld')

    def test_release(self):
        _,v,d=inspect(self.cat,self.s)
        self.assertEqual(d[0].count(b'*Equation'),6)
        s=setup(self.cat,'pin')
        self.assertEqual(inspect(self.cat,s)[2][0].count(b'*Equation'),3)
        s['rows'].append(dict(s['rows'][-1],a='I2:SET_ROOT'))
        self.assertTrue(inspect(self.cat,s)[2])
        s['rows'][1]['type']='weld'
        self.assertFalse(inspect(self.cat,s)[2])

    def test_orphan(self):
        del self.s['rows'][1]
        self.assertFalse(inspect(self.cat,self.s)[2])

    def test_duplicate(self):
        self.s['rows'].append(self.s['rows'][1])
        self.assertFalse(inspect(self.cat,self.s)[2])

    def test_off_face(self):
        self.s['rows'][1]['b']='I1:SET_EDGE'
        self.assertFalse(inspect(self.cat,self.s)[2])
        arm=self.s['items'][1]
        arm['pose'][2]=-5
        self.assertFalse(inspect(self.cat,self.s)[2])
        for c in self.s['rows'][1:]:
            c['refs'][0]=self.cat.describe(arm).ref
        self.assertTrue(inspect(self.cat,self.s)[2])

    def test_shell_edge(self):
        x=self.s['items'][0]
        other=dict(x,id='I2',pose=[0,0,-10,*x['pose'][3:]])
        self.s['items'][1]=other
        self.s['rows'].pop()
        row=self.s['rows'][1]
        row.update(a='I2:Z+',b='I1:SET_EDGE')
        raw=(self.folder/'base.inp').read_text()
        (self.folder/'base.inp').write_text(raw.replace('*End Part','*Nset,nset=other\n3,4\n*End Part'))
        cat=Catalog(self.folder)
        for item in (x,other):item.update(source=cat.entries[0]['items'][0]['source'])
        a,b=map(cat.describe,(x,other))
        self.s['rows'][0]['refs']=[a.ref]
        row.update(a='I2:SET_OTHER',refs=[b.ref,a.ref])
        _,_,d=inspect(cat,self.s)
        self.assertEqual(d[0].count(b'*Equation'),12)

    def test_wrong_orientation(self):
        arm=self.s['items'][1]
        arm['props']['direction']=[1,0,0]
        with self.assertRaises(ValueError):inspect(self.cat,self.s)

    def test_offset(self):
        self.s['items'][0]['props']['offset']=.25
        self.assertIn(b'offset=0.25',inspect(self.cat,self.s)[2][0])
        self.s['items'][0]['props']['offset']=1
        with self.assertRaises(ValueError):inspect(self.cat,self.s)


if __name__=='__main__':unittest.main()
