# -*- coding: utf-8 -*-
"""gmsh-to-PanaParaMesher normalizer.

Gmsh writes one *ELEMENT block per volume (plus T3D2/CPS3 boundary blocks).
PanaPara's .inp reader only copes with a HyperMesh-style single C3D4 block
preceded by a **HW_COMPONENT line -- otherwise it skips blocks or loops forever.
This script keeps NODE + C3D4, merges all C3D4 blocks into one, renumbers the
element ids 1..N and inserts the **HW_COMPONENT line.

Also: choose a working directory whose path contains NO DIGITS -- PanaPara
takes the sub-partition index from the first digit it finds in the submesh
file name (so a path like ".../crossframe_one2/..." makes all partitions
write to the same output file).
"""
import sys


def normalize(src, dst):
    lines = open(src, 'r', errors='replace').read().splitlines()
    nodes, tets, mode = [], [], None
    for L in lines:
        s = L.strip()
        if s.startswith('*'):
            u = s.upper()
            if u.startswith('*NODE'):
                mode = 'node'
            elif u.startswith('*ELEMENT') and 'C3D4' in u:
                mode = 'tet'
            else:
                mode = None
            continue
        if not s:
            continue
        if mode == 'node':
            nodes.append(L)
        elif mode == 'tet':
            tets.append(L)
    out = ['*NODE'] + nodes + ['**HW_COMPONENT', '*ELEMENT, TYPE=C3D4, ELSET=BODY']
    for i, L in enumerate(tets, 1):
        parts = [p.strip() for p in L.split(',')]
        out.append('%d, %s' % (i, ', '.join(parts[1:])))
    open(dst, 'w').write('\n'.join(out) + '\n')
    return len(nodes), len(tets)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print('usage: gmsh_to_panapara_inp.py <gmsh.inp> <out.inp>')
        raise SystemExit(2)
    n, e = normalize(sys.argv[1], sys.argv[2])
    print('NODE %d  C3D4 %d -> %s' % (n, e, sys.argv[2]))
