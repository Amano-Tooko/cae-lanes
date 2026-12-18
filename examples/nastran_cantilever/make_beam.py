# -*- coding: utf-8 -*-
"""Generate beam.bdf — cae-lanes MSC Nastran minimal cantilever smoke case.

Units: mm / N / MPa / tonne (s).
Model : 1000 x 10 x 10 mm solid cantilever, 40 x 4 x 4 = 640 CHEXA, 1025 GRID.
BC    : x = 0 face clamped (SPC 123456).
Load  : 100 N total tip load in -Z, 4 N on each of the 25 tip nodes.
Output: DISPLACEMENT/STRESS/SPCFORCES/OLOAD + PARAM,POST,-2 (OP2)
        + MDLPRM,HDF5,2 (NH5RDB .h5; MSC Nastran 2020 needs this, POST,-2 alone gives no .h5).

Euler-Bernoulli reference: delta = P L^3 / (3 E I), I = b h^3 / 12
  = 100 * 1000^3 / (3 * 210000 * (10*10^3/12)) = 190.476 mm
  sigma_nominal = M c / I = 100*1000*5 / 833.33 = 600 MPa
"""
import os

L = 1000.0
NX, NY, NZ = 40, 4, 4
B, H = 10.0, 10.0
E, NU = 2.1e5, 0.3
F_TOTAL = 100.0
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'beam.bdf')


def gid(ix, iy, iz):
    return ix * (NY + 1) * (NZ + 1) + iy * (NZ + 1) + iz + 1


def build():
    lines = []

    def card(s):
        lines.append(s)

    card('SOL 101')
    card('CEND')
    card('TITLE = cae-lanes minimal cantilever beam (CHEXA, 100 N tip load)')
    card('ECHO = NONE')
    card('SPC = 1')
    card('LOAD = 1')
    card('DISPLACEMENT = ALL')
    card('STRESS = ALL')
    card('SPCFORCES = ALL')
    card('OLOAD = ALL')
    card('BEGIN BULK')
    card('MDLPRM,HDF5,2')
    card('PARAM,POST,-2')
    card('PARAM,PRGPST,NO')
    for ix in range(NX + 1):
        for iy in range(NY + 1):
            for iz in range(NZ + 1):
                card('GRID,%d,0,%.6f,%.6f,%.6f'
                     % (gid(ix, iy, iz), ix * L / NX, iy * B / NY, iz * H / NZ))
    eid = 0
    for ix in range(NX):
        for iy in range(NY):
            for iz in range(NZ):
                eid += 1
                ns = [gid(ix, iy, iz), gid(ix + 1, iy, iz),
                      gid(ix + 1, iy + 1, iz), gid(ix, iy + 1, iz),
                      gid(ix, iy, iz + 1), gid(ix + 1, iy, iz + 1),
                      gid(ix + 1, iy + 1, iz + 1), gid(ix, iy + 1, iz + 1)]
                card('CHEXA,%d,1,' % eid + ','.join(str(n) for n in ns))
    card('PSOLID,1,1')
    card('MAT1,1,2.1E5,,0.3')
    for iy in range(NY + 1):
        for iz in range(NZ + 1):
            card('SPC,1,%d,123456' % gid(0, iy, iz))
    f_node = F_TOTAL / ((NY + 1) * (NZ + 1))
    for iy in range(NY + 1):
        for iz in range(NZ + 1):
            card('FORCE,1,%d,0,%.6f,0.,0.,-1.' % (gid(NX, iy, iz), f_node))
    card('ENDDATA')
    return '\n'.join(lines) + '\n', eid


if __name__ == '__main__':
    text, eid = build()
    with open(OUT, 'w', encoding='ascii', newline='\n') as fh:
        fh.write(text)
    print('wrote %s  lines=%d  CHEXA=%d  GRID=%d'
          % (OUT, text.count('\n'), eid, (NX + 1) * (NY + 1) * (NZ + 1)))
