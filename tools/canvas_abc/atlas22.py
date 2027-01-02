"""Separate bounded S3/B31 gravity profile for the atlas transport."""
from pathlib import Path
import numpy as np
from sol101 import require, digest
from native_axial import template
from native_review09 import key
from mechanics22 import evaluate

READER=Path(__file__).with_name('atlas_odb22.py')


def budget(state):
    ms=state['meshes'].values()
    nodes=sum(len(m['nodes']) for m in ms)
    cells=sum(len(m['elements']) for m in ms)
    modes=state['gravityCopy']['settings']['modes']
    # Nodal U/RF/RM at two endpoints plus modes, S/E at four SP per element.
    rows=(6+modes)*nodes+16*cells
    require(nodes<=4096 and cells<=7500 and rows<=180000 and
            all(len(e)==(3 if m['kind']=='wire' else 4) for m in ms for e in m['elements']),
            'atlas22 unsupported topology or field budget')
    return rows


def screen(state):
    from mixed_run29 import connected
    from static29 import gravity_regions
    import deck28
    rows=budget(state)
    r=state['gravityCopy']
    require(not state.get('gravityLegacy') and r['eligible'] is False and
            r['revision']==state['version'] and r['source']==state['proof'],'stale atlas scope')
    deck28._validate(state['draft'],state['meshes'])
    fixed,world,mass,first=connected(state)
    groups=[(a,d,ids) for a,ids in gravity_regions(state,r['settings']).items() for d in range(1,7)]
    result=evaluate(state,groups,r['settings']['steps'])
    require(result['rank']==result['columns'] and abs(result['kg']-mass)<1e-10*mass and
            np.allclose(np.array(result['center'])*mass,first,atol=1e-8,rtol=1e-10),
            'rigid modes or mass moments')
    return dict(result,rows=rows)


def lock(state):
    report=screen(state)
    return key(['atlas22',report,state['version'],state['proof'],state['gravityCopy'],
                *[digest(template(p)) for p in (READER,Path(__file__),READER.with_name('mechanics22.py'))]])


def validate(data,state):
    from mixed_pages import field_rows
    require(sum(len(v) for t in data['steps'] for v in [*t['fields'].values(),t['S'],t['E']])+
            sum(len(t[2]) for t in data['modes'])==budget(state),'row count')
    for i in range(2):
        for k in ('S','E'):
            for typ,points in [('S3',(1,3,4,6)),('B31',(3,7,11,15))]:
                for n in points:
                    list(field_rows(data,{'steps':[{'name':'GRAV1'},{'name':'GRAV2'}]},f'{i}/{k}/{typ}/{n}'))
