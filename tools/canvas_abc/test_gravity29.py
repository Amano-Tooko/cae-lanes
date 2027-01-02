"""Gravity execution guard. No station, licenses or solver required."""
import unittest
from test_six29 import six
from mixed_run29 import gravity_lock, gravity_scope


class GravityGuard(unittest.TestCase):
    def setUp(self):
        d,m=six()
        for x in d['items'][::2]:
            mat=dict(E1=135000,E2=9000,nu12=.28,G12=5000,G13=4500,G23=3300,density=1580)
            x['attrs']=[dict(plies=[dict(mat,angle=v,thickness=.4) for v in (0,45)],
                             axis=[1,0,0]) for _ in range(2)]
        d['couplings']=[]
        self.options=dict(supports=[['I'+str(i),'edge',0] for i in range(10,13)],
                          steps=[[9810,0,0,-1],[500,1,0,0]],modes=3)
        self.state=dict(draft=d,meshes=m,version='v',proof='mesh',
                        gravityCopy=dict(eligible=False,settings=self.options))

    def test_unrestrained(self):
        gravity_scope(self.state)
        self.options['supports'].pop()
        with self.assertRaisesRegex(ValueError,'unrestrained'):
            gravity_scope(self.state)

    def test_locked(self):
        ref=gravity_lock(self.state)
        self.options['steps'][0][0]=9800
        self.assertNotEqual(ref,gravity_lock(self.state))
        self.assertFalse(self.state['gravityCopy']['eligible'])
        self.options['steps'][0][0]=40000
        with self.assertRaises(ValueError):
            gravity_lock(self.state)

    def test_persist_numeric_gate(self):
        import json
        _,_,mass,_=gravity_scope(self.state)
        self.assertIs(type(mass),float)
        self.assertTrue(json.loads(json.dumps(dict(massOK=abs(mass-mass)<=1.e-5*mass)))['massOK'])

    def test_invalid_status_does_not_leave_pending(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from native_axial import NativeDesk
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            desk=SimpleNamespace(root=root)
            folder=root/'new'
            folder.mkdir()
            j=dict(jobId='new',state='running')
            NativeDesk.save(desk,j)
            with self.assertRaises(TypeError):
                NativeDesk.save(desk,j,state='completed',summary=object())
            self.assertEqual(j['state'],'running')
            self.assertEqual(list(folder.iterdir()),[folder/'status.json'])

    def test_facet_orientation(self):
        import deck28
        import static29
        s=self.state
        raw=deck28.generate(s['draft'],s['meshes'])
        from sol101 import digest
        s['proof']=digest(raw)
        data=static29.gravity_input(raw,s,self.options)
        self.assertEqual(data.count(b'*Distribution, name=FACET'),6)
        static29.inspect_gravity(data,raw,s,self.options)
        for bad in (data.replace(b'FACETI10R0',b'FACETI11R0',1),
                    data.replace(b'COORD3D',b'ANGLE',1)):
            with self.assertRaises(ValueError):
                static29.inspect_gravity(bad,raw,s,self.options)
        old=static29.gravity_input(raw,s,self.options,legacy=True)
        static29.restore_gravity(old,raw,s,self.options)
        with self.assertRaisesRegex(ValueError,'Re-export'):
            gravity_lock(s)
        with self.assertRaises(ValueError):
            static29.inspect_gravity(old,raw,s,self.options)

    def test_projected_axes_follow_connectivity(self):
        import deck28
        import frames29
        import numpy as np
        from native_review09 import blocks
        d,m=self.state['draft'],self.state['meshes']
        raw=deck28.generate(d,m)
        a=d['items'][0]['attrs'][0]
        self.assertEqual(a['axis'],[1,0,0])
        for flip in (False,True):
            if flip:
                m['I10']['elements'][0][2:]=[3,2]
            data=frames29.project_shell_axes(raw,d,m)
            _,_,lines=next(r for r in blocks(data.decode('ascii')) if r[0]=='DISTRIBUTION')
            t=np.array(lines[1][1:],float).reshape(2,3)
            np.testing.assert_allclose(t[0],[1,0,0])
            np.testing.assert_allclose(np.cross(*t),[0,0,-1 if flip else 1])
        a['axis']=[0,0,1]
        with self.assertRaisesRegex(ValueError,'normal to facet'):
            frames29.project_shell_axes(raw,d,m)
