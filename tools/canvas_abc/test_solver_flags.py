import unittest
from copy import deepcopy
from solver_flags import distortion


class SolverFlags(unittest.TestCase):
    def setUp(self):
        self.text="""***WARNING: 2 elements are distorted. See element set
 WarnElemDistorted.
 Distorted isoparametric elements

 Element     Min/max angle   Adjusted nodes
 ----------- ------------ -----------------
    RIB-B.54   138.120  NO
    RIB-A.54    35.600  YES

"""
        self.receipt=dict(inp='input',odb='db',sets={'WarnElemDistorted':[
            ['RIB-A',54,'S3',[1,8,5]],['RIB-B',54,'S4R',[3,5,7,8]]]})
        self.objects=[dict(name='RIB-A',labels=[1,5,8],faces=[[54,1,[0,2,1]]]),
                      dict(name='RIB-B',labels=[8,7,5,3],faces=[[54,1,[3,2,1,0]]])]

    def test_join_not_geometry_threshold(self):
        result=distortion(self.text,self.receipt,self.objects,'input','db')
        self.assertEqual(result,[['RIB-A',54,35.6],['RIB-B',54,138.12]])

    def test_missing_mixed_and_ambiguous(self):
        for text in ('',self.text.replace('RIB-A','RIB-B'),self.text.replace('RIB-A','RIB-C'),
                     self.text.split('RIB-B')[0],self.text.replace('2 elements','3 elements')):
            with self.assertRaises(ValueError):
                distortion(text,self.receipt,self.objects,'input','db')
        for change in [dict(inp='stale'),dict(odb='wrong'),dict(sets={}),dict(sets=None)]:
            with self.assertRaises(ValueError):
                distortion(self.text,dict(self.receipt,**change),self.objects,'input','db')
        for models in [[],self.objects[1:],self.objects*2,deepcopy(self.objects)]:
            if len(models)==2:models[0]['labels'].reverse()
            with self.assertRaises(ValueError):
                distortion(self.text,self.receipt,models,'input','db')
