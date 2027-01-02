"""Constraint graph for linear global DOFs, scoped by instance and load step."""
from collections import defaultdict
import numpy as np
import re
from general_join import match
from sol101 import require
from general_geometry import number,unit

PAIRS=('tie','contact','weld','pin')
LINKS=PAIRS+('couple',)
TYPES=LINKS+('fix','u','force','pressure','rpForce','rpU','ur','moment','gravity','rpUR','rpMoment')


def selected(c):
    defaults=[1,2,3] if c['type']=='couple' else [1,2,3,4,5,6]
    values=c.get('dofs',defaults)
    require(type(values)==list and 1<=len(values)<=6 and
            all(type(i)==int and 1<=i<=6 for i in values) and len(set(values))==len(values),'select distinct DOFs')
    return sorted(values)


def rp_key(c):
    return c.get('rpKey',c['a'])


def select(bodies,target):
    name,k=target.split(':')
    b=bodies[name]
    b.ids(k)
    return b,k


def components(b,c):
    """Resolve part axes to assembly axes. Oblique components ok for force only."""
    if c['type']=='fix':
        return {i:0 for i in selected(c)}
    if 'direction' in c:
        require(c['type'] in ('gravity','force','moment','rpForce','rpMoment') and
                type(c['direction'])==list and len(c['direction'])==3,'vector load')
        v=unit(np.array([number(x) for x in c['direction']]))
        if c['frame']=='part':v=b.R@v
        return {i+(4 if c['type'] in ('moment','rpMoment') else 1):x*c['value']
                for i,x in enumerate(v) if abs(x)>1e-12}
    axis=c['axis']
    require(type(axis)==int and 1<=axis<=3,'direction')
    v=(b.R if c['frame']=='part' else np.eye(3))[:,axis-1]
    if c['type'] in ('u','rpU','ur','rpUR'):
        require(np.max(abs(v))>1-1e-12,'oblique displacement requires global axis')
    return {i+(4 if c['type'] in ('ur','moment','rpUR','rpMoment') else 1):x*c['value'] for i,x in enumerate(v) if abs(x)>1e-8}


def interface(a,ka,b,kb):
    require(a!=b and a.faces.get(ka) and b.faces.get(kb),'select two solid faces')
    x,n=a.axis(ka)
    y,m=b.axis(kb)
    require(n@m<-.999999 and abs(n@(x-y))<1e-5,'opposite coincident faces required')
    dims=np.delete(np.arange(3),np.argmax(abs(n)))
    for body,k in [(a,ka),(b,kb)]:
        require(all(body.elements[e][0].startswith('C3D') for e,_,_ in body.faces[k]),'solid faces required')
    # Reject incomplete interfaces. Every secondary vertex and face center must project inside
    # a real master facet (including non-convex footprints, no convex-hull filling).
    tris=[]
    for _,_,ids in b.faces[kb]:
        for i in range(1,len(ids)-1):
            tris.append([b.X[j][dims] for j in [ids[0],ids[i],ids[i+1]]])
    p=np.array(tris)
    inv=np.linalg.inv(np.transpose(p[:,1:]-p[:,:1],(0,2,1)))
    require(len(p)*len(a.ids(ka))<=1500000,'interface too large')
    samples=[a.X[i] for i in a.ids(ka)]+[np.mean([a.X[i] for i in ids],axis=0) for _,_,ids in a.faces[ka]]
    for point in samples:
        uv=np.einsum('nij,nj->ni',inv,point[dims]-p[:,0])
        require(np.any((uv.min(axis=1)>=-1e-6)&(uv.sum(axis=1)<=1.000001)),'incomplete projection')


def check(bodies,rows,nsteps):
    require(type(nsteps)==int and 1<=nsteps<=8 and type(rows)==list and len(rows)<=256,'steps or conditions')
    findings=[]
    fixed={}
    slaves={}
    relation=set()
    masters=set()
    expansion=0
    references={}
    points={}
    checked=[]
    def issue(level,msg,i,other=None,body=None,node=None,dof=None,step=None):
        if len(findings)>=300:
            if level=='block' and len(findings)==300:
                findings.append(dict(level='block',message='Further conflicts omitted; correct and rescan',source=i))
            return
        item=dict(level=level,message=msg,source=i,other=other,instance=body,node=node,dof=dof,step=step)
        if item not in findings:
            findings.append(item)
    for i,c in enumerate(rows):
        require(set(c)-{'rpKey','dofs','direction'}=={'type','a','b','axis','value','frame','step','active','refs','rp'},'condition schema')
        kind=c['type']
        require(kind in TYPES and type(c['active'])==bool and c['frame'] in ('part','global'),'condition')
        if not c['active']:
            continue
        try:
            require(type(c['step'])==int and 0<=c['step']<=nsteps and
                    (not c['step'] or kind not in LINKS),'permanent connection only')
            number(c['value'])
            if 'direction' in c:require(kind in ('gravity','force','moment','rpForce','rpMoment'),'vector load')
            if 'dofs' in c:
                require(kind in ('fix','couple'),'unexpected DOFs')
                selected(c)
            if 'rpKey' in c:
                require((kind=='couple' or kind.startswith('rp')) and type(c['rpKey'])==str and
                        re.fullmatch(r'RP[1-9][0-9]{0,7}',c['rpKey']),'RP id')
            a,ka=select(bodies,c['a'])
            refs=[a.ref]
            if kind in PAIRS:
                b,kb=select(bodies,c['b'])
                refs.append(b.ref)
            require(refs==c['refs'],'reference invalid after mesh or placement change')
            nodes=sorted(a.ids(ka))
            expansion+=len(nodes)
            require(expansion<=100000,'expanded region limit')
            if kind in ('fix','couple') and 'dofs' in c and max(selected(c))>3:
                require(set(nodes)<=a.rot,'rotational DOF unavailable on solid nodes')
            if kind in ('ur','moment'):
                require(set(nodes)<=a.rot,'rotations require beams or shells')
            if kind in PAIRS:
                if kind in ('weld','pin'):
                    for node,terms in match(a,ka,b,kb):
                        masters.update((b.name,n,d) for n,_ in terms for d in range(1,7 if kind=='weld' else 4))
                else:
                    interface(a,ka,b,kb)
                pair=frozenset((c['a'],c['b']))
                require(pair not in relation,'duplicate interface')
                relation.add(pair)
                if kind=='contact':
                    issue('review','contact opening / free sliding',i,body=a.name,node=nodes[0])
            if kind=='couple':
                require(c['a'] not in references and len(nodes)>=3 and np.linalg.matrix_rank(
                    np.array([a.X[n] for n in nodes])-a.center(ka))>=2,'duplicate or degenerate coupling')
                require(type(c['rp'])==list and len(c['rp'])==3,'RP')
                for x in c['rp']:
                    number(x)
                key=rp_key(c)
                require(points.setdefault(key,c['rp'])==c['rp'],'inconsistent RP position')
                references[c['a']]=c
            if kind=='gravity':
                a.mass(ka)
                require(c['value']!=0,'gravity magnitude')
            if kind=='pressure':
                require(a.faces.get(ka) and all(a.elements[e][0].startswith('C3D') for e,_,_ in a.faces[ka]),'pressure: solid face only')
            if kind not in LINKS and kind!='pressure':
                components(a,c)
            checked.append((i,c,a,ka,nodes))
        except (KeyError,ValueError,IndexError,TypeError,np.linalg.LinAlgError) as ex:
            issue('block',str(ex)[:100],i,body=str(c['a']).split(':')[0])
    for i,c,a,ka,nodes in checked:
        kind=c['type']
        if kind in ('tie','couple','weld','pin'):
            for n in nodes:
                for dof in (selected(c) if kind=='couple' else range(1,7 if kind=='weld' else 4)):
                    k=(a.name,n,dof)
                    if k in masters:issue('block','chained dependent joint',i,body=a.name,node=n,dof=dof)
                    if k in slaves:
                        issue('block','dependent DOF assigned twice',i,slaves[k],*k)
                    slaves[k]=i
        if kind.startswith('rp'):
            creator=references.get(c['a'])
            if not creator or rp_key(creator)!=rp_key(c):
                issue('block','missing RP coupling',i,body=a.name)
            elif 'rpKey' in c and creator['rp']!=c['rp']:
                issue('block','changed RP; reselect',i,body=a.name)
            else:
                active=set(selected(creator))
                # Translational kinematics can also generate moments about the RP.
                if {1,2,3}<=active:active.update((4,5,6))
                if not set(components(a,c))<=active:issue('block','unlinked RP component',i,body=a.name)
    for i,c,a,ka,nodes in checked:
        if c['type'] not in ('fix','u','rpU','ur','rpUR'):
            continue
        is_rp=c['type'].startswith('rp')
        if is_rp:nodes=[rp_key(c)]
        for step in ([c['step']] if c['step'] else range(1,nsteps+1)):
            for n in nodes:
                for dof,u in components(a,c).items():
                    if dof>3 and not is_rp and n not in a.rot:
                        continue
                    k=('RP' if is_rp else a.name,n,dof)
                    if k in slaves:
                        issue('block','boundary on eliminated DOF',i,slaves[k],*k,step)
                    old=fixed.get((*k,step))
                    if old:
                        distinct=abs(u-old[1])>1e-12
                        issue('block' if distinct else 'redundant','contradictory values' if distinct else
                              'same prescribed value; remove duplicate before solve',i,old[0],*k,step)
                    fixed[(*k,step)]=i,u
    if not any(c['type'] in ('fix','u','rpU','ur','rpUR') for _,c,*_ in checked):
        issue('review','no supports',None)
    if len(bodies)>1:
        graph={b:{b} for b in bodies}
        for _,c,a,*_ in checked:
            if c['type'] in PAIRS:
                b=c['b'].split(':')[0]
                graph[a.name].add(b)
                graph[b].add(a.name)
        reach={next(iter(graph))}
        for _ in bodies:
            reach=set.union(*(graph[b] for b in reach))
        if len(reach)<len(graph):
            issue('review','disconnected instances; verify independent supports',None)
            for step in range(1,nsteps+1):
                constrained={b.name for _,c,b,*_ in checked if c['type'] in ('fix','u','rpU') and c['step'] in (0,step)}
                if not constrained:continue
                for _ in bodies:
                    constrained=set.union(*(graph[n] for n in constrained))
                for name in sorted(set(bodies)-constrained):
                    issue('block','unconnected component without translation supports',None,body=name,step=step)
    return findings
