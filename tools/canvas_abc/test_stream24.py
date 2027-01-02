import unittest
import tempfile
from pathlib import Path
from mixed_atlas import Atlas,write_fields
from budget23 import section_budget


class Stream(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.path=self.folder/'fields.ndjson'
        self.mesh={'I1':dict(nodes=[[i,i,0,i*i] for i in range(1,260)],cells=[[1,1,2,3]])}
        self.plan=[('0/U/0','node',''),('0/S/S3/14','S3','Layer = 5')]
        self.j=dict(jobId='abc',proof='inp',owner='phone',requestId='req',digest='lock',
                    summary={'inp':'inp'},artifacts='complete',state='completed')

    def rows(self,k):
        if k=='0/U/0':
            for n in range(1,260):yield 'I1',n,'',n/7
        else:yield 'I1',1,'Layer = 5',5

    def make(self):
        h=write_fields(self.path,'abc','inp',self.mesh,self.plan,self.rows)
        self.j.update(fieldHash=h,hashes={self.path.name:h},stamps={self.path.name:self.path.stat().st_mtime_ns})

    def load(self):
        a=Atlas.streamed(self.folder,self.j,self.mesh,self.plan)
        self.addCleanup(a.temp.cleanup)
        return a

    def test_read(self):
        self.make()
        a=self.load()
        first=a.table('0/U/0',0,'')
        self.assertIn('259',a.table('0/U/0',1,first['manifestHash'])['rows'])
        self.assertIn('Layer = 5',a.fetch('0/S/S3/14',0,'')['manifest'])
        with self.assertRaises(ValueError):a.table('0/U/0',1,'bad')
        with self.assertRaises(ValueError):a.fetch('0/S/S3/26',0,'')
        a.records['0/U/0'][2][0].write_bytes(b'fault')
        with self.assertRaises(ValueError):a.fetch('0/U/0',0,'')

    def test_wrong_layer(self):
        self.plan[1]=('0/S/S3/14','S3','Layer = 6')
        with self.assertRaises(ValueError):self.make()

    def test_missing(self):
        self.make()
        self.path.write_bytes(self.path.read_bytes()[:-4])
        with self.assertRaises(ValueError):self.load()

    def test_scope(self):
        self.make()
        self.j['jobId']='other'
        with self.assertRaises(ValueError):self.load()

    def test_wrong_order(self):
        self.make()
        self.plan.reverse()
        with self.assertRaises(ValueError):self.load()

    def test_mixed_budget(self):
        attrs=[{'plies':[{}]*9},{},{'radius':2},{'box':[3]}]
        m=dict(elements=[[1,1,2,3],[2,1,2,3,4],[3,1,2],[4,3,4]],regions=[[1],[2],[3],[4]])
        s=dict(draft=dict(items=[dict(id='I1',attrs=attrs)]),meshes={'I1':m})
        p={('I1',i):v for i,v in enumerate([list(range(2,27,3)),[1,5],[3,7,11,15],[1]])}
        self.assertEqual(section_budget(s,p)[0],dict(ply=9,plain=2,circle=4,box=1))
        p['I1',0][0]=1
        with self.assertRaises(ValueError):section_budget(s,p)
