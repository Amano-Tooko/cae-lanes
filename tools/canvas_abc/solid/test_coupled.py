"""Small synthetic fixtures only. No private STEP, licence, or solver needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from solid import coupled as c


class Coupling(unittest.TestCase):
    def setUp(self):
        self.p=dict(type='coupled-v1',key='registered',fix=[1,2],move=[3,4],
                    delta=.03,rp=[10,0,0],axis=0,E=1000,nu=.3,nonlinear=True,
                    holes=True,grip=True,size=2)
        self.model=dict(key='registered',center=[5,0,0],mm=[10,2,2],
                        faces={str(i):{} for i in range(1,5)},sizes=[2])
        self.q=dict(X=np.zeros((10,3)),T=np.arange(10).reshape(1,10),
                    lo=np.arange(3),hi=np.arange(3,6),quality=np.array([.4]),minJac=.4)
        self.q['X'][3:6,0]=10

    def test_input(self):
        c.check(self.p,self.model)
        for patch in (dict(source='path'),dict(fix=[1,1]),dict(move=[2,3]),dict(move=[]),
                      dict(rp=[1,None,3]),dict(axis=True),dict(delta=0),dict(delta=1),
                      dict(fix=[True]),dict(key='old'),dict(size=.001),dict(nonlinear=1),
                      dict(E=float('nan')),dict(nu=.5),dict(fix=[5])):
            with self.assertRaises(ValueError):c.check(dict(self.p,**patch),self.model)

    def test_deck(self):
        lines=list(c.deck(self.p,self.q))
        self.assertIn('*RIGID BODY,NSET=MOVE,REF NODE=11,ROT NODE=12',lines)
        self.assertIn('HOLD,1,3',lines)
        self.assertIn('11,1,1,0.03',lines)
        self.assertIn('*STEP,NLGEOM,INC=30',lines)
        lines=list(c.deck(dict(self.p,axis=2,delta=-.1,nonlinear=False),self.q))
        self.assertIn('11,3,3,-0.1',lines)
        self.assertIn('*STEP',lines)
        self.assertFalse(any('NLGEOM' in x for x in lines))

    def test_recheck(self):
        raw=['forces for set HOLD and time 1','1 -1 0 0','2 -1 0 0','3 -1 0 0',
             'forces for set MOVE and time 1','4 1 0 0','5 1 0 0','6 1 0 0',
             'displacements for set REF and time 1','11 .03 0 0',
             'forces for set REF and time 1','11 3 0 0','displacements for set ROT and time 1',
             '12 0 0 0','displacements for set SOLIDN and time 1',
             *[f'{i} {".03" if 4<=i<=6 else "0"} 0 0' for i in range(1,11)],
             'stresses for set VOL and time 1',*[f'1 {i} {i} 0 0 0 0 0' for i in range(1,5)]]
        with TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'solver.log').write_text('Job finished')
            def check(lines):
                (root/'solid.dat').write_text('\n'.join(lines))
                return c.verify(root,self.q,self.p)
            a=c.surface(self.q,*check(raw),self.p)
            self.assertEqual(a['S'],[2.5,2.5,4.])
            self.assertEqual(len(a['owner']),16)
            self.assertEqual(a['stats']['peakIP'],4)
            for i,x in [(2,'2 0 0 0'),(9,'11 .02 0 0'),(11,'11 4 0 0'),
                        (15,'1 1 0 0'),(18,'4 .01 0 0'),(20,'6 nan 0 0'),
                        (-1,''),(-1,'1 3 4 0 0 0 0 0'),(-5,'stresses for set VOL and time .1')]:
                bad=raw.copy();bad[i]=x
                with self.assertRaises(ValueError):check(bad)


if __name__=='__main__':
    unittest.main()
