"""Budget a diagnostic study without opening or reusing results."""
from collections import Counter
from sol101 import require


def partition(state):
    rows=[]
    for x in state['draft']['items']:
        m=state['meshes'][x['id']]
        cells={e:len(ids) for e,*ids in m['elements']}
        require(len(x['attrs'])==len(m['regions']),'regions')
        for j,(a,reg) in enumerate(zip(x['attrs'],m['regions'])):
            kinds=Counter({k:0 for k in ('S3','S4R','B31')})
            for e in reg:kinds[{2:'B31',3:'S3',4:'S4R'}[cells.pop(e)]]+=1
            points=list(range(2,3*len(a.get('plies',[])),3))
            name='ply' if points else 'box' if 'box' in a else 'circle' if 'radius' in a else 'plain'
            rows.append(dict(instance=x['id'],region=j,section=name,points=points,counts=dict(kinds)))
        require(not cells,'unassigned')
    return rows


def plan(state,defaults):
    regions=partition(state)
    nodes=sum(len(m['nodes']) for m in state['meshes'].values())
    rp=sum('control' not in x for x in state['draft']['couplings'])
    modes=state['diagnosticCopy']['settings']['modes']
    counts=Counter()
    for r in regions:
        n=sum(r['counts'].values())
        k=r['section']
        counts[k]+=n*(len(r['points']) if k=='ply' else defaults[k])
    return dict(nodes=nodes,rp=rp,stress=dict(counts),modes=modes,
                fields=[nodes]*(6+modes)+[sum(counts.values())]*2,regions=regions)


def verify_stream(rows,expected,columns):
    """Check exact externally ordered identities without buffering the whole field."""
    import math
    from itertools import zip_longest
    sentinel=object()
    for row,identity in zip_longest(rows,expected,fillvalue=sentinel):
        require(row is not sentinel and identity is not sentinel and
                row[:-1]==identity and len(row[-1])==columns and
                all(math.isfinite(v) for v in row[-1]),'missing, reordered or wrong field')
        yield row


def section_budget(state, points):
    """Plan using explicit station-verified section IDs per region, never guessed defaults."""
    rows=partition(state)
    coverage={}
    total=Counter()
    for r in rows:
        k=r['instance'],r['region']
        require(k not in coverage and k in points,'region')
        family=r['section']
        counts=r['counts']
        beam=family in ('circle','box')
        require((counts['B31']>0)==beam and bool(counts['S3']+counts['S4R'])!=beam,'type')
        labels=points[k]
        require(isinstance(labels,(list,tuple)) and 0<len(labels)<=128 and
                all(type(n) is int and n>0 for n in labels) and list(labels)==sorted(set(labels)) and
                (family!='ply' or list(labels)==r['points']),'section points')
        coverage[k]=tuple(labels)
        total[family]+=sum(counts.values())*len(labels)
    require(set(points)==set(coverage),'scope')
    return total,coverage
