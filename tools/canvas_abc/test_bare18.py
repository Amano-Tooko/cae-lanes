"""No license, APK, private data or service required."""
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import errno
import json
import multiprocessing
import os
import tempfile
import threading
from pathlib import Path
import unittest
from unittest.mock import patch
import native_review09
from bare18 import Parts,generate,key,read,write,code,_selection_lock


class CornerTest(unittest.TestCase):
    def test_centre_screen(self):
        from quality18 import screen
        def case(x):
            return dict(name='wall', xyz=[[0,0,0],[1,0,0],[1+x,1,0],[x,1,0]],
                        faces=[[79,1,[0,1,2,3]],[100,1,[0,1]]])
        results=screen(dict(objects=[case(0),case(1),case(2)]))
        self.assertEqual(results['checked'],3)
        entry,=results['issues']
        self.assertEqual((entry['element'],entry['instance']),(79,'wall'))
        self.assertAlmostEqual(entry['acuteDegrees'],26.565051177)
        with self.assertRaises(ValueError):
            screen(dict(objects=[case(float('nan'))]))


def _parts(folder):
    # Independent station objects sharing only a disposable filesystem.
    p=Parts.__new__(Parts)
    p.library=Path(folder)
    p.root=p.library/'bare18'
    p.rev='model-revision'
    p.check=lambda:None
    p.inv=dict(counts=[[0,0],[0,0]],parts=[
        dict(edges=1,faces=0,seed=10,sections=['rail'],layups=[]),
        dict(edges=4,faces=1,seed=5,sections=[],layups=['carbon'])],
        instances=[dict(part=n,curves=[]) for n in [1,0,1]])
    return p


def _compete(folder, owner, q):
    try:
        return _parts(folder).page(owner,q)
    except ValueError as e:
        return str(e)


class PartsTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=p=_parts(tmp.name)
        p.root.mkdir()
        self.dev='bindingA'
        self.initial=dict(native=p.rev,queue=False,edits={})
        self.page=p.page(self.dev,self.initial)

    def step(self,op):
        self.page=self.p.page(self.dev,dict(native=self.p.rev,cursor=self.page['cursor'],step=op))

    def complete(self):
        for op in ['parts']*2+['instances']*3+['assign']*2+['generate']:
            self.step(op)

    def test_zero_inventory_reopen_and_single_request(self):
        self.complete()
        self.assertTrue(self.page['pending'])
        self.assertEqual(self.p.page(self.dev,self.initial),self.page)
        self.assertEqual(self.page['counts'],[[0,0],[0,0]])
        first=key(self.p.request())
        self.step('generate')
        self.assertEqual(key(self.p.request()),first)
        self.assertFalse((self.p.library/'native09').exists())

    def test_other_device_rejected(self):
        with self.assertRaises(ValueError):self.p.page('bindingB',self.initial)

    def test_processes_share_cursor_and_one_local_request(self):
        # Both processes must re-read under the same lock, even on separate instances.
        folder=self.p.library
        with ProcessPoolExecutor(2, mp_context=multiprocessing.get_context('spawn')) as pool:
            def compete(op):
                msg=dict(native=self.p.rev,cursor=self.page['cursor'],step=op)
                with _selection_lock(self.p.root):
                    pending=[pool.submit(_compete,folder,self.dev,msg) for _ in range(2)]
                return [p.result(timeout=30) for p in pending]
            for op in ['parts']*2+['instances']*3+['assign']*2:
                results=compete(op)
                self.assertEqual(results.count('stale selection'),1,results)
                self.page=_parts(folder).page(self.dev,self.initial)
                self.assertIn(self.page,results)
            both=compete('generate')
            self.assertEqual(both,[dict(self.page,pending=True)]*2)
            request=self.p.root/'request.json'
            before=request.stat()
            self.assertEqual(compete('generate'),both)
            self.assertTrue(before.st_ino and os.path.samestat(before,request.stat()))
            self.assertEqual(read(request),self.p.request())
            self.assertEqual(read(request),read(self.p.root/'selection.json'))
            self.assertFalse((folder/'native09').exists())

    def test_locked_selection_and_cross_device(self):
        path=self.p.root/'selection.json'
        original=path.read_bytes()
        with _selection_lock(self.p.root):
            with self.assertRaises(TimeoutError):
                with _selection_lock(self.p.root,timeout=.035):
                    self.fail('concurrent lock acquired')
        q=dict(native=self.p.rev,cursor=self.page['cursor'],step='parts')
        self.assertEqual(_compete(self.p.library,'bindingB',q),'other device')
        self.assertEqual(path.read_bytes(),original)
        self.step('parts')
        self.assertEqual(_parts(self.p.library).page(self.dev,self.initial),self.page)

    def test_concurrent_first_open_has_one_owner(self):
        folder=self.p.library/'other'
        (folder/'bare18').mkdir(parents=True)
        gate=threading.Barrier(2,timeout=10)
        def attempt(owner):
            gate.wait()
            return _compete(folder,owner,self.initial)
        with ThreadPoolExecutor(2) as pool:
            answers=list(pool.map(attempt,['A','B']))
        self.assertEqual(answers.count('other device'),1)
        winner='A' if answers[1]=='other device' else 'B'
        p=_parts(folder)
        self.assertEqual(read(p.root/'selection.json'),p.expected(winner))
        self.assertIn(p.page(winner,self.initial),answers)

    def test_disk_full_leaves_no_partial_request(self):
        for op in ['parts']*2+['instances']*3+['assign']*2:
            self.step(op)
        saved=self.page
        with patch('native_review09.os.fsync',side_effect=OSError(errno.ENOSPC,'disk full')) as fsync:
            with self.assertRaises(OSError):
                self.step('generate')
            fsync.assert_called_once()
        self.assertFalse((self.p.root/'request.json').exists())
        self.assertFalse(list(self.p.root.glob('*.tmp')))
        self.assertEqual(_parts(self.p.library).page(self.dev,self.initial),saved)
        self.step('generate')
        self.assertTrue(self.page['pending'])

    @unittest.skipUnless(os.name=='nt','Windows file sharing')
    def test_windows_persistent_denial_preserves_cursor(self):
        path=self.p.root/'selection.json'
        before=path.read_bytes()
        with path.open('rb'), self.assertLogs('native_review09',level='WARNING') as logs:
            with self.assertRaises(PermissionError) as caught:
                self.step('parts')
        self.assertIn(caught.exception.winerror,(5,32,33))
        self.assertIn('WinError',logs.output[0])
        self.assertNotIn(str(path),logs.output[0])
        self.assertEqual(before,path.read_bytes())
        self.assertFalse(list(self.p.root.glob('*.tmp')))
        self.assertFalse((self.p.root/'request.json').exists())
        self.assertEqual(_parts(self.p.library).page(self.dev,self.initial),self.page)
        self.step('parts')
        self.assertEqual(self.page['progress'],[1,0,0])

    @unittest.skipUnless(os.name=='nt','Windows file sharing')
    def test_windows_transient_denial_publishes_once(self):
        path=self.p.root/'selection.json'
        before=path.read_bytes()
        with path.open('rb') as held:
            def release(_):
                self.assertEqual(path.read_bytes(),before)
                held.close()
            with patch('native_review09.time.sleep',side_effect=release) as backoff:
                self.step('parts')
                self.assertTrue(backoff.called)
        self.assertEqual(self.page['progress'],[1,0,0])
        self.assertEqual(_parts(self.p.library).page(self.dev,self.initial),self.page)
        self.assertFalse(list(self.p.root.glob('*.tmp')))

    def test_no_shared_staging_or_overwrite_on_create(self):
        target=self.p.root/'notes.json'
        old={'v':'initial'}
        write(target,old,create=True)
        with self.assertRaises(FileExistsError):write(target,{'v':'bad'},create=True)
        self.assertEqual(read(target),old)
        publish=native_review09._publish
        barrier=threading.Barrier(4,timeout=10)
        files={}
        def paired(staged,dest,create):
            # A transient sharing error can call publish again after another writer won.
            if staged not in files:
                files[staged]=read(staged)
                self.assertEqual(read(target),old)
                barrier.wait()
            publish(staged,dest,create)
        drafts=[{'v':i,'payload':str(i)*32768} for i in range(4)]
        with patch.object(native_review09,'_publish',paired),ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda obj:write(target,obj),drafts))
        self.assertCountEqual(list(files.values()),drafts)
        self.assertIn(read(target),drafts)
        self.assertFalse(list(self.p.root.glob('*.tmp')))
        saved=target.read_bytes()
        with self.assertRaises(ValueError):write(target,dict(v=float('nan')))
        self.assertEqual(saved,target.read_bytes())
        self.assertEqual(saved,json.dumps(read(target),allow_nan=False).encode('utf8'))

    @unittest.skipUnless(os.name=='nt','Windows sharing errors')
    def test_retry_is_limited_to_publish_not_action(self):
        import ctypes
        original=native_review09._publish
        calls=[]
        def sharing(staged,path,create):
            calls.append((staged,staged.read_bytes()))
            if len(calls)<3:raise ctypes.WinError(31+len(calls))
            original(staged,path,create)
        with patch.object(native_review09,'_publish',sharing):
            self.step('parts')
        self.assertEqual(len(calls),3)
        self.assertEqual(len(set(calls)),1)
        self.assertEqual(self.page['progress'],[1,0,0])
        path=self.p.root/'selection.json'
        before=path.read_bytes()
        with patch.object(native_review09,'_publish',side_effect=ctypes.WinError(112)) as fail:
            with self.assertRaises(OSError):
                self.step('parts')
            fail.assert_called_once()
        self.assertEqual(path.read_bytes(),before)
        self.assertFalse(list(self.p.root.glob('*.tmp')))

    def test_wrong_order_or_stale(self):
        old=dict(native=self.p.rev,cursor=self.page['cursor'],step='parts')
        for name in ['instances','assign','generate','run']:
            with self.assertRaises(ValueError):self.step(name)
        self.step('parts')
        for q in [old,dict(old,native='other'),dict(old,file='arbitrary')]:
            with self.assertRaises(ValueError):self.p.page(self.dev,q)

    def test_mismatch_cannot_generate(self):
        self.complete()
        with patch('bare18.run') as launch:
            with self.assertRaises(ValueError):generate(self.p,None,'wrong')
            launch.assert_not_called()
        state=self.p.request()
        state['assign']=[1,0]
        write(self.p.root/'selection.json',state)
        with self.assertRaises(ValueError):self.p.request()
        write(self.p.root/'request.json',state)
        with self.assertRaises(ValueError):self.p.request()

    def test_submit_without_mesh_or_pin(self):
        from general import Project
        from types import SimpleNamespace
        project=Project.__new__(Project)
        project.geometry='a'*64
        q=dict(op='submit',geometry=project.geometry,settings=dict(native=self.p.rev,proof='b'*64),
               parent=None,requestId='c'*32)
        for ready in [False,True]:
            if ready:project.review=SimpleNamespace(pin=None)
            with self.assertRaisesRegex(ValueError,'mesh and local input review required'):
                project.submit(None,self.dev,q)

    def test_bad_index_types(self):
        for x in [[False],[0,0],[-1],[0.0],[0,1,2]]:
            with self.assertRaises(ValueError):
                self.p.verify(dict(self.p.expected('test'),parts=x),False)

    def test_cae_only_writes_deck(self):
        self.assertIn(b'writeInput(consistencyChecking=ON)',code())
        self.assertNotIn(b'.submit(',code())
        self.assertNotIn(b'waitForCompletion',code())
        self.assertIn(b'generateMesh()',code())
        self.assertIn(b'deleteMesh()',code())
