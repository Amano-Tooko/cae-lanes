"""Independent checks for the public prismatic bar only, never a general certificate."""
from pathlib import Path
import json
import math
import sys
import tempfile
import shutil

import numpy as np
from scipy.sparse import bmat, coo_matrix, csr_matrix
from scipy.sparse.linalg import eigsh, spsolve

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = ROOT / 'build/mech-qa'
NODE = shutil.which("node")
EXACT = math.sqrt(200e9 / 7850) / (4 * .060)


def assembly(x, t, centroid=False, volume=12000, nu=0.):
    # Conventional engineering-strain matrix, independent of the JS kernel.
    pos = x[t]
    v = np.abs(np.linalg.det(pos[:, 1:] - pos[:, :1])) / 6
    assert np.isclose(sum(v), volume)
    g = np.linalg.inv(np.concatenate((np.ones((*t.shape, 1)), pos), axis=2))[:, 1:]
    b = np.zeros((len(t), 6, 12))
    for i in range(3):
        b[:, i, i::3] = g[:, i]
        j = (i+1) % 3
        b[:, 3+i, i::3], b[:, 3+i, j::3] = g[:, j], g[:, i]
    mu = 1e5 / (1+nu)
    d = np.diag([2*mu]*3 + [mu]*3)
    d[:3, :3] += 2*mu*nu/(1-2*nu)
    k = b.transpose(0, 2, 1) @ d @ b
    coef = np.full((4, 4), 1/16) if centroid else (np.ones((4, 4)) + np.eye(4))/20
    m = np.kron(coef * 7850e-12, np.eye(3))
    dofs = (t[:, :, None]*3 + np.arange(3)).reshape(-1, 12)
    i, j = np.broadcast_arrays(dofs[:, :, None], dofs[:, None, :])
    return [coo_matrix(((e*v[:, None, None]).ravel(), (i.ravel(), j.ravel())),
                       shape=(x.size, x.size)).tocsr() for e in (k, m)]


def load_face(x, t, on_face, force):
    # Convex outer flat faces of the reference solids. Reconstruct triangular
    # patches from all tetrahedra, without using the client's load weights.
    from itertools import combinations
    nodes = np.zeros(len(x))
    for col in combinations(range(4), 3):
        tri = t[:, col]
        tri = tri[np.all(on_face[tri], axis=1)]
        xyz = x[tri]
        a = np.linalg.norm(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]), axis=1)/2
        np.add.at(nodes, tri.ravel(), np.repeat(a/3, 3))
    assert nodes.sum() > 0
    return (nodes[:, None] / nodes.sum()) * force


def contact(path, gap=0, side=0):
    """Independent multiplier formulation for the matching two-bar patch."""
    data = json.loads(path.read_bytes())
    for r in data.get('levels', data.get('fields')):
        x, t = np.array(r['X'], float), np.array(r['T'])
        x -= x.min(0)
        k, _ = assembly(x, t, volume=24000)
        left = np.isclose(x[:, 0], 0)
        right = np.isclose(x[:, 0], 120+gap)
        second = np.arange(len(x)) >= len(x)//2
        free = ~np.column_stack((left, left | right, left | right)).ravel()
        f = load_face(x, t, right, [-2000, 0, 0])
        if side:
            f += load_face(x, t, second & np.isclose(x[:, 1], 0), [0, side, 0])
        a = np.where(~second & np.isclose(x[:, 0], 60))[0]
        b = np.where(second & np.isclose(x[:, 0], 60+gap))[0]
        pairs = [(i, next(j for j in a if np.allclose(x[i, 1:], x[j, 1:]))) for i in b]
        c = np.zeros((len(b), x.size))
        for row, (i, j) in enumerate(pairs):
            c[row, 3*i], c[row, 3*j] = 1, -1
        active = np.ones(len(b), dtype=bool)
        for _ in range(30):
            g = csr_matrix(c[active][:, free])
            system = bmat([[k[free, :][:, free], -g.T], [g, None]], format='csc')
            sol = spsolve(system, np.r_[f.ravel()[free], np.full(sum(active), -gap)])
            u, normal = np.zeros(x.size), np.zeros(len(b))
            u[free], normal[active] = sol[:sum(free)], sol[sum(free):]
            opening = c@u + gap
            if normal.min() < -1e-8:
                active[np.argmin(normal)] = False
            elif opening.min() < -1e-10:
                active[np.argmin(opening)] = True
            else:
                break
        else:
            raise AssertionError('Contact did not equilibrate')
        report = {q['i']: q for q in r['joint']['contact']}
        delta = max(abs(report[i]['normal']-h) for i, h in zip(b, normal))
        diff = max(abs(u-np.array(r['U']).ravel()))
        print(path.stem, r['level'], 'active', sum(active), '/', len(active),
              'max normal diff N', delta, 'max U diff mm', diff)
        assert diff < 1e-9 and delta < 1e-5 and abs(normal.sum()-2000) < 1e-6
        assert abs(r['energy'] - u@(k@u)/2) < 1e-7


def tapered():
    """A taper with a sloping loaded face cannot use the straight Z extrusion shortcut."""
    import subprocess
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from solid.volume import compute
    folder = Path(tempfile.mkdtemp(prefix='taper-', dir=OUT))
    body = json.loads((OUT/'press.json').read_bytes())['p']['bodies'][0]
    for i in (5, 6):
        body['v'][3*i+2] = 7
    body.update(volume=10200, nu=.3)
    request = dict(type='mesh-study-1', parts=[{k: body[k] for k in ('v', 't', 'volume')}])
    assert len(list(compute(request, folder))) == 3
    p = dict(analysis='static', bodies=[body], conditions=[
        dict(part=0, face=5, kind='fix', v=[0, 0, 0]),
        dict(part=0, face=3, kind='force', v=[1400, 0, 0]),
        dict(part=0, face=1, kind='pressure', v=[.05, 0, 0])])
    (folder/'p.json').write_text(json.dumps(p))
    driver = """
const fs=require('node:fs'),fe=require('./tools/canvas_abc/solid/advanced.js')
const M=new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync('build/abc/fem/band.wasm'))).exports
const read=f=>JSON.parse(fs.readFileSync(process.argv[1]+'/'+f+'.json'))
const p=read('p'),fields=[5,8,12].map((k,i)=>fe.solve(M,p,k,read(i+'/field').meshes))
fs.writeFileSync(process.argv[1]+'/result.json',JSON.stringify({fields,verdict:fe.assessment(p,fields)}))
"""
    assert NODE, 'Node.js is required for the taper check'
    subprocess.run([NODE, '-e', driver, str(folder)], cwd=ROOT, check=True)
    results = json.loads((folder/'result.json').read_bytes())
    for r in results['fields']:
        x, t = np.array(r['X']), np.array(r['T'])
        k, _ = assembly(x, t, volume=10200, nu=.3)
        free = ~supports(x, False)
        f = load_face(x, t, np.isclose(x[:, 0], 60), [1400, 0, 0])
        f += load_face(x, t, np.isclose(x[:, 2]+.05*x[:, 0], 10), [-3, 0, -60])
        u = spsolve(k[free, :][:, free], f.ravel()[free])
        diff = max(abs(u-np.array(r['U']).ravel()[free]))
        print(folder.name, r['level'], 'max U diff mm', diff, 'reaction N', r['reaction'])
        assert diff < 1e-8 and np.allclose(r['reaction'], [-1397, 0, 60], atol=1e-6)
    print('taper mesh check', results['verdict'])


def supports(x, guided):
    fixed = np.repeat((abs(x[:, :1]-x[:, 0].min()) < 1e-7), 3, axis=1)
    if guided:
        for d in (1, 2):
            fixed[:, d] |= (abs(x[:, d]-x[:, d].min()) < 1e-7) | (abs(x[:, d]-x[:, d].max()) < 1e-7)
    return fixed.ravel()


def bar_deck(x, t, fixed):
    # Keep the exported connectivity. Only the boundary detection is independent.
    lines = ['*HEADING', 'Axial modes', '*NODE']
    lines.extend(f'{i},' + ','.join(f'{v:.11g}' for v in p) for i, p in enumerate(x, 1))
    lines.append('*ELEMENT,TYPE=C3D4,ELSET=ALL')
    lines.extend(f'{i},' + ','.join(str(k+1) for k in c) for i, c in enumerate(t, 1))
    lines.extend(['*MATERIAL,NAME=A', '*ELASTIC', '200000.,0.', '*DENSITY', '7.85e-9',
                  '*SOLID SECTION,ELSET=ALL,MATERIAL=A', '*BOUNDARY'])
    lines.extend(f'{k//3+1},{k%3+1},{k%3+1}' for k in np.where(fixed)[0])
    lines.extend(['*STEP', '*FREQUENCY', '4', '*NODE FILE', 'U', '*END STEP'])
    return '\n'.join(lines)+'\n'


def reference(x, t, fixed):
    from cae_lanes import calculix
    folder = Path(tempfile.mkdtemp(prefix='ccx-mode-', dir=OUT))
    (folder/'solid.inp').write_text(bar_deck(x, t, fixed), encoding='ascii')
    calculix.run_ccx(folder, calculix.solver(strict=True), 'solid')
    data = (folder/'solid.dat').read_text().splitlines()
    values = [float(s[3]) for line in data if len(s := line.split()) == 5 and s[0].isdigit()][:4]
    assert len(values) == 4
    print(folder.name, 'CCX Hz', values)
    return np.array(values)


def verify(path, guided, ccx=False):
    data = json.loads(path.read_bytes())
    for r in data.get('levels', data.get('fields')):
        x, t = np.array(r['X']), np.array(r['T'])
        fixed = supports(x, guided)
        k, m = (a[~fixed, :][:, ~fixed] for a in assembly(x, t))
        values, ref = eigsh(k, M=m, k=4, sigma=0, which='LM', v0=np.random.default_rng(123).normal(size=k.shape[0]))
        target = np.sqrt(values)/(2*math.pi)
        shape = np.array([u['U'] for u in r['modes']]).reshape(4, -1).T
        assert np.max(np.abs(shape[fixed])) < 1e-10
        v = shape[~fixed]
        f = np.array([u['hz'] for u in r['modes']])
        mac = np.diag(ref.T @ (m @ v))**2 / np.diag(v.T @ (m @ v))
        ratio = np.abs(f/target - 1)
        res = np.linalg.norm(k@v - (m@v)*(2*math.pi*f)**2, axis=0)/np.linalg.norm(k@v, axis=0)
        print(path.stem, r['level'], 'Hz', np.round(f, 4), 'max diff', ratio.max(),
              'min MAC', mac.min(), 'max residual', res.max())
        assert ratio.max() < 1e-6 and mac.min() > .99999 and res.max() < 1.1e-6
        if guided:
            print('axial analytic Hz', EXACT, 'relative error', f[0]/EXACT-1)
            assert abs(f[0]/EXACT-1) < .006
            if ccx and r['level'] == 12:
                cc = reference(x, t, fixed)
                print('Pocket vs CCX signed relative difference', f/cc-1)
                print('direct agreement within 1e-5', np.allclose(f, cc, rtol=1e-5))
                # Keep the discrepancy above. Change only mass quadrature in a
                # separate reference solve to test the integration hypothesis.
                mc = assembly(x, t, centroid=True)[1][~fixed, :][:, ~fixed]
                wc = eigsh(k, M=mc, k=4, sigma=0, which='LM', return_eigenvectors=False)
                fc = np.sqrt(wc)/(2*math.pi)
                print('one-point mass vs CCX', fc/cc-1)
                assert np.allclose(fc, cc, rtol=1e-5)
                comparison = dict(pocket_hz=f.tolist(), ccx_hz=cc.tolist(),
                                  direct_relative_error=(f/cc-1).tolist(), limit=1e-5,
                                  direct_pass=bool(np.max(abs(f/cc-1)) <= 1e-5),
                                  one_point_test_hz=fc.tolist(),
                                  one_point_relative_error=(fc/cc-1).tolist())
                (OUT/'ccx-comparison.json').write_text(json.dumps(comparison, indent=2)+'\n')
                return comparison['direct_pass']


if __name__ == '__main__':
    contact(OUT/'compression-zh-393.json')
    contact(OUT/'gap.json', gap=.001)
    contact(OUT/'partial-zh-393.json', side=400)
    verify(OUT/'modal.json', False)
    direct = verify(OUT/'modal-zh-393.json', True, '--ccx' in sys.argv)
    if '--gmsh' in sys.argv:
        tapered()
        verify(OUT/'modal-zh-1366.json', True)
    print('SCIPY_REFERENCE_OK')
    if direct is False:
        print('CCX_DIRECT_MISMATCH: see ccx-comparison.json. One-point reference agrees separately.')
        sys.exit(2)
