"""One-way, solver-free assembly export from reviewed native meshes, in mm/N/t.

No inherited input text. Instance placements are rigid. Node-based secondaries
are validated against the actual triangulated shell midsurface, not CAD bounds.
"""
from hashlib import sha256
import math
import re

import numpy as np

from assembly_inventory import blocks
from assembly_mesh import transform
from sol101 import require


_TYPES = {'wire': 'B31', 'shell': 'S3', 'solid': 'C3D4'}
_GAP = 1e-5  # mm, explicit position tolerance on the exported Tie
_SETS = ('point', 'edge', 'face', 'body')


def _nums(seq):
    require(all(type(x) in (float, int) and math.isfinite(x) for x in seq), 'non-numeric field')
    return ', '.join(map(str, seq))


def _vector(seq):
    require(len(seq) == 3, '3-vector required')
    _nums(seq)
    return np.asarray(seq, dtype=float)


def _labels(seq):
    require(seq and all(type(x) is int and 0 < x <= 999999999 for x in seq)
            and len(seq) == len(set(seq)), 'invalid labels')
    return sorted(seq)


def _chunks(ids):
    labels = _labels(ids)
    return [_nums(labels[i:i + 12]) for i in range(0, len(labels), 12)]


def _world(item, mesh):
    # Independent from Abaqus keyword order: rotate about local origin then translate.
    axis = _vector(item['axis'])
    require(abs(np.linalg.norm(axis) - 1) < 1e-6, 'rotation axis')
    axis /= np.linalg.norm(axis)
    angle = math.radians(item['angle'])
    xyz = np.array([r[1:] for r in mesh['nodes']], float)
    c, s = math.cos(angle), math.sin(angle)
    placed = xyz*c + np.cross(axis, xyz)*s + np.outer(xyz @ axis, axis)*(1-c) + _vector(item['t'])
    return {r[0]: x for r, x in zip(mesh['nodes'], placed)}


def _projection(nodes, triangles):
    """Require one interpolation per secondary node, accepting shared edges."""
    require(0 < len(nodes)*len(triangles) <= 8000000, 'Tie projection size limit')
    tri = np.asarray([xyz for _, xyz in triangles], dtype=float)
    v = tri[:, 1] - tri[:, 0]
    w = tri[:, 2] - tri[:, 0]
    n = np.cross(v, w)
    norm2 = (n*n).sum(axis=1)
    require(np.min(norm2) > 1e-24, 'degenerate main surface')
    du = np.cross(w, n) / norm2[:, None]
    dv = np.cross(n, v) / norm2[:, None]
    gap = 0.
    for point in nodes:
        delta = point - tri[:, 0]
        h = np.abs((delta*n).sum(axis=1))/np.sqrt(norm2)
        u, t = (delta*du).sum(axis=1), (delta*dv).sum(axis=1)
        weights = np.column_stack((1-u-t, u, t))
        near = np.flatnonzero((h <= _GAP) & (weights.min(axis=1) >= -1e-9))
        require(len(near) > 0, 'unmatched Tie node')
        # A point on a common edge is shared only if both facets interpolate
        # the same labels with the same coefficients. Reject coincident sheets.
        terms = set()
        for i in near:
            coeffs = zip(triangles[i][0], weights[i])
            terms.add(tuple(sorted((a, round(float(v), 8)) for a, v in coeffs if abs(v) > 1e-8)))
        require(len(terms) == 1, 'ambiguous Tie projection')
        gap = max(gap, float(h[near].max()))
    return gap


def _members(meshes, ref, allowed):
    name, kind, idx = ref
    require(name in meshes and kind in allowed and type(idx) is int and
            0 <= idx < len(meshes[name]['mapping'][kind]), 'unknown region')
    mesh = meshes[name]
    require(mesh['kind'] in ('shell', 'wire') and (kind != 'face' or mesh['kind'] == 'shell'),
            'beam or shell region required')
    return _labels(mesh['mapping'][kind][idx])


_ENGINEERING = ('E1','E2','E3','nu12','nu13','nu23','G12','G13','G23')
_LAMINA = ('E1','E2','nu12','G12','G13','G23')


def basis(a):
    # Axis 1 is projected onto the S3 facet by the shell orientation definition.
    u=_vector(a['axis'])
    require(abs(np.linalg.norm(u)-1)<1e-6,'invalid material axis')
    u/=np.linalg.norm(u)
    v=np.eye(3)[np.argmin(abs(u))]
    v-=u*(u@v)
    v/=np.linalg.norm(v)
    return u.tolist()+v.tolist()


def shell_triangles(row,xyz):
    require(len(row) in (3,4),'shell connectivity')
    if len(row)==3:return [row]
    pts=np.array([xyz[n] for n in row])
    sides=np.roll(pts,-1,axis=0)-pts
    normal=np.cross(sides,np.roll(sides,-1,axis=0))
    require(np.all(normal@normal.sum(axis=0)>0),'inverted quad corner')
    return [row[:3],[row[0],row[2],row[3]]]


def element_groups(mesh):
    if mesh['kind']=='shell':
        for width,code in ((4,'S3'),(5,'S4R'),(3,'B31')):
            rows=[row for row in mesh['elements'] if len(row)==width]
            if rows:yield code,rows
    else:
        yield _TYPES[mesh['kind']],mesh['elements']


def mass_faces(item,n):
    mass=item['mass']
    require(type(mass)==dict and set(mass)=={'kg','faces'} and
            type(mass['kg']) in (int,float) and 0<mass['kg']<=1e7,'nonstructural mass kg')
    faces=mass['faces']
    require(type(faces)==list and faces and all(type(i)==int and 0<=i<n for i in faces)
            and faces==sorted(set(faces)),'invalid mass faces')
    return faces


def mass_ids(item,m):
    require(m['kind']=='shell','shell mass only')
    faces=mass_faces(item,len(m['mapping']['face']))
    ids=[e for f in faces for e in m['regions'][f]]
    require(ids and len(ids)==len(set(ids)),'mass distribution overlap')
    return ids


def ball_members(nodes,center,radius):
    require(type(radius) in (float,int) and 0<radius<=1e6,'sphere radius')
    distances=np.linalg.norm(np.asarray([v for v in nodes.values()])-_vector(center),axis=1)
    require(np.all(np.isfinite(distances)) and np.all(abs(distances-radius)>1e-7),
            'ambiguous sphere boundary')
    return _labels([n for n,d in zip(nodes,distances) if d<radius])


def targets(link,meshes,xyz):
    ref=link['region']
    if 'radius' in link:
        require(ref[0] in meshes and ref[1:]==['sphere',0],'sphere reference')
        pts=xyz[ref[0]]
        found=ball_members(pts,link['rp'],link['radius'])
        if any(d>3 for d in link['dofs']):
            require(len(found)>=3 and np.linalg.matrix_rank(
                [pts[n]-pts[found[0]] for n in found],tol=1.e-6)>=2,
                'rotational sphere requires three non-collinear nodes; refine mesh')
        return found
    return _members(meshes,ref,('edge','face'))


def main_faces(tie,mesh):
    require(tie['master'][1]=='face','main must be a face')
    first=tie['master'][2]
    faces=tie.get('faces',[first])
    require(type(faces)==list and first in faces and
            all(type(f)==int and 0<=f<len(mesh['mapping']['face']) for f in faces)
            and faces==sorted(set(faces)),'master face selection')
    require(tie.get('side','SPOS') in ('SPOS','SNEG') and type(tie.get('adjust',False))==bool,'surface options')
    return faces


def point_pairs(couplings):
    first={}
    paired=set()
    pairs=[]
    for i,c in enumerate(couplings,1):
        p=tuple(c['rp'])
        if 'join' in c:
            require(c['join'] is True and p in first and p not in paired,'missing or duplicate RP mate')
            j=first[p]
            master=couplings[j-1]
            require('control' not in c and 'control' not in master and
                    c['region'][0]!=master['region'][0] and
                    c['dofs']==master['dofs']==[1,2,3,4,5,6],'RP pair requires distinct parts and all DOFs')
            paired.add(p)
            pairs.append((j,i))
        else:
            require(p not in first,'duplicate RP')
            first[p]=i
    return pairs


def _validate(draft, meshes):
    items = draft['items']
    require(items and len(items) == len(meshes) and set(i['id'] for i in items) == set(meshes),
            'instance mismatch')
    xyz = {}
    connectivity = {}
    for item in items:
        name = item['id']
        require(re.fullmatch(r'I[1-9][0-9]{0,10}', name), 'invalid instance')
        m = meshes[name]
        typ = _TYPES[m['kind']]
        labels = _labels([r[0] for r in m['nodes']])
        regions = m['regions']
        require(len(regions) == len(item['attrs']) and all(regions), 'unassigned region')
        require(_labels([e for group in regions for e in group]) ==
                _labels([e[0] for e in m['elements']]), 'element partition')
        conn = connectivity[name] = {e[0]: e[1:] for e in m['elements']}
        wires=m.get('wires',[])
        allowed={'B31':(2,),'S3':(3,4) if item.get('quad') else (3,),'C3D4':(4,)}
        require(all(len(ids)==len(set(ids)) and len(ids) in (allowed[typ]+((2,) if wires else ()))
                    for ids in conn.values()) and sorted({i for ids in conn.values() for i in ids}) == labels,
                'connectivity')
        local = {node: np.array(p) for node, *p in m['nodes']}
        domain = {'wire': 'edge', 'shell': 'face', 'solid': 'body'}[m['kind']]
        mapped=m['mapping'][domain]+[m['mapping']['edge'][w] for w in wires]
        require(len(regions)==len(mapped)==len(item['attrs']), 'region count')
        for j,(region, assigned, attr) in enumerate(zip(regions, mapped, item['attrs'])):
            typ='B31' if j>=len(mapped)-len(wires) else _TYPES[m['kind']]
            require(all(len(conn[e]) in allowed[typ] for e in region),'region type')
            require(_labels(assigned) == sorted({n for e in region for n in conn[e]}), 'region members')
            if typ=='S3':
                tris=[tri for e in region for tri in shell_triangles(conn[e],local)]
            if typ=='S3' and 'axis' in attr:
                direction=np.array(basis(attr)[:3])
                require('plies' in attr and all('E1' in p for p in attr['plies']),'lamina definition')
                for elem in region:
                    if 'discrete' in attr:
                        direction=np.array(m['frames'][str(elem)][:3])
                    for tri in shell_triangles(conn[elem],local):
                        a,b,c=[local[n] for n in tri]
                        normal=np.cross(b-a,c-a)
                        require(np.linalg.norm(np.cross(normal,direction))>1e-4*np.linalg.norm(normal),
                            'lamina reference normal to shell')
            if typ == 'B31':
                axis = _vector(attr['axis'])
                for e in region:
                    a, b = conn[e]
                    d = local[b]-local[a]
                    require(np.linalg.norm(np.cross(d, axis)) > np.linalg.norm(d)*1e-4,
                            'beam axis parallel to tangent')
        xyz[name] = _world(item, m)
    dependent = set()
    main = set()
    stats = dict(maxGap=0., tieNodes=0, coupledNodes=0)
    for tie in draft['ties']:
        master, slave = tie['master'], tie['slave']
        a, _, idx = master
        b = slave[0]
        require(a != b, 'self Tie')
        faces=main_faces(tie,meshes[a])
        surface={n for f in faces for n in _members(meshes,[a,'face',f],('face',))}
        members = _members(meshes, slave, ('edge',))
        main.update((a, n) for n in surface)
        target = {(b, n) for n in members}
        require(not dependent.intersection(target), 'duplicate Tie slave')
        dependent.update(target)
        ids = [tri for f in faces for e in meshes[a]['regions'][f] for tri in shell_triangles(connectivity[a][e],xyz[a])]
        facets = [(row, [xyz[a][n] for n in row]) for row in ids]
        gap = _projection([xyz[b][n] for n in members], facets)
        stats['maxGap'] = max(stats['maxGap'], gap)
        stats['tieNodes'] += len(members)
    require(not dependent.intersection(main), 'chained or cyclic Tie')
    point_pairs(draft['couplings'])
    controls=set()
    for link in draft['couplings']:
        dofs = link['dofs']
        require(_labels(dofs) == dofs and max(dofs) <= 6, 'kinematic DOFs')
        _vector(link['rp'])
        ref = link['region']
        members = targets(link,meshes,xyz)
        if 'control' in link:
            r=link['control']
            n,=_members(meshes,r,('point',))
            require(r[0]!=ref[0] and (r[0],n) not in dependent and
                    np.linalg.norm(xyz[r[0]][n]-link['rp'])<1e-5,'control vertex drift')
            require((r[0],n) not in controls,'duplicate control')
            controls.add((r[0],n))
        target = {(ref[0], n) for n in members}
        require(not dependent.intersection(target), 'duplicate kinematic dependency')
        dependent.update(target)
        stats['coupledNodes'] += len(members)
    require(not dependent.intersection(controls),'chained dependency')
    return stats


def generate(draft, meshes, *, base_only=False):
    import frames29
    if any(frames29.specs(x) for x in draft['items']):
        require(not base_only,'discrete field preview only')
        return frames29.extend(_generate(draft,meshes),draft,meshes)
    return _generate(draft,meshes,base_only=base_only)


def _generate(draft, meshes, *, base_only=False):
    """Return an ASCII model deck. No job, executable directives or analysis steps."""
    _validate(draft, meshes)
    world={x['id']:_world(x,meshes[x['id']]) for x in draft['items']}
    out = ['*Heading', 'Pocket assembly in mm N t s']
    materials = []

    def mat(a):
        label = 'M' + str(len(materials)+1)
        materials.append(['*Material, name='+label, '*Density', _nums([a['density']*1e-12]),
                          *(['*Elastic, type=ENGINEERING CONSTANTS',_nums([a[k] for k in _ENGINEERING[:8]]),
                             _nums([a['G23']])] if 'E3' in a else
                            ['*Elastic, type=LAMINA',_nums([a[k] for k in _LAMINA])]
                            if 'E1' in a else ['*Elastic', _nums([a['E'], a['nu']])])])
        return label

    for item in draft['items']:
        name = item['id']
        m = meshes[name]
        out += ['*Part, name=P'+name, '*Node']
        out.extend(map(_nums, m['nodes']))
        for code,rows in element_groups(m):
            out.append('*Element, type='+code)
            out.extend(map(_nums, rows))
        for kind in _SETS:
            for i, group in enumerate(m['mapping'][kind]):
                out.append('*Nset, nset='+kind.upper()+str(i))
                out.extend(_chunks(group))
        for j, (ids, a) in enumerate(zip(m['regions'], item['attrs'])):
            key = 'elset=R'+str(j)
            out.append('*Elset, '+key)
            out.extend(_chunks(ids))
            if m['kind']=='wire' or (m.get('wires') and j>=len(m['mapping']['face'])):
                shape='BOX' if 'box' in a else 'CIRC'
                out += ['*Beam Section, section='+shape+', '+key+', material='+mat(a),
                        _nums(a['box'] if 'box' in a else [a['radius']]), _nums(a['axis'])]
            elif m['kind'] == 'solid':
                out += ['*Solid Section, '+key+', material='+mat(a), ',']
            elif 'plies' in a:
                require(a['plies'], 'empty layup')
                option=''
                if 'axis' in a:
                    ref='DIR'+str(j)
                    out+=['*Orientation, name='+ref+', system=RECTANGULAR',_nums(basis(a)),'3, 0.']
                    option=', orientation='+ref
                out.append('*Shell Section, composite, '+key+option)
                for layer in a['plies']:
                    out.append(_nums([layer['thickness'], 3])+', '+mat(layer)+', '+
                               _nums([float(layer['angle'])]))
            else:
                out += ['*Shell Section, '+key+', material='+mat(a), _nums([a['thickness'], 5])]
        if 'mass' in item:
            out.append('*Elset, elset=EXTRAMASS')
            out.extend(_chunks(mass_ids(item,m)))
            out+=['*Nonstructural Mass, elset=EXTRAMASS, units=TOTAL MASS, distribution=VOLUME PROPORTIONAL',
                  _nums([item['mass']['kg']/1000.])]
        for i,c in enumerate(draft['couplings'],1):
            if 'radius' in c and c['region'][0]==name:
                out.append('*Nset, nset=BALL'+str(i))
                out.extend(_chunks(targets(c,meshes,world)))
        out.append('*End Part')
    if base_only:
        draft=dict(draft,ties=[],couplings=[])
    out.append('*Assembly, name=BUILD')
    for item in draft['items']:
        name = item['id']
        t = item['t']
        axis_end = (_vector(t) + _vector(item['axis'])).tolist()
        out += ['*Instance, name='+name+', part=P'+name, _nums(t),
                _nums(t+axis_end+[item['angle']]), '*End Instance']
    for i, link in enumerate(draft['couplings'], 1):
        if 'control' in link:
            r=link['control']
            out+=['*Nset, nset=RP%d, instance=%s'%(i,r[0])]
            out.extend(_chunks(_members(meshes,r,('point',))))
        else:
            out += ['*Node', _nums([i]+link['rp']), '*Nset, nset=RP'+str(i), str(i)]
    links = []

    def surface(label, ref, selected=None):
        out.append('*Nset, nset=N'+label+', instance='+ref[0])
        out.extend(_chunks(selected if selected is not None else _members(meshes, ref, ('face', 'edge'))))
        out.extend(['*Surface, type=NODE, name='+label, 'N'+label+', 1.'])

    for i, tie in enumerate(draft['ties'], 1):
        a, _, idx = tie['master']
        surface('SECONDARY'+str(i), tie['slave'])
        out.append('*Surface, type=ELEMENT, name=MAIN'+str(i))
        out.extend(a+'.R'+str(f)+', '+tie.get('side','SPOS') for f in main_faces(tie,meshes[a]))
        options=', adjust=YES' if tie.get('adjust') else ', type=NODE TO SURFACE, adjust=NO, no thickness, position tolerance=0.00001'
        links += ['*Tie, name=BOND'+str(i)+options,
                  'SECONDARY'+str(i)+', MAIN'+str(i)]
    for i, link in enumerate(draft['couplings'], 1):
        surface('TARGET'+str(i), link['region'],targets(link,meshes,world))
        links += ['*Coupling, constraint name=LINK'+str(i)+', ref node=RP'+str(i)+', surface=TARGET'+str(i),
                  '*Kinematic']
        links.extend(_nums([n, n]) for n in link['dofs'])
    for j,i in point_pairs(draft['couplings']):
        for k in (j,i):
            out+=['*Surface, type=NODE, name=AT%d'%k,'RP%d, 1.'%k]
        links+=['*Tie, name=PAIR%d, adjust=YES'%i,'AT%d, AT%d'%(i,j)]
    out += links + ['*End Assembly']
    for rows in materials:
        out.extend(rows)
    return ('\n'.join(out)+'\n').encode('ascii')


def _audit(raw, draft, meshes):
    """Read back each keyword and its actual data. Do not infer values from counts."""
    stats = _validate(draft, meshes)
    text = raw.decode('ascii')
    require(all(len(row) <= 256 and row and not row.startswith('**') and '"' not in row
                and (row == ',' or all(part.strip() for part in row.split(',')))
                for row in text.splitlines()), 'invalid export syntax')
    stream = iter(blocks(text))

    def take(k, options=None, count=None):
        found, fields, data = next(stream)
        require(found == k and fields == (options or {}) and (count is None or len(data) == count),
                'unexpected '+k)
        return data

    def ids(rows, expected):
        require(sorted(int(i) for r in rows for i in r) == _labels(expected), 'member drift')

    def values(row, expected):
        require(list(map(float, row)) == list(expected), 'value drift')

    world={x['id']:_world(x,meshes[x['id']]) for x in draft['items']}
    def node_surface(label, ref,selected=None):
        group = 'N'+label
        ids(take('NSET', dict(NSET=group, INSTANCE=ref[0])), selected if selected is not None else meshes[ref[0]]['mapping'][ref[1]][ref[2]])
        require(take('SURFACE', dict(TYPE='NODE', NAME=label)) == [[group, '1.']], 'node surface drift')

    def bind(material, prop):
        require(material == 'M'+str(len(mat)+1), 'material reference')
        mat[material] = prop

    # blocks() is shared with the existing inventory. Do not allow duplicate
    # keyword options to disappear during conversion to a dictionary.
    for row in text.splitlines():
        if row.startswith('*'):
            options = [v.split('=')[0].strip().upper() for v in row.split(',')[1:]]
            require(len(options) == len(set(options)), 'duplicate option')
    require(text.startswith('*Heading\n') and take('HEADING') == [['POCKET ASSEMBLY IN MM N T S']], 'heading')
    mat = {}
    points = {}
    stats.update(nodes=0, elements=0, instances=len(meshes), regions=0, plies=0,
                 ties=len(draft['ties']), couplings=len(draft['couplings']), sha256=sha256(raw).hexdigest())
    for item in draft['items']:
        name = item['id']
        m = meshes[name]
        take('PART', dict(NAME='P'+name), 0)
        nodes = take('NODE', count=len(m['nodes']))
        points[name] = []
        for r, expected in zip(nodes, m['nodes']):
            require(int(r[0]) == expected[0], 'node label')
            values(r[1:], expected[1:])
            points[name].append(list(map(float, r[1:])))
        for code,expected in element_groups(m):
            elems=take('ELEMENT',dict(TYPE=code))
            require([list(map(int,row)) for row in elems]==expected,'connectivity drift')
        stats['nodes'] += len(nodes)
        stats['elements'] += len(m['elements'])
        for dim in _SETS:
            for idx, labels in enumerate(m['mapping'][dim]):
                ids(take('NSET', dict(NSET=dim.upper()+str(idx))), labels)
        for j, a in enumerate(item['attrs']):
            group = 'R'+str(j)
            ids(take('ELSET', dict(ELSET=group)), m['regions'][j])
            stats['regions'] += 1
            if 'plies' in a:
                section=dict(COMPOSITE='', ELSET=group)
                if 'axis' in a:
                    label='DIR'+str(j)
                    axes,rotation=take('ORIENTATION',dict(NAME=label,SYSTEM='RECTANGULAR'),2)
                    values(axes,basis(a))
                    values(rotation,[3,0])
                    section['ORIENTATION']=label
                rows = take('SHELL SECTION', section, len(a['plies']))
                for row, ply in zip(rows, a['plies']):
                    require(len(row) == 4 and row[1] == '3', 'composite row')
                    bind(row[2], ply)
                    values([row[0], row[3]], [ply['thickness'], ply['angle']])
                    stats['plies'] += 1
                continue
            label = 'M'+str(len(mat)+1)
            args = dict(ELSET=group, MATERIAL=label)
            bind(label, a)
            if m['kind']=='wire' or (m.get('wires') and j>=len(m['mapping']['face'])):
                profile, axis = take('BEAM SECTION', dict(args, SECTION='BOX' if 'box' in a else 'CIRC'), 2)
                values(profile, a['box'] if 'box' in a else [a['radius']])
                values(axis, a['axis'])
            elif m['kind'] == 'shell':
                values(take('SHELL SECTION', args, 1)[0], [a['thickness'], 5])
            else:
                require(take('SOLID SECTION', args) == [[]], 'solid row')
        if 'mass' in item:
            ids(take('ELSET', dict(ELSET='EXTRAMASS')),mass_ids(item,m))
            values(take('NONSTRUCTURAL MASS',dict(ELSET='EXTRAMASS',UNITS='TOTAL MASS',
                         DISTRIBUTION='VOLUME PROPORTIONAL'),1)[0],[item['mass']['kg']/1000.])
        for i,c in enumerate(draft['couplings'],1):
            if 'radius' in c and c['region'][0]==name:
                ids(take('NSET',dict(NSET='BALL'+str(i))),targets(c,meshes,world))
        take('END PART', count=0)
    take('ASSEMBLY', dict(NAME='BUILD'), 0)
    for item in draft['items']:
        name = item['id']
        pose = take('INSTANCE', dict(NAME=name, PART='P'+name), 2)
        values(pose[0], item['t'])
        values(pose[1], item['t']+[u+v for u, v in zip(item['t'], item['axis'])]+[item['angle']])
        xyz = transform(points[name], pose)
        expected = list(_world(item, meshes[name]).values())
        require(np.allclose(xyz, expected, atol=1e-7, rtol=1e-10), 'placement mismatch')
        take('END INSTANCE', count=0)
    for i, link in enumerate(draft['couplings'], 1):
        if 'control' in link:
            r=link['control']
            ids(take('NSET',dict(NSET='RP'+str(i),INSTANCE=r[0])),_members(meshes,r,('point',)))
            continue
        values(take('NODE', count=1)[0], [i]+link['rp'])
        ids(take('NSET', dict(NSET='RP'+str(i))), [i])
    for i, tie in enumerate(draft['ties'], 1):
        node_surface('SECONDARY'+str(i), tie['slave'])
        name, _, group = tie['master']
        rows = take('SURFACE', dict(NAME='MAIN'+str(i), TYPE='ELEMENT'))
        require(rows==[[name+'.R'+str(f),tie.get('side','SPOS')] for f in main_faces(tie,meshes[name])],'main surface drift')
    for i, link in enumerate(draft['couplings'], 1):
        node_surface('TARGET'+str(i), link['region'],targets(link,meshes,world))
    pairs=point_pairs(draft['couplings'])
    for j,i in pairs:
        for k in (j,i):
            require(take('SURFACE',dict(TYPE='NODE',NAME='AT%d'%k))==[['RP%d'%k,'1.']],'RP surface drift')
    for i,tie in enumerate(draft['ties'],1):
        rows = take('TIE',dict(NAME='BOND'+str(i),ADJUST='YES') if tie.get('adjust') else {'NAME': 'BOND'+str(i), 'TYPE': 'NODE TO SURFACE',
                            'ADJUST': 'NO', 'NO THICKNESS': '', 'POSITION TOLERANCE': '0.00001'})
        require(rows == [['SECONDARY'+str(i), 'MAIN'+str(i)]], 'Tie drift')
    for i, link in enumerate(draft['couplings'], 1):
        take('COUPLING', {'CONSTRAINT NAME': 'LINK'+str(i),
                          'REF NODE': 'RP'+str(i), 'SURFACE': 'TARGET'+str(i)}, 0)
        rows = take('KINEMATIC')
        require(rows == [[str(x), str(x)] for x in link['dofs']], 'DOF mismatch')
    for j,i in pairs:
        require(take('TIE',dict(NAME='PAIR%d'%i,ADJUST='YES'))==[['AT%d'%i,'AT%d'%j]],'RP pair drift')
    take('END ASSEMBLY', count=0)
    for label, prop in mat.items():
        take('MATERIAL', dict(NAME=label), 0)
        values(take('DENSITY', count=1)[0], [prop['density']*1e-12])
        if 'E3' in prop:
            first,last=take('ELASTIC',dict(TYPE='ENGINEERING CONSTANTS'),2)
            values(first,[prop[k] for k in _ENGINEERING[:8]])
            values(last,[prop['G23']])
        elif 'E1' in prop:
            values(take('ELASTIC',dict(TYPE='LAMINA'),1)[0],[prop[k] for k in _LAMINA])
        else:
            values(take('ELASTIC', count=1)[0], [prop['E'], prop['nu']])
    require(next(stream, None) is None, 'unexpected trailer')
    return dict(stats, materials=len(mat))


def audit(raw, draft, meshes):
    """Check one native mesh export only. No external files or execution."""
    try:
        import frames29
        if any(frames29.specs(x) for x in draft['items']):
            base=_generate(draft,meshes)
            stats=_audit(base,draft,meshes)
            frames29.verify(raw,base,draft,meshes)
            return dict(stats,sha256=sha256(raw).hexdigest())
        return _audit(raw, draft, meshes)
    except (KeyError, TypeError, IndexError, StopIteration, OverflowError) as exc:
        raise ValueError('incomplete export') from exc
