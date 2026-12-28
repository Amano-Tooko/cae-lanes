"""Independent generation + original cae-lanes CalculiX deck and raw-output checks."""
import argparse
from dataclasses import asdict
from hashlib import sha256
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from cae_lanes import calculix, plate

OUT = ROOT / 'build/abc/fem'
LEVELS = (6, 12, 24, 48)
EXAMPLES = {'square': plate.Plate(length=100, diameter=10, thickness=5),
            'reference': plate.Plate()}
LIMITS = dict(length=(20, 1200), width=(20, 500), diameter=(1, 250), thickness=(.1, 25),
              young=(1000, 500000), poisson=(0, .48), traction=(.01, 500))
RAW = ('plate.inp', 'mesh.json', 'plate.dat', 'solver.log')


def parameters(data):
    if type(data) is not dict or data.keys() != LIMITS.keys():
        raise ValueError('Expected seven parameters')
    for k, (lo, hi) in LIMITS.items():
        if type(data[k]) not in (int, float) or not lo <= data[k] <= hi:
            raise ValueError('Invalid ' + k)
    p = plate.Plate(**data)
    if not (p.width <= p.length <= 4*p.width and .05*p.width <= p.diameter <= .5*p.width
            and p.thickness <= .1*p.width and p.traction/p.young <= .001):
        raise ValueError('Outside demo limits')
    return p


def refinement(value):
    if type(value) is not int or value not in (0, 1, 2):
        raise ValueError('Invalid ring refinement')
    return value


def mesh(p, n, refine=0):
    # Generate independently of the browser. Match the same node IDs and edge ordering.
    base = (3*n+2)//4
    extra = (n*refinement(refine)+7)//8
    m = base+extra
    r, w, length = p.diameter/2, p.width/2, p.length/2
    radial = [((3*w/r)**(j/base)-1)/(3*w/r-1) for j in range(base+1)]
    for j in reversed(range(extra)):
        radial.insert(j+1, (radial[j]+radial[j+1])/2)
    xy, tri, rim, end = {}, {}, [], []
    stride = 2*m+1
    for i in range(2*n+1):
        theta = math.pi*i/(4*n)
        theta -= .11*math.sin(4*theta)
        x, y = math.cos(theta), math.sin(theta)
        h = max(x, y)
        for j in range(0, (1 if i%2 else 2*m+1), 2):
            t = radial[j//2]
            xy[1+i*stride+j] = [0 if i == 2*n else x*(r*(1-t)+t*(w+(length-w)*t)/h),
                                0 if i == 0 else y*(r*(1-t)+t*w/h)]
    for i in range(n):
        for j in range(m):
            a = 1+2*i*stride+2*j
            b, d = a+2, a+2*stride
            c = d+2
            for h, k in [(a,b), (b,c), (c,d), (a,d), (a,c)]:
                xy.setdefault((h+k)//2, [(u+v)/2 for u,v in zip(xy[h], xy[k])])
            tri[len(tri)+1] = [a,b,c,a+1,b+stride,a+stride+1]
            tri[len(tri)+1] = [a,c,d,a+stride+1,d+1,a+stride]
            if j == 0:
                rim.append([a,d,a+stride])
            if j == m-1 and i < n//2:
                end.append([b,c,b+stride])
    # Only side 31 can be curved, so det J is affine and has extrema at vertices.
    def determinant(ids, s, t):
        a,b,c,_,_,ac = [xy[k] for k in ids]
        delta = [mid-(u+v)/2 for mid,u,v in zip(ac,a,c)]
        xs,ys = [v-u-4*t*z for v,u,z in zip(b,a,delta)]
        xt,yt = [v-u+4*(1-s-2*t)*z for v,u,z in zip(c,a,delta)]
        return xs*yt-xt*ys
    jac = min(determinant(ids,s,t) for ids in tri.values() for s,t in ((0,0),(1,0),(0,1)))
    if not jac > 0:
        raise ValueError('Inverted element')
    return dict(xy=dict(sorted(xy.items())), tri=tri, rim=rim, end=end, min_det=jac)


def raw_hashes(root):
    return {f'{n}/{name}':sha256((root/str(n)/name).read_bytes()).hexdigest()
            for n in LEVELS for name in RAW}


def assess(p, root, refine=0):
    rows = []
    for n in LEVELS:
        folder = root/str(n)
        if plate.read_grid(folder) != mesh(p,n,refine):
            raise ValueError('Changed mesh')
        row, _ = plate.measure(p, folder)
        rows.append(row)
    result = plate.assess(p, rows, .003)
    if p.length < 2*p.width:
        result['finite_gross'] = None
        result['checks']['ccx_finite_width'] = None
        if 'ccx_wide_kirsch' in result['checks']:
            result['checks']['ccx_wide_kirsch'] = None
        for row in rows:
            row['ccx']['finite_error'] = None
        result['passed'] = False
    if refine:
        result['refine'] = refine
    result['raw'] = raw_hashes(root)
    return result


def verify(p, root, refine=0):
    result = assess(p, root, refine)
    if json.loads((root/'report.json').read_bytes()) != result:
        raise ValueError('Result or summary changed')
    return result


def solve(p, root, refine=0):
    refinement(refine)
    cmd = calculix.solver(strict=True)
    if not cmd:
        raise RuntimeError('CalculiX not available')
    root.mkdir(exist_ok=False, parents=True)
    for n in LEVELS:
        folder = root/str(n)
        folder.mkdir()
        g = mesh(p, n, refine)
        (folder/'mesh.json').write_text(json.dumps(g), encoding='ascii')
        (folder/'plate.inp').write_text('\n'.join(plate.deck(p,g))+'\n', encoding='ascii')
        calculix.run_ccx(folder, cmd, 'plate')
    result = assess(p, root, refine)
    (root/'report.json').write_text(json.dumps(result, indent=2, allow_nan=False), encoding='ascii')
    return verify(p,root,refine)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('out', type=Path)
    cli.add_argument('--refine', type=int, choices=(0,1,2), default=0)
    cli.add_argument('--check', action='store_true')
    cli.add_argument('--input', type=Path, help='One local JSON parameter set')
    args = cli.parse_args()
    cases = {'custom': parameters(json.loads(args.input.read_bytes()))} if args.input else EXAMPLES
    for name, p in cases.items():
        report = (verify if args.check else solve)(p, args.out/name, args.refine)
        print(name, [r['ccx']['kt_gross'] for r in report['levels']], report['checks'], flush=True)
    print('CCX_RECHECKED (raw integrity only)')
