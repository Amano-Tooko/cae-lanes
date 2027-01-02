"""Immutable preflight tickets. No solver entry point or approval token."""
from pathlib import Path
import tempfile
import math
import re
import deck28
import static29
from pure_geo import clean
from native_review09 import read,write,key
from sol101 import require,digest


def report(state):
    record=state['diagnosticCopy']
    s=record['settings']
    groups,hits=static29.review_regions(state,s)
    ms,d=state['meshes'],state['draft']
    world={x['id']:deck28._world(x,ms[x['id']]) for x in d['items']}
    spans={}
    for x in d['items']:
        name=x['id']
        m=ms[name]
        cells={e:n for e,*n in m['elements']}
        types={i:sum(len(row)==i for row in cells.values()) for i in (2,3,4)}
        require(sum(types.values())==len(cells),'unsupported element')
        plies=[len(a.get('plies',[])) for a in x['attrs']]
        mapped={n for j,a in enumerate(x['attrs']) if 'discrete' in a for n in m['regions'][j]}
        require(mapped=={int(n) for n in m.get('frames',{})},'frame coverage')
        mass=[]
        if 'mass' in x:
            deck28.mass_ids(x,m)
            for f in x['mass']['faces']:
                mass.append([f,len(m['regions'][f]),key(sorted(m['regions'][f]))])
        spans[name]=dict(nodes=len(m['nodes']),B31=types[2],S3=types[3],S4R=types[4],
                         regions=len(plies),layers=sum(plies),frames=len(mapped),
                         massKg=x.get('mass',{}).get('kg',0),massFaces=mass,
                         frameHash=key(m.get('frames',{})),mesh=key(m))
    rp=[]
    for c in d['couplings']:
        ns=deck28.targets(c,ms,world)
        rp.append([c['region'][0],len(ns),key(sorted(ns)),c['dofs']])
    nodes=sum(len(m['nodes']) for m in ms.values())
    cells=sum(len(m['elements']) for m in ms.values())
    blockers=['reviewOnly','restraintRank']
    if nodes>1000 or cells>1800:blockers.append('size')
    if any(t['S4R'] for t in spans.values()):blockers.append('quad')
    if any('box' in a or ('thickness' in a or 'plies' in a) and len(a.get('plies',[]))!=2
           for x in d['items'] for a in x['attrs']):blockers.append('section')
    if any(c.get('join') for c in d['couplings']):blockers.append('pairedRP')
    if any(ms[t['slave'][0]]['kind']!='wire' for t in d['ties']):blockers.append('tieType')
    if any(abs(sum(n*n for n in v[1:])-1)>=1e-10 for v in s['steps']):blockers.append('direction')
    if hits:blockers.append('support')
    if any(v['massFaces'] for v in spans.values()):blockers.append('mass')
    return dict(nodes=nodes,elements=cells,instances=spans,regions=sum(v['regions'] for v in spans.values()),
                support=[[name,dof,len(ns),key(ns)] for name,dof,ns in groups],
                excluded=len(hits),excludedHash=key(sorted(hits)),rp=rp,
                ties=len(d['ties'])+len(deck28.point_pairs(d['couplings'])),
                settings=s,norms=record['norms'],blocks=blockers,eligible=False)


def location(space,owner,state):
    return clean(space.folder(owner)/str(state['run'])/('diagnostic-%03d'%state['diagnosticCopy']['sequence']))


def evidence(space,owner,state):
    r=state['diagnosticCopy']
    require(r['revision']==state['version'] and r['source']==state['proof'] and r['eligible'] is False,'stale study')
    doc=clean(location(space,owner,state)/'Diagnostic.inp').read_bytes()
    require(digest(doc)==r['proof'],'study mismatch')
    body=dict(owner=owner,version=state['version'],mesh=state['proof'],record=key(r),input=r['proof'],
              report=report(state),policy=1)
    return dict(body,ticket=key(body),status='pendingReview'),doc


def checked(space,owner,state):
    folder=clean(location(space,owner,state)/'review21')
    receipt,doc=evidence(space,owner,state)
    require(read(clean(folder/'review.json'))==receipt and
            clean(folder/'Review.inp').read_bytes()==doc,'invalid review evidence')
    return receipt


def handle(space,device,q):
    owner=key(device)
    if q.get('action')=='requestReview':
        require(set(q)=={'action','version','mesh','record','input'},'review fields')
        state,pending=space.current(owner)
        require(not pending and state.get('diagnosticCopy'),'no current study')
        receipt,doc=evidence(space,owner,state)
        require(all(q[k]==receipt[k] for k in ('version','mesh','record','input')),'stale study')
        base=location(space,owner,state)
        target=base/'review21'
        require(not target.exists(),'review already requested')
        with tempfile.TemporaryDirectory(dir=base) as td:
            stage=Path(td)/'new'
            stage.mkdir()
            (stage/'Review.inp').write_bytes(doc)
            write(stage/'review.json',receipt,create=True)
            stage.rename(target)
    else:
        state=space.page(device,q)
    if state.get('diagnosticCopy') and (location(space,owner,state)/'review21').exists():
        receipt=checked(space,owner,state)
        state['review21']=dict(ticket=receipt['ticket'],report=receipt['report'])
    return state


def pending(space):
    for sub in space.root.iterdir():
        if not re.fullmatch('[0-9a-f]{64}',sub.name):continue
        state,busy=space.current(sub.name)
        if not busy and state.get('diagnosticCopy') and (location(space,sub.name,state)/'review21').exists():
            yield checked(space,sub.name,state)


if __name__=='__main__':
    from assembly28 import Workspace
    from mesh_start import local
    import json
    space=Workspace(local(input('Library: '),True))
    print('Pending engineering reviews only. Solver unavailable.')
    for entry in pending(space):
        print(json.dumps(entry,indent=2))
