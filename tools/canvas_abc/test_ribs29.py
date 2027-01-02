from unittest import TestCase

from assembly28 import reinforce, audit_chain, with_ribs, check_props
from deck28 import generate, audit
from test_deck28 import sample


class Stringers(TestCase):
    def setUp(self):
        d,m=sample()
        self.g=dict(kind='shell',points=[[0,0,0],[6,0,0],[6,3,0],[0,3,0]],edges=[[0,1],[1,2],[2,3],[3,0]],faces=[dict(edges=[0,1,4]),dict(edges=[4,2,3])])
        self.g['edges']+=[[0,2]]
        self.g['samples']=[[[0,0,0],[1,0,0]]]*5
        self.m=m['I43']
        self.m['mapping']['edge'].append([7,3])
        self.item=d['items'][0]
        self.item['ribs']=[4]
        self.box=dict(box=[2,3,.1,.2,.3,.4],axis=[0,0,1],density=2600,E=70000,nu=.3)
        self.item['attrs'].append(self.box)

    def test_shared_edge(self):
        mesh=reinforce(self.g,self.item,self.m)
        self.assertEqual(len(mesh['nodes']),4)
        self.assertEqual(mesh['elements'][-1],[10,7,3])
        d=dict(items=[self.item],ties=[],couplings=[])
        m={'I43':mesh}
        raw=generate(d,m)
        self.assertEqual(audit(raw,d,m)['elements'],3)
        with self.assertRaises(ValueError):
            audit(raw.replace(b'10, 7, 3',b'10, 7, 2'),d,m)

    def test_mismatch(self):
        for ids in ([4,4],[5],[-1],[False]):
            with self.assertRaises(ValueError):
                with_ribs(self.g,dict(ribs=ids))
        self.m['mapping']['edge'][4]=[7,2]
        with self.assertRaises(ValueError):
            reinforce(self.g,self.item,self.m)
        with self.assertRaises(ValueError):
            check_props(with_ribs(self.g,self.item),2,dict(self.box,box=[2,2,1,1,1,1]))

    def test_cycles(self):
        audit_chain([(0,1),(1,2),(2,0)],range(3),[0,0])
        with self.assertRaises(ValueError):
            audit_chain([(0,1),(1,2),(2,0),(3,4),(4,5),(5,3)],range(6),[0,0])
