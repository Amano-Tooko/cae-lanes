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

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from cae_lanes.cantilever import Beam

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'beam.bdf')


def build(beam=Beam()):
    lines = []

    def card(s):
        lines.append(s)

    card('SOL 101')
    card('CEND')
    card('TITLE = cae-lanes minimal cantilever beam (CHEXA, %g N tip load)' % beam.load)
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
    for node in beam.nodes():
        card('GRID,%d,0,%.6f,%.6f,%.6f' % node)
    for eid, ns in enumerate(beam.elements(), 1):
        card('CHEXA,%d,1,' % eid + ','.join(str(n) for n in ns))
    card('PSOLID,1,1')
    card('MAT1,1,%s,,%g' % ('2.1E5' if beam.young == 210000 else str(beam.young), beam.poisson))
    for n in beam.face(0):
        card('SPC,1,%d,123456' % n)
    for n in beam.face(beam.nx):
        card('FORCE,1,%d,0,%.6f,0.,0.,-1.' % (n, beam.load / beam.face_size))
    card('ENDDATA')
    return '\n'.join(lines) + '\n', eid


if __name__ == '__main__':
    text, eid = build()
    with open(OUT, 'w', encoding='ascii', newline='\n') as fh:
        fh.write(text)
    print('wrote %s  lines=%d  CHEXA=%d  GRID=%d'
          % (OUT, text.count('\n'), eid, (Beam().nx + 1) * Beam().face_size))
