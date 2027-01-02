"""Independent analytical patch, bad inputs, raw-output and receipt gates. No solver required."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
import uuid

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from solid import volume as v
from solid import bridge


def block():
    return dict(v=[0,0,0,60,0,0,60,20,0,0,20,0,0,0,10,60,0,10,60,20,10,0,20,10],
                t=[0,2,1,0,3,2,4,5,6,4,6,7,0,1,5,0,5,4,1,2,6,1,6,5,2,3,7,2,7,6,3,0,4,3,4,7],
                fix=10,load=6,force=[2000,0,0],E=200000,nu=0,volume=12000,refine=False)


class SolidChecks(unittest.TestCase):
    def test_face_and_shape(self):
        p=block()
        x,rings,a,b,area,_,volume=v.patches(p)
        self.assertEqual((len(x),len(rings),area[a],area[b],volume),(8,6,200,200,12000))
        for bad in [dict(t=p['t'][:-3],fix=9),dict(t=p['t']+[0,2,1]),dict(volume=7),
                    dict(fix=7),dict(force=[0,0,0]),dict(nu=.5),dict(E=float('nan')),
                    dict(command='ignored'),dict(load=True),dict(t=[99,2,1]),dict(refine=1),dict(dense='yes')]:
            with self.subTest(key=list(bad)),self.assertRaises(ValueError):
                v.patches(dict(p,**bad))

    def test_mesh_only_contract(self):
        body = {k: block()[k] for k in ('v', 't', 'volume')}
        req = dict(type='mesh-study-1', parts=[body])
        v.mesh_study(req)
        v.mesh_study(dict(req, parts=[body, body]))
        for forbidden in (dict(req, command='no'), dict(req, parts=[]), dict(req, parts=[body]*3),
                          dict(req, parts=[dict(body, path='no')]), dict(req, parts=[block()]),
                          dict(req, parts=[dict(body, volume=-1)])):
            with self.assertRaises(ValueError):
                v.mesh_study(forbidden)

    def test_inverted_and_volume(self):
        X=np.vstack([np.zeros(3),np.eye(3)])
        for t,V in [([0,1,3,2],1/6),([0,1,2,3],1),([0,1,2,2],1/6)]:
            with self.assertRaises(ValueError):
                v.geometry(X,np.array([t]),V)

    def test_stress_force_and_energy(self):
        # Six tetrahedra on a shared body diagonal, homogeneous axial strain.
        X=np.asarray(block()['v'],float).reshape(8,3)
        T=np.array([[0,1,2,6],[0,2,3,6],[0,3,7,6],[0,7,4,6],[0,4,5,6],[0,5,1,6]])
        V,G,_=v.geometry(X,T,12000)
        fixed=np.array([0,3,4,7])
        w=np.array([0,2,1,0,0,1,2,0],float)/6
        U=X*[.00005,0,0]
        S=np.tile([10.,0,0,0,0,0],(6,1))
        R=np.outer([2,1,1,2],[-2000./6,0,0])
        def verify(u=U,r=R,s=S):
            return v.verify(block(),X,T,fixed,w,V,G,u,r,s)
        result=verify()
        self.assertAlmostEqual(result['tip'][0],.003)
        self.assertAlmostEqual(result['energy'],3)
        for bad in [dict(u=U+.1),dict(r=R*.98),dict(s=S*1.1),dict(s=S+[0,0,0,1,0,0])]:
            with self.assertRaises(ValueError):
                verify(**bad)

    def test_incomplete_and_duplicate(self):
        data=(' displacements (vx,vy,vz) for set ALLN and time 1\n1 0 0 0\n'
              ' forces (fx,fy,fz) for set HOLD and time 1\n1 2 0 0\n'
              ' stresses for set VOL and time 1\n1 1 1 2 3 4 5 6\n')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'synthetic.dat'
            f.write_text(data,'ascii')
            self.assertEqual(v.read(f,1,1,[0])[2][0].tolist(),[1,2,3,4,5,6])
            for s in [data[:-18],data+data,data.replace('5 6','5 NaN'),
                      data.replace('1 1 1','1 2 1'),data+'1 1 1 2 3 4 5 6\n']:
                f.write_text(s,'ascii')
                with self.assertRaises(ValueError):
                    v.read(f,1,1,[0])

    def test_compact_binding_and_recovery(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp, patch.object(bridge.threading,'Thread') as thread:
            srv=SimpleNamespace(root=Path(tmp),volume_lock=threading.Lock(),lock=threading.Lock(),
                                checks=SimpleNamespace(work=Path('instanceA')))
            src=json.dumps(block())
            meta=dict(id=uuid.uuid4().hex,project=uuid.uuid4().hex,revision=1,
                      index=0,digest=sha256(src.encode()).hexdigest())
            def call(**kwargs):
                return bridge.process(srv,dict(meta,action='poll') | kwargs)['status']
            self.assertEqual(call(),'missing')
            for bad in [dict(action='read'),dict(revision=True),dict(revision=0),dict(index=3),
                        dict(source=src),dict(action='start',source=src+' '),dict(params=block())]:
                with self.assertRaises(ValueError):
                    call(**bad)
            self.assertEqual(call(action='start',source=src),'running')
            self.assertEqual(call(action='start',source=src),'running')
            self.assertEqual(call(),'running')
            self.assertEqual(thread.call_count,1)
            for bad in [dict(revision=2),dict(digest='d'*64),
                        dict(action='start',source=src,id=uuid.uuid4().hex)]:
                with self.assertRaises(ValueError):
                    call(**bad)
            srv.checks.work=Path('instanceB')
            self.assertEqual(call(),'failed')
            srv.volume_lock.release()
            other=uuid.uuid4().hex
            self.assertEqual(call(action='start',id=other,revision=2,source=src),'running')
            for op in ('poll','field'):
                with self.assertRaises(ValueError):
                    call(action=op)
            self.assertEqual(thread.call_count,2)
            folder=srv.root/'solid'/other
            ref=json.loads((folder/'ref.json').read_bytes())
            (folder/'ref.json').write_text(json.dumps(dict(ref,source=src+' ')))
            with self.assertRaises(ValueError):
                call(id=other,revision=2)

    def test_job_identity_and_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            srv=SimpleNamespace(root=Path(tmp),volume_lock=threading.Lock(),lock=threading.Lock())
            req=dict(id=uuid.uuid4().hex,project=uuid.uuid4().hex,params=block(),action='poll',index=0)
            def call(**kwargs):
                return bridge.process(srv,dict(req,**kwargs))['status']
            self.assertEqual(call(),'missing')
            for bad in [dict(project='..'),dict(action='read'),dict(id='../x'),dict(index=-1),dict(path='test')]:
                with self.assertRaises(ValueError):
                    call(**bad)
            srv.volume_lock.acquire()
            self.assertEqual(call(action='start'),'busy')
            folder=srv.root/'solid'/req['id']
            (folder/'0').mkdir(parents=True)
            (folder/'request.json').write_text(json.dumps({k:req[k] for k in ['project','id','params']}))
            (folder/'receipt.json').write_text(json.dumps(dict(ok=True,hashes=['wrong']*3)))
            (folder/'0/field.json').write_text('{}')
            self.assertEqual(call(action='start'),'done')
            self.assertEqual(call(action='field'),'failed')
            for bad in [dict(params=dict(block(),E=99)),dict(project=uuid.uuid4().hex)]:
                with self.assertRaises(ValueError):
                    call(**bad)


if __name__=='__main__':
    unittest.main(verbosity=2)
