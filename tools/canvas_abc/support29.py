"""Local independent restraint audit. Never issues an execution token."""
import numpy as np
import deck28, static29, topology27, resource27, four26
from assembly28 import support_screen
from native_review09 import key
from sol101 import digest,require


def selection(state,regions):
    """Bind the picked subset to its oriented assembly, mesh and per-DOF ownership."""
    ms=state['meshes']
    screen=support_screen(state['draft'],ms)
    require(screen==state['supportScreen'],'constraint mapping drift')
    seen=set()
    rows=[]
    for name,kind,i,dofs in regions:
        require(kind in ('all','point','edge','face') and type(i) is int and i>=0
                and name in ms and dofs and all(type(d) is int and 1<=d<=6 for d in dofs)
                and dofs==sorted(set(dofs)),'selection')
        m=ms[name]
        labels={r[0] for r in m['nodes']}
        require(i==0 if kind=='all' else i<len(m['mapping'][kind]),'region drift')
        ns=sorted(labels if kind=='all' else m['mapping'][kind][i])
        require(ns and len(ns)==len(set(ns)) and set(ns)<=labels,'region membership')
        for d in dofs:
            selected={(name,n,d) for n in ns}
            require(not seen.intersection(selected),'duplicate restraint')
            seen.update(selected)
            sources={r['source']:sorted(set(ns).intersection(r['nodes'])) for r in screen[name] if d in r['dofs']}
            hits=set().union(*sources.values())
            rows.append(dict(instance=name,kind=kind,index=i,dof=d,members=key(ns),
                             conflicts={k:v for k,v in sources.items() if v},kept=sorted(set(ns)-hits)))
    require(rows and len(regions)<=64,'support count')
    stamp=key([state['version'],state['proof'],state['draft'],ms,regions,rows])
    return dict(rows=rows,stamp=stamp,blocked=any(r['conflicts'] for r in rows))


def preview(state,raw,settings,stamp):
    check=selection(state,settings['regions'])
    require(stamp==check['stamp'] and check['blocked']==settings['exclude'],'stale selection or exclusion')
    data=static29.review_input(raw,state,settings)
    record=static29.inspect_review(data,raw,state,settings)
    groups,hits=static29.review_regions(state,settings)
    require(groups==[(r['instance'],r['dof'],r['kept']) for r in check['rows']],'support assembly mismatch')
    require(len(hits)==record['excluded'],'exclusion mismatch')
    return data,record


def save_review(destination,state,raw,settings,stamp):
    """Persist a diagnostic sibling only. Caller supplies a trusted local parent."""
    import tempfile
    from native_review09 import write,read
    data,rec=preview(state,raw,settings,stamp)
    report=audit(dict(state,diagnosticCopy=rec),raw,data)
    require(not destination.exists(),'review already exists')
    with tempfile.TemporaryDirectory(dir=destination.parent) as td:
        from pathlib import Path
        stage=Path(td)/'new'
        stage.mkdir()
        (stage/'Diagnostic.inp').write_bytes(data)
        write(stage/'record.json',dict(rec,selection=stamp),create=True)
        require(read(stage/'record.json')==dict(rec,selection=stamp) and
                digest((stage/'Diagnostic.inp').read_bytes())==rec['proof'],'review write mismatch')
        stage.rename(destination)
    return report


def audit(state,raw,doc):
    record=state['diagnosticCopy']
    cfg=record['settings']
    sel=selection(state,cfg['regions'])
    expected,copy=preview(state,raw,cfg,sel['stamp'])
    require(expected==doc and all(record[k]==v for k,v in copy.items()),'modified diagnostic')
    info=topology27.inspect(state,raw,doc)
    regions=info['regions']
    nodes=info['report']['nodes']
    loads=info['loads']
    draft=state['draft']
    pairs=info['pairs']
    statuses={}
    for channel,opt in info['costs'].items():
        p=dict.fromkeys(['mesh','source','journal','input'],digest(doc))
        p.update(nodes=nodes,modes=cfg['modes'],strain=channel!='S',rows=opt['rows'],
                 sizes={t:r['count'] for t,r in regions.items()},points={t:list(r['points']) for t,r in regions.items()},
                 version='Abaqus/Standard 2022')
        # Capacity only. No ODB exists, use the candidate fingerprint for schema checks.
        try:resource27.budget(p)
        except ValueError as e:statuses[channel]=str(e)
        else:statuses[channel]='fits reader'
    checks=dict(fullClamp=not cfg['exclude'] and all(r[1]=='edge' and r[3]==list(range(1,7)) for r in cfg['regions']),
                rigidRank=loads['rank']==loads['columns'],profile=four26.enabled(state),
                paired=0<len(pairs)*2==len(draft['couplings']),
                nodeCap=nodes<=4096,conservativeRows=info['costs']['S+E']['rows']<=120000,
                magnitudes=max(v[0] for v in cfg['steps'])<=20000,
                noExclusion=not sel['blocked'],noDirectionRounding=all(v==1 for v in copy['norms']))
    world={x['id']:deck28._world(x,state['meshes'][x['id']]) for x in draft['items']}
    for i,c in enumerate(draft['couplings']):
        ids=list(deck28.targets(c,state['meshes'],world))
        w=world[c['region'][0]]
        checks['patch%d'%i]=bool(len(ids)>=3 and np.linalg.matrix_rank([w[j]-w[ids[0]] for j in ids],tol=1e-6)>=2)
    # Include every check, even when the legacy full-clamp predicate fails.
    controls=[]
    for c in draft['couplings']:
        ids=sorted(deck28.targets(c,state['meshes'],world))
        controls.append(dict(instance=c['region'][0],count=len(ids),members=key(ids),
                             dofs=c['dofs'],point=c['rp'],control=c.get('control')))
    return dict(eligible=False,physicalRegions=sum(len(i['attrs']) for i in draft['items']),controls=controls,checks=checks,capacity=statuses,costs=info['costs'],selection=sel,
                excluded=copy['excluded'],norms=copy['norms'],loads=loads,regions=len(regions),
                nodes=nodes,pairs=pairs,ties=info['ties'],proof=copy['proof'])


def reviewed(space,owner):
    """The phone must already have sent this exact diagnostic copy for review."""
    import review21
    from pure_geo import clean
    state,busy=space.current(owner)
    require(not busy and state.get('diagnosticCopy'),'no current diagnostic')
    receipt=review21.checked(space,owner,state)
    folder=review21.location(space,owner,state)
    raw=clean(folder.parent/'Assembly.inp').read_bytes()
    doc=clean(folder/'review21'/'Review.inp').read_bytes()
    result=audit(state,raw,doc)
    again,busy=space.current(owner)
    require(not busy and receipt==review21.checked(space,owner,again),'review changed')
    return dict(result,ticket=receipt['ticket'])


if __name__=='__main__':
    import json
    import review21
    from assembly28 import Workspace
    from mesh_start import local
    space=Workspace(local(input('Local library / no solve: '),True))
    for receipt in review21.pending(space):
        r=reviewed(space,receipt['owner'])
        print(json.dumps(r,indent=2,allow_nan=False))
