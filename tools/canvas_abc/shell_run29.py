"""Bounded discrete shell jobs. Only station-generated, current static copies."""
from pathlib import Path
import json
import re
import numpy as np
from native_review09 import key
from sol101 import require,digest,put
from pure_geo import clean as safe
from native_axial import template,solve_abq,hashes,read,clean
from static29 import resolve,inspect

READER=Path(__file__).with_name('shell_odb29.py')
FILES=['axial.inp','axial.odb','axial.dat','axial.msg','axial.sta','read_odb.py',
       'solve.log','odb.json','approval.json','preview.json']


def scope(state):
    item,=state['draft']['items']
    mesh=state['meshes'][item['id']]
    row=state['staticCopy']
    settings=row['settings']
    require(settings['strain'] and not any(item['t']) and not item['angle']
            and all(len(a['plies'])==2 for a in item['attrs']),'shell scope')
    name,edge,tip=resolve(state,settings)
    cells=mesh['elements']
    require(1<=len(cells)<=150 and all(len(c)==4 for c in cells),'small S3 only')
    # A shell clamp fixes translations and rotations. Require an edge-connected
    # patch, not two shells touching through a single shared node.
    nodes={i:np.array(v,float) for i,*v in mesh['nodes']}
    reached=set(edge)
    remaining=list(cells)
    while remaining:
        prior=len(remaining)
        for c in remaining[:]:
            if len(reached.intersection(c[1:]))>=2:
                reached.update(c[1:])
                remaining.remove(c)
        require(len(remaining)<prior,'disconnected shell')
    require(reached==set(nodes) and np.linalg.norm(nodes[edge[0]]-nodes[edge[1]])>1.e-9,'support')
    require(len(nodes)<=300 and len(edge)>=2,'scope')
    return name,edge,tip[0],mesh


def lock(state):
    scope(state)
    return key([state['version'],state['proof'],state['staticCopy'],digest(template(READER))])


def candidate(project,owner,settings,proof):
    require(project.studies and hasattr(project,'multi'),'scope')
    db=project.multi
    state,pending=db.current(key(owner))
    require(not pending and state.get('staticCopy') and settings=={'shell':lock(state)},'changed')
    base=db.folder(key(owner))/str(state['run'])
    row=state['staticCopy']
    path=safe(base/('static-%03d'%row['sequence'])/'Static.inp')
    inp=path.read_bytes()
    require(digest(inp)==proof==row['proof'],'changed')
    inspect(inp,safe(base/'Assembly.inp').read_bytes(),state,row['settings'])
    return inp,state


def audit(state,data):
    name,edge,tip,m=scope(state)
    s=state['staticCopy']['settings']
    require(data['version']=='Abaqus/Standard 2022' and data['instance']==name.upper()
            and data['step'].upper()==s['step'].upper() and data['time']==1
            and data['increment']>0,'round')
    xyz={i:np.array(v,float) for i,*v in m['nodes']}
    require(sorted(data['cells'])==sorted(m['elements']) and
            len(data['coords'])==len(xyz) and set(xyz)=={r[0] for r in data['coords']}
            and all(np.allclose(xyz[i],v,rtol=1.e-6,atol=1.e-6) for i,*v in data['coords']),'shape')
    fields=data['fields']
    def nodal(k):
        a={i:np.array(v,float) for i,v in fields[k]}
        require(len(a)==len(fields[k]) and set(a)==set(xyz) and
                all(v.shape==(3,) and np.isfinite(v).all() for v in a.values()),'shape')
        return a
    u,r,mom=map(nodal,('U','RF','RM'))
    require(all(np.linalg.norm(u[i])<1.e-9 for i in edge),'support')
    force=np.array(s['force'],float)
    rf=sum(r[i] for i in edge)
    rm=sum(mom[i]+np.cross(xyz[i],r[i]) for i in edge)
    ferr=float(np.linalg.norm(rf+force))
    merr=float(np.linalg.norm(rm+np.cross(xyz[tip],force)))
    peaks={}
    points={}
    for k in ('S','E'):
        idx=data['components'][k].index(k+'11')
        values={}
        for e,ip,n,desc,v in fields[k]:
            require(ip==1 and n>0 and desc and len(v)==len(data['components'][k])
                    and np.isfinite(v).all() and (e,ip,n,desc) not in values,'shape')
            values[e,ip,n,desc]=v[idx]
        cells={c[0] for c in m['elements']}
        layers={a[2:] for a in values}
        # This exporter emits exactly two plies with three integration points each.
        require(len(layers)==2 and {n for n,_ in layers}=={1,6} and all(
            desc.startswith('SNEG,' if n==1 else 'SPOS,') and
            re.search(r'Layer\s*=\s*%d$'%(1 if n==1 else 2),desc) for n,desc in layers),'section mismatch')
        require(len(values)==len(cells)*len(layers)
                and {a[0] for a in values}==cells,'layer coverage')
        points[k]=set(values)
        peak=max(values,key=lambda a:abs(values[a]))
        peaks[k]=[values[peak],*peak]
    require(points['S']==points['E'],'section mismatch')
    return dict(step=data['step'],instance=name,tip=tip,u=u[tip].tolist(),rf=rf.tolist(),
                moment=rm.tolist(),forceError=ferr,momentError=merr,
                balanced=ferr<.01 and merr<.01,peaks=peaks,sections=sorted(layers),
                cells=len(cells),nodes=len(u),converged=None)


def run(project,desk,j):
    folder=desk.root/j['jobId']
    def alive():
        require(j['owner'] in desk.station.devices and not desk.station.stop.is_set(),'denied')
    alive()
    require([f.name for f in folder.iterdir()]==['status.json'],'stale')
    import mixed_run29
    mixed=j['caseId']=='mixed'
    resolve_job=mixed_run29.candidate if mixed else candidate
    reader=mixed_run29.READER if mixed else READER
    inp,state=resolve_job(project,j['owner'],j['settings'],j['proof'])
    expanded=mixed and 'gravity' in j['settings'] and mixed_run29.expanded(state)
    import laminate23
    rib=mixed and 'gravity' in j['settings'] and laminate23.topology(state)
    if expanded or rib:
        import atlas22
        reader=atlas22.READER
    review=mixed and 'review28' in j['settings']
    if review:
        import study28
        reader=study28.READER
    require(j['review']==state['stressCopy' if review else 'gravityCopy' if 'gravity' in j['settings'] else 'mixedCopy' if mixed else 'staticCopy'],'changed')
    if review and 'regional' in j['review']['settings']:
        import regional30
        regional30.capacity(folder,study28.plan(state)[1]['resources'])
    put(folder/'approval.json',{k:j[k] for k in ('jobId','owner','proof','review','requestId','settings','digest')})
    if review:put(folder/'request27.json',study28.config(state))
    with (folder/'axial.inp').open('xb') as f:f.write(inp)
    with (folder/'read_odb.py').open('xb') as f:f.write(template(reader))
    alive()
    require(digest((folder/'axial.inp').read_bytes())==j['proof'],'changed')
    solve_abq(folder,desk.engines['abaqus'],desk.timeout,lambda rc:desk.save(j,exitCode=rc,phase='read'))
    logs='\n'.join(read(folder,k) for k in ('axial.dat','axial.msg','axial.sta'))
    clean(logs)
    require('THE ANALYSIS HAS BEEN COMPLETED' in read(folder,'axial.dat').upper(),'round')
    if review:
        plan,data,info=study28.readback(folder,state)
    elif expanded or rib:
        import partition25
        data=partition25.journal(folder/'odb.json')
        partition25.bind(data,state)
    else:
        data=json.loads((folder/'odb.json').read_bytes())
    if review:
        regional='resources' in info
        summary=mixed_run29.audit(state if regional else study28.equivalent(state),data,read(folder,'axial.dat'),gravity=True,review=True,regional=info if regional else None)
        summary.update(four26=info,strain27=False,controls=study28.config(state)['controls'],vertices=len(state['draft']['couplings'])-study28.config(state)['controls'])
    else:summary=mixed_run29.audit(state,data,read(folder,'axial.dat'),gravity='gravity' in j['settings']) if mixed else audit(state,data)
    if rib:
        import four26
        if four26.enabled(state):
            summary['four26']=four26.screen(state)
            require(summary['four26']['rows']==sum(len(r) for r in data['channels'].values()),'mixed budget')
        else:summary['laminate23']=laminate23.screen(state)
    elif expanded:
        atlas22.validate(data,state)
        summary['atlas22']=atlas22.screen(state)
    passed=summary['balanced'] and summary.get('massOK',True)
    summary.update(warnings=logs.upper().count('***WARNING'),inp=j['proof'])
    if expanded or rib or review:
        summary['zones25']=data['zones']
        put(folder/'preview.json',dict(journal25=data['stamp'],sourceJob=j['jobId'],inp=j['proof'],**({'read27':plan} if review else {})))
    else:
        put(folder/'preview.json',dict(data,sourceJob=j['jobId'],inp=j['proof']))
    files=list(FILES)+(['controls.json','request27.json'] if review else [])
    raw=hashes(folder,files)
    if review:require(raw['axial.odb']==plan['source'] and raw['odb.json']==plan['journal'],'output drift')
    require(raw['axial.inp']==j['proof'] and raw['read_odb.py']==digest(template(reader)),'changed')
    with desk.lock:
        alive()
        resolve_job(project,j['owner'],j['settings'],j['proof'])
        desk.save(j,state='completed',phase='done',artifacts='complete',summary=summary,
                  fieldHash=raw['preview.json'],hashes=raw,stamps={k:(folder/k).stat().st_mtime_ns for k in files},
                  verdict='unchecked' if passed else 'failed',
                  reason='' if passed else 'numerical')
