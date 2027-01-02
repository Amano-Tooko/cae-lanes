"""Regional review stays separate from a solver-authorized gravity study."""
import unittest
from test_six29 import six
from assembly28 import support_screen
from deck28 import generate
from static29 import review_regions,review_input,inspect_review,digest


class Review(unittest.TestCase):
    def setUp(self):
        d,m=six()
        self.raw=generate(d,m)
        self.state=dict(draft=d,meshes=m,version='test',proof=digest(self.raw),supportScreen=support_screen(d,m))
        self.s=dict(regions=[['I25','all',0,[1,6]]],steps=[[9820,.1,.994987,0],[123,0,1,0]],modes=20,exclude=True)

    def test_conflict(self):
        with self.assertRaises(ValueError):
            review_regions(self.state,dict(self.s,exclude=False))
        rows,hits=review_regions(self.state,self.s)
        self.assertEqual(len(hits),6)
        self.assertEqual(rows,[('I25',1,[10]),('I25',6,[10])])
        for r in (['I25','all',0,[1]],['I25','edge',30,[2]],['I99','all',0,[6]],['I25','all',0,[7]]):
            with self.assertRaises(ValueError):
                review_regions(self.state,dict(self.s,regions=self.s['regions']+[r]))

    def test_distinct_dofs(self):
        test=dict(self.s,regions=[['I10','edge',2,[6]]],exclude=False)
        self.assertFalse(review_regions(self.state,test)[1])
        with self.assertRaises(ValueError):
            review_regions(self.state,dict(test,exclude=True))
        with self.assertRaises(ValueError):
            review_regions(self.state,dict(test,regions=[['I10','edge',2,[1]]]))

    def test_roundtrip(self):
        data=review_input(self.raw,self.state,self.s)
        check=inspect_review(data,self.raw,self.state,self.s)
        self.assertFalse(check['eligible'])
        self.assertNotEqual(check['norms'][0],1)
        for wrong in [data.replace(b'20,',b'19,'),data.replace(b'9820.0',b'9000.0')]:
            with self.assertRaises(ValueError):
                inspect_review(wrong,self.raw,self.state,self.s)
    def test_embedded_beams_do_not_enable_execution(self):
        from static29 import review_scope,gravity_scope
        state=dict(proof='preview',meshes={'alpha':dict(kind='shell'),'beta':dict(kind='shell')})
        self.assertTrue(review_scope(state))
        self.assertFalse(gravity_scope(state))
        state['meshes']['beta']['kind']='solid'
        self.assertFalse(review_scope(state))
