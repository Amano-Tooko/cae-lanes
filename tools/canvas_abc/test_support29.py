import unittest
from copy import deepcopy
import numpy as np
from test_six29 import six
from assembly28 import support_screen
from deck28 import generate
from static29 import digest
from study28 import facet_frame
from support29 import selection,preview


class Review29(unittest.TestCase):
    def test_oriented(self):
        for h in (-.12,0,.12):
            v=[[0,0,0],[1,0,0],[1,1,h],[0,1,h]]
            for row in (v,v[:3],v[::-1]):
                a,b=np.array(facet_frame(row,[1,0,0])).reshape(2,3)
                np.testing.assert_allclose(a,[1,0,0])
                self.assertGreater(np.cross(a,b)@np.cross(np.subtract(row[1],row[0]),np.subtract(row[2],row[0])),0)
        with self.assertRaises(ValueError):facet_frame(v,[0,-.12,1]/np.linalg.norm([0,-.12,1]))
        with self.assertRaises(ValueError):facet_frame([[0,0,0],[1,0,0],[1,1e-10,0]],[1,0,0])
        with self.assertRaises(ValueError):facet_frame([v[0],v[2],v[1],v[3]],[1,0,0])

    def test_conflicts(self):
        d,m=six()
        raw=generate(d,m)
        state=dict(draft=d,meshes=m,version='one',proof=digest(raw),supportScreen=support_screen(d,m))
        cfg=dict(regions=[['I25','all',0,[1,6]]],steps=[[9820,.1,.994987,0],[123,0,1,0]],modes=20,exclude=False)
        pick=selection(state,cfg['regions'])
        self.assertTrue(pick['blocked'])
        with self.assertRaises(ValueError):preview(state,raw,cfg,pick['stamp'])
        cfg['exclude']=True
        self.assertEqual(preview(state,raw,cfg,pick['stamp'])[1]['excluded'],6)
        with self.assertRaises(ValueError):preview(dict(state,version='two'),raw,cfg,pick['stamp'])
        with self.assertRaises(ValueError):preview(state,raw,dict(cfg,regions=[['I25','all',0,[2,6]]]),pick['stamp'])
        with self.assertRaises(ValueError):selection(state,cfg['regions']*2)
        other=deepcopy(state)
        other['meshes']['I25']['nodes'][0][1]+=.25
        with self.assertRaises(ValueError):preview(other,raw,cfg,pick['stamp'])
        with self.assertRaises(ValueError):preview(state,raw+b' ',cfg,pick['stamp'])
        for k in ('edge','face','point'):
            name=next(n for n,t in m.items() if t['mapping'].get(k))
            reg=[[name,k,0,[2,5]]]
            partial=selection(state,reg)
            self.assertEqual([r['dof'] for r in partial['rows']],[2,5])
            changed=deepcopy(state)
            old=changed['meshes'][name]['mapping'][k][0]
            old[0]=next(n[0] for n in m[name]['nodes'] if n[0] not in old)
            with self.assertRaises(ValueError):preview(changed,raw,dict(cfg,regions=reg,exclude=partial['blocked']),partial['stamp'])
        original=deepcopy(cfg['regions'])
        cfg['regions'].append(['I25','point',0,[3]])
        selection(state,cfg['regions'])
        cfg['regions'].pop()
        self.assertEqual(cfg['regions'],original)
        self.assertEqual(selection(state,original),pick)

    def test_reviewed_and_saved(self):
        import tempfile,review21,json
        from pathlib import Path
        from types import SimpleNamespace
        from native_review09 import key
        from support29 import reviewed,save_review
        import static29
        d,m=six()
        for panel in d['items'][::2]:
            panel['attrs'][1]=dict(plies=[dict(E1=135000,E2=9000,nu12=.28,G12=5000,G13=4500,G23=3300,density=1580,angle=45,thickness=.4)]*9,axis=[1,0,0])
        raw=generate(d,m)
        s=dict(draft=d,meshes=m,version='one',proof=digest(raw),supportScreen=support_screen(d,m),run=1)
        cfg=dict(regions=[['I25','all',0,[1,6]]],steps=[[9820,.1,.994987,0],[123,0,1,0]],modes=20,exclude=True)
        pick=selection(s,cfg['regions'])
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            root=p/'1'/'diagnostic-001'
            root.parent.mkdir()
            (root.parent/'Assembly.inp').write_bytes(raw)
            a=save_review(root,s,raw,cfg,pick['stamp'])
            self.assertFalse(a['eligible'])
            with self.assertRaises(ValueError):save_review(root,s,raw,cfg,pick['stamp'])
            doc=(root/'Diagnostic.inp').read_bytes()
            rec=s['diagnosticCopy']=dict(static29.inspect_review(doc,raw,s,cfg),sequence=1)
            space=SimpleNamespace(folder=lambda owner:p,current=lambda owner:(s,None))
            review21.handle(space,'A',dict(action='requestReview',version=s['version'],mesh=s['proof'],record=key(rec),input=rec['proof']))
            out=reviewed(space,key('A'))
            self.assertEqual(out['selection'],pick)
            json.dumps(out,allow_nan=False)
            with self.assertRaises(ValueError):reviewed(space,key('B'))
            (root/'review21'/'Review.inp').write_bytes(b'bad')
            with self.assertRaises(ValueError):reviewed(space,key('A'))
