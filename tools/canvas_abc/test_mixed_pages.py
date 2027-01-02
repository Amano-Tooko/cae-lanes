import json
import math
from pathlib import Path
import tempfile
import unittest
import mixed_pages as mp
from sol101 import digest


def fixture(n):
    nodes=[[i,0,0,0] for i in range(1,n+1)]
    rows=[['I1',i,[i*.01,-i*.02,i*.03]] for i in range(1,n+1)]
    data=dict(sourceJob='test',inp='proof',mesh={'I1':dict(nodes=nodes,cells=[])},
              steps=[dict(step='A',time=1,fields=dict(U=rows))],modes=[[1,22.,rows]])
    job=dict(jobId='test',requestId='testreq',proof='proof',digest='d',fieldHash='hash',
             summary=dict(inp='proof',steps=[dict(name='A')],freq=[22.]))
    return data,job


class Pages(unittest.TestCase):
    def test_bind(self):
        d,j=fixture(257)
        a=mp.page(d,j,'0/U/0',0,'')
        h=a['manifestHash']
        self.assertEqual(json.loads(mp.page(d,j,'0/U/0',1,h)['rows'])[0][1],257)
        for k,i,t in [('0/U/1',1,h),('M/1/0',1,h),('0/U/0',2,h),('0/U/0',True,h),
                      ('0/U/0',1,''),('0/U/0',0,h),('M/2/0',0,''),('0/U/-1',0,'')]:
            with self.assertRaises(ValueError):mp.page(d,j,k,i,t)
        for k in ('requestId','digest','jobId','fieldHash','proof'):
            with self.assertRaises(ValueError):mp.page(d,dict(j,**{k:'other'}),'0/U/0',1,h)

    def test_coverage(self):
        for case in ('duplicate','lost','nan','nonfinite'):
            d,j=fixture(3)
            r=d['steps'][0]['fields']['U']
            if case=='duplicate':r[1]=r[2]
            if case=='lost':r.pop()
            if case=='nan':r[0][2][0]=math.nan
            if case=='nonfinite':r[2][2][0]=math.inf
            with self.assertRaises(ValueError):mp.page(d,j,'0/U/0',0,'')

    def test_source(self):
        d,j=fixture(10)
        b=mp.encode(d).encode()
        h=digest(b)
        j.update(fieldHash=h,hashes={'preview.json':h})
        q=dict(jobId='test',mixedHash=h,proof='proof',selector='M/1/0',pageIndex=0,previous='')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'preview.json'
            p.write_bytes(b)
            mp.read_page(p.parent,j,q)
            for k in ('mixedHash','proof','jobId'):
                with self.assertRaises(ValueError):mp.read_page(p.parent,j,dict(q,**{k:'bad'}))
            p.write_bytes(b+b' ')
            with self.assertRaises(ValueError):mp.read_page(p.parent,j,q)

    def test_limit(self):
        d,j=fixture(mp.MAX_ROWS+1)
        with self.assertRaises(ValueError):mp.page(d,j,'0/U/0',0,'')
