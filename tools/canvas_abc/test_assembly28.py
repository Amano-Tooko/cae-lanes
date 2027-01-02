"""Synthetic validation only, no Abaqus imports."""
import unittest
from copy import deepcopy
from assembly28 import validate


class Validation(unittest.TestCase):
    def setUp(self):
        self.parts={'a':dict(kind='shell',faces=[{}],edges=[[0,1],[1,2],[2,0]],
                             samples=[[[0,0,0],[40,0,0]],[[40,0,0],[0,20,0]],[[0,20,0],[0,0,0]]]),
                    'b':dict(kind='wire',faces=[],edges=[[0,1]],samples=[[[0,0,0],[40,0,0]]])}
        m=dict(E=70000,density=2700,nu=.3)
        a=dict(id='I81',source='a',axis=[0,1,0],angle=0,t=[0,0,0],size=6,
               attrs=[dict(thickness=1,**m)],local=[],hidden=True)
        b=dict(a,id='I82',source='b',attrs=[dict(radius=2,axis=[0,0,1],**m)])
        self.draft=dict(items=[a,b],ties=[dict(master=['I81','face',0],slave=['I82','edge',0])],
                        couplings=[dict(region=['I81','edge',2],rp=[3,4,5],dofs=[1,3,6])])

    def test_valid(self):
        for action in ('save','layout','mesh'):
            validate(self.parts,self.draft,action)

    def test_missing(self):
        d=deepcopy(self.draft)
        d['items'][1]['attrs']=[None]
        validate(self.parts,d,'save')
        with self.assertRaises(ValueError):
            validate(self.parts,d,'layout')
        d=deepcopy(self.draft)
        d['ties']=[]
        validate(self.parts,d,'layout')
        with self.assertRaises(ValueError):
            validate(self.parts,d,'mesh')

    def test_invalid(self):
        for change in [dict(source='x'),dict(angle=True),dict(t=[1,2]),dict(size=.001),
                       dict(local=[dict(edge=3,size=2)]),dict(local=[dict(edge=0,size=1)]*2),
                       dict(hidden=0),dict(axis=[0,0,0]),dict(id='I82'),dict(attrs=[]),
                       dict(attrs=[dict(plies=[])]),dict(script='fake')]:
            d=deepcopy(self.draft)
            d['items'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate(self.parts,d,'mesh')

    def test_conflict(self):
        for change in [dict(region=['I82','edge',0]),dict(region=['I81','edge',3]),
                       dict(dofs=[0]),dict(dofs=[1,1]),dict(dofs=[7]),dict(rp=[0,0])]:
            d=deepcopy(self.draft)
            d['couplings'][0].update(change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate(self.parts,d,'mesh')
        for name in ('ties','couplings'):
            d=deepcopy(self.draft)
            d[name]*=2
            with self.assertRaises(ValueError):
                validate(self.parts,d,'mesh')

    def test_device_reopen_and_stale(self):
        import tempfile
        from pathlib import Path
        from assembly28 import Workspace, WORKER, fingerprint, write, key, digest
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            ids=[]
            for name,geo in self.parts.items():
                data=name.encode()
                path=root/'geometry28'/'parts'/digest(data)
                path.mkdir(parents=True)
                (path/'original.cae').write_bytes(data)
                record=dict(geo=geo,worker=fingerprint(WORKER),format='cae',label=name,source=digest(data))
                ids.append(key(record))
                write(path/'geometry.json',geo)
                write(path/'registered.json',record)
            ws=Workspace(root)
            for item,src in zip(self.draft['items'],ids):
                item['source']=src
            initial=ws.page('first',{})
            q=dict(base=initial['version'],draft=self.draft,action='save')
            saved=ws.page('first',q)
            self.assertEqual(saved,Workspace(root).page('first',{}))
            self.assertEqual(ws.page('second',{})['run'],0)
            self.assertIn('error',ws.page('second',q))
            self.assertIn('error',ws.page('first',q))
            request=dict(q,base=saved['version'],action='mesh')
            pending=ws.page('first',request)
            self.assertTrue(pending['pending'])
            self.assertEqual(ws.page('first',request),pending)
            self.assertIn('error',ws.page('first',dict(request,action='save')))
            record,_=next(ws.pending())
            with self.assertRaises(ValueError):
                ws.execute(None,record,'obsolete')
            (path/'original.cae').write_bytes(b'changed')
            self.assertIn('error',ws.page('first',{}))
