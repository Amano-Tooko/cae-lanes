"""Ordinary native compare path, synthetic data only. No CAE or authorization."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from native_review09 import compare, write

# A rotated mast has two anchors and two separate satellite surface regions.
DECK = """*Heading
*Part, name=Grove
*Node
11,0,0,0
13,0,0,4
19,0,0,8
*Element,type=B31
41,11,13
45,13,19
*Elset,elset=Spine
41,45
*Nset,nset=Pelican
11
*Nset,nset=Tern
19
*Nset,nset=Safety
11,13
** Section: Shaft
*Beam Section,elset=Spine,material=Ash,section=CIRC
2
1,0,0
*End Part
*Part, name=Reef
*Node
70,1,0,0
80,2,2,0
90,3,0,0
95,5,2,0
*Element,type=S3
14,70,90,80
17,90,95,80
*Elset,elset=Cover
14,17
*Nset,nset=Delta
70,80
*Nset,nset=Bay
90,95
** Section: Sail
*Shell Section,elset=Cover,material=Ash
0.7,5
*End Part
*Assembly,name=Air
*Instance,name=Long,part=Grove
4,5,1
0,0,0,1,0,0,90
*End Instance
*Instance,name=Other,part=Grove
4,5,1
0,0,0,1,0,0,90
*End Instance
*Instance,name=Canvas,part=Reef
*End Instance
*Surface,type=NODE,name=Lower
Canvas.Delta,1.
*Surface,type=NODE,name=Upper
Canvas.Bay,1.
*Coupling,constraint name=Grip,ref node=Long.Pelican,surface=Lower
*Kinematic
1,3
*Coupling,constraint name=Clamp,ref node=Long.Tern,surface=Upper
*Kinematic
1,6
*End Assembly
"""
ROWS = [dict(tag='Mesh', part=p, kind='seed', value=9) for p in ['Grove','Reef']] + [
    dict(tag='Beam',part='Grove',name='Shaft',attr='r',kind='factor',value=2),
    dict(tag='Shell',part='Reef',name='Sail',attr='thickness',kind='factor',value=.7)]
NEW = DECK.replace('11','311').replace('19','319').replace('41','381').replace('45','385')
SPLIT = DECK.replace('13,0,0,4','12,0,0,2\n13,0,0,4').replace(
    '41,11,13','51,11,12\n52,12,13').replace('41,45','51,52,45').replace('11,13\n**','11,12,13\n**')
PAIR = (dict(part='Grove',ids=[41]),dict(part='Grove',ids=[51,52]))


class ReferenceTests(unittest.TestCase):
    def compare(self, base, edited, changes=(0,), split=None):
        with TemporaryDirectory() as tmp:
            a,b = Path(tmp)/'a',Path(tmp)/'b'
            for folder, deck in [(a,base),(b,edited)]:
                folder.mkdir()
                (folder/'Review.inp').write_bytes(deck.encode())
                write(folder/'regions.json',[])
                for name in ('before','after'):
                    write(folder/(name+'.json'),ROWS)
            return compare(a,b,ROWS,{str(i):9 for i in changes},beam_split=split)

    def test_renamed_rotated_two_anchors(self):
        for x,y in [(DECK,NEW),(DECK.replace('Long','Rod-88'),NEW.replace('Long','Rod-88'))]:
            d = self.compare(x,y)
            self.assertEqual([(r['before'],r['after']) for r in d['referenceRemap']],[(11,311),(19,319)])
            self.assertFalse(d['eligible'])

    def test_split_only_proven_straight_edge(self):
        d=self.compare(DECK,SPLIT,split=PAIR)
        self.assertNotIn('referenceRemap',d)
        with self.assertRaises(ValueError):
            self.compare(DECK,SPLIT)
        for old,new in [('12,0,0,2','12,0,0,3'),('52,12,13','52,13,12'),('11,12,13','11,13')]:
            with self.subTest(new=new),self.assertRaises(ValueError):
                self.compare(DECK,SPLIT.replace(old,new),split=PAIR)
        with self.assertRaises(ValueError):
            self.compare(DECK,SPLIT.replace('11','311'),split=PAIR)

    def test_reject_anchor(self):
        for name,old,new in [
            ('missing','311\n*Nset','99\n*Nset'),
            ('multiple','311\n*Nset','311,13\n*Nset'),
            ('coincident','13,0,0,4','14,0,0,0\n13,0,0,4'),
            ('inexact','311,0,0,0','311,0,0,1e-17'),
            ('wrong owner','Long.Tern','Other.Tern'),
            ('alias','319\n*Nset','311\n*Nset'),
            ('same count','311\n*Nset','13\n*Nset'),
            ('reversed','381,311,13','381,13,311'),
            ('neighbor','13,0,0,4','13,0,0,4.00000000000000001'),
            ('changed membership','311,13\n**','319,13\n**'),
            ('swapped surface','surface=Lower','surface=Upper'),
            ('dof','1,3\n*Coupling','2,3\n*Coupling'),
            ('no anchor','Long.Pelican','Long.Void'),
            ('transform','4,5,1','4,5,2')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.compare(DECK,NEW.replace(old,new))

    def test_no_label_change_still_checked(self):
        with self.assertRaisesRegex(ValueError,'position'):
            self.compare(DECK,DECK.replace('11,0,0,0','11,0,1,0'))

    def test_induced_region(self):
        for old,new in [('70,80\n*Nset','70,90\n*Nset'),('14,70,90,80','14,70,80,90'),
                        ('80,2,2,0','80,2,2,1'),('95,5,2,0','95,2,2,0')]:
            with self.subTest(new=new),self.assertRaises(ValueError):
                self.compare(DECK,NEW.replace(old,new),(0,1))

    def test_unsupported_declaration_in_both_decks(self):
        for old,new in [('1,3\n*Coupling','1,7\n*Coupling'),('name=Grip','name=Clamp'),
                        ('Long.Tern','Long.Pelican'),('*Kinematic','*Kinematic, local=foo'),
                        ('*End Assembly','*End Assembly\n*Cload\nLong.11,1,2')]:
            with self.subTest(new=new),self.assertRaises(ValueError):
                self.compare(DECK.replace(old,new),NEW.replace(old,new))

if __name__=='__main__':
    unittest.main()
