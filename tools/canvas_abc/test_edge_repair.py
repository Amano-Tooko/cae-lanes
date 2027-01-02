"""Synthetic edge identities, independent of assembly names and numbering."""
from unittest import TestCase
from edge_review14 import remap_beam


def example(labels, nodes=(8, 12, 20), part='Pole'):
    a,b,c=nodes
    u,v=labels
    return f"""*Part,name={part}
*Node
{a},0.,0.,0.
{b},0.,20.,0.
{c},0.,40.,0.
*Element,type=B31
{u},{a},{b}
{v},{b},{c}
*Elset,elset=Tube
{u},{v}
*End Part
""".encode('ascii')


class BeamMap(TestCase):
    def test_new_labels(self):
        original=example((101,102))
        fresh=example((72,21),(7,34,2))
        self.assertEqual(remap_beam(original,fresh,dict(part='Pole',ids=[101,102])),[72,21])

    def test_reject_drift(self):
        original=example((101,102))
        fresh=example((72,21),(7,34,2))
        for other in (
                fresh.replace(b'Pole',b'Different'),
                fresh.replace(b'20.',b'20.00001'),
                fresh.replace(b'72,7,34',b'72,34,7'),
                fresh.replace(b'Tube',b'Strap'),
                fresh.replace(b'72,7,34',b'72,7,34\n88,7,34'),
                fresh.replace(b'21,34,2',b'21,35,2').replace(b'34,0.,20.,0.',b'34,0.,20.,0.\n35,0.,20.,0.')):
            with self.subTest(body=other),self.assertRaises(ValueError):
                remap_beam(original,other,dict(part='Pole',ids=[101,102]))

    def test_overlapping_old_and_new_ranges(self):
        # Reusing a valid label could pick a different segment, with identical element count.
        original=example((3,4))
        fresh=example((4,5))
        self.assertEqual(remap_beam(original,fresh,dict(part='Pole',ids=[3,4])),[4,5])
        with self.assertRaises(ValueError):
            remap_beam(original,fresh,dict(part='Pole',ids=[4,3]))
