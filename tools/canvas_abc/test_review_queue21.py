from pathlib import Path
import json
import unittest
from types import SimpleNamespace
import tempfile
import review21
import review_fields21 as rf
from native_review09 import key
from test_six29 import six
from assembly28 import support_screen
import deck28
import static29

class ReviewQueue(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.p=Path(t.name)
        root=self.p/'1/diagnostic-001'
        root.mkdir(parents=True)
        d,m=six()
        raw=deck28.generate(d,m)
        s=dict(draft=d,meshes=m,version='one',proof=rf.digest(raw),supportScreen=support_screen(d,m),run=1)
        opts=dict(steps=[[9810,0,0,1],[9820,1,0,0]],regions=[['I25','all',0,[1,2,3]]],modes=20,exclude=True)
        data=static29.review_input(raw,s,opts)
        (root/'Diagnostic.inp').write_bytes(data)
        rec=s['diagnosticCopy']=dict(static29.inspect_review(data,raw,s,opts),sequence=1)
        self.space=SimpleNamespace(folder=lambda owner:self.p,current=lambda owner:(s,None))
        self.q=dict(action='requestReview',version='one',mesh=s['proof'],record=key(rec),input=rec['proof'])
        self.s=s

    def test_locked(self):
        for k in ('version','mesh','record','input'):
            with self.assertRaises(ValueError): review21.handle(self.space,'A',dict(self.q,**{k:'new'}))
        ready=review21.handle(self.space,'A',self.q)
        self.assertFalse(ready['review21']['report']['eligible'])
        with self.assertRaises(ValueError): review21.handle(self.space,'A',self.q)
        with self.assertRaises(ValueError): review21.checked(self.space,key('B'),self.s)
        self.s['version']='new'
        with self.assertRaises(ValueError): review21.checked(self.space,key('A'),self.s)

    def test_changed_file(self):
        review21.handle(self.space,'A',self.q)
        next(self.p.rglob('Review.inp')).write_bytes(b'x')
        with self.assertRaises(ValueError): review21.checked(self.space,key('A'),self.s)

    def test_corrupt_chunk(self):
        data=b'[]'
        (self.p/'a').write_bytes(data)
        raw=json.dumps(dict(fields={'S':[['a',1,rf.digest(b'[{1}]')]]},binding='owner')).encode()
        (self.p/'index.json').write_bytes(raw)
        with self.assertRaises(ValueError):rf.retrieve(self.p,'owner',rf.digest(raw),'S',0)
        with self.assertRaises(ValueError):rf.retrieve(self.p,'owner','wrong','S',0)
