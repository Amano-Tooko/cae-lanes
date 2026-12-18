# -*- coding: utf-8 -*-
"""Build result_summary.json + f06_excerpt.txt from a real run directory.

Usage:
    python make_evidence.py --run-dir D:/temp/nastran_dev/examples_run/nastran_cantilever
The run dir must contain beam.bdf / beam.f06 / beam.op2 / beam.h5 / beam_deform.gif
(as produced by `cae-lanes-nastran run` + `cae-lanes-nastran gif`).
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
if REPO not in sys.path:
    sys.path.insert(0, REPO)
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from cae_lanes import nastran as n  # noqa: E402

L, B, H, E, F_TOTAL = 1000.0, 10.0, 10.0, 2.1e5, 100.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--out-dir', default=HERE)
    args = ap.parse_args()
    rd = os.path.abspath(args.run_dir)
    od = os.path.abspath(args.out_dir)
    os.makedirs(od, exist_ok=True)

    f06p = os.path.join(rd, 'beam.f06')
    op2p = os.path.join(rd, 'beam.op2')
    h5p = os.path.join(rd, 'beam.h5')
    logp = os.path.join(rd, 'beam.log')
    gifp = os.path.join(rd, 'beam_deform.gif')

    f06 = n.judge_f06_file(f06p)
    op2 = n.read_op2(op2p, node=1011)
    h5 = n.read_h5_info(h5p)

    log_txt = open(logp, encoding='utf-8', errors='replace').read()
    m_real = re.search(r'Real:\s+([\d.]+)\s+seconds', log_txt)
    m_exit = re.search(r'NSEXIT:\s*EXIT\((-?\d+)\)', log_txt)

    # ---- analytic reference ----
    I = B * H ** 3 / 12.0
    delta_eb = F_TOTAL * L ** 3 / (3.0 * E * I)
    sigma_nom = F_TOTAL * L * (H / 2.0) / I
    disp = op2['displacements'][0]
    st = op2['stresses'][0]
    delta_fea = abs(disp['max_translation_xyz'][2])
    rel = (delta_fea - delta_eb) / delta_eb * 100.0

    gif = {}
    if os.path.isfile(gifp):
        gif = {'file': 'beam_deform.gif', 'bytes': os.path.getsize(gifp)}
        try:
            from PIL import Image
            im = Image.open(gifp)
            gif['frames'] = int(getattr(im, 'n_frames', 1))
            gif['size_px'] = list(im.size)
        except Exception as exc:
            gif['pil_note'] = str(exc)

    summary = {
        'case': 'nastran_cantilever',
        'what': 'MSC Nastran SOL 101 linear static, 1000x10x10 mm solid cantilever, 640 CHEXA / 1025 GRID, tip load 100 N in -Z, E=210 GPa nu=0.3',
        'solver': {'f06_version': f06.get('version'), 'log_real_seconds': float(m_real.group(1)) if m_real else None,
                   'log_nsexit': int(m_exit.group(1)) if m_exit else None},
        'f06_verdict': {'verdict': f06['verdict'], 'end_of_job': f06['end_of_job'],
                        'fatal_count': f06['fatal_count'], 'warnings': f06['warnings'],
                        'chars': f06['chars'], 'lines': f06['lines']},
        'op2_displacement': {
            'max_translation_mm': disp['max_translation'],
            'max_translation_node': disp['max_translation_node'],
            'max_tz_mm': disp['max_translation_xyz'][2],
            'max_tx_mm': disp['max_abs_by_component']['TX'],
            'n_nodes': disp['n_nodes'],
            'node_1011_xyz_mm': disp['node']['xyz'],
        },
        'op2_stress': {
            'element': st['element'], 'table': st['name'], 'n_rows': st['n_rows'],
            'von_mises_peak_mpa': st['peak'], 'peak_kind': st['peak_kind'],
            'peak_eid': st['peak_eid'], 'peak_node': st['peak_node'],
        },
        'analytic_euler_bernoulli': {
            'I_mm4': I, 'delta_tip_mm': delta_eb, 'sigma_nominal_mpa': sigma_nom,
            'delta_fea_vs_eb_pct': rel,
            'sigma_peak_vs_nominal_pct': (st['peak'] - sigma_nom) / sigma_nom * 100.0,
            'note': '3D solid FEA includes shear/ Poisson effects; peak von Mises is at the restrained corner element (stress concentration), nominal M*c/I is at the extreme fibre.',
        },
        'hdf5': {
            'domains': [{'id': d['id'], 'subcase': d['subcase'], 'time_freq_eigr': d['time_freq_eigr']} for d in h5['domains']],
            'displacement_domain_ids': h5['results'].get('displacement', {}).get('domain_ids'),
            'displacement_rows': h5['results'].get('displacement', {}).get('rows'),
            'max_translation_mm': h5['results'].get('displacement', {}).get('max_translation'),
        },
        'gif': gif,
        'artifacts_in_run_dir': {f: os.path.getsize(os.path.join(rd, f)) for f in sorted(os.listdir(rd)) if os.path.isfile(os.path.join(rd, f))},
        'reproduce': [
            'python examples/nastran_cantilever/make_beam.py',
            'python -m cae_lanes.nastran run --bdf <run_dir>/beam.bdf --workdir <run_dir>',
            'python -m cae_lanes.nastran gif --bdf <run_dir>/beam.bdf --h5 <run_dir>/beam.h5 --out <run_dir>/beam_deform.gif --frames 12 --duration 300',
        ],
    }
    json.dump(summary, open(os.path.join(od, 'result_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=2)

    # ---- f06 excerpt ----
    lines = open(f06p, encoding='utf-8', errors='replace').read().splitlines()
    out = []
    out.append('$ beam.f06 excerpt (machine-generated from the real run; full file is %d lines / %d chars)' % (len(lines), f06['chars']))
    out.append('$ judge_f06: verdict=%s  end_of_job=%s  fatal_count=%d  warnings=%d  version=%s'
               % (f06['verdict'], f06['end_of_job'], f06['fatal_count'], f06['warnings'], f06['version']))
    out.append('')
    out.append('==== [1] header (lines 1-32) ====')
    out.extend(lines[0:32])
    # displacement table containing node 1011
    idx1011 = next(i for i, l in enumerate(lines) if re.match(r'^\s*1011\s+G\s', l))
    start = max(0, idx1011 - 6)
    while start > 0 and 'D I S P L A C E M E N T   V E C T O R' not in lines[start]:
        start -= 1
    start = max(0, start - 2)
    out.append('')
    out.append('==== [2] DISPLACEMENT VECTOR table around node 1011 (lines %d-%d) ====' % (start + 1, idx1011 + 6))
    out.extend(lines[start:idx1011 + 6])
    # first stress table block
    si = next(i for i, l in enumerate(lines) if 'S T R E S S E S   I N   H E X A H E D R O N' in l)
    out.append('')
    out.append('==== [3] first HEXA stress table block (lines %d-%d) ====' % (si - 1, si + 16))
    out.extend(lines[si - 1:si + 16])
    out.append('')
    out.append('==== [4] tail (last 10 lines) ====')
    out.extend(lines[-10:])
    open(os.path.join(od, 'f06_excerpt.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
    print('wrote', os.path.join(od, 'result_summary.json'))
    print('wrote', os.path.join(od, 'f06_excerpt.txt'))
    print('delta_fea=%.6f mm  delta_EB=%.6f mm  rel=%.3f%%  vm_peak=%.3f MPa  verdict=%s'
          % (delta_fea, delta_eb, rel, st['peak'], f06['verdict']))
    print('EVIDENCE_OK')


if __name__ == '__main__':
    main()
