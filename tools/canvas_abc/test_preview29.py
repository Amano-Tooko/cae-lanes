"""Inspection must never make a discrete model eligible for job submission."""
import unittest
from unittest.mock import Mock
from test_deck28 import sample
from assembly28 import Workspace, digest, key
from deck28 import generate
from frames29 import inspect_study, study_copy


class Preview(unittest.TestCase):
    def setUp(self):
        d,m=sample()
        a=d['items'][0]['attrs'][1]
        a.update(axis=[1.,0.,0.],discrete=dict(face=1))
        for ply in a['plies']:
            del ply['E'],ply['nu']
            ply.update(E1=120000,E2=9000,nu12=.3,G12=4000,G13=4000,G23=3500)
        m['I43']['frames']={'9':[0.,1.,0.,-1.,0.,0.]}
        self.d,self.m=d,m
        self.raw=generate(d,m)
        self.rev=key(d)
        self.copy=study_copy(self.raw,d,m,self.rev)

    def test_read_only(self):
        v=inspect_study(self.copy,self.raw,self.d,self.m,self.rev)
        self.assertEqual(v['steps'],0)
        self.assertFalse(v['eligible'])
        self.assertEqual(v['regions'],[dict(instance='I43',face=1,axes=1,elements=1,plies=2)])
        ws=Workspace.__new__(Workspace)
        ws.current=Mock(return_value=(dict(draft=self.d,meshes=self.m,version=self.rev,proof=v['source']),None))
        with self.assertRaisesRegex(ValueError,'preview only'):
            ws.study_source('phone',dict(assembly=self.rev,proof=v['source']))
        with self.assertRaises(ValueError):
            ws.study_source('phone',dict(assembly=self.rev,proof=digest(self.copy)))
        with self.assertRaises(ValueError):
            generate(self.d,self.m,base_only=True)

    def test_changed_snapshot(self):
        for data,rev in [(self.copy+b'*Step\n',self.rev),(self.copy,key('new')),(self.raw,self.rev)]:
            with self.assertRaises(ValueError):
                inspect_study(data,self.raw,self.d,self.m,rev)
        self.m['I43']['frames']['9']=[1,0,0,0,1,0]
        with self.assertRaises(ValueError):
            inspect_study(self.copy,self.raw,self.d,self.m,self.rev)
