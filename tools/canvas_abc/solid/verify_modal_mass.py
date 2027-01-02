"""Diagnostic for the guided bar only. Never substitute the matched tests for direct agreement."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np
from scipy.linalg import eigh

from verify_advanced import OUT, assembly, bar_deck, supports
from cae_lanes import calculix

LIMIT = 1e-5


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_dofs(path, fixed):
    labels = path.read_text('ascii').splitlines()
    require(all(re.fullmatch(r'[1-9]\d*\.[123]', s) for s in labels), 'Invalid node.direction')
    ids = np.array([3*(int(s[:-2])-1) + int(s[-1])-1 for s in labels], dtype=int)
    require(np.array_equal(np.sort(ids), np.flatnonzero(~fixed)), 'Wrong or duplicate free DOF')
    return ids


def read_matrix(path, n):
    # CCX 2.21 stores one triangle in 1-based equation numbering.
    matrix = np.zeros((n, n))
    seen = np.zeros((n, n), dtype=bool)
    for line in path.read_text('ascii').splitlines():
        row, col, number = line.split()
        i, j = int(row)-1, int(col)-1
        value = float(number)
        require(0 <= i <= j < n and not seen[i, j] and np.isfinite(value), 'Invalid COO entry')
        matrix[i, j] = matrix[j, i] = value
        seen[i, j] = True
    require(seen.diagonal().all() and np.all(matrix.diagonal() > 0), 'Missing or invalid diagonal')
    return matrix


def frequency(folder, nodes):
    text = (folder/'solid.dat').read_text('ascii')
    require('E I G E N V A L U E   O U T P U T' in text and 'P A R T I C I P A T I O N' in text,
            'Missing DAT frequency table')
    table = text.split('E I G E N V A L U E   O U T P U T')[1].split('P A R T I C I P A T I O N')[0]
    rows = [s.split() for s in table.splitlines() if s.strip() and s.split()[0].isdigit()]
    require([r[0] for r in rows] == ['1', '2', '3', '4'] and
            all(len(r)==5 and float(r[4])==0 for r in rows), 'Missing or complex DAT mode')
    hz = np.array([float(r[3]) for r in rows])
    require(np.all(hz > 0) and np.all(np.diff(hz) > 0), 'Invalid frequency order')
    vectors = []
    mode = 0
    data = (folder/'solid.frd').read_text('ascii').splitlines()
    for i, line in enumerate(data):
        if line.strip().startswith('1PMODE'):
            mode = int(line.split()[1])
        if not line.startswith(' -4  DISP'):
            continue
        require(mode == len(vectors)+1 and mode <= 4, 'FRD mode number mismatch')
        require('100CL' in data[i-1] and abs(float(data[i-1].split()[2])/hz[mode-1]-1) <= LIMIT,
                'FRD frequency differs from DAT')
        v = np.full((nodes, 3), np.nan)
        for record in data[i+1:]:
            if record.startswith(' -5'):
                continue
            if record.startswith(' -3'):
                break
            require(record.startswith(' -1'), 'Unexpected FRD record')
            node = int(record[3:13])-1
            require(0 <= node < nodes and np.isnan(v[node]).all(), 'Bad FRD node number')
            v[node] = [float(record[a:a+12]) for a in (13, 25, 37)]
        else:
            raise ValueError('Truncated FRD result')
        require(np.isfinite(v).all(), 'Missing FRD vector')
        vectors.append(v.ravel())
    require(len(vectors)==4 and data[-1].strip()=='9999', 'Incomplete FRD')
    return hz, np.array(vectors).T


def eig(k, m):
    # Solve the inverse pencil. A centroid mass can be singular, K is SPD for this bar.
    w, phi = eigh(m, k, subset_by_index=(len(k)-4, len(k)-1))
    require(np.all(w > 0), 'Nonpositive inverse eigenvalue')
    return 1/(2*np.pi*np.sqrt(w[::-1])), phi[:, ::-1]


def relative(a, b):
    return float(np.linalg.norm(a-b)/np.linalg.norm(b))


def compare(k, m, hz, phi):
    ref, v = eig(k, m)
    mac = np.diag(v.T @ m @ phi)**2 / (np.diag(v.T @ m @ v)*np.diag(phi.T @ m @ phi))
    err = hz/ref-1
    require(np.isfinite(mac).all() and np.isfinite(err).all() and
            np.max(abs(err)) <= LIMIT and np.min(mac) > .99999, 'Matched eigenpairs disagree')
    return dict(reference_hz=ref.tolist(), relative_error=err.tolist(), mac=mac.tolist())


def measure(data, out, command):
    level = data['level']
    x, t = np.array(data['X']), np.array(data['T'])
    require(x.shape==({5:54,8:108,12:195}[level],3) and np.isfinite(x).all()
            and np.array_equal(np.min(x, axis=0), [-30,-10,0])
            and np.array_equal(np.max(x, axis=0), [30,10,10]), 'Expected guided local bar')
    require(t.shape==({5:120,8:288,12:576}[level],4) and t.dtype.kind in 'iu'
            and t.min()>=0 and t.max()<len(x), 'Invalid tetrahedra')
    fixed = supports(x, True)
    js = np.array([v['U'] for v in data['modes']]).reshape(4, -1).T
    pocket = np.array([v['hz'] for v in data['modes']])
    require(js.shape==(x.size,4) and np.isfinite(js).all() and np.max(abs(js[fixed])) < 1e-10,
            'Bad Pocket eigenvector')
    deck = bar_deck(x, t, fixed)
    raw, storage = (out / f'L{level}-{kind}' for kind in ('modes', 'matrix'))
    for folder, content in [(raw, deck), (storage, deck.replace('*FREQUENCY\n', '*FREQUENCY,SOLVER=MATRIXSTORAGE\n'))]:
        folder.mkdir()
        (folder/'solid.inp').write_text(content, encoding='ascii')
        calculix.run_ccx(folder, command, 'solid')
    versions = [re.search(r'CalculiX Version ([\w.]+)', (d/'solver.log').read_text(errors='replace'))[1]
                for d in (raw, storage)]
    require(versions[0] == versions[1], 'Changed CCX version')
    hz, phi = frequency(raw, len(x))
    require(np.max(abs(phi[fixed])) < 1e-9, 'Wrong CCX supports')
    ids = read_dofs(storage/'solid.dof', fixed)
    kc = read_matrix(storage/'solid.sti', len(ids))
    mc = read_matrix(storage/'solid.mas', len(ids))
    k, full = (a[ids,:][:,ids].toarray() for a in assembly(x,t))
    one = assembly(x,t,centroid=True)[1][ids,:][:,ids].toarray()
    errors = dict(stiffness=relative(kc,k), centroid=relative(mc,one),
                  consistent=relative(mc,full))
    require(errors['stiffness'] < 1e-10 and errors['centroid'] < 1e-10 and
            errors['consistent'] > LIMIT, 'Mass-model hypothesis not established')
    result = dict(level=level, ccx_version=versions[0], dofs=len(ids), matrix_relative_frobenius=errors,
                  pocket_hz=pocket.tolist(), ccx_dat_hz=hz.tolist(), direct_error=(pocket/hz-1).tolist(),
                  direct_pass=bool(max(abs(pocket/hz-1)) <= LIMIT),
                  ccx_vs_independent_centroid=compare(k, one, hz, phi[ids]),
                  ccx_vs_exported_matrices=compare(kc, mc, hz, phi[ids]),
                  pocket_vs_ccx_stiffness_consistent_mass=compare(kc, full, pocket, js[ids]))
    print('L', level, 'free DOFs', len(ids), 'matrix errors', errors, 'direct pass', result['direct_pass'])
    return result


def run(source, out):
    data = json.loads(source.read_bytes())
    p = data['params']
    require(data['schema']=='cae-mechanics-1' and p['analysis']=='modal' and
            not p['joint'] and len(p['bodies'])==1 and
            [p['bodies'][0][k] for k in ('E','nu','rho','volume')]==[200000,0,7850,12000] and
            [r['level'] for r in data['levels']]==[5,8,12], 'Expected the three-level guided bar')
    expected = {(2,'fix'), (4,'uy'), (0,'uy'), (3,'uz'), (1,'uz')}
    require(len(p['conditions'])==5 and {(c['face'],c['kind']) for c in p['conditions']}==expected
            and all(c['part']==0 and c['v']==[0,0,0] for c in p['conditions']), 'Different bar restraints')
    out.mkdir(parents=True, exist_ok=False)
    command = calculix.solver(strict=True)
    results = [measure(r,out,command) for r in data['levels']]
    direct = all(r['direct_pass'] for r in results)
    files = {f.relative_to(out).as_posix():digest(f) for f in sorted(out.glob('*/*'))
             if f.suffix in {'.inp','.dof','.mas','.sti','.dat','.frd','.log'}}
    report = dict(source_sha256=digest(source), sha256=files, levels=results, direct_limit=LIMIT,
                  direct_pass=direct, matched_reference_pass=True)
    (out/'audit.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n', encoding='ascii')
    print('MATCHED_MATRIX_CHECKS_OK')
    if not direct:
        print('CCX_DIRECT_MISMATCH')
        return 2
    return 0


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=OUT/'modal-zh-393.json')
    parser.add_argument('--out', type=Path, required=True, help='Fresh directory outside the previous QA run')
    args = parser.parse_args()
    raise SystemExit(run(args.source, args.out.resolve()))
