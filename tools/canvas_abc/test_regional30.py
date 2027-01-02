import unittest
from unittest.mock import patch
from types import SimpleNamespace
import regional30
import study28
import static29
from test_six29 import six
from assembly28 import support_screen
from deck28 import generate
from support29 import selection


class Regional(unittest.TestCase):
    def test_reader_envelope(self):
        p=dict(nodes=23979,modes=20,rows=781034,sizes={'a':32000})
        b=regional30.resources(p)
        self.assertGreater(b['scratch'],b['working'])
        with patch('shutil.disk_usage',return_value=SimpleNamespace(free=b['scratch']-1)):
            with self.assertRaises(ValueError):regional30.capacity('.',b)
        with self.assertRaises(ValueError):regional30.resources(dict(p,rows=1100000))
        with self.assertRaises(ValueError):regional30.resources(dict(p,rows=500))

    def test_reference_numbers(self):
        s=dict(draft=dict(couplings=[dict(control=['A','point',1]),{},dict(control=['B','point',0]),{}]))
        self.assertEqual(regional30.references(s),[2,4])

    def test_regions(self):
        d,m=six()
        raw=generate(d,m)
        state=dict(draft=d,meshes=m,version='one',proof=static29.digest(raw),supportScreen=support_screen(d,m))
        r=[['I25','all',0,[1,6]]]
        settings=dict(regions=r,exclude=True,steps=[[1,0,0,1],[1,1,0,0]],modes=6)
        sel=selection(state,r)
        ticket=dict(settings,regional=dict(stamp=sel['stamp']))
        self.assertEqual(regional30.unpack(state,ticket),settings)
        for change in (dict(exclude=False),dict(regions=[['I25','all',0,[2,6]]])):
            with self.assertRaises(ValueError):regional30.unpack(state,dict(ticket,**change))
        with self.assertRaises(ValueError):regional30.unpack(dict(state,version='new'),ticket)
        with self.assertRaises(ValueError):study28.build(raw,state,settings)
