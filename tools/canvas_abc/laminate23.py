"""Nine-ply, co-nodal box rib diagnostic profile. No automatic release."""
from pathlib import Path
import re
import numpy as np
import deck28
from mechanics22 import evaluate
from native_axial import template
from native_review09 import key
from sol101 import digest,require

MID=tuple(range(2,27,3))
POINTS={'S3':MID,'S4R':MID,'B31':(1,)}


def topology(state):
    ms=state.get('meshes',{})
    return bool(state.get('proof') and len(ms)>1 and all(m['kind']=='shell' for m in ms.values())
                and any(m.get('wires') for m in ms.values()))


def groups(state):
    result={k:set() for k in POINTS}
    for name,m in state['meshes'].items():
        for k,rows in deck28.element_groups(m):
            result[k].update((name,e[0]) for e in rows)
    return result


def region_points(a):
    if 'box' in a:return [1]
    require(len(a.get('plies',[]))==9 and 'axis' in a,'requires nine-ply shell or box')
    return list(MID)


def screen(state):
    from static29 import gravity_regions
    r=state['gravityCopy']
    require(topology(state) and not state.get('gravityLegacy') and r['source']==state['proof'] and
            r['revision']==state['version'] and r['eligible'] is False,'stale rib model')
    d,ms=state['draft'],state['meshes']
    s=r['settings']
    clamps=gravity_regions(state,s)
    counts=groups(state)
    n=sum(len(m['nodes']) for m in ms.values())
    rows=n*(6+s['modes'])+4*sum(len(v)*len(POINTS[k]) for k,v in counts.items())
    require(all(counts.values()) and n<=4096 and rows<=120000 and
            max(v[0] for v in s['steps'])<=20000,'S4R/S3/box field budget')
    deck28._validate(d,ms)
    require(d['ties'] and len(deck28.point_pairs(d['couplings']))*2==len(d['couplings'])>0,
            'paired reference points required')
    world={x['id']:deck28._world(x,ms[x['id']]) for x in d['items']}
    for x in d['items']:
        m=ms[x['id']]
        for i,a in enumerate(x['attrs']):
            region_points(a)
            require(('box' in a)==(i>=len(m['mapping']['face'])),'section type')
    for c in d['couplings']:
        a=c['region'][0]
        ids=list(deck28.targets(c,ms,world))
        require(len(ids)>=3 and np.linalg.matrix_rank([world[a][i]-world[a][ids[0]] for i in ids],
                tol=1e-6)>=2,'rank deficient patch')
    result=evaluate(state,[(a,i,ns) for a,ns in clamps.items() for i in range(1,7)],s['steps'])
    require(result['rank']==result['columns'],'free component')
    return dict(result,rows=rows,counts={k:len(v) for k,v in counts.items()})


def lock(state):
    base=Path(__file__).parent
    return key(['rib23',screen(state),state['version'],state['proof'],state['gravityCopy'],
                *[digest(template(base/(s+'.py'))) for s in
                  ('laminate23','mechanics22','atlas_odb22','mixed_run29','static29','frames29')]])


def loads(state):
    from static29 import gravity_regions
    result=screen(state)
    ms=state.get('meshes',{})
    world={x['id']:deck28._world(x,ms[x['id']]) for x in state['draft']['items']}
    fixed={(a,i) for a,ns in gravity_regions(state,state['gravityCopy']['settings']).items() for i in ns}
    return fixed,world,result['kg'],np.array(result['center'])*result['kg']


def midpoint_map(state):
    # Each section uses exactly three Simpson points per ply. The ODB fraction
    # is relative to the whole laminate, whereas the point index is per ply.
    result={}
    for x in state['draft']['items']:
        m=state['meshes'][x['id']]
        for reg,a in zip(m['regions'],x['attrs']):
            if 'box' in a:continue
            thick=[q['thickness'] for q in a['plies']]
            require(len(thick)==9 and min(thick)>0,'invalid laminate')
            fractions=[(2*sum(thick[:i])+v)/sum(thick)-1 for i,v in enumerate(thick)]
            for e in reg:result[x['id'],e]=fractions
    return result


def check_midpoint(desc,layer,z):
    match=re.fullmatch(r'(?:Mid, \(fraction = (0\.0+)\)|fraction = (-?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?)), Layer = ([1-9])',desc)
    require(match and int(match[3])==layer,'wrong ply or position')
    # Abaqus 2022 displays these fractions to six significant digits.
    if match[1]:
        require(abs(z)<1.e-12,'not laminate midplane')
    else:
        require(abs(float(match[2])-z)<=5.01e-7,'not a ply midpoint')


def fields(step,state):
    positions=midpoint_map(state)
    regions=groups(state)
    points={(a,e):POINTS[k] for k,v in regions.items() for a,e in v}
    expected={(a,e,i) for (a,e),ids in points.items() for i in ids}
    for k in ('S','E'):
        seen=set()
        shell={}
        for name,e,ip,sp,desc,x in step[k]:
            p=(name,e,sp)
            require(ip==1 and p in expected and p not in seen and len(desc)<=96 and
                    x and np.isfinite(x).all(),'rib field identity')
            seen.add(p)
            if (name,e) not in regions['B31']:
                check_midpoint(desc,(sp+1)//3,positions[name,e][(sp-2)//3])
                shell[p]=x[0]
            else:require(desc=='Bottom Right Corner','box point identity')
        require(seen==expected,'rib field coverage')
        if k=='S':
            p=max(shell,key=lambda i:abs(shell[i]))
            peak=[shell[p],*p]
    return peak
