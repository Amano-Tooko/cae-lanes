import unittest
from test_six29 import six
from assembly28 import support_screen
from deck28 import generate
from static29 import review_input,inspect_review,digest
from topology27 import inspect
from resource27 import budget

class LargeReview(unittest.TestCase):
    def test_independent_beams(self):
        d,m=six()
        for panel in d['items'][::2]:
            panel['attrs'][1]=dict(plies=[dict(E1=135000,E2=9000,nu12=.28,G12=5000,G13=4500,G23=3300,density=1580,angle=45,thickness=.4)]*9,axis=[1,0,0])
        raw=generate(d,m)
        state=dict(draft=d,meshes=m,version='test',proof=digest(raw),supportScreen=support_screen(d,m))
        s=dict(regions=[['I25','all',0,[1,6]]],steps=[[9820,.1,.994987,0],[123,0,1,0]],modes=20,exclude=True)
        doc=review_input(raw,state,s)
        state['diagnosticCopy']=inspect_review(doc,raw,state,s)
        report=inspect(state,raw,doc)
        self.assertEqual(len(report['locations']),3)
        self.assertEqual(report['report']['excluded'],6)
        self.assertFalse(report['eligible'])
        self.assertLess(report['loads']['rank'],report['loads']['columns'])
        state['diagnosticCopy']['revision']='stale'
        with self.assertRaises(ValueError):inspect(state,raw,doc)

    def test_cost(self):
        p=dict.fromkeys(['mesh','source','input','journal'],'d'*64)
        p.update(version='Abaqus/Standard 2022',strain=False,nodes=24000,modes=20,
                 sizes={'S4R@I1.R0':20000},points={'S4R@I1.R0':list(range(2,27,3))},rows=984000)
        self.assertEqual(budget(p),984000)
        for change in [dict(strain=True,rows=1344000),dict(rows=0),dict(points={'S4R@I1.R0':[1]}),
                       dict(modes=21),dict(nodes=33000),dict(input=''),dict(journal=''),dict(version='other')]:
            with self.assertRaises(ValueError):budget(dict(p,**change))
