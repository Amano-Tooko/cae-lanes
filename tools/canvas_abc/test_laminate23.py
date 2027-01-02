import unittest
import numpy as np
from laminate23 import fields,groups,POINTS,MID,region_points,topology
from budget23 import verify_stream
from mixed_pages import field_rows
from mixed_atlas import order
from frames29 import project_shell_axes
from static29 import gravity_scope


class Profile(unittest.TestCase):
    def setUp(self):
        self.m={'I5':dict(kind='shell',elements=[[1,1,2,3,4],[2,1,3,5],[3,1,2]],wires=[0])}
        self.m['I5']['regions']=[[1,2],[3]]
        self.s=dict(meshes=self.m,draft=dict(items=[dict(id='I5',attrs=[
            dict(plies=[dict(thickness=1.)]*9),dict(box=True)])]))
        rows=[['I5',e,1,i,('Mid, (fraction = 0.0)' if i==14 else 'fraction = %.6f'%((i-14)/13.5))+', Layer = '+str((i+1)//3),[float(e)]]
              for e in (1,2) for i in MID]+[['I5',3,1,1,'Bottom Right Corner',[3.]]]
        self.step=dict(S=rows,E=rows,step='GRAV1',time=1)
        self.d=dict(mesh={'I5':dict(cells=self.m['I5']['elements'])},steps=[self.step])
        self.summary=dict(steps=[dict(name='GRAV1')],laminate23=True)

    def test_empty_save(self):
        self.assertFalse(gravity_scope(dict(draft={},version='v')))
        self.assertFalse(topology({}))

    def test_points(self):
        self.assertEqual(region_points({'box':[]}),[1])
        with self.assertRaises(ValueError):region_points({'axis':[], 'plies':[{}]*8})
        self.assertEqual(fields(self.step,self.s)[0],2)

    def test_mixed_cell_selector(self):
        for tag,n in [('S3/2',2),('S4R/26',1),('B31/1',3)]:
            row,=list(field_rows(self.d,self.summary,'0/S/'+tag))
            self.assertEqual(row[0],['I5',n,n])
        for tag in ['S4R/3','B31/5','S3/1','S4R/02']:
            with self.assertRaises(ValueError):list(field_rows(self.d,self.summary,'0/S/'+tag))

    def test_wrong_layer(self):
        self.step['S'][1][4]='Mid, (fraction = 0.0), Layer = 7'
        with self.assertRaises(ValueError):fields(self.step,self.s)

    def test_duplicate(self):
        self.step['E'][4]=self.step['E'][3]
        with self.assertRaises(ValueError):fields(self.step,self.s)

    def test_layer_fraction(self):
        from laminate23 import check_midpoint,midpoint_map
        self.s['draft']['items'][0]['attrs'][0]['plies']=[dict(thickness=t) for t in [2,1,1,1,1,1,1,1,2]]
        z=midpoint_map(self.s)['I5',1][0]
        check_midpoint('fraction = -0.818182, Layer = 1',1,z)
        for bad in ('fraction = -0.888889, Layer = 1','Mid, (fraction = 0.0), Layer = 1',
                    'Layer = 1','Top, (fraction = -0.818182), Layer = 1'):
            with self.assertRaises(ValueError):check_midpoint(bad,1,z)

    def test_wrong_side(self):
        self.step['S'][0][4]='Top, (fraction = 1.0), Layer = 1'
        with self.assertRaises(ValueError):fields(self.step,self.s)

    def test_stream(self):
        rows=[[1,[0.]],[2,[1.]]]
        self.assertEqual(list(verify_stream(rows,[[1],[2]],1)),rows)
        for bad in [rows[::-1],rows[1:],rows+rows,rows[:1]*2,[[1,[float('nan')]],rows[1]]]:
            with self.assertRaises(ValueError):list(verify_stream(bad,[[1],[2]],1))
