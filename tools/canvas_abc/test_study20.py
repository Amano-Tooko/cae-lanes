"""Offline review queue and synthetic postprocessor test. Never authorize or invoke a solver."""
import json
from pathlib import Path
import threading
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import numpy as np

from native_axial import NativeDesk
from general import Project
from test_conditions19 import SAMPLE,example
from registered_results import verify
from sol101 import digest,put,FIELDS
from study20 import candidate


class Gate(TestCase):
    def setUp(self):
        td=TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root=Path(td.name)
        self.lib=root/'parts'
        self.lib.mkdir()
        self.file=self.lib/'Example.inp'
        self.file.write_bytes(SAMPLE.read_bytes())
        self.st=SimpleNamespace(lock=threading.RLock(),stop=threading.Event(),room='offline',devices={'A':{},'B':{}})
        launcher=root/'abq2022.bat'
        launcher.write_bytes(b'@exit /b 79\r\n')
        self.d=NativeDesk(self.st,root,launcher)
        self.p=Project(self.d,self.lib,studies=True)
        self.src=dict(deck=next(iter(self.p.catalog.decks)))
        self.view=self.call('open')
        self.state=example(self.view)
        self.state['analysis']=dict(modes=3,name='Scan',layers=False)

    def call(self,action,**opts):
        m=dict(source=self.src,action=action)
        if action!='open':m.update(state=self.state,revision=self.view['revision'],**opts)
        return self.d.handle('A',dict(op='survey',source=dict(conditions=m),geometry=self.p.geometry))

    def lock(self):
        res=self.call('preview')
        self.proof=res['proof']
        self.receipt=self.call('export',expected=self.proof)
        self.inp=self.lib/'condition-copies'/self.receipt['exported']
        self.req=dict(op='prepare',geometry=self.p.geometry,parent=self.proof,requestId='e'*32,settings=dict(
            study=dict(source=self.src,revision=self.view['revision'],state=self.state,proof=self.proof)))
        self.assertFalse(res['eligible'])
        self.assertNotIn('requestable',res)
        self.assertTrue(self.receipt['requestable'])
        self.assertEqual(digest(self.inp.read_bytes()),self.proof)

    def test_old_separator_receipt_cannot_lock_new_export(self):
        self.lock()
        current=self.inp.read_bytes()
        join=b'\n*Step, name=PULL'
        self.assertEqual(current.count(join),1)
        self.assertNotIn(b'\n'+join,current)
        stale=digest(current.replace(join,b'\n'+join))
        self.assertEqual(self.call('export',expected=stale),{'error':'stale preview'})
        settings=dict(study=dict(self.req['settings']['study'],proof=stale))
        with self.assertRaisesRegex(ValueError,'changed'):
            candidate(self.p,'A',settings,stale)
        locked,_,spec=candidate(self.p,'A',self.req['settings'],self.proof)
        self.assertEqual(locked,current)
        self.assertEqual(spec['inp'],self.proof)
        self.assertFalse(self.d.jobs)

    def test_only_to_pc_review(self):
        self.lock()
        with patch('general.solve_abq',side_effect=AssertionError('execution forbidden')):
            refused=dict(self.req,parent='1'*64)
            with self.assertRaises(ValueError):self.d.handle('A',refused)
            with self.assertRaises(ValueError):self.d.handle('B',self.req)
            job=self.d.handle('A',self.req)
            self.assertEqual(job['state'],'approval')
            self.assertEqual(job['proof'],self.proof)
            self.assertEqual(job['jobId'],self.d.handle('A',dict(self.req,requestId='f'*32))['jobId'])
            self.assertEqual(len(self.d.jobs),1)
            self.assertFalse(self.d.handle('B',dict(op='list'))['jobs'])
            ref={k:job[k] for k in (*FIELDS,'requestId')}
            self.assertEqual(job,self.d.handle('A',dict(op='get',**ref)))
            with self.assertRaises(ValueError):self.d.handle('B',dict(op='get',**ref))
            with self.assertRaises(ValueError):self.d.handle('A',dict(op='field',**ref,part=0,chunk=0))
            with self.assertRaises(ValueError):self.d.handle('B',dict(op='submit',**ref))
            pending,=list(self.d.pending())
            self.assertEqual(self.d.input_digest(pending),job['digest'])
            self.inp.write_bytes(self.inp.read_bytes()+b'\n')
            self.assertIsNone(self.d.input_digest(pending))
            with self.assertRaises(ValueError):self.d.handle('A',self.req)
            self.assertEqual(pending['state'],'approval')

    def test_unsupported_modes_remesh_and_disabled(self):
        for props in [dict(modes=21),dict(modes=-1),dict(name='PULL'),dict(layers=True),dict(step='*Include')]:
            opts=self.state['analysis']
            self.state['analysis']=dict(opts,**props)
            self.assertIn('error',self.call('preview'))
            self.state['analysis']=opts
        self.lock()
        self.p.studies=False
        with self.assertRaises(ValueError):self.d.handle('A',self.req)
        self.p.studies=True
        self.file.write_bytes(self.file.read_bytes().replace(b'10,3,12,46',b'150,3,12,46'))
        with self.assertRaises(ValueError):self.d.handle('A',self.req)
        self.assertIn('error',self.call('preview'))


    def test_synthetic_readback_only(self):
        for n in [3,0]:
            self.state['analysis']=dict(modes=n,name='Scan' if n else '',layers=False)
            self.lock()
            buf,view,plan=candidate(self.p,'A',self.req['settings'],self.proof)
            self.assertTrue(np.allclose(plan['steps'][0]['net'],[0,0,5]))
            self.assertTrue(np.allclose(plan['steps'][1]['net'],[0,0,-162]))
            # Synthetic completion files only. No job or approval is created.
            path=self.lib/str(n)
            path.mkdir()
            (path/'axial.inp').write_bytes(buf)
            (path/'axial.dat').write_bytes(b'TOTAL MASS OF MODEL 1.000000E-3\nANALYSIS COMPLETE\n')
            (path/'axial.sta').write_bytes(b'THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n')
            (path/'axial.msg').write_bytes(b'***WARNING synthetic only')
            summary=dict(version='Abaqus/Standard 2022',warnSets={},steps=['PULL','PRESS']+(['SCAN'] if n else []),
                         results=[],modes=[11.+i for i in range(n)])
            count=sum(len(o['labels']) for o in view['objects'])
            for i in range(2+n):
                (path/('u%d.bin'%i)).write_bytes(np.full((count,3),i+.01,dtype='<f4').tobytes())
            for i,name in enumerate(['PULL','PRESS']):
                peak=dict(value=17.+i,element=10,instance='LEAF',ip=1,section=1,description='test')
                summary['results'].append(dict(name=name,time=1.,frame=1,rf=[0.,0.,-5.] if not i else [0.,9.81,162.],stress=peak))
                put(path/('s%d.json'%i),[[o['name'],e,17.+i if e==10 else 10.] for o in view['objects'] for e,_,_ in o['faces']])
            def validate():
                put(path/'odb.json',summary)
                return verify(path,view,plan,dict(jobId='fixture',proof=self.proof))
            status,fields=validate()
            self.assertTrue(all(r['balance'] for r in status['results']))
            self.assertEqual(len(fields['hashes']),4+n)
            self.assertEqual(fields['inp'],self.proof)
            # Independent fixture of a completed journal; do not advance an actual pending row.
            import base64
            fixture=self.p.case(self.req['settings'])
            fixture.update(jobId='fixture',requestId='8'*32,owner='A',mode=self.d.mode,state='completed',
                           created=0,summary=status,proof=self.proof,fieldHash='',stamps={})
            target=self.d.root/'fixture'
            target.mkdir(parents=True)
            put(target/'preview.json',fields)
            fixture['fieldHash']=digest((target/'preview.json').read_bytes())
            for i in range(len(fields['hashes'])):
                name='u%d.bin'%i
                (target/name).write_bytes((path/name).read_bytes())
                fixture['stamps'][name]=(target/name).stat().st_mtime_ns
            self.d.cases.append(self.p.case(self.req['settings']))
            self.d.jobs['fixture']=fixture
            ref={k:fixture[k] for k in (*FIELDS,'requestId')}
            for part,expected in enumerate(fields['hashes'],1):
                payload=dict(ref,op='field',part=part,chunk=0)
                answer=self.d.handle('A',payload)
                self.assertEqual(digest(base64.b64decode(answer['payload'])),expected)
                self.assertEqual(answer['jobId'],'fixture')
                with self.assertRaises(ValueError):self.d.handle('B',payload)
                with self.assertRaises(ValueError):self.d.handle('A',dict(payload,digest='0'*64))
            (target/'u0.bin').write_bytes(b'wrong')
            with self.assertRaises(ValueError):self.d.handle('A',dict(ref,op='field',part=1,chunk=0))
            self.d.jobs.clear()
            for f in target.iterdir():f.unlink()
            target.rmdir()
            summary['results'][1]['rf'][0]=.019
            self.assertFalse(validate()[0]['results'][1]['balance'])
            summary['steps'][0]='OTHER'
            with self.assertRaises(ValueError):validate()
            summary['steps'][0]='PULL'
            (path/'u0.bin').write_bytes(b'')
            with self.assertRaises(ValueError):validate()
            self.assertFalse(self.d.jobs)
