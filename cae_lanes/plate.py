"""Central hole in tension. Full STEP -> quarter plane stress -> CPS6."""

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

if __package__:
    from . import cad_build, calculix
else:
    import cad_build
    import calculix


@dataclass(frozen=True)
class Plate:
    length: float = 300.0
    width: float = 100.0
    diameter: float = 20.0
    thickness: float = 1.0
    young: float = 210000.0
    poisson: float = 0.3
    traction: float = 10.0

    def __post_init__(self):
        if not all(
            math.isfinite(v) and v > 0
            for v in (
                self.length,
                self.width,
                self.diameter,
                self.thickness,
                self.young,
                self.traction,
            )
        ):
            raise ValueError('positive finite dimensions, modulus and tension required')
        if not -1 < self.poisson < 0.5 or self.diameter >= self.width:
            raise ValueError('invalid Poisson ratio or hole diameter')

    @property
    def force(self):
        return self.width * self.thickness * self.traction / 2

    @property
    def finite_kt(self):
        q = self.diameter / self.width
        return (3 - 3.14 * q + 3.667 * q * q - 1.527 * q**3) / (1 - q)

    def model(self, folder):
        return cad_build.plate_holes(
            w=self.length / 1000,
            h=self.width / 1000,
            t=self.thickness / 1000,
            hole_d=self.diameter / 1000,
            nx=1,
            ny=1,
            center_single=True,
            out_dir=folder,
            name='plate',
        )


def mesh(p, step, folder, divisions):
    import gmsh as g

    if g.isInitialized():
        raise RuntimeError('use a separate process for the Gmsh study')
    g.initialize([], readConfigFiles=False)
    try:
        g.option.setNumber('General.Terminal', 0)
        g.model.add('quarter')
        occ = g.model.occ
        (solid,) = occ.importShapes(str(Path(step).resolve()))
        occ.rotate([solid], 0, 0, 0, 1, 0, 0, -math.pi / 2)
        occ.synchronize()
        # The CAD plate is in XZ. Retain the upper broad face, translating it into XY.
        faces = g.model.getBoundary([solid], oriented=False)
        (top,) = [f for f in faces if abs(occ.getCenterOfMass(*f)[2] - p.thickness / 2) < 1e-6]
        # Gmsh 5 forbids transforming a face still attached to a solid.
        (top,) = occ.copy([top])
        occ.remove([solid], recursive=True)
        occ.synchronize()
        occ.translate([top], 0, 0, -p.thickness / 2)
        rect = occ.addRectangle(0, 0, 0, p.length / 2, p.width / 2)
        result, _ = occ.intersect([top], [(2, rect)])
        (face,) = result
        occ.synchronize()
        radius = p.diameter / 2
        expected = (p.length * p.width - math.pi * radius**2) / 4
        if not math.isclose(occ.getMass(*face), expected, rel_tol=1e-7):
            raise ValueError('unexpected STEP section area')
        (arc,) = [
            tag
            for dim, tag in g.model.getBoundary([face], oriented=False)
            if g.model.getType(dim, tag) == 'Circle'
        ]
        h = math.pi * radius / (2 * divisions)
        far = p.width / 16
        m = g.model.mesh
        m.setTransfiniteCurve(arc, divisions + 1)
        field = m.field.add('MathEval')
        m.field.setString(field, 'F', f'Min({far}, {h}+0.22*Abs(Sqrt(x*x+y*y)-{radius}))')
        m.field.setAsBackgroundMesh(field)
        for opt in ('MeshSizeExtendFromBoundary', 'MeshSizeFromPoints', 'MeshSizeFromCurvature'):
            g.option.setNumber('Mesh.' + opt, 0)
        g.option.setNumber('Mesh.Algorithm', 6)
        m.generate(2)
        m.setOrder(2)
        ids, coords, _ = m.getNodes()
        xy = {int(n): (float(x), float(y)) for n, (x, y, _) in zip(ids, coords.reshape(-1, 3))}
        types, tags, conn = m.getElements(*face)
        if list(types) != [9]:
            raise ValueError('expected quadratic triangles')
        tri = {int(n): list(map(int, c)) for n, c in zip(tags[0], conn[0].reshape(-1, 6))}
        jac = float(min(m.getElementQualities(tags[0], 'minDetJac')))
        if not jac > 0:
            raise ValueError('inverted elements')

        def edges(tag):
            _, nodes = m.getElementsByType(8, tag)
            return [list(map(int, e)) for e in nodes.reshape(-1, 3)]

        (end,) = [
            tag
            for dim, tag in g.model.getBoundary([face], oriented=False)
            if abs(occ.getCenterOfMass(dim, tag)[0] - p.length / 2) < 1e-6
        ]
        rim = edges(arc)
        if len(rim) != divisions or any(
            abs(math.hypot(*xy[n]) - radius) > 1e-6 for e in rim for n in e
        ):
            raise ValueError('unexpected bore')
        g.write(str(folder / 'plate.msh'))
        return {'xy': xy, 'tri': tri, 'rim': rim, 'end': edges(end), 'min_det': jac}
    finally:
        g.finalize()


def loads(p, grid):
    forces = {}
    for a, b, c in grid['end']:
        f = math.dist(grid['xy'][a], grid['xy'][b]) * p.traction * p.thickness / 6
        for n, k in ((a, 1), (b, 1), (c, 4)):
            forces[n] = forces.get(n, 0.0) + k * f
    if not math.isclose(sum(forces.values()), p.force, rel_tol=1e-8):
        raise ValueError('wrong end resultant')
    return forces


def deck(p, grid):
    yield '*HEADING'
    yield 'cae-lanes central hole mm N MPa'
    yield '*NODE,NSET=ALLN'
    for n, (x, y) in grid['xy'].items():
        yield f'{n},{x:.12g},{y:.12g}'
    yield '*ELEMENT,TYPE=CPS6,ELSET=PLATE'
    for n, c in grid['tri'].items():
        yield ','.join(map(str, [n] + c))
    for axis, name in enumerate(('XSYM', 'YSYM')):
        yield '*NSET,NSET=' + name
        for n, pt in grid['xy'].items():
            if abs(pt[axis]) < 1e-7:
                yield str(n)
    yield '*MATERIAL,NAME=MAT'
    yield '*ELASTIC'
    yield f'{p.young:.12g},{p.poisson:.12g}'
    yield '*SOLID SECTION,ELSET=PLATE,MATERIAL=MAT'
    yield f'{p.thickness:.12g}'
    yield '*BOUNDARY'
    yield 'XSYM,1,1'
    yield 'YSYM,2,2'
    yield '*STEP'
    yield '*STATIC'
    yield '*CLOAD'
    for n, f in loads(p, grid).items():
        yield f'{n},1,{f:.12g}'
    yield '*NODE PRINT,NSET=ALLN'
    yield 'U'
    yield '*NODE PRINT,NSET=XSYM'
    yield 'RF'
    yield '*EL PRINT,ELSET=PLATE'
    yield 'S'
    yield '*END STEP'


def read_grid(folder):
    grid = json.loads((folder / 'mesh.json').read_text())
    for k in ('xy', 'tri'):
        grid[k] = {int(n): v for n, v in grid[k].items()}
    return grid


def parse(text, grid, abaqus=False):
    """One linear step. Require all integration points and both nodal tables."""
    tables = {'U': {}, 'RF': {}, 'S': {}}
    if abaqus and ('THE ANALYSIS HAS BEEN COMPLETED' not in text or '***ERROR' in text):
        raise ValueError('Abaqus analysis incomplete')
    mode = None
    for line in text.splitlines():
        parts = line.split()
        if not parts:
            continue
        if abaqus:
            if parts[:2] == ['ELEMENT', 'PT'] and 'S11' in parts:
                mode = 'S'
            elif parts[:2] == ['NODE', 'FOOT-']:
                mode = {'U1': 'U', 'RF1': 'RF'}.get(parts[2])
            elif not parts[0].isdigit():
                continue
        else:
            label = parts[0]
            if label in ('displacements', 'forces', 'stresses'):
                mode, expected = {
                    'displacements': ('U', 'ALLN'),
                    'forces': ('RF', 'XSYM'),
                    'stresses': ('S', 'PLATE'),
                }[label]
                if f'for set {expected} ' not in line:
                    raise ValueError('unexpected set')
                continue
        if mode is None or not parts[0].isdigit():
            continue
        n = int(parts[0])
        if mode == 'S':
            key = (n, int(parts[1]))
            values = parts[2:]
            size = 3 if abaqus else 6
        else:
            key = n
            values = parts[1:]
            size = 2 if abaqus else 3
        numbers = [float(x.replace('D', 'E')) for x in values]
        if key in tables[mode] or len(values) != size or not all(map(math.isfinite, numbers)):
            raise ValueError(f'invalid {mode} row: {key}')
        tables[mode][key] = numbers
    xsym = {n for n, (x, y) in grid['xy'].items() if abs(x) < 1e-7}
    if set(tables['U']) != set(grid['xy']) or set(tables['RF']) != xsym:
        raise ValueError('missing or unexpected nodal rows')
    ips = 3 if abaqus else 9
    if set(tables['S']) != {(i, j + 1) for i in grid['tri'] for j in range(ips)}:
        raise ValueError('incomplete integration point table')
    return tables


def recover(grid, stress, abaqus):
    """CPS6: fit a linear stress field through the 3 in-plane points.

    Points have barycentric weights (2/3,1/6,1/6) and permutations.
    Invert that map before averaging incident element predictions at corners.
    CCX expands CPS6 into a wedge with three through-thickness layers.
    """
    weights = (1.0,) if abaqus else (5 / 18, 8 / 18, 5 / 18)
    values = {}
    for eid, nodes in grid['tri'].items():
        plane = []
        for j in range(3):
            ips = [stress[eid, 3 * k + j + 1] for k in range(len(weights))]
            plane.append(
                [sum(w * v[c] for w, v in zip(weights, ips)) for c in (0, 1, 2 if abaqus else 3)]
            )
        mean = [sum(v) / 3 for v in zip(*plane)]
        for n, point in zip(nodes[:3], plane):
            values.setdefault(n, []).append([2 * x - y for x, y in zip(point, mean)])
    return {n: tuple(sum(v) / len(v) for v in zip(*rows)) for n, rows in values.items()}


def evaluate(p, grid, text, abaqus=False):
    fields = parse(text, grid, abaqus)
    corners = recover(grid, fields['S'], abaqus)
    xy = grid['xy']
    rim = {n for edge in grid['rim'] for n in edge[:2]}
    (crown,) = [n for n in rim if abs(xy[n][0]) < 1e-7]
    # Independent estimate from the tangential strain along the traction-free edge.
    (edge,) = [e for e in grid['rim'] if crown in e[:2]]
    other = next(n for n in edge[:2] if n != crown)

    def tangent(v):
        return -3 * v[crown][0] + 4 * v[edge[2]][0] - v[other][0]

    surface = p.young * tangent(fields['U']) / tangent(xy)
    stress = corners[crown][0]
    reaction = sum(v[0] for v in fields['RF'].values())
    hoop = []
    for n in rim:
        x, y = xy[n]
        sx, sy, sxy = corners[n]
        hoop.append(
            (
                math.degrees(math.atan2(y, x)),
                (y * y * sx + x * x * sy - 2 * x * y * sxy) / (x * x + y * y),
            )
        )
    clamp = max(abs(fields['U'][n][a]) for n, pt in xy.items() for a in (0, 1) if abs(pt[a]) < 1e-7)
    row = {
        'crown_s11_MPa': stress,
        'kt_gross': stress / p.traction,
        'kt_net': stress / p.traction * (1 - p.diameter / p.width),
        'peak_ip_s11_MPa': max(v[0] for v in fields['S'].values()),
        'edge_strain_MPa': surface,
        'reaction_x_N': reaction,
        'force_error': calculix.relative(reaction, -p.force),
        'symmetry_mm': clamp,
        'edge_error': calculix.relative(stress, surface),
        'finite_error': calculix.relative(stress, p.traction * p.finite_kt),
        'kirsch_error': calculix.relative(stress, 3 * p.traction),
    }
    return row, corners, sorted(hoop)


def measure(p, folder, abaqus_dir=None):
    grid = read_grid(folder)
    inp = (folder / 'plate.inp').read_text(encoding='ascii')
    if inp != '\n'.join(deck(p, grid)) + '\n':
        raise ValueError('mesh or input changed')
    log = (folder / 'solver.log').read_text(errors='replace')
    if 'Job finished' not in log or '*ERROR' in log or '*WARNING' in log:
        raise ValueError('check CalculiX log')
    result, corners, hoop = evaluate(p, grid, (folder / 'plate.dat').read_text())
    row = {
        'arc': len(grid['rim']),
        'nodes': len(grid['xy']),
        'elements': len(grid['tri']),
        'arc_step_mm': math.pi * p.diameter / (4 * len(grid['rim'])),
        'min_det': grid['min_det'],
        'ccx': result,
    }
    if abaqus_dir is not None:
        ad = abaqus_dir / folder.name
        if (ad / 'plate.inp').read_text(encoding='ascii') != inp:
            raise ValueError('Abaqus and CCX must use identical decks')
        row['abaqus'], _, _ = evaluate(
            p, grid, (ad / 'plate.dat').read_text(errors='replace'), True
        )
        row['solver_error'] = calculix.relative(result['kt_gross'], row['abaqus']['kt_gross'])
    return row, (grid, corners, hoop)


def assess(p, rows, tol):
    checks = {'mesh': all(r['min_det'] > 0 for r in rows)}
    for name in ('ccx', 'abaqus') if 'abaqus' in rows[0] else ('ccx',):
        series = [r[name] for r in rows]
        for a, b in zip(series, series[1:]):
            b['change'] = calculix.relative(a['kt_gross'], b['kt_gross'])
        checks[name + '_equilibrium'] = all(
            v['force_error'] < 0.001 and v['symmetry_mm'] < 1e-8 for v in series
        )
        checks[name + '_converged'] = all(v['change'] <= tol for v in series[-2:])
        if p.diameter / p.width <= 0.05:
            checks[name + '_wide_kirsch'] = series[-1]['kirsch_error'] <= 0.01
        checks[name + '_finite_width'] = series[-1]['finite_error'] <= 0.015
        checks[name + '_edge_strain'] = series[-1]['edge_error'] <= 0.005
    if 'abaqus' in rows[0]:
        checks['matched_solvers'] = all(r['solver_error'] <= 0.005 for r in rows)
    return {
        'plate': asdict(p),
        'kirsch_gross': 3.0,
        'finite_gross': p.finite_kt,
        'tolerance': tol,
        'levels': rows,
        'checks': checks,
        'passed': all(checks.values()),
    }


def draw(out, report, fields, comparison):
    from matplotlib.figure import Figure
    from matplotlib.tri import Triangulation

    grid, corners, hoop = fields
    xy = grid['xy']
    labels = list(corners)
    index = {n: i for i, n in enumerate(labels)}
    tri = Triangulation(
        [xy[n][0] for n in labels],
        [xy[n][1] for n in labels],
        [[index[n] for n in t[:3]] for t in grid['tri'].values()],
    )
    fig = Figure(figsize=(11, 4.7), layout='constrained')
    mesh_ax, field = fig.subplots(1, 2)
    radius = report['plate']['diameter'] / 2
    mesh_ax.triplot(tri, color='#264664', lw=0.38)
    image = field.tripcolor(
        tri, [corners[n][0] for n in labels], cmap='RdYlBu_r', shading='gouraud'
    )
    fig.colorbar(image, ax=field, label='S11 (MPa)', shrink=0.8)
    for ax in (mesh_ax, field):
        ax.set(
            xlim=(0, 2.5 * radius),
            ylim=(0, 2.5 * radius),
            xlabel='X (mm)',
            ylabel='Y (mm)',
            aspect='equal',
        )
    mesh_ax.set_title('Gmsh   /   CPS6 corner mesh')
    field.set_title('CalculiX   /   recovered axial stress')
    if not comparison:
        fig.savefig(out / 'field.png', dpi=150)
    fig = Figure(figsize=(11, 4.5), layout='constrained')
    rim, ax = fig.subplots(1, 2)
    s0 = report['plate']['traction']
    angles = [a for a, _ in hoop]
    rim.plot(angles, [v / s0 for _, v in hoop], color='#00776c', lw=2, label='CalculiX')
    rim.plot(
        angles,
        [1 - 2 * math.cos(math.radians(2 * a)) for a in angles],
        '--',
        color='#233856',
        label='Kirsch, infinite plate',
    )
    rim.set(
        xlabel='Angle from load axis (deg)',
        ylabel='Hoop stress / gross stress',
        title='Bore boundary',
        xticks=[0, 15, 30, 45, 60, 75, 90],
    )
    rows = report['levels']
    ns = [r['arc'] for r in rows]
    ax.set_xscale('log', base=2)
    ax.plot(ns, [r['ccx']['kt_gross'] for r in rows], 'o-', color='#00776c', label='CalculiX')
    if comparison:
        ax.plot(
            ns,
            [r['abaqus']['kt_gross'] for r in rows],
            's--',
            color='#bc531e',
            mfc='none',
            label='Abaqus',
        )
    ax.axhline(report['finite_gross'], color='#233856', ls=':', label='Finite-width fit')
    ax.set_xticks(ns, [str(n) for n in ns])
    ax.set(
        xlabel='Quadratic edges per quarter circle',
        ylabel='Crown stress / gross stress',
        title='Stress concentration',
    )
    for a in (rim, ax):
        a.grid(alpha=0.2)
        a.legend(frameon=False, loc='lower right')
    fig.savefig(out / ('comparison.png' if comparison else 'convergence.png'), dpi=150)


def validate(p, initial, levels, tol):
    if type(initial) is not int or type(levels) is not int:
        raise ValueError('integer mesh divisions and levels required')
    if not 0 < tol < 1 or not 3 <= levels <= 7 or initial < 4 or initial * 2 ** (levels - 1) > 384:
        raise ValueError('use 3–7 levels, 4–384 edges per quadrant and 0 < tol < 1')
    if not 2 <= p.length / p.width <= 10 or not 0.05 <= p.diameter / p.width <= 0.5:
        raise ValueError('benchmark requires 2 <= L/W <= 10 and 0.05 <= d/W <= 0.5')


def summarize(out, abaqus_dir=None, verify=False):
    params = json.loads((out / 'study.json').read_text())
    p = Plate(**params['plate'])
    validate(p, params['initial'], params['levels'], params['tol'])
    rows = []
    for i in range(params['levels']):
        n = params['initial'] * 2**i
        row, fields = measure(p, out / f'arc-{n}', abaqus_dir)
        if row['arc'] != n:
            raise ValueError('mesh sequence changed')
        rows.append(row)
    report = assess(p, rows, params['tol'])
    path = out / ('comparison.json' if abaqus_dir else 'summary.json')
    if verify:
        if report != json.loads(path.read_text()):
            raise ValueError('summary does not match raw results')
    else:
        draw(out, report, fields, abaqus_dir is not None)
        path.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    return report


def study(out, p, initial=6, levels=5, tol=0.003):
    validate(p, initial, levels, tol)
    try:
        import build123d, gmsh, matplotlib
        if not all((build123d, gmsh, matplotlib)):
            raise ImportError('plate dependencies missing')
    except (OSError, ImportError) as exc:
        raise ImportError(f'Plate requires build123d, gmsh, matplotlib and Linux GLU. {exc}') from exc
    cmd = calculix.solver(strict=True)
    if not cmd:
        raise RuntimeError('install ccx or set CAE_CCX_EXE')
    out.mkdir(parents=True, exist_ok=False)
    step = p.model(out)
    (out / 'study.json').write_text(
        json.dumps({'plate': asdict(p), 'initial': initial, 'levels': levels, 'tol': tol})
    )
    for i in range(levels):
        n = initial * 2**i
        folder = out / f'arc-{n}'
        folder.mkdir()
        grid = mesh(p, step, folder, n)
        (folder / 'mesh.json').write_text(json.dumps(grid, allow_nan=False))
        (folder / 'plate.inp').write_text('\n'.join(deck(p, grid)) + '\n', encoding='ascii')
        calculix.run_ccx(folder, cmd, 'plate')
    return summarize(out)


def build_run(out, initial=6, levels=5, tol=0.003, **kwargs):
    folder = Path(out).resolve()
    if folder.exists():
        raise FileExistsError('choose a new output directory')
    p = Plate(**kwargs)
    validate(p, initial, levels, tol)
    argv = [
        sys.executable,
        '-m',
        'cae_lanes.plate',
        'study',
        '--out',
        str(folder),
        '--initial',
        str(initial),
        '--levels',
        str(levels),
        '--tol',
        str(tol),
    ]
    for key, value in asdict(p).items():
        argv.extend(['--' + key, str(value)])
    return calculix.command_spec(folder, argv, 'PLATE-STUDY-OK')


def _main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    for action in ['study', 'compare', 'check']:
        sub = modes.add_parser(action)
        sub.add_argument('--out', type=Path, required=True)
        if action == 'study':
            for key, value in asdict(Plate()).items():
                sub.add_argument('--' + key, type=float, default=value)
            sub.add_argument('--initial', type=int, default=6)
            sub.add_argument('--levels', type=int, default=5)
            sub.add_argument('--tol', type=float, default=0.003)
        else:
            sub.add_argument('--abaqus-dir', type=Path, required=action == 'compare')
    args = parser.parse_args(argv)
    if args.mode == 'study':
        p = Plate(**{k: getattr(args, k) for k in asdict(Plate())})
        report = study(args.out, p, args.initial, args.levels, args.tol)
    else:
        report = summarize(args.out, args.abaqus_dir, verify=args.mode == 'check')
    print(json.dumps(report, indent=2))
    print('PLATE-STUDY-OK' if report['passed'] else 'PLATE-STUDY-FAILED')
    return 0 if report['passed'] else 1


def main(argv=None):
    try:
        return _main(argv)
    except Exception as exc:
        # Gmsh also raises plain Exception for OCC and file errors.
        print(calculix.diagnose(exc), file=sys.stderr)
        print('PLATE-STUDY-FAILED')
        return 1


if __name__ == '__main__':
    sys.exit(main())
