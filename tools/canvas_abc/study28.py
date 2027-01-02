"""Sealed stress-only REVIEW study. No automatic approval or legacy ticket promotion."""
import json
from pathlib import Path
import numpy as np
import regional30
import four26,static29,deck28,resource27,partition25
from native_axial import template,hashes
from native_review09 import key
from sol101 import require,digest
from pure_geo import clean

READER=Path(__file__).with_name('atlas_odb27.py')

def facet_frame(xyz,axis):
    """Right handed part frame, using the oriented midsurface at the facet centre."""
    v=np.asarray(xyz,dtype=float)
    a=np.asarray(axis,dtype=float)
    require(v.shape in ((3,3),(4,3)) and np.isfinite(v).all() and a.shape==(3,)
            and abs(np.linalg.norm(a)-1)<1e-6,'invalid shell frame')
    u,w=v[1]-v[-1],v[2]-v[0]
    n=np.cross(u,w)
    require(np.linalg.norm(n)>1e-8*np.linalg.norm(u)*np.linalg.norm(w),'degenerate shell')
    n/=np.linalg.norm(n)
    for i in range(len(v)):
        p,q=v[i]-v[i-1],v[(i+1)%len(v)]-v[i]
        require(np.cross(p,q)@n>1e-8*np.linalg.norm(p)*np.linalg.norm(q),'folded shell')
    first=a-n*(n@a)
    require(np.linalg.norm(first)>1e-6,'material axis normal to shell')
    first/=np.linalg.norm(first)
    return [*first.tolist(),*np.cross(n,first).tolist()]

def oriented(raw,state):
    text=raw.decode('ascii')
    tables=[]
    for item in state['draft']['items']:
        name=item['id']
        m=state['meshes'][name]
        nodes={i:p for i,*p in m['nodes']}
        cells={e:ids for e,*ids in m['elements']}
        for j,a in enumerate(item['attrs']):
            if 'plies' not in a or 'discrete' in a:continue
            start=text.index('*Part, name=P'+name+'\n')
            end=text.index('*End Part',start)
            ref='*Orientation, name=DIR%d, system=RECTANGULAR\n'%j
            pos=text.index(ref,start,end)
            tail=text.index('\n',pos+len(ref),end)
            tag='FAC%sR%d'%(name,j)
            rows=['*Distribution, name='+tag+', location=ELEMENT, table=T'+tag,', 1.,0.,0.,0.,1.,0.']
            for e in sorted(m['regions'][j]):
                frame=facet_frame([nodes[i] for i in cells[e]],a['axis'])
                rows.append(deck28._nums([e]+frame))
            tables.extend(['*Distribution Table, name=T'+tag,'COORD3D, COORD3D'])
            text=text[:pos]+'\n'.join(rows)+'\n'+ref+tag+text[tail:]
    return text.replace('*End Assembly\n','*End Assembly\n'+'\n'.join(tables)+'\n',1).encode()

def build(raw,state,s):
    if 'regional' in s:
        s=regional30.unpack(state,s)
        require(four26.enabled(state),'regional profile')
    else:require(four26.enabled(state) and not s['exclude'] and
            all(r[1]=='edge' and r[3]==[1,2,3,4,5,6] for r in s['regions']),'full edge clamps only')
    base=static29.review_input(raw,state,s)
    for x in state['draft']['items']:
        for i,a in enumerate(x['attrs']):
            if 'plies' in a:continue
            marker=('*Element Output, directions=YES, elset=%s.R%d\n'%(x['id'],i)).encode()
            require(base.count(marker)==2,'output mismatch')
            base=base.replace(marker,marker+(', '.join(map(str,four26.points(a)))+'\n').encode())
    return oriented(base,state).replace(b'** Diagnostic only - no execution lock',b'** Stress-only diagnostic - approval required')

def check(data,raw,state,s):
    require(data==build(raw,state,s),'study drift')
    cfg=regional30.unpack(state,s) if 'regional' in s else s
    base=static29.review_input(raw,state,cfg)
    result=static29.inspect_review(base,raw,state,cfg)
    require('regional' in s or not result['excluded'],'support overlap')
    return dict(result,settings=s,proof=digest(data))

def equivalent(state):
    r=state['stressCopy']
    s=r['settings']
    require(not s['exclude'] and not r['excluded'] and all(a[1]=='edge' and a[3]==list(range(1,7)) for a in s['regions']),'support')
    g=dict(supports=[a[:3] for a in s['regions']],steps=s['steps'],modes=s['modes'])
    groups,hits=static29.review_regions(state,s)
    clamps=static29.gravity_regions(state,g)
    require(not hits and {(a,k):ns for a,k,ns in groups}=={(a,k):ns for a,ns in clamps.items() for k in range(1,7)},'support mismatch')
    return dict(state,gravityCopy=dict(r,settings=g))

def plan(state):
    r=state['stressCopy']
    regional='regional' in r['settings']
    info=regional30.screen(state) if regional else four26.screen(equivalent(state))
    sizes={}
    points={}
    nodes=0
    for x in state['draft']['items']:
        m=state['meshes'][x['id']]
        nodes+=len(m['nodes'])
        elements={e:len(ids) for e,*ids in m['elements']}
        for i,(ids,a) in enumerate(zip(m['regions'],x['attrs'])):
            for e in ids:
                tag={2:'B31',3:'S3',4:'S4R'}[elements.pop(e)]+'@'+x['id']+'.R'+str(i)
                sizes[tag]=sizes.get(tag,0)+1
                points[tag]=four26.points(a)
        require(not elements,'coverage')
    modes=r['settings']['modes']
    rows=nodes*(6+modes)+2*sum(v*len(points[t]) for t,v in sizes.items())
    p=dict(nodes=nodes,modes=modes,points=points,sizes=sizes,input=r['proof'],strain=False,
           version='Abaqus/Standard 2022',rows=rows,stepNames=['REVIEW1','REVIEW2'])
    require(resource27.budget(dict(p,source=r['proof'],journal=r['proof'],mesh=state['proof']))==rows,'budget')
    if regional:info['resources']=regional30.resources(p)
    return p,dict(info,rows=rows)

def lock(state):
    p,info=plan(state)
    r=state['stressCopy']
    if 'regional' in r['settings']:
        require(r['settings']['regional']['source']==key(state['diagnosticCopy']),'outdated support review')
    return key(['review28',state['version'],state['proof'],state['stressCopy'],p,info,
                *[digest(template(READER.with_name(k+'.py'))) for k in
                  ('regional30','support29','study28','atlas_odb27','resource27','mixed_run29','static29','partition25','four26','deck28','mechanics22','shell_run29')]])

def candidate(project,owner,settings,proof):
    db=project.multi
    state,busy=db.current(key(owner))
    require(not busy and state.get('stressCopy') and settings==dict(review28=lock(state)),'changed')
    r=state['stressCopy']
    base=db.folder(key(owner))/str(state['run'])
    data=clean(base/('stress-%03d'%r['sequence'])/'Stress.inp').read_bytes()
    require(digest(data)==proof==r['proof'] and r['eligible'] is False,'proof')
    # Workspace.current already re-generates and verifies the exact latest Stress.inp.
    require(r['revision']==state['version'] and r['source']==state['proof'],'stale copy')
    return data,state

def config(state):
    p,_=plan(state)
    return dict(rows=p['rows'],synthetic=False,strain=False,review=True,
                controls=len(regional30.references(state)),**({'vertex':True} if 'regional' in state['stressCopy']['settings'] else {}))

def readback(folder,state):
    p,info=plan(state)
    require(json.loads((folder/'request27.json').read_bytes())==config(state),'reader config')
    raw=hashes(folder,['axial.odb','odb.json'])
    path=folder/'odb.json'
    with path.open('rb') as f:
        mesh=json.loads(f.readline(8000001))[2]
    p.update(mesh=resource27.mesh_key(mesh),source=raw['axial.odb'],journal=raw['odb.json'])
    data=partition25.journal(path,p['journal'],plan=p)
    partition25.bind(data,state)
    ctrl=json.loads((folder/'controls.json').read_bytes())
    refs=regional30.references(state)
    count=len(refs)
    require(len(ctrl)==2 and count>0,'RP count')
    for frame in ctrl:
        for k in ('U','UR'):
            rows=frame[k]
            v={i:np.array(a) for i,a in rows}
            require(len(rows)==count and set(v)==set(refs) and
                    all(x.shape==(3,) and np.isfinite(x).all() for x in v.values()),'RP output')
            for a,b in deck28.point_pairs(state['draft']['couplings']):
                require(np.linalg.norm(v[a]-v[b])<1e-8,'RP mismatch')
    if 'resources' in info:regional30.check_kinematics(state,ctrl,data)
    return p,data,info
