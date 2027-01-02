"""Offline connection and version tests. No CAE, approvals or network."""
import unittest
from copy import deepcopy
from unittest.mock import Mock
from types import SimpleNamespace

from assembly28 import Workspace, key, digest
from deck28 import generate
from test_deck28 import sample
from condition_studio import handle


class AssemblyStudy(unittest.TestCase):
    def setUp(self):
        d,m=sample()
        version=key(d)
        proof=digest(generate(d,m))
        ws=Workspace.__new__(Workspace)
        self.saved=dict(version=version,proof=proof,draft=d,meshes=m)
        ws.current=Mock(return_value=(self.saved,None))
        self.p=SimpleNamespace(multi=ws,studies=False)
        self.src=dict(assembly=version,proof=proof)
        view=self.view=handle(self.p,'pair',dict(source=self.src,action='open'))
        ws.current.assert_called_once_with(key('pair'))
        self.state=dict(view['assemblyLinks'],steps=['Pull'],analysis=dict(name='Modes',modes=4,layers=True))
        self.state['rows'].extend([
            dict(kind='fix',name='Base',step=1,region=dict(rp='RP1'),dofs=[1,2,3,4,5,6]),
            dict(kind='gravity',name='G',step=1,value=9810,xyz=[0,0,-1])])

    def preview(self):
        return handle(self.p,'pair',dict(source=self.src,action='preview',
                      revision=self.view['revision'],state=self.state))

    def test_linked(self):
        self.assertFalse(self.view['studies'])
        result=self.preview()
        self.assertEqual(result['plan']['links'],2)
        self.assertTrue(any('no thickness' in x for x in result['preview']))
        self.assertEqual(result['readback']['modes'],4)
        self.assertEqual(result['readback']['layers'],[['I43.R1',[2,5]]])

    def test_changed_connections(self):
        original=deepcopy(self.state)
        for change in ('rp','dofs','face','delete'):
            self.state=deepcopy(original)
            if change=='rp':self.state['points'][0]['xyz'][0]+=1
            if change=='dofs':self.state['rows'][1]['dofs']=[1]
            if change=='face':self.state['rows'][0]['main']['ids']='part/R1'
            if change=='delete':self.state['rows'].pop(0)
            with self.assertRaises(ValueError):self.preview()

    def test_drift(self):
        for delta in (dict(proof=None),dict(version='x'),dict(proof='a'*64)):
            self.p.multi.current.return_value=(dict(self.saved,**delta),None)
            with self.assertRaises(ValueError):self.preview()
        self.p.multi.current.return_value=(self.saved,dict(pending=True))
        with self.assertRaises(ValueError):self.preview()
        self.p.multi.current.return_value=(self.saved,None)
        self.saved['draft']['items'][0]['attrs'][0]['thickness']=2
        with self.assertRaises(ValueError):self.preview()

    def test_lost_receipt_and_invalidated_approval(self):
        from test_study20 import Gate
        gate=Gate()
        gate.setUp()
        self.addCleanup(gate.doCleanups)
        gate.p.multi=self.p.multi
        gate.src,gate.state=self.src,self.state
        gate.view=gate.call('open')
        gate.lock()
        desk=gate.d
        # Drop the first response, recover by device and input before any approval.
        desk.handle('A',gate.req)
        pending,=desk.pending()
        same=desk.handle('A',dict(gate.req,requestId='d'*32))
        self.assertEqual(same['jobId'],pending['jobId'])
        self.assertEqual(len(desk.jobs),1)
        self.assertEqual(desk.input_digest(pending),pending['digest'])
        self.saved['version']='replacement'
        self.assertIsNone(desk.input_digest(pending))
        with self.assertRaises(ValueError):desk.handle('A',gate.req)
        self.assertEqual(len(desk.jobs),1)
