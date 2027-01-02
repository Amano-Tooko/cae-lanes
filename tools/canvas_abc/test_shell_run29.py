"""Synthetic shell diagnostics only. No Abaqus execution or grants."""
import unittest
from unittest.mock import Mock
import copy
import tempfile
from pathlib import Path
from test_deck28 import sample
from native_axial import NativeDesk
from shell_run29 import scope,audit,lock


class Checks(unittest.TestCase):
    def setUp(self):
        d,m=sample()
        d.update(items=d['items'][:1],ties=[],couplings=[])
        d['items'][0].update(t=[0,0,0],angle=0)
        attrs=d['items'][0]['attrs']
        attrs[0]=copy.deepcopy(attrs[1])
        fields={k:[[n,[0,0,0]] for n,*_ in m['I43']['nodes']] for k in ['U','RF','RM']}
        fields['RF'][0][1]=[0,0,10]
        fields['RM'][0][1]=[30,0,0]
        for k in ('S','E'):
            fields[k]=[[e,1,n,'SNEG, Layer = 1' if n==1 else 'SPOS, Layer = 2',[float(n),0,0,0]] for e in [4,9] for n in (1,6)]
        self.data=dict(version='Abaqus/Standard 2022',instance='I43',step='LOAD',time=1,increment=1,
            coords=m['I43']['nodes'],cells=m['I43']['elements'],fields=fields,
            components={k:[k+x for x in ['11','22','33','12']] for k in ('S','E')})
        self.state=dict(draft=d,meshes=m,readOnlyStudy=True,version='mesh',proof='base',
                        staticCopy=dict(settings=dict(force=[0,0,-10],step='Load',strain=True,point=3,edge=0)))
        m['I43']['frames']={'4':[1,0,0,0,1,0],'9':[0,1,0,-1,0,0]}

    def test_balance(self):
        v=audit(self.state,self.data)
        self.assertTrue(v['balanced'])
        self.assertIsNone(v['converged'])
        self.data['fields']['RM'][0][1][0]=29
        self.assertFalse(audit(self.state,self.data)['balanced'])
        self.data['fields']['RF'][0][1][2]=20
        self.assertEqual(audit(self.state,self.data)['forceError'],10)

    def test_mismatch(self):
        for k in ('U','RF','RM','S','E'):
            other=copy.deepcopy(self.data)
            other['fields'][k].pop()
            with self.assertRaises(ValueError):
                audit(self.state,other)
        for change in [dict(instance='I42'),dict(step='Wrong'),dict(time=.99)]:
            with self.assertRaises(ValueError):
                audit(self.state,dict(self.data,**change))

    def test_connectivity_and_lock(self):
        token=lock(self.state)
        self.state['version']='new'
        self.assertNotEqual(token,lock(self.state))
        self.state['meshes']['I43']['elements'][1]=[9,7,8,11]
        with self.assertRaisesRegex(ValueError,'disconnected'):
            scope(self.state)

    def test_changed(self):
        desk=NativeDesk.__new__(NativeDesk)
        desk.input_digest=Mock(return_value=None)
        desk.save=lambda j,**kw:j.update(kw)
        job=dict(caseId='shell',state='completed',summary={'tip':1},digest='a')
        desk.check_output(job)
        self.assertEqual((job['state'],job['summary'],job['artifacts']),('failed',None,'invalid'))

    def test_duplicate_is_original_request_only(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from general import Project
        from threading import RLock
        from sol101 import digest
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            exe=root/'abq2022.bat'
            exe.write_text('@exit /b 79')
            st=SimpleNamespace(lock=RLock(),devices={'a':{},'b':{}},room='test')
            desk=NativeDesk(st,root,exe)
            proj=Project.__new__(Project)
            proj.geometry='g'
            desk.prep=proj
            q=dict(op='prepare',geometry='g',requestId='c'*32,settings={'shell':'k'},parent=digest(b'inp'))
            with patch('shell_run29.candidate',return_value=(b'inp',self.state)):
                a=desk.handle('a',q)
                b=desk.handle('a',dict(q,requestId='d'*32))
                self.assertEqual((a['jobId'],a['requestId']),(b['jobId'],b['requestId']))
                self.assertEqual(a['state'],'approval')
                with self.assertRaises(ValueError):
                    desk.handle('b',q)
                self.assertEqual(len(desk.jobs),1)
            with patch('shell_run29.candidate',side_effect=ValueError('changed')):
                self.assertIsNone(desk.input_digest(desk.jobs[a['jobId']]))

    def test_wrong_section_identity(self):
        for number,description in [(2,'SNEG, Layer = 1'),(1,'SPOS, Layer = 1'),(1,'SNEG, Layer = 2')]:
            # Corrupt both outputs identically, including every element.
            other=copy.deepcopy(self.data)
            for field in ('S','E'):
                for row in other['fields'][field]:
                    if row[2]==1:
                        row[2:4]=number,description
            with self.assertRaisesRegex(ValueError,'section mismatch'):
                audit(self.state,other)
