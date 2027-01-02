import unittest
from test_six29 import six
from assembly28 import support_screen
from deck28 import generate
from static29 import digest
from study28 import build

class ReviewStudy(unittest.TestCase):
    def test_nonrib(self):
        d,m=six()
        raw=generate(d,m)
        state=dict(draft=d,meshes=m,version='test',proof=digest(raw),supportScreen=support_screen(d,m))
        s=dict(regions=[['I25','edge',1,[1,2,3,4,5,6]]],steps=[[9820,0,0,-1],[123,0,1,0]],modes=20,exclude=False)
        with self.assertRaises(ValueError):build(raw,state,s)
