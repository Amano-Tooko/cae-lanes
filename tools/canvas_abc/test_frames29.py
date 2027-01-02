from unittest import TestCase
from copy import deepcopy
from frames29 import check,verify,extend


class FrameAudit(TestCase):
    def setUp(self):
        self.g=dict(edges=[[0,1],[1,2],[0,2]],samples=[[[0,0,0],[1,0,0]],[[1,0,0],[1,1,0]],[[0,0,0],[1,1,0]]],
                    faces=[dict(normal=[0,0,1],edges=[0,1])])
        self.r=dict(source='sample',face=0,normal=[0,0,1],reverse=False,flip=False,edges=[0,1],ends=self.g['samples'][:2])
        self.item=dict(id='I3',source='sample',attrs=[dict(axis=[1,0,0],discrete=self.r)])

    def test_drift(self):
        check(self.g,self.item,0)
        for change in [dict(face=1),dict(edges=[0,2]),dict(edges=[]),dict(edges=[1,1]),dict(normal=[0,1,0]),
                       dict(reverse=True),dict(ends=[]),dict(source='Other'),dict(flip=1)]:
            item=deepcopy(self.item)
            item['attrs'][0]['discrete'].update(change)
            with self.assertRaises(ValueError):check(self.g,item,0)

    def test_shared_normal_set(self):
        self.g['faces'].append(dict(normal=[0,0,1],edges=[2]))
        r=self.r
        r.update(faces=[0,1],edges=[0,2],ends=[self.g['samples'][j] for j in (0,2)])
        with self.assertRaises(ValueError):check(self.g,self.item,0)
        self.item['attrs'].append(dict(axis=[1,0,0],discrete=dict(r,face=1)))
        for i in range(2):check(self.g,self.item,i)
        self.item['attrs'][1]['discrete']['flip']=True
        with self.assertRaises(ValueError):check(self.g,self.item,0)

    def test_wrong_member(self):
        base=b'*Part, name=PI3\n*Orientation, name=DIR0, system=RECTANGULAR\n1,0,0,0,1,0\n3, 0.\n*End Part\n'
        mesh=dict(I3=dict(regions=[[91]],frames={'91':[1,0,0,0,1,0]}))
        draft=dict(items=[self.item])
        data=extend(base,draft,mesh)
        verify(data,base,draft,mesh)
        with self.assertRaises(ValueError):
            verify(data.replace(b'91,',b'92,'),base,draft,mesh)
