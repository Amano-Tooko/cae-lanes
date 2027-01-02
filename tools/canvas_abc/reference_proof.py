"""Prove identity of coupled nodes across a trusted native remesh.

No label rewriting, coordinate search, input generation or execution authority.
Only used after the two exports have passed the ordinary keyword inventory checks.
"""
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from math import dist

from assembly_inventory import blocks
from general_survey import decode
from sol101 import require


def _coords(values):
    require(len(values) == 3, 'RP coordinate arity')
    try:
        point = tuple(map(Decimal, values))
    except InvalidOperation as exc:
        raise ValueError('RP coordinate') from exc
    require(all(x.is_finite() for x in point), 'RP nonfinite coordinate')
    return point


def _catalog(raw):
    """Recover printed coordinates before float rounding and reject ambiguous declarations."""
    local = defaultdict(dict)
    orientation = defaultdict(list)
    seen = set()
    part = inst = ''
    cards = blocks(decode(raw)[0])
    for index, (kind, opt, rows) in enumerate(cards):
        if kind == 'PART':
            part = opt['NAME']
        elif kind == 'END PART':
            part = ''
        elif kind == 'INSTANCE':
            inst = opt['NAME']
        elif kind == 'END INSTANCE':
            inst = ''
        elif kind == 'NODE':
            require(not inst and not opt, 'RP unsupported node definition')
            for label, *coords in rows:
                n = int(label)
                require(n > 0 and n not in local[part], 'RP duplicate node')
                local[part][n] = _coords(coords)
        elif kind == 'ELEMENT':
            require(set(opt) == {'TYPE'}, 'RP implicit element set')
        elif kind in ('NSET', 'ELSET', 'SURFACE'):
            name = opt['NAME' if kind == 'SURFACE' else kind]
            ident = (kind, part, name, opt.get('INSTANCE',''))
            require(not inst and not (part and 'INSTANCE' in opt) and ident not in seen,
                    'RP ambiguous region declaration')
            seen.add(ident)
        elif kind == 'DISTRIBUTION':
            require(part and opt.get('LOCATION') == 'ELEMENT' and rows and len(rows[0]) == 6,
                    'RP unsupported distribution')
            title = opt['NAME']
            require((kind, part, title) not in seen, 'RP duplicate distribution')
            seen.add((kind, part, title))
            explicit = {}
            for label, *data in rows[1:]:
                n = int(label)
                require(n not in explicit and len(data) == 6, 'RP ambiguous orientation')
                explicit[n] = tuple(data)
            orientation[part].append((title, tuple(rows[0]), explicit))
        elif kind == 'COUPLING':
            require(index+1 < len(cards) and cards[index+1][0] == 'KINEMATIC' and not rows,
                    'RP requires a kinematic coupling')
            name = opt.get('CONSTRAINT NAME')
            require(name and (kind, name) not in seen, 'RP ambiguous coupling')
            seen.add((kind, name))
        elif kind == 'KINEMATIC':
            require(index and cards[index-1][0] == 'COUPLING' and not opt, 'RP kinematic method')
            used = set()
            for row in rows:
                require(len(row) in (1, 2), 'RP kinematic DOF range')
                lo, hi = int(row[0]), int(row[-1])
                require(1 <= lo <= hi <= 6 and not used.intersection(range(lo, hi+1)),
                        'RP ambiguous kinematic DOF')
                used.update(range(lo, hi+1))
        elif kind == 'EQUATION':
            raise ValueError('RP equation references require review')
        elif kind in ('BOUNDARY', 'CLOAD', 'DLOAD'):
            for row in rows:
                require(row and not row[0].rsplit('.', 1)[-1].isdigit(), 'RP direct label in load or support')
    return local, orientation


class _Instance:
    """Incidence and scoped group membership, indexed once per participating instance."""
    def __init__(self, obj, local, distributions, groups):
        self.local = local
        self.distributions = distributions
        self.labels = obj['labels']
        self.world = dict(zip(self.labels, map(tuple, obj['xyz'])))
        self.nsets = defaultdict(set)
        self.elsets = defaultdict(set)
        self.star = defaultdict(list)
        self.elements = {}
        self.split = {}
        self.local_counts = Counter(local.values())
        self.world_counts = Counter(self.world.values())
        for e, _, indices in obj['faces']:
            nodes = tuple(self.labels[t] for t in indices)
            self.elements[e] = nodes
            for n in nodes:
                self.star[n].append((e, nodes))
        for group, values in groups.items():
            scope, kind, _, owner = group
            if scope == obj['part'] or owner == obj['name']:
                membership = self.nsets if kind == 'NSET' else self.elsets
                for label in values:
                    membership[label].add(group)

    def point(self, n):
        require(n in self.local and n in self.world, 'RP missing node')
        p, w = self.local[n], self.world[n]
        require(self.local_counts[p] == self.world_counts[w] == 1, 'RP ambiguous coordinate')
        return p, w, frozenset(self.nsets[n])

    def properties(self, e):
        directions = tuple((k, table.get(e, fallback)) for k, fallback, table in self.distributions)
        return frozenset(self.elsets[e]), directions

    def prove_beam_split(self, original, pick, refined):
        # Only the registered straight-edge tool supplies this pair. Preserve the
        # original directed edge for comparison at a non-renumbered endpoint.
        old, new = pick['ids'], refined['ids']
        require(dict(refined,ids=old)==pick and len(set(old))==len(old)>0 and
                len(set(new))==len(new)==2*len(old), 'RP invalid split inventory')
        for e, left, right in zip(old, new[::2], new[1::2]):
            prev = original.elements.get(e, ())
            u, v = self.elements.get(left, ()), self.elements.get(right, ())
            require(len(prev)==len(u)==len(v)==2 and u[1]==v[0], 'RP split connectivity')
            a, mid, b = u[0], u[1], v[1]
            require(original.point(prev[0])==self.point(a) and original.point(prev[1])==self.point(b)
                    and self.properties(left)==self.properties(right)==original.properties(e),
                    'RP split endpoints or assignment')
            require(len(self.star[mid])==2 and self.nsets[mid]==self.nsets[a]&self.nsets[b],
                    'RP split has a branch or a new node role')
            x, y, z = self.point(a)[0], self.point(mid)[0], self.point(b)[0]
            # Same line tolerance as the native straight-edge inventory, for
            # the new midpoint only. No tolerance on either existing endpoint.
            require(dist(y, [(i+j)/2 for i,j in zip(x,z)]) < min(.001, .001*dist(x,z)),
                    'RP split midpoint')
            self.split[left] = self.split[right] = (a,b)

    def signature(self, members, anchor):
        # Current survey accepts exactly B31/S3/S4R, uniquely identified by arity.
        # Reference: full ordered star. Cloud: preserve induced edges, winding, face
        # incidence and group roles, allowing remeshing outside the selected set.
        pts = {n:self.point(n) for n in members}
        cells = {}
        for n in members:
            require(self.star[n], 'RP disconnected node')
            for e, nodes in self.star[n]:
                if e in cells:
                    continue
                if anchor:
                    chain = self.split.get(e, nodes)
                    require(n in chain, 'RP split cannot create an anchor')
                    topology = tuple(self.point(j) for j in chain)
                else:
                    topology = tuple(pts.get(j) for j in nodes)
                    if len(nodes) > 2:
                        # A shell may start at another corner, but never reverse its winding.
                        start = min((j for j in range(len(nodes)) if topology[j] is not None),
                                    key=lambda j: topology[j][0])
                        topology = topology[start:] + topology[:start]
                cells[e] = (topology, self.properties(e))
        return frozenset(pts.values()), Counter(cells.values())


def _proof(raw, view, groups, previous=None, split=None):
    local, distributions = _catalog(raw)
    info = view['info']
    objects = {o['name']: o for o in view['objects']}
    surfaces = {s['name']:s for s in info['surfaces'] if not s['scope']}
    cache = {}
    def instance(owner):
        require(owner in objects, 'RP unknown instance')
        if owner not in cache:
            obj = objects[owner]
            part = obj['part']
            cache[owner] = _Instance(obj, local[part], distributions[part], groups)
            if split and split[0]['part'].upper()==part:
                cache[owner].prove_beam_split(previous[owner], *split)
        return cache[owner]

    def resolve(ref):
        # Named part set or an unambiguous assembly set on a single owner.
        candidates = [(i,v) for (s,k,g,i),v in groups.items() if not s and k=='NSET' and g==ref]
        owner, dot, name = ref.partition('.')
        if dot and owner in objects:
            values = groups.get((objects[owner]['part'], 'NSET', name, ''))
            if values:
                candidates.append((owner, values))
        require(len(candidates)==1, 'RP missing or ambiguous set')
        return candidates[0]

    result = {}
    occupied = set()
    for link in info['couplings']:
        name = link['rp']
        ref = info['referencePoints'][name]
        require(name not in result and len(ref)==1 and link['kind']=='KINEMATIC', 'RP missing or repeated anchor')
        row = ref[0]
        owner, n = row['instance'], row['node']
        require(resolve(name)==(owner,{n}) and (owner,n) not in occupied, 'RP non-bijective reference')
        occupied.add((owner,n))
        if owner:
            anchor = instance(owner).signature({n}, True)
        else:
            # Distinct assembly RP labels can intentionally coincide. Never remap them.
            require(n in local[''] and row['assemblyPosition'] and local[''][n]==_coords(row['assemblyPosition']),
                    'RP missing assembly coordinate')
            anchor = (n, local[''][n])
        surf = surfaces.get(link['surface'])
        require(surf and surf['type']=='NODE' and len(surf['members'])==1, 'RP unsupported surface')
        member = surf['members'][0]
        require(member and len(member)<=2, 'RP unresolved cloud')
        target, ids = resolve(member[0])
        require(target and ids and not (owner==target and n in ids), 'RP missing or self-coupled cloud')
        result[name] = (owner, anchor, target, instance(target).signature(ids, False))
    require(result.keys()==info['referencePoints'].keys(), 'RP incomplete coverage')
    return result, cache


def prove(a, b, old, new, groups, updated, changed, beam_split):
    """Only an explicitly remeshed instance may change an anchor label."""
    x, y = old['info'], new['info']
    require(x['referencePoints'].keys()==y['referencePoints'].keys(), 'referencePoints mapping changed')
    if not x['referencePoints'] or not changed:
        require(x['referencePoints']==y['referencePoints'], 'referencePoints mapping changed')
        return []
    before, cache = _proof(a, old, groups)
    # Never use the subdivision exception as a route to remap a reference.
    split = beam_split if x['referencePoints']==y['referencePoints'] else None
    after, _ = _proof(b, new, updated, cache, split)
    moves = []
    for name, (owner, anchor, target, cloud) in before.items():
        part, point, surface, nodes = after[name]
        require(owner==part and anchor==point, 'RP instance, position, membership or topology changed')
        require(target==surface and cloud==nodes, 'RP coupling region changed')
        u = x['referencePoints'][name][0]['node']
        v = y['referencePoints'][name][0]['node']
        if u != v:
            require(owner and x['instances'][owner]['part'] in changed, 'RP unrelated label change')
            moves.append(dict(reference=name, instance=owner, before=u, after=v))
    return moves
