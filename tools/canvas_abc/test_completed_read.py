"""Completed-read cache must never turn a new approval into a cache hit."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock

from native_axial import NativeDesk


class CompletedRead(TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.file=self.root/'input'
        self.file.write_bytes(b'aaa')
        desk=self.desk=object.__new__(NativeDesk)
        db=SimpleNamespace(verify=Mock(),folder=lambda owner:self.root,
                           parts={},placements=None,catalog='catalog')
        desk.prep=SimpleNamespace(multi=db,geometry='geometry')
        desk._rebuild_digest=Mock(return_value='expected')
        self.job=dict(projectId='rib-panel',caseId='mixed',revision=5,settings={'review28':'study'},
                      state='completed',artifacts='complete',phase='done',digest='expected',
                      owner='one',jobId='job',proof='proof')
        self.assertEqual(desk.input_digest(self.job),'expected')
        self.assertEqual(desk.input_digest(self.job),'expected')
        desk._rebuild_digest.assert_called_once()
        desk._rebuild_digest.return_value=None

    def test_same_length_timestamp_change(self):
        s=self.file.stat()
        self.file.write_bytes(b'bbb')
        os.utime(self.file,ns=(s.st_atime_ns,s.st_mtime_ns))
        self.assertIsNone(self.desk.input_digest(self.job))

    def test_revision_directory(self):
        (self.root/'2').mkdir()
        self.assertIsNone(self.desk.input_digest(self.job))

    def test_identity_and_lifecycle(self):
        for change in [dict(owner='two'),dict(jobId='different'),dict(proof='changed'),
                       dict(state='approval'),dict(state='running'),dict(phase='recovered'),
                       dict(settings={'review28':'new'}),dict(artifacts='invalid')]:
            self.assertIsNone(self.desk.input_digest(dict(self.job,**change)))

    def test_unstable_snapshot(self):
        self.desk._verified_review=None
        def change(j):
            self.file.write_bytes(b'bbb')
            return 'expected'
        self.desk._rebuild_digest.side_effect=change
        with self.assertRaises(ValueError):
            self.desk.input_digest(self.job)
        self.assertIsNone(self.desk._verified_review)

    def prime(self):
        from general import token
        job=dict(self.job,geometry='geometry',review={'settings':{}},requestId='request',exitCode=0,
                 hashes={'axial.inp':'proof'},digest=token('geometry',self.job['settings']))
        self.desk._rebuild_digest.return_value=job['digest']
        for _ in range(2):
            self.desk.input_digest(dict(job,state='approval'))
        self.assertEqual(self.desk._rebuild_digest.call_count,3)
        self.desk._rebuild_digest.return_value=None
        return job

    def test_verified_inputs_only_match_exact_completed_job(self):
        job=self.prime()
        for change in [dict(owner='other'),dict(requestId='another'),dict(exitCode=1),
                       dict(review={'settings':{'load':3}}),dict(hashes={'axial.inp':'wrong'}),
                       dict(state='running'),dict(jobId='two')]:
            self.assertIsNone(self.desk.input_digest(dict(job,**change)))
        self.assertEqual(self.desk.input_digest(job),job['digest'])
        self.assertIsNone(self.desk._verified_inputs)
        self.assertIsNone(self.desk.input_digest(dict(job,state='approval')))

    def test_modified_input_after_review(self):
        job=self.prime()
        self.file.write_bytes(b'aba')
        self.assertIsNone(self.desk.input_digest(job))
