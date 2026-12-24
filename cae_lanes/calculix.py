"""CalculiX linear statics, with an independently runnable public benchmark."""

import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

if __package__:
    from .cantilever import Beam
    from .config import ccx_command as solver
else:
    from cantilever import Beam
    from config import ccx_command as solver



def deck(b):
    yield '*HEADING'
    yield 'cae-lanes linear cantilever mm N MPa'
    yield '*NODE,NSET=ALLN'
    for n, x, y, z in b.nodes():
        yield f'{n},{x:.12g},{y:.12g},{z:.12g}'
    yield '*ELEMENT,TYPE=C3D8I,ELSET=SOLID'
    for i, ns in enumerate(b.elements(), 1):
        yield ','.join(map(str, (i,) + ns))
    for name, idx in [('ROOT', 0), ('TIP', b.nx)]:
        face = b.face(idx)
        yield f'*NSET,NSET={name},GENERATE'
        yield f'{face[0]},{face[-1]},1'
    yield '*MATERIAL,NAME=MAT'
    yield '*ELASTIC'
    yield f'{b.young:.12g},{b.poisson:.12g}'
    yield '*SOLID SECTION,ELSET=SOLID,MATERIAL=MAT'
    yield '*BOUNDARY'
    yield 'ROOT,1,3'
    yield '*STEP'
    yield '*STATIC'
    yield '*CLOAD'
    yield f'TIP,3,{-b.load / b.face_size:.12g}'
    yield '*NODE PRINT,NSET=ALLN'
    yield 'U'
    yield '*NODE PRINT,NSET=ROOT'
    yield 'RF'
    yield '*NODE FILE'
    yield 'U'
    yield '*END STEP'


def solve(b, directory, cmd):
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'beam.inp').write_text('\n'.join(deck(b)) + '\n', encoding='ascii')
    run_ccx(directory, cmd, 'beam')


def run_ccx(directory, cmd, job):
    with (directory / 'solver.log').open('wb') as log:
        proc = subprocess.run(
            cmd + ['-i', job],
            cwd=directory,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
            timeout=600,
        )
    text = (directory / 'solver.log').read_text(errors='replace')
    if proc.returncode or 'Job finished' not in text or '*ERROR' in text:
        raise RuntimeError(f'CalculiX failure (exit {proc.returncode}, error or missing Job finished). See {directory}/solver.log')


def read_dat(path, b):
    """Only accept the one-step ALLN U and ROOT RF tables requested in deck()."""
    tables = {'displacements': {}, 'forces': {}}
    active = None
    for line in path.read_text(encoding='ascii').splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] in tables:
            expected = 'ALLN' if fields[0] == 'displacements' else 'ROOT'
            active = tables[fields[0]]
            if f'for set {expected} ' not in line or active:
                raise ValueError('unexpected set or repeated step')
        elif active is not None:
            index, x, y, z = fields
            node = int(index)
            values = tuple(float(s.replace('D', 'E')) for s in (x, y, z))
            if node in active or not all(map(math.isfinite, values)):
                raise ValueError('duplicate node or invalid data')
            active[node] = values
    u, rf = tables.values()
    if set(u) != set(range(1, b.face(b.nx)[-1] + 1)) or set(rf) != set(b.face(0)):
        raise ValueError('incomplete displacement or reaction table')
    return u, rf


def relative(value, ref):
    if ref == 0 or not math.isfinite(ref):
        raise ValueError('invalid reference for relative error')
    return abs(value - ref) / abs(ref)


def metrics(b, u, rf):
    mean = [math.fsum(u[n][2] for n in b.face(i)) / b.face_size for i in range(b.nx + 1)]
    rz = math.fsum(v[2] for v in rf.values())
    sizes = [b.length / b.nx, b.width / b.ny, b.height / b.nz]
    row = {
        'mesh': [b.nx, b.ny, b.nz],
        'elements': b.nx * b.ny * b.nz,
        'nodes': len(u),
        'aspect_ratio': max(sizes) / min(sizes),
        'tip_mean_mm': mean[-1],
        'theory_mm': b.theory,
        'theory_error': relative(mean[-1], b.theory),
        'root_rf3_N': rz,
        'balance_error': relative(rz, b.load),
        'root_u_max_mm': max(abs(x) for n in b.face(0) for x in u[n]),
    }
    if b == Beam():
        row.update(
            node_1011_u3_mm=u[1011][2],
        )
    return row, mean


def analyze(b, folder):
    log = (folder / 'solver.log').read_text(errors='replace')
    version = re.search(r'CalculiX Version ([\d.]+)', log)
    if not version or 'Job finished' not in log or '*ERROR' in log:
        raise ValueError('missing or unsuccessful CalculiX run')
    row, mean = metrics(b, *read_dat(folder / 'beam.dat', b))
    row['ccx'] = version[1]
    row['warnings'] = log.count('*WARNING')
    return row, mean


def abaqus_input(b):
    return ('\n'.join(deck(b)) + '\n').replace(
        '*NODE FILE\nU\n', '*OUTPUT,FIELD\n*NODE OUTPUT\nU,RF\n'
    )


def abaqus_reference(path):
    """Compare the optional Abaqus/Standard nodal print, never require its runtime."""
    if path.with_suffix('.inp').read_text(encoding='ascii').strip() != abaqus_input(Beam()).strip():
        raise ValueError('Abaqus input differs from the benchmark')
    text = path.read_text(errors='replace')
    if 'THE ANALYSIS HAS BEEN COMPLETED' not in text:
        raise ValueError('Abaqus did not finish')
    if 'NODE SET ALLN' not in text or 'NODE SET ROOT' not in text:
        raise ValueError('missing Abaqus nodal output')
    table = text.split('NODE SET ALLN')[-1].split('NODE SET ROOT')[0]
    rows = re.findall(r'^\s*1011\s+(\S+)\s+(\S+)\s+(\S+)\s*$', table, re.MULTILINE)
    if len(rows) != 1 or not math.isfinite(float(rows[0][2])) or not float(rows[0][2]):
        raise ValueError('missing or invalid Abaqus U3')
    return float(rows[0][2])


def plot_surface(folder, b):
    # Project the actual y=0 face, preserving both the mesh and nodal displacements.
    from matplotlib.figure import Figure
    from matplotlib.tri import Triangulation

    u, _ = read_dat(folder / 'beam.dat', b)
    nodes = [n for n in b.nodes() if n[2] == 0]
    x = [x + u[n][0] for n, x, _, _ in nodes]
    z = [z + u[n][2] for n, _, _, z in nodes]
    colors = [u[n][2] for n, _, _, _ in nodes]
    tris = []
    stride = b.nz + 1
    for i in range(b.nx):
        for k in range(b.nz):
            j = i * stride + k
            tris.extend([(j, j + stride, j + 1), (j + 1, j + stride, j + stride + 1)])
    fig = Figure(figsize=(10, 3.6), layout='constrained')
    ax = fig.subplots()
    ax.plot(
        [0, b.length, b.length, 0, 0],
        [0, 0, b.height, b.height, 0],
        color='#718395',
        lw=1,
        ls='--',
        label='Undeformed',
    )
    field = ax.tripcolor(Triangulation(x, z, tris), colors, shading='gouraud', cmap='viridis')
    ax.set_aspect('equal', adjustable='datalim')
    ax.set(xlabel='X (mm)', ylabel='Z (mm)', title='Deformed side face  /  true scale   •   C3D8I')
    ax.legend(frameon=False, loc='lower left')
    fig.colorbar(field, ax=ax, label='U3 (mm)', shrink=0.8)
    fig.savefig(folder.parent / 'deformed.png', dpi=160)


def plot(path, rows, b, mean, tol):
    from matplotlib.figure import Figure

    fig = Figure(figsize=(11, 4.5), layout='constrained')
    shape, errors = fig.subplots(1, 2)
    fig.suptitle('Cantilever  /  CalculiX C3D8I   •   linear statics', fontsize=15)
    t = [i / b.nx for i in range(b.nx + 1)]
    x = [s * b.length for s in t]
    shape.plot(
        x, [b.theory * s * s * (3 - s) / 2 for s in t], color='#132e45', label='Euler–Bernoulli'
    )
    shape.plot(
        x, mean, 'o', ms=4, markevery=max(1, b.nx // 10), color='#008478', label='FE section mean'
    )
    shape.set(xlabel='Axial position (mm)', ylabel='Vertical displacement (mm)')
    count = [r['elements'] for r in rows]
    errors.set_xscale('log')
    errors.plot(
        count,
        [100 * r['theory_error'] for r in rows],
        'o-',
        color='#008478',
        label='Relative to theory',
    )
    if len(rows) > 1:
        errors.plot(
            count[1:],
            [100 * r['change'] for r in rows[1:]],
            's-',
            color='#c65524',
            label='Change vs previous mesh',
        )
        errors.axhline(100 * tol, ls=':', color='#132e45', label='Change tolerance')
    errors.set(xlabel='Solid elements (log scale)', ylabel='Absolute relative error (%)')
    errors.set_ylim(bottom=0)
    errors.set_xticks(count, [str(n) for n in count])
    for ax in (shape, errors):
        ax.grid(alpha=0.2)
        ax.legend(frameon=False)
    fig.savefig(path, dpi=160)


def assess(rows, tol):
    for prev, cur in zip(rows, rows[1:]):
        cur['change'] = relative(prev['tip_mean_mm'], cur['tip_mean_mm'])
    return {
        'clamp': all(r['root_u_max_mm'] < 1e-9 for r in rows),
        'equilibrium': all(r['balance_error'] <= 0.001 for r in rows),
        'downward': all(r['tip_mean_mm'] < 0 for r in rows),
        'theory': rows[-1]['theory_error'] <= 0.01,
        'solver_warnings_absent': all(not r['warnings'] for r in rows),
        **{
            key: all(r[key] <= 0.001 for r in rows if key in r)
            for key in ('nastran_error', 'abaqus_error')
            if any(key in r for r in rows)
        },
        **(
            {'mesh_converged': len(rows) >= 3 and all(r['change'] <= tol for r in rows[-2:])}
            if len(rows) > 1
            else {}
        ),
    }


def validate(b, levels, tol):
    if not 0 < tol < 1 or levels not in (1, 3, 4, 5, 6):
        raise ValueError('use one solve or 3–6 levels, 0 < tol < 1')
    if b.nx * b.ny * b.nz * 8 ** (levels - 1) > 100000:
        raise ValueError('study limited to 100000 elements per mesh')


def run(out, b, levels=1, tol=0.003, abaqus_dat=None, charts=True):
    validate(b, levels, tol)
    if charts:
        from importlib.util import find_spec

        if not find_spec('matplotlib'):
            raise ImportError('install cae-lanes[calculix] or use --no-plot')
    cmd = solver(strict=True)
    if not cmd:
        raise RuntimeError('ccx not found; install calculix-ccx or set CAE_CCX_EXE')
    ref = abaqus_reference(abaqus_dat) if abaqus_dat else None
    if ref is not None:
        candidate = b
        for _ in range(levels):
            if candidate == Beam():
                break
            candidate = candidate.refine()
        else:
            raise ValueError('Abaqus reference requires the default 40x4x4 benchmark')
    rows = []
    out.mkdir(parents=True, exist_ok=False)
    result = {'initial': asdict(b), 'change_tolerance': tol, 'levels': rows}
    for level in range(levels):
        folder = out / f'level-{level + 1}'
        solve(b, folder, cmd)
        row, mean = analyze(b, folder)
        if b == Beam() and os.environ.get('CAE_NASTRAN_REFERENCE'):
            path = Path(os.environ['CAE_NASTRAN_REFERENCE'])
            value = float(json.loads(path.read_text(encoding='utf8'))['op2_displacement']['node_1011_xyz_mm'][2])
            if not math.isfinite(value) or value >= 0:
                raise ValueError('invalid local reference U3')
            row.update(nastran_mm=value, nastran_error=relative(row['node_1011_u3_mm'], value))
        if ref is not None and b == Beam():
            row.update(abaqus_mm=ref, abaqus_error=relative(row['node_1011_u3_mm'], ref))
        rows.append(row)
        if level + 1 < levels:
            b = b.refine()
    result['checks'] = assess(rows, tol)
    result['passed'] = all(result['checks'].values())
    if charts:
        plot_surface(folder, b)
        plot(out / 'convergence.png', rows, b, mean, tol)
    (out / 'summary.json').write_text(
        json.dumps(result, indent=2, allow_nan=False) + '\n', encoding='utf8'
    )
    return result


def build_run(out, study=False, mesh=None, levels=None, tol=0.003, charts=True, **params):
    """Build argv like the Nastran lane. No files created, no solver launch."""
    folder = Path(out).resolve()
    if folder.exists():
        raise FileExistsError(f'choose a new output directory: {folder}')
    if set(params) - {'length', 'width', 'height', 'young', 'poisson', 'load'}:
        raise ValueError('unknown beam parameter')
    if mesh is not None and len(mesh) != 3:
        raise ValueError('mesh requires nx, ny, nz')
    nx, ny, nz = mesh if mesh is not None else ((10, 1, 1) if study else (40, 4, 4))
    b = Beam(nx=nx, ny=ny, nz=nz, **params)
    if levels is not None and (not study or levels not in range(3, 7)):
        raise ValueError('levels requires study and 3–6 meshes')
    validate(b, levels or (5 if study else 1), tol)
    argv = [
        sys.executable,
        '-m',
        'cae_lanes.calculix',
        'study' if study else 'run',
        '--out',
        str(folder),
        '--tol',
        str(tol),
        '--mesh',
        str(nx),
        str(ny),
        str(nz),
    ]
    if levels:
        argv.extend(['--levels', str(levels)])
    if not charts:
        argv.append('--no-plot')
    for name, value in params.items():
        argv.extend(['--' + name, str(value)])
    return command_spec(folder, argv, 'CALCULIX-RUN-OK')


def command_spec(folder, argv, marker):
    # cmd.exe expands % variables even inside quotes.
    if os.name == 'nt' and any(c in str(folder) for c in '%!&|<>^()\r\n"'):
        raise ValueError('choose an output path without shell metacharacters')
    return {
        'argv': argv,
        'cmd': subprocess.list2cmdline(argv) if os.name == 'nt' else shlex.join(argv),
        'cwd': str(Path.cwd()),
        'summary': str(folder / 'summary.json'),
        'success_keyword': marker,
    }


def check(out):
    """Re-read raw CCX outputs, not just the cached pass flag."""
    root = Path(out)
    report = json.loads((root / 'summary.json').read_text(encoding='utf8'))
    b = Beam(**report['initial'])
    records = report['levels']
    validate(b, len(records), report['change_tolerance'])
    rows = []
    for i, record in enumerate(records, 1):
        folder = root / f'level-{i}'
        if (folder / 'beam.inp').read_text(encoding='ascii') != '\n'.join(deck(b)) + '\n':
            raise ValueError('input deck changed')
        row, _ = analyze(b, folder)
        if 'nastran_mm' in record:
            value = record['nastran_mm']
            row.update(nastran_mm=value, nastran_error=relative(row['node_1011_u3_mm'], value))
        if 'abaqus_mm' in record:
            row.update(
                abaqus_mm=record['abaqus_mm'],
                abaqus_error=relative(row['node_1011_u3_mm'], record['abaqus_mm']),
            )
        rows.append(row)
        b = b.refine()
    checks = assess(rows, report['change_tolerance'])
    if rows != records or checks != report['checks'] or all(checks.values()) != report['passed']:
        raise ValueError('report does not match solver output')
    return report


def diagnose(exc):
    if isinstance(exc, FileExistsError):
        return 'Output already exists. Select a new --out directory to avoid stale results.'
    if isinstance(exc, PermissionError):
        return f'Permission denied. Check output directory and solver execute permission. {exc}'
    if isinstance(exc, subprocess.TimeoutExpired):
        return 'Solver or WSL probe timed out. Inspect solver.log and available resources.'
    if isinstance(exc, ImportError):
        return f'Install the required extra with python -m pip install ".[plate]" or ".[calculix]". {exc}'
    if isinstance(exc, FileNotFoundError):
        return f'Missing file or solver. Verify paths and completed output. {exc}'
    return str(exc)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['run', 'study', 'abaqus-input', 'check'])
    parser.add_argument('--out', type=Path, required=True, help='new directory')
    parser.add_argument('--mesh', nargs=3, type=int, metavar=('NX', 'NY', 'NZ'))
    parser.add_argument('--levels', type=int, choices=range(3, 7))
    parser.add_argument('--tol', type=float, default=0.003, help='relative mesh change')
    parser.add_argument('--abaqus-dat', type=Path)
    parser.add_argument('--no-plot', action='store_true')
    for key in ('length', 'width', 'height', 'young', 'poisson', 'load'):
        parser.add_argument('--' + key, type=float, default=getattr(Beam(), key))
    a = parser.parse_args(argv)
    study = a.action == 'study'
    if a.levels and not study:
        parser.error('--levels is for study')
    mesh = a.mesh or ((10, 1, 1) if study else (40, 4, 4))
    try:
        if a.action == 'check':
            result = check(a.out)
            print(json.dumps(result['checks']))
            print('CALCULIX-CHECK-OK' if result['passed'] else 'CALCULIX-CHECK-FAILED')
            return 0 if result['passed'] else 1
        b = Beam(a.length, a.width, a.height, a.young, a.poisson, a.load, *mesh)
        if a.action == 'abaqus-input':
            if b != Beam():
                parser.error('Abaqus comparison uses the reference case only')
            a.out.mkdir(parents=True, exist_ok=False)
            (a.out / 'beam.inp').write_text(abaqus_input(b), encoding='ascii')
            return 0
        result = run(a.out, b, (a.levels or 5) if study else 1, a.tol, a.abaqus_dat, not a.no_plot)
        print(json.dumps(result, indent=2))
        if result['passed']:
            print('CALCULIX-RUN-OK')
            return 0
    except (
        OSError,
        RuntimeError,
        ValueError,
        ArithmeticError,
        subprocess.TimeoutExpired,
        ImportError, KeyError, TypeError,
    ) as exc:
        print(diagnose(exc), file=sys.stderr)
    print('CALCULIX-RUN-FAILED')
    return 1


if __name__ == '__main__':
    sys.exit(main())
