"""Read-only geometry/mesh evidence checks for the six synthetic fixtures.

python -B audit_native28.py ./build/native
The planar tests use convex polygon half-spaces. Circular samples cover
semicircular edges and half-cylinder patches, not arbitrary curved CAD.
"""
import json
from pathlib import Path
from copy import deepcopy
import sys

import numpy as np


def require(ok, message):
    if not ok:
        raise ValueError(message)


def evaluate(g, m):
    ids = np.array([row[0] for row in m['nodes']])
    xyz = np.array([row[1:] for row in m['nodes']])
    require(len(set(ids)) == len(ids) > 1 and np.isfinite(xyz).all(), 'invalid nodes')
    eps = 1.e-4

    def match(kind, expected):
        listed = m['mapping'][kind]
        require(len(expected) == len(listed), 'count ' + kind)
        for subset, actual in zip(expected, listed):
            require(sorted(subset) == sorted(actual) and actual, 'label mismatch ' + kind)

    p = np.asarray(g['points'])
    match('point', [ids[np.linalg.norm(xyz-v, axis=1)<eps] for v in p])
    edge_nodes = []
    for (a, b), points in zip(g['edges'], g['samples']):
        require(np.allclose(points[0], p[a]) and np.allclose(points[-1], p[b]), 'edge orientation')
        if len(points) == 2:
            length = np.linalg.norm(p[b]-p[a])
            d = (p[b]-p[a])/length
            u = (xyz-p[a])@d
            inside = ((np.linalg.norm(np.cross(xyz-p[a], d), axis=1) < eps) &
                      (u >= -eps) & (u <= length + eps))
        else:
            center = (p[a]+p[b])/2
            radius = np.linalg.norm(p[a]-center)
            v = np.asarray(points[len(points)//2])-center
            n = np.cross(p[a]-center, v)/radius**2
            inside = ((np.abs(np.linalg.norm(xyz-center, axis=1)-radius) < eps) &
                      (np.abs((xyz-center)@n) < eps) & ((xyz-center)@v >= -eps))
        edge_nodes.append(ids[inside])
    match('edge', edge_nodes)
    face_nodes = []
    for f in g['faces']:
        n = np.array(f['normal'])
        center = np.array(f['center'])
        corners = []
        ends = []
        curves = []
        for j, reverse in zip(f['edges'], f['reverse']):
            a,b = g['edges'][j]
            if reverse:
                a,b = b,a
            corners.append(a)
            ends.append(b)
            if len(g['samples'][j]) > 2:
                curves.append((a,b))
        require(ends == corners[1:]+corners[:1], 'open face')
        if curves:
            (a,b),(u,v) = curves
            base = (p[a]+p[b])/2
            span = (p[u]+p[v])/2-base
            radius = np.linalg.norm(p[a]-base)
            t = ((xyz-base)@span)/(span@span)
            radial = xyz-base-t[:,None]*span
            inside = ((np.abs(np.linalg.norm(radial, axis=1)-radius) < eps) &
                      ((xyz-base)@(center-base-span/2) >= -eps) &
                      (t >= -eps) & (t <= 1+eps))
        else:
            inside = np.abs((xyz-center)@n) < eps
            for a,b in zip(p[corners], p[ends]):
                side = np.cross(n, b-a)
                sign = np.sign(side@(center-a))
                inside &= ((xyz-a)@side)*sign >= -eps*np.linalg.norm(side)
        face_nodes.append(ids[inside])
    match('face', face_nodes)
    match('body', [ids] if g['kind']=='solid' else [])
    domains = {'solid':[ids], 'shell':face_nodes, 'wire':edge_nodes}[g['kind']]
    el = dict((row[0], set(row[1:])) for row in m['elements'])
    require(len(el)==len(m['elements']) and set.union(*el.values())==set(ids), 'elements')
    require(sorted(i for row in m['regions'] for i in row)==sorted(el), 'domain coverage')
    require(len(domains)==len(m['regions']), 'region count')
    for region, actual in zip(domains, m['regions']):
        allowed = set(region)
        require(sorted(actual) == sorted(i for i, nodes in el.items() if nodes <= allowed),
                'region labels')


def audit(root):
    def read(folder, key):
        return json.loads((folder/(key+'.json')).read_bytes())
    for name in ('Panel','Rail','Tank','Kite','Vane','Dogleg'):
        a,b = [root/run/name for run in ('test','fine')]
        raw = read(a, 'geometry')
        require(raw == read(b, 'geometry') and raw['counts']==[0,0], 'changed geometry')
        counts = []
        for path in (a,b):
            m = read(path, 'mesh')
            evaluate(raw,m)
            bad = deepcopy(m)
            points = bad['mapping']['point']
            points[0],points[-1] = points[-1],points[0]
            try:
                evaluate(raw,bad)
            except ValueError as exc:
                require(str(exc)=='label mismatch point', 'unexpected rejection')
            else:
                raise AssertionError('wrong point mapping accepted')
            counts.append((len(m['nodes']),len(m['elements']),len(m['mapping']['edge'][0])))
        require(counts[1][2]>counts[0][2], 'no local refinement')
        print(name, counts)


if __name__=='__main__':
    audit(Path(sys.argv[1]))
