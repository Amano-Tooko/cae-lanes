import unittest
from assembly28 import checked_positions,check_props
from deck28 import generate,audit
import test_lamina28

class Round(unittest.TestCase):
    def test_placement(self):
        m=[dict(points=[0,1],edges=[0],faces=[])]
        r=dict(part=0,axis=[0,0,1],angle=89.999999,local=[[0,0,0],[4000,0,0],[500,0,0]],
               world=[[3,2,1],[3,4002,1],[3,502,1]])
        result,=checked_positions([r],m)
        self.assertLess(result['error'],1.e-5)
        for change in [dict(part=1),dict(angle=88),dict(world=list(reversed(r['world']))),
                       dict(world=r['world'][:-1])]:
            with self.assertRaises(ValueError):
                checked_positions([dict(r,**change)],m)

    def test_mass_and_moduli(self):
        t=test_lamina28.Lamina()
        t.setUp()
        layer=t.section['plies'][0]
        layer.update(E3=7000,nu13=.25,nu23=.36)
        check_props(dict(kind='shell'),1,t.section)
        item=t.draft['items'][0]
        item.update(mass=dict(kg=1.3,faces=[0,1]))
        raw=generate(t.draft,t.meshes)
        audit(raw,t.draft,t.meshes)
        for k,v in [(b'0.0013',b'1.3'),(b'7000,',b'7001,'),(b'VOLUME PROPORTIONAL',b'MASS PROPORTIONAL')]:
            self.assertIn(k,raw)
            with self.assertRaises(ValueError):audit(raw.replace(k,v),t.draft,t.meshes)
        for faces in [[1,1],[],[2]]:
            item['mass']['faces']=faces
            with self.assertRaises(ValueError):generate(t.draft,t.meshes)
        layer.update(nu23=3.)
        with self.assertRaises(ValueError):check_props(dict(kind='shell'),1,t.section)


    def test_support_screen(self):
        from assembly28 import support_screen
        parts=[dict(id=n,t=[0,0,0],axis=[0,0,1],angle=0) for n in ('First','Other')]
        meshes={x['id']:dict(kind='wire',nodes=[[4,0,0,0],[5,1,0,0]],mapping={'edge':[[4,5]]}) for x in parts}
        d=dict(items=parts,ties=[dict(slave=['First','edge',0])],
               couplings=[dict(region=['Other','edge',0],dofs=[1,6])])
        report=support_screen(d,meshes)
        self.assertEqual(report['First'],[dict(source='Tie 1',nodes=[4,5],dofs=list(range(1,7)))])
        self.assertEqual(report['Other'],[dict(source='RP 1',nodes=[4,5],dofs=[1,6])])
        d['couplings'][0]['region'][0]='Missing'
        with self.assertRaises((ValueError,KeyError)):
            support_screen(d,meshes)
