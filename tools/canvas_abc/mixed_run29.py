"""Conservative mixed study gate, independent of the export-only receipt."""
import re
from pathlib import Path
import numpy as np
import deck28
from sol101 import require,digest
from native_axial import template
from native_review09 import key
from pure_geo import clean
from static29 import mixed_regions,inspect_mixed

READER=Path(__file__).with_name('mixed_odb29.py')


def scope(state):
    d=state['draft']
    meshes=state['meshes']
    settings=state['mixedCopy']['settings']
    support,clamp=mixed_regions(state,settings)
    require(len(d['items'])==2 and len(d['ties'])==len(d['couplings'])==1 and
            settings['modes']<=6 and sum(len(m['elements']) for m in meshes.values())<=180,'scope')
    tie=d['ties'][0]
    rp=d['couplings'][0]
    beam=tie['slave'][0]
    require(beam!=support and tie['master'][0]==rp['region'][0]==support and
            rp['region'][1]=='edge' and not tie.get('adjust') and len(tie.get('faces',[0]))==1,
            'connection scope')
    world={x['id']:deck28._world(x,meshes[x['id']]) for x in d['items']}
    target=deck28.targets(rp,meshes,world)
    require(len(target)>1 and set(target).isdisjoint(clamp),'support')
    nodes=world[support]
    arm=np.stack([nodes[n] for n in clamp])
    require(np.linalg.norm(arm-arm[0])>1e-6,'support')
    mass=0.
    for x in d['items']:
        name=x['id']
        mesh=meshes[name]
        xyz=world[name]
        conn={e:v for e,*v in mesh['elements']}
        if name==beam:
            require(set(deck28._members(meshes,tie['slave'],('edge',)))==set(xyz)
                    and len(xyz)>1,'free beam')
        else:
            reached=set(clamp)
            for _ in range(len(conn)):
                old=len(reached)
                for v in conn.values():
                    if len(reached.intersection(v))>=2: reached.update(v)
                if old==len(reached):break
            require(reached==set(nodes),'disconnected')
            mass+=x.get('mass',{}).get('kg',0.)
        for ids,a in zip(mesh['regions'],x['attrs']):
            for e in ids:
                v=[xyz[n] for n in conn[e]]
                if name==beam:
                    require(len(v)==2 and 'radius' in a,'circular B31 only')
                    mass+=np.linalg.norm(v[1]-v[0])*np.pi*a['radius']**2*a['density']*1e-9
                else:
                    require(len(v)==3 and 'discrete' in a and len(a['plies'])==2,'two-ply S3 only')
                    area=np.linalg.norm(np.cross(v[1]-v[0],v[2]-v[0]))/2
                    mass+=area*sum(l['density']*l['thickness'] for l in a['plies'])*1e-9
    return support,clamp,beam,world,float(mass)


def lock(state):
    scope(state)
    return key([state['version'],state['proof'],state['mixedCopy'],digest(template(READER))])


def candidate(project,owner,settings,proof):
    require(project.studies and hasattr(project,'multi'),'scope')
    if 'review28' in settings:
        import study28
        return study28.candidate(project,owner,settings,proof)
    if 'gravity' in settings:
        return gravity_candidate(project,owner,settings,proof)
    db=project.multi
    state,pending=db.current(key(owner))
    require(not pending and state.get('mixedCopy') and settings=={'mixed':lock(state)},'changed')
    base=db.folder(key(owner))/str(state['run'])
    r=state['mixedCopy']
    data=clean(base/('mixed-%03d'%r['sequence'])/'Mixed.inp').read_bytes()
    require(digest(data)==proof==r['proof'] and r['eligible'] is False,'changed')
    inspect_mixed(data,clean(base/'Assembly.inp').read_bytes(),state,r['settings'])
    return data,state


def audit(state,data,dat,*,gravity=False,review=False,regional=None):
    import laminate23
    import four26
    rib=gravity and laminate23.topology(state)
    profile=four26 if rib and four26.enabled(state) else laminate23
    if regional is not None:
        import regional30
        fixed=regional30.supports(state)
        world={x['id']:deck28._world(x,state['meshes'][x['id']]) for x in state['draft']['items']}
        s=state['stressCopy']['settings']
        mass=regional['kg']
        loads=[tuple(map(np.array,v['raw'])) for v in regional['loads']]
        names=['REVIEW1','REVIEW2']
    elif gravity:
        fixed,world,mass,first=profile.loads(state) if rib else connected(state) if expanded(state) else gravity_scope(state)
        s=state['gravityCopy']['settings']
        accelerations=[np.array(v[1:])*v[0]*.001 for v in s['steps']]
        loads=[(mass*g,np.cross(first,g)) for g in accelerations]
        names=['REVIEW1','REVIEW2'] if review else ['GRAV1','GRAV2']
    else:
        a,clamp,b,world,mass=scope(state)
        s=state['mixedCopy']['settings']
        rp=state['draft']['couplings'][0]['rp']
        fixed={(a,i) for i in clamp}
        loads=[(v,np.cross(rp,v)) for v in s['forces']]
        names=['STATIC1','STATIC2']
    require(data['version']=='Abaqus/Standard 2022' and set(data['mesh'])==set(world)
            and [t['step'] for t in data['steps']]==names,'round')
    for name,m in data['mesh'].items():
        require(sorted(m['cells'])==sorted(state['meshes'][name]['elements'])
                and len(m['nodes'])==len(world[name]) and {r[0] for r in m['nodes']}==set(world[name])
                and all(np.allclose(x,world[name][n],rtol=1.e-6,atol=1.e-6) for n,*x in m['nodes']),'shape')
    def vectors(rows):
        v={(name,i):np.array(x,float) for name,i,x in rows}
        require(len(v)==len(rows) and set(v)=={(name,i) for name in world for i in world[name]}
                and all(x.shape==(3,) and np.isfinite(x).all() for x in v.values()),'shape')
        return v
    steps=[]
    for t,(force,torque) in zip(data['steps'],loads):
        require(t['time']==1 and t['increment']>0,'round')
        u,r,m=[vectors(t['fields'][k]) for k in ('U','RF','RM')]
        if regional is None:require(all(np.linalg.norm(u[k])<1e-9 for k in fixed),'support')
        else:
            for node,mask in fixed.items():
                for i in range(3):
                    if i+1 in mask:require(abs(u[node][i])<1e-9,'constrained displacement')
                    else:require(abs(r[node][i])<1e-8,'unexpected reaction')
                    if i+4 not in mask:require(abs(m[node][i])<1e-8,'unexpected moment')
        rf=sum(r[k] for k in fixed)
        rm=sum(m[a,i]+np.cross(world[a][i],r[a,i]) for a,i in fixed)
        errors=[float(np.linalg.norm(rf+force)),float(np.linalg.norm(rm+torque))]
        if rib:peak=profile.fields(t,state,stress_only=True) if review else profile.fields(t,state)
        for k in (() if rib else ('S','E')):
            shell={}
            beams=set()
            for name,e,ip,n,desc,x in t[k]:
                require(name in world and x and np.isfinite(x).all(),'shape')
                if state['meshes'][name]['kind']=='wire':
                    beams.add((name,e))
                    continue
                require(ip==1 and n in (1,3,4,6) and (name,e,n) not in shell and
                        re.search(r'Layer\s*=\s*%d$'%(1 if n<4 else 2),desc),'layer')
                shell[name,e,n]=x[0]
            require(beams=={(j,e[0]) for j,v in state['meshes'].items() if v['kind']=='wire' for e in v['elements']} and
                    set(shell)=={(j,e[0],n) for j,v in state['meshes'].items() if v['kind']=='shell' for e in v['elements'] for n in (1,3,4,6)},'coverage')
            if k=='S':
                j,e,n=max(shell,key=lambda i:abs(shell[i]))
                peak=[shell[j,e,n],j,e,n]
        steps.append(dict(name=t['step'],rf=rf.tolist(),moment=rm.tolist(),peak=peak,
                          umax=float(max(map(np.linalg.norm,u.values()))),forceError=errors[0],momentError=errors[1]))
    freq=[]
    for i,hz,rows in data['modes']:
        v=vectors(rows)
        require(i==len(freq)+1 and np.isfinite(hz) and hz>0 and max(map(np.linalg.norm,v.values()))>0,'mode')
        freq.append(hz)
    masses=re.findall(r'TOTAL MASS OF MODEL\s+([\d.E+-]+)',dat.upper())
    require(len(masses)==1 and len(freq)==s['modes'],'mass or modes')
    actual=float(masses[0])*1000
    return dict(steps=steps,freq=freq,mass=actual,integral=mass,converged=None,
                massOK=abs(actual-mass)<=1e-5*mass,
                balanced=all(t['forceError']<.01 and t['momentError']<.01 for t in steps))

def gravity_scope(state):
    """Restrict gravity runs to supported connected S3/B31 components, mm/N/kg."""
    from static29 import gravity_regions
    d,ms=state['draft'],state['meshes']
    settings=state['gravityCopy']['settings']
    clamps=gravity_regions(state,settings)
    require(sum(len(m['elements']) for m in ms.values())<=1800 and
            sum(len(m['nodes']) for m in ms.values())<=1000, 'diagnostic limits')
    return connected(state)


def connected(state):
    from static29 import gravity_regions
    d,ms=state['draft'],state['meshes']
    settings=state['gravityCopy']['settings']
    clamps=gravity_regions(state,settings)
    require(all(step[0]<=20000 for step in settings['steps']), 'diagnostic limits')
    world={item['id']:deck28._world(item,ms[item['id']]) for item in d['items']}
    parent={(k,i):(k,i) for k in ms for i in world[k]}
    def root(x):
        while x!=parent[x]:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    def weld(nodes):
        first=root(nodes[0])
        for node in nodes[1:]:
            parent[root(node)]=first
    masses=[]
    for item in d['items']:
        name=item['id']
        m=ms[name]
        xyz=world[name]
        cells={e:v for e,*v in m['elements']}
        extra=set(deck28.mass_ids(item,m)) if 'mass' in item else set()
        volumes=[]
        for ids,a in zip(m['regions'],item['attrs']):
            for e in ids:
                weld([(name,n) for n in cells[e]])
                pts=np.array([xyz[n] for n in cells[e]])
                center=pts.mean(axis=0)
                if m['kind']=='wire':
                    require(len(pts)==2 and 'radius' in a,'circular B31 only')
                    mass=np.linalg.norm(pts[1]-pts[0])*np.pi*a['radius']**2*a['density']*1e-9
                else:
                    require(len(pts)==3 and len(a.get('plies',[]))==2 and 'axis' in a,
                            'two-ply S3 only')
                    area=np.linalg.norm(np.cross(pts[1]-pts[0],pts[2]-pts[0]))/2
                    mass=area*sum(l['density']*l['thickness'] for l in a['plies'])*1e-9
                    if e in extra:
                        volumes.append((area*sum(l['thickness'] for l in a['plies']),center))
                masses.append((mass,center))
        if extra:
            volume=sum(v for v,_ in volumes)
            require(volume>0,'mass coverage')
            masses.extend((item['mass']['kg']*v/volume,c) for v,c in volumes)
    for tie in d['ties']:
        a,b=tie['master'][0],tie['slave'][0]
        require(ms[a]['kind']=='shell' and ms[b]['kind']=='wire','shell to beam only')
        surface=[(a,n) for f in deck28.main_faces(tie,ms[a])
                 for n in ms[a]['mapping']['face'][f]]
        require(len({root(v) for v in surface})==1,'disconnected master')
        weld(surface+[(b,n) for n in deck28._members(ms,tie['slave'],('edge',))])
    for c in d['couplings']:
        name=c['region'][0]
        targets=deck28.targets(c,ms,world)
        require(not c.get('join') and c['dofs'] in ([1,2,3,4,5],[1,2,3,4,5,6])
                and len(targets)>=3 and np.linalg.matrix_rank(
                [world[name][i]-world[name][targets[0]] for i in targets],tol=1e-6)>=2,
                'coupling geometry')
        patch=[(name,i) for i in targets]
        require(len({root(v) for v in patch})==1,'split patch')
        if 'control' in c:
            require(len(c['dofs'])==6,'released cross-part control')
            r=c['control']
            weld(patch+[(r[0],n) for n in deck28._members(ms,r,('point',))])
    fixed={(a,i) for a,ids in clamps.items() for i in ids}
    require({root(k) for k in parent}=={root(k) for k in fixed},'unrestrained component')
    return fixed,world,float(sum(m for m,c in masses)),sum(m*c for m,c in masses)


def expanded(state):
    ms=state['meshes'].values()
    return sum(len(m['nodes']) for m in ms)>1000 or sum(len(m['elements']) for m in ms)>1800


def execution_lock(state):
    import laminate23
    import four26
    if four26.enabled(state):return four26.lock(state)
    if laminate23.topology(state):return laminate23.lock(state)
    if expanded(state):
        from atlas22 import lock
        return lock(state)
    return gravity_lock(state)


def gravity_lock(state):
    require(not state.get('gravityLegacy'),'Re-export study for facet axes')
    gravity_scope(state)
    return key(['gravity',state['version'],state['proof'],state['gravityCopy'],digest(template(READER))])


def gravity_candidate(project,owner,settings,proof):
    from static29 import inspect_gravity
    db=project.multi
    state,pending=db.current(key(owner))
    require(not pending and state.get('gravityCopy') and settings=={'gravity':execution_lock(state)},'changed')
    r=state['gravityCopy']
    base=db.folder(key(owner))/str(state['run'])
    data=clean(base/('gravity-%03d'%r['sequence'])/'Gravity.inp').read_bytes()
    require(digest(data)==proof==r['proof'] and r['eligible'] is False,'changed')
    inspect_gravity(data,clean(base/'Assembly.inp').read_bytes(),state,r['settings'])
    return data,state
