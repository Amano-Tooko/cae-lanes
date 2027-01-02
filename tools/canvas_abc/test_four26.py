import unittest
import four26
import laminate23


class MixedProfile(unittest.TestCase):
    def setUp(self):
        self.shell={'thickness':1.}
        self.ply={'axis':[1,0,0],'plies':[dict(thickness=.3)]*9}
        self.box={'axis':[0,1,0],'box':[4,4,.4,.4,.4,.4]}
        self.circle={'axis':[0,0,1],'radius':2.}
        self.ms=dict(mapping=dict(face=[[],[]]),regions=[[40],[26],[6],[7]],
                     elements=[[40,1,2,3],[26,1,2,5,4],[6,1,2],[7,2,3]])
        self.state=dict(meshes={'I8':self.ms},draft=dict(items=[dict(id='I8',
                        attrs=[self.shell,self.ply,self.box,self.circle])]))

    def test_legacy_restricted(self):
        for a in (self.shell,self.circle):
            with self.assertRaises(ValueError):laminate23.region_points(a)

    def test_sections(self):
        table=four26.mapping(self.state)
        self.assertEqual(four26.points(table['I8',40]),[1,5])
        self.assertEqual(four26.points(table['I8',7]),[3,7,11,15])
        self.assertEqual(four26.points(table['I8',6]),[1])
        self.assertEqual(four26.points(table['I8',26]),list(range(2,27,3)))

    def test_wrong_region(self):
        self.ms['regions']=[[40],[7],[6],[26]]
        with self.assertRaises(ValueError):four26.mapping(self.state)

    def test_overlap(self):
        self.ms['regions'][2]=[6,7]
        with self.assertRaises(ValueError):four26.mapping(self.state)

    def test_type(self):
        with self.assertRaises(ValueError):four26.points(dict(self.circle,box=[]))
        with self.assertRaises(ValueError):four26.points(dict(self.ply,plies=[{}]*8))
        with self.assertRaises(ValueError):four26.points(dict(self.circle,axis=[0,0,.2]))

    def test_face(self):
        four26.position(self.shell,5,'SPOS, (fraction = 1.0)')
        four26.position(self.shell,1,'SNEG, (fraction = -1.0)')
        with self.assertRaises(ValueError):four26.position(self.shell,1,'SPOS, (fraction = 1.0)')
        with self.assertRaises(ValueError):four26.position(self.shell,5,'SPOS, (fraction = -1.0)')

    def test_beam(self):
        four26.position(self.circle,11,'Rel. radius = 1.0000, Angle = 90.0000')
        with self.assertRaises(ValueError):four26.position(self.circle,11,'Rel. radius = 1.0000, Angle = 0.0000')
        with self.assertRaises(ValueError):four26.position(self.box,1,'SNEG, (fraction = -1.0)')
