"""No solver, no network. Exercise public statics through catalog and INP generation."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
import numpy as np
from general_examples import make
from general_geometry import Catalog, DEFAULT
from assembly_cases import example
from general import inspect


class General16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        td=tempfile.TemporaryDirectory()
        cls.addClassCleanup(td.cleanup)
        root=Path(td.name)/'parts'
        make(root)
        cls.cat=Catalog(root)
        cls.p=SimpleNamespace(catalog=cls.cat,draft=dict(library=cls.cat.entries))

    def setUp(self):
        self.s=example(self.p)
        self.fix,self.tie,self.force=self.s['rows']

    def check(self,error=None):
        _,view,result=inspect(self.cat,self.s)
        if error:
            self.assertIsNone(result)
            self.assertIn(error,str(view['findings']))
            return
        self.assertIsNotNone(result,view['findings'])
        return result[0].decode(),result[-1]

    def test_scoped(self):
        self.s.update(steps=4,stepInfo=[dict(name=x,increments=5) for x in ('Lift','Hold','翻转','Rest')])
        self.force['step']=2
        self.s['rows'].append(dict(self.force,step=4,value=-250,direction=[3,4,0]))
        raw,f=self.check()
        np.testing.assert_allclose(f,[[0,0,0],[0,0,1000],[0,0,0],[-150,-200,0]])
        self.assertNotIn('Lift',raw)
        self.assertEqual(raw.count('*Cload,op=NEW'),3)
        self.assertIn('*Cload,op=NEW\n*Output',raw)
        self.assertEqual(raw.count('0.2, 1\n'),4)
        self.fix['step']=1
        self.check('without translation')
        self.s['stepInfo'][2]['name']='x\n*Include'
        with self.assertRaises(ValueError):self.check()

    def test_density(self):
        self.force.update(type='gravity',a='I2:EL_SET_CORE',value=-9810)
        self.check('requires density')
        self.s['items'][1]['props']['density']=7800
        raw,f=self.check()
        self.assertIn('7.8e-09',raw)
        self.assertIn('GRAV, 9810, 0, 0, -1',raw)
        self.assertAlmostEqual(f[0][2],-9810*1e3*7800e-12)
        self.force['direction']=[0,0,0]
        self.check('zero direction')
        self.force.update(active=False)
        self.assertNotIn('GRAV',self.check()[0])

    def test_rp(self):
        rp=dict(self.force,type='couple',rpKey='RP5',rp=[5,5,20],dofs=[1,2,3])
        self.force.update(type='rpForce',rpKey='RP5',rp=[5,5,20])
        self.s['rows'].append(rp)
        text,f=self.check()
        self.assertIn('R3, 3, 1000',text)
        self.assertEqual(f,[[0,0,1000]])
        rp['dofs']=[1,3,6]
        self.check('rotational DOF')
        rp['dofs']=[1,2]
        self.check('unlinked RP')
        rp['rp'][1]=4
        self.check('changed RP')
        rp['active']=False
        self.check('missing RP')

    def test_kinematic_shell(self):
        src=next(v['items'][0] for v in self.cat.entries if v['name']=='Wing.inp')
        part=dict(self.s['items'][0],source=src['source'],pose=src['pose'])
        self.s['items']=[part]
        b=self.cat.describe(part)
        rp=dict(self.fix,a='I1:ALL',refs=[b.ref],type='couple',rpKey='RP6',dofs=[1,3,4,6])
        clamp=dict(rp,type='fix',a='I1:SET_SUPPORT',dofs=[2,5])
        clamp.pop('rpKey')
        self.s['rows']=[rp,clamp]
        text,_=self.check()
        self.assertIn('*Kinematic\n1, 1\n3, 4\n6, 6',text)
        self.assertIn('I1.11, 5, 5, 0',text)
        clamp['dofs']=[6]
        self.check('eliminated DOF')

    def test_shared_rp(self):
        # Both picks can be on different instances; their local node labels overlap.
        a=dict(self.force,type='couple',rpKey='RP7',rp=[5,5,10])
        b=dict(a,a='I1:Z+',refs=self.fix['refs'])
        rp=dict(a,type='rpU',value=0)
        self.s['rows']=[self.fix,a,b,rp]
        raw,_=self.check()
        self.assertEqual(raw.count('*Node,nset=R'),1)
        self.assertEqual(raw.count('ref node=R1'),2)
        self.s['rows'].append(dict(rp,a=b['a'],refs=b['refs'],value=.2))
        self.check('contradictory')
        b['rp']=[0,0,0]
        self.check('inconsistent RP')

    def test_new_shape(self):
        library=Path(__file__).resolve().parents[2]/'examples/pocket-workstation'
        self.cat=Catalog(library)
        src=next(v['items'][0] for v in self.cat.entries if v['name']=='Angle.inp')
        part=dict(self.s['items'][0],source=src['source'],pose=src['pose'],
                  overrides={'SET_RIB':dict(DEFAULT,h=5),'SET_SKIN':dict(DEFAULT,t=2)})
        self.s['items']=[part]
        b=self.cat.describe(part)
        self.assertEqual(b.view()['sectionTypes']['SET_RIB'],['B31'])
        self.assertEqual(b.view()['sectionTypes']['SET_SKIN'],['S4R'])
        self.fix.update(a='I1:SET_BASE',refs=[b.ref])
        rp=dict(self.fix,a='I1:SET_TIP',type='couple',rpKey='RP1',rp=[30,3.333333333,3.333333333])
        self.s['rows']=[self.fix,rp,dict(rp,type='rpForce',axis=1,value=1000)]
        raw,f=self.check()
        self.assertIn('R1, 1, 1000',raw)
        self.assertEqual(f,[[1000,0,0]])
        self.assertIn('2, 5',raw)

    def test_mesh_motion_and_contact(self):
        self.tie['type']='contact'
        raw,_=self.check()
        self.assertIn('*Contact Pair',raw)
        self.assertNotIn('*Tie',raw)
        self.s['items'][1]['pose'][0]+=5
        self.check('reference invalid')

    def test_solid_force_and_moment(self):
        self.force.update(type='moment')
        self.check('require beams or shells')
        self.force.update(type='force',direction=[0,1,1])
        self.fix.update(dofs=[1,2,3])
        _,f=self.check()
        np.testing.assert_allclose(f[0],[0,500*2**.5,500*2**.5])
        self.fix['dofs']=[1,1]
        self.check('distinct DOFs')


if __name__=='__main__':
    unittest.main()
