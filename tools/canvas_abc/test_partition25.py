import json
from pathlib import Path
import tempfile
import unittest

from partition25 import journal,bind,project


class Partitions(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'odb.json'
        self.mesh=dict(I1=dict(nodes=[[1,0,0,0],[2,1,0,0],[3,0,1,0],[4,1,1,.25]],
                              cells=[[1,1,2,3],[2,2,4,3],[3,1,2],[4,2,4]],
                              zones={'R'+str(i):[i+1] for i in range(4)}))
        self.records=[['A25','Abaqus/Standard 2022',self.mesh]]
        count=0
        # Folded S3 surface: homogeneous and layered faces. Two B31 profiles.
        for i in range(2):
            self.records.append(['static','GRAV'+str(i+1),1.,1])
            for k in ('U','RF','RM'):
                self.records.append([[i,k,'I1','',0],[['I1',n,[0,0,1]] for n in range(1,5)]])
                count+=4
            for k in ('S','E'):
                for r,points in enumerate(([1,5],range(2,27,3),[3,7,11,15],[1])):
                    for n in points:
                        row=['I1',r+1,1,n,['Face','Ply','Circle','Box'][r],[r*100+n]]
                        self.records.append([[i,k,'I1','R'+str(r),n],[row]])
                        count+=1
        self.records.extend([['mode',1,1.], [['M1','U','I1','',0],[['I1',n,[0,0,1]] for n in range(1,5)]],['end',count+4]])

    def load(self):
        self.path.write_text(''.join(json.dumps(x)+'\n' for x in self.records),encoding='ascii')
        return journal(self.path)

    def test_profiles(self):
        data=self.load()
        for key,e,x in [('S3@I1.R0/5',1,5),('S3@I1.R1/14',2,114),
                        ('B31@I1.R2/3',3,203),('B31@I1.R3/1',4,301)]:
            self.assertEqual(project(data,'0/S/'+key)[1],{('I1',e):x})
        with self.assertRaises(ValueError):project(data,'0/S/S3@I1.R0/14')

    def test_cross_region(self):
        self.records[5][1][0][1]=2
        with self.assertRaises(ValueError):self.load()

    def test_wrong_point(self):
        self.records[5][1][0][3]=5
        with self.assertRaises(ValueError):self.load()

    def test_changed_region(self):
        with self.assertRaises(ValueError):
            bind(self.load(),dict(meshes={'I1':dict(regions=[[2],[1],[3],[4]])}))

    def test_damaged_block(self):
        data=self.load()
        self.path.write_bytes(self.path.read_bytes().replace(b'Face',b'Fake'))
        with self.assertRaises(ValueError):project(data,'1/S/S3@I1.R0/5')

    def test_incomplete(self):
        self.records.pop()
        with self.assertRaises(ValueError):self.load()
