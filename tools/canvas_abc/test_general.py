"""Unlicensed offline regression, generated examples only."""
import unittest
import tempfile
import json
from pathlib import Path
from types import SimpleNamespace
from general_examples import make
from general_geometry import Catalog,position
from assembly_cases import example,inspect
from general_constraints import check


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root=Path(cls.temp.name)/'parts'
        make(cls.root)
        data=(cls.root/'Bridge.inp').read_bytes()
        (cls.root/'Alternative.inp').write_bytes(data.replace(b'Tile',b'TileNew').replace(b'UPPER',b'USER'))
        (cls.root/'Unsupported.inp').write_bytes(data+b'*Include,input=bad\n')
        cls.cat=Catalog(cls.root)
        cls.project=SimpleNamespace(catalog=cls.cat,draft=dict(library=cls.cat.entries))

    def setUp(self):
        self.s=example(self.project)
        self.b,self.v,self.deck=inspect(self.cat,self.s)
        self.rows=self.s['rows']
        self.fix,self.join,self.force=self.rows

    def test_instances(self):
        self.assertEqual(len(self.cat.errors),1)
        self.assertEqual(self.b['I2'].ids('SET_RIM'),{5,6,7,8})
        self.assertAlmostEqual(self.b['I2'].X[1][2],10)
        self.assertEqual(self.deck[2],[[0,0,1000]])
        alt=next(x for x in self.cat.entries if x['name']=='Alternative.inp')
        for it,src in zip(self.s['items'],alt['items']):
            it['source']=src['source']
        self.assertIsNone(inspect(self.cat,self.s)[2])
        self.s['rows']=[]
        self.assertTrue(inspect(self.cat,self.s)[2])

    def test_scopes(self):
        a=dict(self.fix,type='u',step=1,axis=1)
        b=dict(a,value=1)
        for v,level in [(b,'block'),(a,'redundant'),(dict(b,axis=2),None),
                        (dict(b,step=2),None),(dict(b,active=False),None),
                        (dict(b,a='I2:Z+',refs=self.force['refs']),None)]:
            issues=check(self.b,[a,v,self.join],2)
            self.assertEqual(issues[0]['level'] if issues else None,level)
        self.assertTrue(check(self.b,self.rows+[dict(self.force,type='fix',a='I2:Z-')],1))
        self.assertTrue(check(self.b,self.rows+[dict(self.force,type='couple',a='I2:Z-')],1))
        self.assertTrue(check(self.b,[self.fix,dict(self.join,a='I2:Z+')],1))
        self.assertTrue(check(self.b,[self.fix,dict(self.join,type='contact')],1)[0]['level']=='review')

    def test_mesh(self):
        s=example(self.project,True)
        bs,v,d=inspect(self.cat,s)
        self.assertTrue(d,v['findings'])
        self.assertAlmostEqual(d[2][0][0],1000)
        s['items'][0]['seed']=3
        ns,v,d=inspect(self.cat,s)
        self.assertIsNone(d)
        self.assertGreater(len(ns['I1'].nodes),len(bs['I1'].nodes))
        self.assertEqual(ns['I2'].ref,bs['I2'].ref)
        pose=position(bs['I1'],'X+',bs['I2'],'X-',2,False)
        self.assertAlmostEqual(pose[0],22)
        self.assertLess(abs(pose[1])+abs(pose[2]),1e-9)

    def test_axis(self):
        src=next(x for x in self.cat.entries if x['name']=='Bush.step')['items'][0]['source']
        a,b=[self.cat.describe(dict(it,source=src,seed=2)) for it in self.s['items']]
        pose=position(a,a.cylinders[0],b,b.cylinders[0],3,True)
        self.assertAlmostEqual(abs(pose[2]),3,places=2)

    def test_part_axes(self):
        it=self.s['items'][0]
        it['pose'][3:]=[0,-1,0,1,0,0,0,0,1]
        b=self.cat.describe(it)
        a=dict(self.fix,type='u',axis=1,frame='part',value=1,refs=[b.ref])
        f=lambda **kw:check({'I1':b},[a,dict(a,frame='global',**kw)],1)
        self.assertFalse(f(axis=1))
        self.assertEqual(f(axis=2)[0]['level'],'redundant')
        self.assertEqual(f(axis=2,value=-1)[0]['level'],'block')

    def test_bad_input(self):
        from general_import import read_inp
        raw=(self.root/'Bridge.inp').read_bytes()
        for x in (raw+b'*Boundary\n',raw.replace(b'name=Tile',b'name=Other,name=Tile'),b'junk\n'+raw):
            with self.assertRaises(ValueError):read_inp(x)
        it=self.s['items'][0]
        for change in (dict(id='I1,*End Part'),dict(scale=2),dict(seed=1),dict(props=dict(it['props'],nu=.5))):
            with self.assertRaises(ValueError):self.cat.describe(dict(it,**change))
        self.s['items'][0]['id']='I2'
        with self.assertRaises(ValueError):inspect(self.cat,self.s)

    def test_mixed(self):
        src=next(x for x in self.cat.entries if x['name']=='Wing.inp')['items'][0]['source']
        x=self.s['items'][0]
        it=dict(x,source=src,overrides={'SET_WEB':dict(x['props'],t=2)})
        b,v,d=inspect(self.cat,dict(items=[it],rows=[],steps=1))
        self.assertIn(b'*Beam Section',d[0])
        self.assertEqual(b['I1'].prop[20]['t'],2)
        self.assertEqual(b['I1'].prop[30]['t'],1)
        self.assertEqual(b['I1'].ids('SET_END'),{14,16})

if __name__=='__main__':unittest.main()
