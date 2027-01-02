"""Read-only result transfer. Synthetic fixtures only, no approval or solver."""
import base64
import gzip
import json
import os
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from native_axial import NativeDesk, warning_groups
from sol101 import FIELDS, digest


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name)
        self.d=d=NativeDesk.__new__(NativeDesk)
        d.root=root
        d.prep=None
        d.lock=threading.RLock()
        d.station=SimpleNamespace(devices={'alpha','beta'})
        folder=self.folder=root/('c'*32)
        folder.mkdir()
        j=self.job=dict(projectId='rib-panel',revision=5,requestId='a'*32,engine='abaqus',
                        caseId='study',digest='d'*64,owner='alpha',jobId=folder.name,
                        proof='b'*64,summary=dict(registered=True,inp='b'*64,warnings=2),
                        state='completed',artifacts='complete',exitCode=0,verdict='failed')
        self.raw=bytes(range(256))*1100
        (folder/'u0.bin').write_bytes(self.raw)
        (folder/'axial.dat').write_bytes(b' ***WARNING: OVERCONSTRAINT CHECKS: private name\n'
                                         b' ***WARNING: SOMETHING PRIVATE\n')
        view=dict(registered=True,staticCount=1,modes=[],hashes=[digest(self.raw)]*2,
                  inp=j['proof'],sourceJob=j['jobId'])
        self.preview=json.dumps(view).encode()
        (folder/'preview.json').write_bytes(self.preview)
        j['fieldHash']=digest(self.preview)
        j['stamps']={f.name:f.stat().st_mtime_ns for f in folder.iterdir()}
        d.cases=[{k:j[k] for k in FIELDS}]
        d.jobs={j['jobId']:j}
        self.q=dict(d.cases[0],requestId=j['requestId'],op='field',chunk=0,part=0,
                    snapshot=j['fieldHash'],codec='gzip',probe=False)

    def get(self,owner='alpha',**kw):
        return self.d.handle(owner,dict(self.q,**kw))

    def test_identity_codec_and_field(self):
        get=dict(self.d.cases[0],op='get',requestId=self.job['requestId'])
        brief=self.d.handle('alpha',get)
        self.assertEqual(brief['snapshotV1'],self.job['fieldHash'])
        self.assertEqual(brief['verdict'],'failed')
        self.assertEqual(brief['warningGroups'],dict(constraint=1,other=1))
        self.assertNotIn('PRIVATE',json.dumps(brief))
        self.assertIsNone(warning_groups(self.folder,3))
        self.assertEqual(gzip.decompress(base64.b64decode(self.get()['payload'])),self.preview)
        self.assertEqual(base64.b64decode(self.get(codec='raw')['payload']),self.preview)
        chunks=[self.get(part=1,chunk=i) for i in range(self.get(part=1)['total'])]
        self.assertTrue(all(len(json.dumps(c))<150000 for c in chunks))
        self.assertEqual(b''.join(base64.b64decode(c['payload']) for c in chunks),self.raw)
        self.assertEqual(self.get(part=1,probe=True)['payload'],'')
        self.assertEqual(self.get(part=1,probe=True)['checksum'],digest(self.raw))
        # A pre-upgrade client can still use the compact JSON protocol.
        old={k:v for k,v in self.q.items() if k not in ('snapshot','codec','probe')}
        self.assertEqual(json.loads(base64.b64decode(self.d.handle('alpha',old)['payload'])),json.loads(self.preview))

    def test_no_cache_authority(self):
        self.get()
        for kw in [dict(owner='beta'),dict(snapshot='c'*64),dict(revision=4),dict(probe=1),
                   dict(digest='e'*64),dict(requestId='f'*32),dict(part=3),dict(part=-1),
                   dict(codec='other'),dict(probe=True,chunk=1),dict(chunk=8),dict(path='unknown')]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                self.get(**kw)
        self.d.station.devices.remove('alpha')
        with self.assertRaises(ValueError):
            self.get(probe=True)

    def test_changed_bytes_even_if_stamp_restored(self):
        self.get(part=1)
        path=self.folder/'u0.bin'
        stamp=path.stat().st_mtime_ns
        path.write_bytes(b'!'*len(self.raw))
        os.utime(path,ns=(stamp,stamp))
        with self.assertRaisesRegex(ValueError,'changed'):
            self.get(part=1,probe=True)

    def test_no_field_for_exit_zero_fatal(self):
        self.job.update(state='failed',reason='fatal',artifacts='invalid',summary=None)
        with self.assertRaises(ValueError):
            self.get()


if __name__=='__main__':
    unittest.main()
