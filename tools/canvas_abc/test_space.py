import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from orbit_geometry import generate,sample,candidate
from general_copy import assess
from general import Project


class Gravity(unittest.TestCase):
    def test_properties(self):
        d=dict(skin=1.1,brace=1.65,root='support',seed=2)
        buf,v,r=candidate(sample(),d)
        self.assertTrue(r['eligible'],r)
        self.assertEqual(v['info']['counts'],[96,80])
        self.assertAlmostEqual(v['series']['position'][2],90)
        self.assertAlmostEqual(v['series']['mass'],.00014988449,places=10)
        self.assertEqual(len(v['series']['pairs']),16)
        for a,b in [(b'Truss',b'Longeron'),(b'Probe',b'UpperSensor'),(b'Cap',b'Payload'),(b'501',b'801')]:
            self.assertTrue(assess(buf.replace(a,b),{})[2]['eligible'])
        self.assertEqual(assess(generate(sample()),{})[2]['overlap'],8)
        self.assertFalse(assess(generate(sample()),{})[2]['eligible'])
        self.assertTrue(assess(buf.replace(b'adjust=no',b'adjust=yes'),{})[2]['eligible'])

    def test_topology(self):
        src=sample().replace(b'"sectors":8',b'"sectors":12')
        for n in (1,2,3):
            s=generate(src,n,'support')
            _,v,r=assess(s,{})
            self.assertTrue(r['eligible'])
            self.assertEqual(len(v['series']['pairs']),24)
            self.assertEqual(v['info']['counts'][0],12*(4*n+4))

    def test_refusal(self):
        raw=generate(sample(),1,'support')
        for a,b in [('FaceLow,SideBase','FaceLow,SideCap'),('FaceHigh,SideCap','FaceLow,SideBase'),
                    ('ref node=Probe','ref node=Mount'),('1,6','1,5'),('0,0,1,90','0,0,1,17'),
                    ('*Heading','*Include, input=model'),('GRAV','P'),('9810.','-1'),
                    ('4,4,.35,.35,.35,.35','4,4,.5,.5,.5,.5'),('120000.','-1.'),
                    ('3,Film','3,None'),('1,0,0\n*Beam','0,0,1\n*Beam'),
                    ('0.22','5.'),('20,\n','21,\n'),('directions=YES','directions=NO')]:
            with self.subTest(s=a):
                changed=raw.replace(a.encode(),b.encode())
                self.assertNotEqual(changed,raw)
                try:r=assess(changed,{})[2]
                except (ValueError,KeyError):continue
                self.assertFalse(r['eligible'])

    def test_geometry_binding(self):
        with TemporaryDirectory() as tmp:
            f=Path(tmp)/'Orbit.orbit'
            f.write_bytes(sample())
            desk=SimpleNamespace(engines={'abaqus':Path('abq2022.bat')},jobs={})
            p=Project(desk,Path(tmp))
            s=dict(source=p.draft['decks'][0]['id'],edits=dict(seed=2,skin=1.1,brace=1.65,root='support'))
            self.assertTrue(p.page('qa',dict(op='preflight',geometry=p.geometry,settings=s))['eligible'])
            v=p.page('qa',dict(op='survey',geometry=p.geometry,source=s))
            self.assertIn('orbit',v['info'])
            for x in [dict(root='unknown'),dict(seed=8),dict(path='elsewhere'),dict(skin=True)]:
                with self.assertRaises(ValueError):p.candidate(dict(s,edits=dict(s['edits'],**x)))
            f.write_bytes(sample()+b' ')
            with self.assertRaises(ValueError):p.candidate(s)


    def test_triangular_mesh_and_renumbered_elements(self):
        raw=generate(sample().replace(b'"sectors":8',b'"sectors":12'),1,'support').decode()
        header,rest=raw.split('*Element, type=S4R, elset=Panels\n')
        rows,rest=rest.split('*Distribution,')
        triangles=[]
        for row in rows.splitlines():
            e,i,j,k,l=map(int,row.split(','))
            triangles.extend(['%d,%d,%d,%d'%(1000+e,i,j,k),'%d,%d,%d,%d'%(2000+e,k,l,i)])
        header2,tail=rest.split('*Orientation,')
        h,default,*dirs=header2.splitlines()
        data=[h,default]
        for d in dirs:
            key,v=d.split(',',1)
            data.extend([str(int(key)+offset)+','+v for offset in (1000,2000)])
        body=header+'*Element, type=S3, elset=Panels\n'+'\n'.join(triangles)+'\n*Distribution,'+'\n'.join(data)+'\n*Orientation,'+tail
        _,v,r=assess(body.encode(),{})
        self.assertTrue(r['eligible'],r)
        self.assertEqual(v['info']['counts'],[96,120])
        self.assertAlmostEqual(v['series']['mass'],assess(raw.encode(),{})[1]['series']['mass'],places=12)
