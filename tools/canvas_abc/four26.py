"""Restricted simultaneous shell/laminate and round/box co-nodal ribs."""
from pathlib import Path
import re
import numpy as np
import deck28
import laminate23
from native_axial import template
from native_review09 import key
from sol101 import require,digest

SP={'plain':(1,5),'ply':laminate23.MID,'circle':(3,7,11,15),'box':(1,)}


def family(a):
    items=[v for k,v in [('thickness','plain'),('plies','ply'),('radius','circle'),('box','box')] if k in a]
    require(len(items)==1,'ambiguous section')
    return items[0]


def enabled(state):
    return laminate23.topology(state) and {family(a) for x in state['draft']['items']
                                          for a in x['attrs']}==set(SP)


def points(a):
    k=family(a)
    if k=='ply':
        require(len(a['plies'])==9 and 'axis' in a,'nine-ply axis required')
    if k in ('box','circle'):
        require('axis' in a and abs(np.linalg.norm(a['axis'])-1)<1e-6,'beam axis')
    return list(SP[k])


def mapping(state):
    table={}
    for item in state['draft']['items']:
        name=item['id']
        m=state['meshes'][name]
        cells={e:v for e,*v in m['elements']}
        require(len(m['regions'])==len(item['attrs']),'section count')
        for i,(reg,a) in enumerate(zip(m['regions'],item['attrs'])):
            f=family(a)
            beam=f in ('box','circle')
            require(reg and beam==(i>=len(m['mapping']['face'])),'section type')
            points(a)
            for e in reg:
                require((name,e) not in table and len(cells[e]) in ((2,) if beam else (3,4)),'element type')
                table[name,e]=a
        require(set(cells)=={e for n,e in table if n==name},'coverage')
    return table


def screen(state):
    from static29 import gravity_regions
    from mechanics22 import evaluate
    r=state['gravityCopy']
    require(enabled(state) and not state.get('gravityLegacy') and r['source']==state['proof']
            and r['revision']==state['version'] and r['eligible'] is False,'stale mixed copy')
    d,ms=state['draft'],state['meshes']
    settings=r['settings']
    clamps=gravity_regions(state,settings)
    deck28._validate(d,ms)
    table=mapping(state)
    n=sum(len(m['nodes']) for m in ms.values())
    rows=n*(6+settings['modes'])+4*sum(len(points(a)) for a in table.values())
    require(n<=4096 and rows<=120000 and max(s[0] for s in settings['steps'])<=20000,'field budget')
    require(d['ties'] and len(deck28.point_pairs(d['couplings']))*2==len(d['couplings'])>0,'paired controls')
    world={x['id']:deck28._world(x,ms[x['id']]) for x in d['items']}
    for c in d['couplings']:
        a=c['region'][0]
        ids=list(deck28.targets(c,ms,world))
        require(len(ids)>=3 and np.linalg.matrix_rank([world[a][i]-world[a][ids[0]] for i in ids],
                tol=1e-6)>=2,'rank deficient patch')
    result=evaluate(state,[(a,i,ns) for a,ns in clamps.items() for i in range(1,7)],settings['steps'])
    require(result['rank']==result['columns'],'free component')
    counts={f:sum(family(a)==f for a in table.values()) for f in SP}
    return dict(result,rows=rows,counts=counts)


def lock(state):
    base=Path(__file__).parent
    return key(['four26',screen(state),state['version'],state['proof'],state['gravityCopy'],
                *[digest(template(base/(s+'.py'))) for s in
                  ('four26','laminate23','mechanics22','atlas_odb22','mixed_run29','static29','frames29','partition25','deck28')]])


def loads(state):
    from static29 import gravity_regions
    info=screen(state)
    world={x['id']:deck28._world(x,state['meshes'][x['id']]) for x in state['draft']['items']}
    fixed={(a,i) for a,ns in gravity_regions(state,state['gravityCopy']['settings']).items() for i in ns}
    return fixed,world,info['kg'],np.array(info['center'])*info['kg']


def position(a,n,desc):
    f=family(a)
    require(n in SP[f] and len(desc)<=96,'section point')
    if f=='plain':
        side='SNEG' if n==1 else 'SPOS'
        match=re.fullmatch(side+r', \(fraction = ([+-]?1(?:\.0+)?)\)',desc)
        require(match and float(match[1])==(-1 if n==1 else 1),'shell face')
    elif f=='circle':
        match=re.fullmatch(r'Rel\. radius = ([0-9.]+), Angle = (-?[0-9.]+)',desc)
        require(match and float(match[1])==1 and float(match[2])=={3:-90,7:0,11:90,15:180}[n],'circle point')
    elif f=='box':require(desc=='Bottom Right Corner','box point')
    else:
        ts=[p['thickness'] for p in a['plies']]
        i=(n-2)//3
        laminate23.check_midpoint(desc,i+1,(2*sum(ts[:i])+ts[i])/sum(ts)-1)


def fields(step,state,*,stress_only=False):
    table=mapping(state)
    expected={(a,e,n) for (a,e),v in table.items() for n in points(v)}
    for k in (('S',) if stress_only else ('S','E')):
        seen=set()
        peak=None
        for a,e,ip,n,desc,x in step[k]:
            p=(a,e,n)
            require(ip==1 and p in expected and p not in seen and x and np.isfinite(x).all(),'invalid field')
            seen.add(p)
            prop=table[a,e]
            position(prop,n,desc)
            if k=='S' and family(prop) in ('plain','ply') and (peak is None or abs(x[0])>abs(peak[0])):
                peak=[x[0],a,e,n]
        require(seen==expected,'field coverage')
        if k=='S':result=peak
    return result
