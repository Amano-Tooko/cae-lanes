"""Offline multi-instance export and fail-closed regressions."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from test_deck28 import sample
from native_review09 import key
from sol101 import digest
import deck28
import static29


class Mixed(unittest.TestCase):
    def setUp(self):
        d,m=sample()
        d['couplings'][0]['dofs']=list(range(1,7))
        p=d['items'][0]
        p['mass']=dict(kg=.003,faces=[0,1])
        a=dict(E1=10000,E2=7000,nu12=.3,G12=3000,G13=2400,G23=2500,
               density=1700,thickness=.4,angle=30)
        p['attrs'][1]=dict(axis=[1,0,0],plies=[a,dict(a,angle=-45)],discrete=dict(face=1))
        m[p['id']]['frames']={'9':[0,1,0,-1,0,0]}
        self.raw=deck28.generate(d,m)
        self.state=dict(draft=d,meshes=m,version=key(d),proof=digest(self.raw),readOnlyStudy=True)
        self.s=dict(instance='I43',edge=0,rp=1,forces=[[0,1,0],[2,0,0]],modes=3)

    def test_reopen(self):
        t=self.state
        with TemporaryDirectory() as tmp:
            w=Path(tmp)
            (w/'Assembly.inp').write_bytes(self.raw)
            q=dict(base=t['version'],proof=t['proof'],previous=key({}),settings=self.s)
            def export(**change):
                static29.export(w,t,dict(q,**change),'mixed','Mixed.inp',
                                static29.mixed_input,static29.inspect_mixed)
            export()
            static29.restore_copy(w,t,'mixed','Mixed.inp',static29.inspect_mixed)
            self.assertFalse(t['mixedCopy']['eligible'])
            self.assertFalse(static29.supported(t))
            self.assertNotIn('staticCopy',t)
            for changes in [{},dict(previous=key(t['mixedCopy']),base='old'),
                            dict(previous=key(t['mixedCopy']),proof='old')]:
                with self.assertRaises(ValueError):
                    export(**changes)
            self.assertFalse((w/'mixed-002').exists())

    def test_mutations(self):
        data=static29.mixed_input(self.raw,self.state,self.s)
        for source,target in [(b'1, 3, 4, 6',b'1, 3, 5, 6'),(b'RP1, 2',b'RP2, 2'),
                              (b'SUPPORT, 1, 6',b'SUPPORT, 1, 3'),(b'AXI43R1',b'AXI43R2'),
                              (b'EXTRAMASS',b'FAKE'),(b'BOND1',b'BOND2')]:
            self.assertIn(source,data)
            with self.assertRaises(ValueError):
                static29.inspect_mixed(data.replace(source,target),self.raw,self.state,self.s)

    def test_reject(self):
        for change in [dict(edge=2),dict(edge=1),dict(instance='I8'),dict(edge=-1),dict(rp=0),
                       dict(modes=21),dict(modes=True),dict(forces=[[0,0,0],[1,0,0]]),
                       dict(forces=[[0,0,1]]),dict(filename='x')]:
            with self.assertRaises(ValueError):
                static29.mixed_input(self.raw,self.state,dict(self.s,**change))
        self.state['draft']['couplings'][0]['dofs']=[1,2,3]
        self.assertFalse(static29.mixed(self.state))
