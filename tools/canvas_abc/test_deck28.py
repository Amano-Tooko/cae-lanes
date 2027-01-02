"""Offline mesh conversion and readback tests. No CAE or solver."""
import copy
import unittest

from assembly_mesh import mesh as inspect_mesh
from deck28 import generate, audit


def sample():
    mat = dict(E=72000, nu=.31, density=2680)
    panel = dict(kind='shell', nodes=[[7, 0, 0, 0], [2, 6, 0, 0], [3, 6, 3, 0], [8, 0, 3, 0]],
                 elements=[[4, 7, 2, 3], [9, 7, 3, 8]], regions=[[4], [9]],
                 mapping=dict(point=[[7], [2], [3], [8]], edge=[[7, 2], [2, 3], [3, 8], [7, 8]],
                              face=[[2, 3, 7], [3, 7, 8]], body=[]))
    rib = dict(kind='wire', nodes=[[2, 6, 0, 0], [4, 0, 0, 0], [8, 3, 0, 0]],
               elements=[[4, 4, 8], [13, 8, 2]], regions=[[4, 13]],
               mapping=dict(point=[[2], [4]], edge=[[2, 4, 8]], face=[], body=[]))
    lower = dict(mat, angle=15, thickness=.4)
    upper = dict(mat, angle=90, thickness=.6, E=40000)
    pose = dict(t=[3, 7, 10], axis=[0, 1, 0], angle=90)
    a = dict(pose, id='I43', attrs=[dict(mat, thickness=1), dict(plies=[lower, upper])])
    b = dict(pose, id='I8', attrs=[dict(mat, radius=2, axis=[0, 0, 1])])
    draft = dict(items=[a, b], ties=[dict(master=['I43', 'face', 0], slave=['I8', 'edge', 0])],
                 couplings=[dict(rp=[0, 10, -2], dofs=[1, 3, 4, 6], region=['I43', 'edge', 2])])
    return draft, {'I43': panel, 'I8': rib}


class Export(unittest.TestCase):
    def test_assembly(self):
        d, m = sample()
        raw = generate(d, m)
        proof = audit(raw, d, m)
        self.assertEqual(proof['materials'], 4)
        self.assertEqual(proof['regions'], 3)
        self.assertEqual(proof['plies'], 2)
        self.assertEqual(proof['tieNodes'], 3)
        self.assertEqual(proof['coupledNodes'], 2)
        self.assertLess(proof['maxGap'], 1e-9)
        self.assertNotIn(b'*Step', raw)
        view = inspect_mesh(raw)
        self.assertEqual(len(view['objects']), 2)
        self.assertEqual(view['info']['referencePoints']['RP1'][0]['assemblyPosition'], ['0', '10', '-2'])
        self.assertIn(b'*Density\n2.68e-09', raw)

    def test_translation_and_projection(self):
        d, m = sample()
        # Nodal line through face interior, endpoints on the boundary.
        m['I8']['nodes'] = [[2, 6, 1, 0], [4, 2, 1, 0], [8, 3, 1, 0]]
        audit(generate(d, m), d, m)
        d['items'][1]['t'] = [3.2, 7, 10]
        with self.assertRaisesRegex(ValueError, 'unmatched'):
            generate(d, m)

    def test_wrong_mapping_or_connection(self):
        for mutation in ('counts', 'slave', 'same', 'swap', 'projection', 'parallel',
                         'empty', 'repeat', 'master', 'slave_coupling', 'ambiguous', 'unsafe'):
            d, m = sample()
            if mutation == 'counts':
                m['I43']['mapping']['face'][0][0] = 8
            if mutation == 'slave':
                d['ties'][0]['slave'][1] = 'point'
            if mutation == 'same':
                d['ties'][0]['slave'][0] = 'I43'
            if mutation == 'swap':
                d['ties'][0]['master'][2] = 1
            if mutation == 'projection':
                m['I8']['nodes'][2][3] = .001
            if mutation == 'parallel':
                d['items'][1]['attrs'][0]['axis'] = [1, 0, 0]
            if mutation == 'empty':
                d['couplings'][0]['dofs'] = []
            if mutation == 'repeat':
                d['ties'].append(copy.deepcopy(d['ties'][0]))
            if mutation == 'master':
                d['ties'][0]['master'][1] = 'edge'
            if mutation == 'slave_coupling':
                d['couplings'][0]['region'] = ['I8', 'edge', 0]
            if mutation == 'ambiguous':
                group = m['I43']
                group['nodes'].append([6, 6, 0, 0])
                group['mapping']['face'][0].append(6)
                group['regions'][0].append(31)
                group['elements'].append([31, 7, 6, 3])
            if mutation == 'unsafe':
                d['items'][0]['id'] = 'I1\n*Include'
            with self.subTest(mutation), self.assertRaises(ValueError):
                generate(d, m)

    def test_equal_count_drift(self):
        d, m = sample()
        raw = generate(d, m)
        for old, new in [
                ('*Nset, nset=NTARGET1, instance=I43\n3, 8', '*Nset, nset=NTARGET1, instance=I43\n2, 8'),
                ('I43.R0, SPOS', 'I43.R1, SPOS'), ('SPOS', 'SNEG'), ('3, 7, 10\n', '3, 9, 10\n'),
                ('1, 0, 10, -2', '1, 0, 11, -2'), ('3, 3\n4, 4', '3, 3\n5, 5'),
                ('position tolerance=0.00001', 'position tolerance=0.1'),
                ('0.6, 3, M3, 90.0', '0.6, 3, M3, 95.0'), ('40000, 0.31', '40001, 0.31'),
                ('*Beam Section, section=CIRC', '*Beam Section, section=RECT'),
                ('3, 7, 10, 3.0, 8.0, 10.0, 90', '3, 7, 10, 3.0, 8.0, 10.0, 0')]:
            corrupted = raw.replace(old.encode(), new.encode(), 1)
            self.assertNotEqual(corrupted, raw, old)
            with self.subTest(old), self.assertRaises(ValueError):
                audit(corrupted, d, m)
        for edited in [raw+b'*Step\n', raw+b'*Include, input=file\n', raw[:len(raw)//2]]:
            with self.assertRaises(ValueError):
                audit(edited, d, m)

    def test_solid(self):
        m = dict(kind='solid', nodes=[[1, 0, 0, 0], [2, 5, 0, 0], [3, 1, 1, 0], [4, 2, 2, 4]],
                 elements=[[21, 1, 2, 3, 4]], regions=[[21]],
                 mapping=dict(point=[[1], [2], [3], [4]], body=[[1, 2, 3, 4]],
                              edge=[[1, 2], [2, 3], [3, 1], [1, 4], [2, 4], [3, 4]],
                              face=[[1, 2, 3], [1, 2, 4], [1, 3, 4], [2, 3, 4]]))
        d = dict(items=[dict(id='I92', t=[0, 0, 0], axis=[0, 0, 1], angle=0,
                             attrs=[dict(E=8000, nu=.21, density=2100)])], ties=[], couplings=[])
        meshes = {'I92': m}
        self.assertEqual(audit(generate(d, meshes), d, meshes)['elements'], 1)


    def test_reused_source_has_independent_assignments(self):
        draft, meshes = sample()
        clone = copy.deepcopy(draft['items'][1])
        clone.update(id='I9', t=[3, 10, 10])
        clone['attrs'][0]['radius'] = 2.5
        draft['items'].append(clone)
        draft['ties'].append(dict(master=['I43', 'face', 1], slave=['I9', 'edge', 0]))
        meshes['I9'] = copy.deepcopy(meshes['I8'])
        raw = generate(draft, meshes)
        report = audit(raw, draft, meshes)
        self.assertEqual((report['instances'], report['tieNodes']), (3, 6))
        self.assertEqual(draft['items'][1]['attrs'][0]['radius'], 2)
        with self.assertRaises(ValueError):
            audit(raw.replace(b'2.5', b'2'), draft, meshes)


def native(path):
    """Read-only optional cross-check of the native sample suite at two mesh scales."""
    from pathlib import Path
    import json
    for directory in ('test', 'fine'):
        root = Path(path)/directory
        material = dict(E=70000, nu=.3, density=2700)
        meshes, items = {}, []
        for i, part in enumerate(('Panel','Rail','Tank','Kite','Vane','Dogleg'), 1):
            folder, name = root/part, 'I%d'%i
            mesh = json.loads((folder/'mesh.json').read_bytes())
            kind = json.loads((folder/'geometry.json').read_bytes())['kind']
            props = dict(wire=dict(axis=[0,0,1], radius=1), shell=dict(thickness=1), solid={})[kind]
            meshes[name] = dict(mesh, kind=kind)
            attrs = [dict(material, **props) for _ in mesh['regions']]
            item = dict(id=name, attrs=attrs, angle=25, t=[3,4,5], axis=[0,0,1])
            items.append(item)
            cfg = dict(items=[item], ties=[], couplings=[])
            m = {name:meshes[name]}
            print(directory, part, audit(generate(cfg,m), cfg,m)['elements'])
        combined = {k:meshes[k] for k in ['I1','I2']}
        cfg = dict(items=items[:2], ties=[dict(master=['I1','face',0], slave=['I2','edge',0])],
                   couplings=[dict(region=['I1','edge',5], dofs=[1,2,3,6], rp=[0,1,2])])
        print(audit(generate(cfg,combined),cfg,combined))


if __name__ == '__main__':
    unittest.main()
