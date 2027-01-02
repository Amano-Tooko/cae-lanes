import json
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from mixed_atlas import serve, Atlas
from mixed_pages import encode
from sol101 import digest
from test_mixed_pages import fixture


class AtlasTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        d,j=fixture(257)
        d['steps'][0]['fields'].update(RF=d['steps'][0]['fields']['U'],RM=d['steps'][0]['fields']['U'])
        folder=root/j['jobId']
        folder.mkdir()
        path=folder/'preview.json'
        path.write_bytes(encode(d).encode())
        h=digest(path.read_bytes())
        j.update(fieldHash=h,hashes={path.name:h},stamps={path.name:path.stat().st_mtime_ns},owner='phone',
                 revision=5,projectId='rib-panel',caseId='mixed',phase='done',exitCode=0,state='completed',artifacts='complete')
        self.job=j
        self.path=path
        self.desk=SimpleNamespace(jobs={j['jobId']:j},root=root,station=SimpleNamespace(devices={'phone'}),
            matches=lambda j:True,check_output=Mock(),input_digest=lambda j:j['digest'])
        self.q=dict(view='0/U/1',pageIndex=0,previous='',mixedHash=h,op='field',
                    **{k:j[k] for k in ('jobId','proof','projectId','revision','caseId','requestId','digest')})

    def fetch(self,**kw):
        return serve(self.desk,'phone',dict(self.q,**kw))

    def test_mesh_roundtrip_multiple_blocks(self):
        import base64,gzip,random
        r=random.Random(341)
        data=[[i,r.random(),r.random(),r.random()] for i in range(18000)]
        self.fetch()
        store=self.desk._field_store
        store.put('mesh',data,'')
        manifest,stamp,parts=store.records['mesh']
        self.assertGreater(len(parts),1)
        chunks=[]
        for i,h in enumerate(json.loads(manifest)[-1]):
            row=store.fetch('mesh',i,stamp if i else '')
            chunk=base64.b64decode(row['payload'])
            self.assertEqual(digest(chunk),h)
            chunks.append(chunk)
        self.assertEqual(gzip.decompress(b''.join(chunks)),encode(data).encode())
        with self.assertRaises(ValueError):
            store.fetch('mesh',1,'wrong')

    def test_revoked(self):
        self.fetch()
        self.desk.station.devices.clear()
        with self.assertRaises(ValueError):self.fetch()

    def test_scope(self):
        for key in ('jobId','requestId','digest','proof','mixedHash','revision','caseId','view','extra'):
            with self.assertRaises(ValueError):self.fetch(**{key:'other'})
        self.job['owner']='other'
        with self.assertRaises(ValueError):self.fetch()

    def test_cache(self):
        self.fetch()
        self.q['selector']=self.q.pop('view')
        h=self.fetch()['manifestHash']
        r=self.fetch(previous=h,pageIndex=1)
        self.assertEqual(json.loads(r['rows']),[['I1',257,-5.14]])
        self.desk.check_output.assert_called_once()
        with self.assertRaises(ValueError):self.fetch(previous=h,pageIndex=1,selector='0/U/0')
        self.path.write_bytes(b'changed')
        with self.assertRaises(ValueError):self.fetch(previous=h,pageIndex=1)

    def test_corrupt(self):
        self.fetch()
        s=self.desk._field_store
        self.addCleanup(s.temp.cleanup)
        s.records['0/U/1'][2][0].write_bytes(b'wrong')
        with self.assertRaises(ValueError):self.fetch()
        s.tables['0/U/1'][0].write_bytes(b'wrong')
        with self.assertRaises(ValueError):s.table('0/U/1',0,'')

    def tearDown(self):
        if hasattr(self.desk,'_field_store'):
            self.desk._field_store.temp.cleanup()
