"""Offline static authoring checks. No analysis jobs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import static29 as api
from test_deck28 import sample
from sol101 import digest
from native_review09 import key


class Static(unittest.TestCase):
    def setUp(self):
        d,m=sample()
        d.update(items=d['items'][:1],ties=[],couplings=[])
        m['I43']['frames']={'4':[1,0,0,0,1,0],'9':[0,1,0,-1,0,0]}
        self.raw=b'*Assembly, name=A\n*Instance, name=I43, part=P\n*End Instance\n*End Assembly\n'
        self.state=dict(draft=d,meshes=m,proof=digest(self.raw),version=key(d),readOnlyStudy=True)
        self.settings=dict(step='Bend_2',edge=0,point=3,force=[0,10,-2],strain=True)
        self.req=dict(settings=self.settings,proof=digest(self.raw),base=key(d),previous=key({}))

    def test_invalid_settings(self):
        for change in [dict(edge=-1),dict(edge=True),dict(point=1),dict(point=4),
                       dict(step='xx\n*Step'),dict(strain=1),dict(force=[0]*3),
                       dict(force=[0,float('inf'),0]),dict(path='input.inp')]:
            with self.assertRaises(ValueError):
                api.generate(self.raw,self.state,dict(self.settings,**change))

    def test_drift(self):
        data=api.generate(self.raw,self.state,self.settings)
        for old,new in [(b'2, 7',b'2, 8'),(b'TIP, 2',b'TIP, 1'),(b'S, E',b'S'),(b'part=P',b'part=Q')]:
            with self.assertRaises(ValueError):
                api.inspect(data.replace(old,new),self.raw,self.state,self.settings)

    def test_stale_and_reopen(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/'Assembly.inp').write_bytes(self.raw)
            for name in ('base','proof','previous'):
                with self.assertRaises(ValueError):
                    api.export(path,self.state,dict(self.req,**{name:key(2)}))
            api.export(path,self.state,self.req)
            api.restore(path,self.state)
            self.assertFalse(self.state['staticCopy']['eligible'])
            with self.assertRaises(ValueError):
                api.export(path,self.state,self.req)
            with self.assertRaises(ValueError):
                api.restore(path,dict(self.state,version=key(3)))
            self.state['meshes']['I43']['mapping']['edge'][0]=[3,7]
            with self.assertRaises(ValueError):
                api.restore(path,self.state)

    def test_unsupported_and_repeated(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)
            (path/'Assembly.inp').write_bytes(self.raw)
            api.export(path,self.state,self.req)
            api.restore(path,self.state)
            req=dict(self.req,previous=key(self.state['staticCopy']))
            with self.assertRaisesRegex(ValueError,'unchanged'):
                api.export(path,self.state,req)
            second=dict(req,settings=dict(self.settings,strain=False,force=[1,0,0]))
            api.export(path,self.state,second)
            api.restore(path,self.state)
            self.assertEqual(self.state['staticCopy']['sequence'],2)
            self.assertFalse(self.state['staticCopy']['eligible'])
            self.assertEqual(len(list(path.glob('*/Static.inp'))),2)
            self.state['draft']['ties'].append({})
            self.assertFalse(api.supported(self.state))
            with self.assertRaises(ValueError):
                api.generate(self.raw,self.state,self.settings)
