"""Paired, versioned geometry workspaces. Native preprocessing is a local operator action."""
from pathlib import Path
import frames29
import static29
import json
import re
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    sys.path.insert(1,str(HERE.parents[1]))

from pure_geo import clean, fingerprint, launch, check_step, number
from mesh_start import local, confirm
from native_review09 import read, write, key
from sol101 import require, digest

WORKER=HERE/'cae_geo28.py'
EMPTY={'items':[],'ties':[],'couplings':[]}
DOMAIN={'shell':'face','solid':'body','wire':'edge'}


def vec(v,unit=False):
    require(type(v)==list and len(v)==3,'use XYZ')
    a=np.array([number(x) for x in v],dtype=float)
    require(not unit or abs(np.linalg.norm(a)-1)<1.e-6,'use unit axis')
    return a


def fields(s,names):
    require(type(s)==dict and set(s)==set(names.split()),'unexpected fields')


def index(i,n):
    require(type(i)==int and 0<=i<n,'invalid region')
    return i


def orthotropic(layer,extra):
    if extra:
        number(layer['E3'],.001,1e7)
        number(layer['nu13'],-10,10)
        number(layer['nu23'],-10,10)
    for prop in ('E1','E2','G12','G13','G23'):
        number(layer[prop],.001,1e7)
    nu=number(layer['nu12'],-10,10)
    require(1-nu*nu*layer['E2']/layer['E1']>1e-8,'invalid lamina compliance')
    if extra:
        x,y,z=[layer[k] for k in ('E1','E2','E3')]
        xy,xz,yz=nu/x,layer['nu13']/x,layer['nu23']/y
        compliance=np.array([[1/x,-xy,-xz],[-xy,1/y,-yz],[-xz,-yz,1/z]])
        require(np.linalg.eigvalsh(compliance)[0]>0,'unstable engineering constants')
    number(layer['density'],.001,1e5)


def check_props(g,i,s):
    k=g['kind']
    if k=='shell' and g.get('wires') and i>=len(g['faces']):
        i=g['wires'][i-len(g['faces'])]
        k='wire'
    def material(a):
        number(a['E'],.001,1e7)
        number(a['nu'],-.95,.499)
        number(a['density'],.001,1e5)
    if k=='shell' and 'plies' in s:
        ortho='axis' in s
        fields(s,('plies axis edgeRef' if 'edgeRef' in s else 'plies axis discrete' if 'discrete' in s else 'plies axis') if ortho else 'plies')
        if ortho:
            vec(s['axis'],True)
        require(type(s['plies'])==list and 2<=len(s['plies'])<=16,'use 2 to 16 plies')
        for layer in s['plies']:
            if ortho:
                extra=' E3 nu13 nu23' if 'E3' in layer else ''
                fields(layer,'E1 E2 nu12 G12 G13 G23 density thickness angle'+extra)
                orthotropic(layer,extra)
            else:
                fields(layer,'E nu density thickness angle')
                material(layer)
            number(layer['thickness'],.001,1e4)
            number(layer['angle'],-360,360)
        return
    section={'solid':'','shell':'thickness','wire':'box axis' if 'box' in s else 'radius axis'}[k]
    if k=='wire' and 'E3' in s:
        fields(s,'E1 E2 E3 nu12 nu13 nu23 G12 G13 G23 density '+section)
        orthotropic(s,True)
    else:
        fields(s,'E nu density '+section)
        material(s)
    if k=='shell':
        number(s['thickness'],.001,1e4)
    if k=='wire':
        if 'box' in s:
            require(type(s['box'])==list and len(s['box'])==6,'box dimensions')
            a,b,*walls=[number(x,.001,1e4) for x in s['box']]
            require(2*max(walls)<min(a,b),'box wall thickness')
        else:
            number(s['radius'],.001,1e4)
        axis=vec(s['axis'],True)
        delta=np.diff(np.asarray(g['samples'][i]),axis=0)
        require(np.all(np.linalg.norm(np.cross(axis,delta),axis=1)>
                       np.linalg.norm(delta,axis=1)*1.e-5),'beam axis parallel')


def edge_axis(g,item,i):
    s=item['attrs'][i]
    ref=s['edgeRef']
    fields(ref,'source face edge ends reverse')
    e=index(ref['edge'],len(g['edges']))
    require(ref['source']==item['source'] and index(ref['face'],len(g['faces']))==i
            and e in g['faces'][i]['edges'],'stale ply reference, reselect edge')
    ends=g['samples'][e]
    require(type(ref['reverse'])==bool and len(ends)==2 and ref['ends']==ends,
            'changed or curved ply edge, reselect')
    u=vec(ends[1])-vec(ends[0])
    require(np.linalg.norm(u)>0,'zero ply edge')
    u=u/np.linalg.norm(u)*(-1 if ref['reverse'] else 1)
    require(np.linalg.norm(vec(s['axis'],True)-u)<1e-12,'ply edge direction mismatch')
    return u


def remesh_axes(g,item,mesh):
    """Recompute local projected axes on the current connectivity, never reuse old labels."""
    from deck28 import shell_triangles
    result={}
    for i,s in enumerate(item['attrs']):
        if not s or 'edgeRef' not in s:continue
        u=edge_axis(g,item,i)
        if not result:
            xyz={n:np.asarray(p,float) for n,*p in mesh['nodes']}
            cells={e:ns for e,*ns in mesh['elements']}
        rows={}
        for e in mesh['regions'][i]:
            axes=[]
            for a,b,c in shell_triangles(cells[e],xyz):
                n=np.cross(xyz[b]-xyz[a],xyz[c]-xyz[a])
                n=n/np.linalg.norm(n)
                tangent=u-n*(n@u)
                require(np.linalg.norm(tangent)>1.e-4,'ply edge normal to remeshed facet')
                axes.append((tangent/np.linalg.norm(tangent)).tolist())
            rows[e]=axes
        require(rows and len(rows)==len(mesh['regions'][i]),'invalid ply region')
        result[i]=rows
    return result


def with_ribs(g,item):
    ribs=item.get('ribs',[])
    require(type(ribs)==list and len(ribs)<=len(g['edges']),'stringer selection')
    if not ribs:
        return g
    wires=list(g.get('wires',[]))
    for idx in ribs:
        index(idx,len(g['edges']))
        require(g['kind']=='shell' and idx not in wires and len(g['samples'][idx])==2
                and any(idx in f['edges'] for f in g['faces']),'straight shell edge required')
        wires.append(idx)
    return dict(g,wires=wires)


def reinforce(g,item,m):
    # Derive shared-node B31 strings only from individually verified S3 rims.
    ext=with_ribs(g,item)
    if ext is g:
        return m
    elems={e:row for e,*row in m['elements']}
    top=max(elems)
    added=[]
    zones=[]
    for idx in item['ribs']:
        members=set(m['mapping']['edge'][idx])
        chain=None
        for i,face in enumerate(g['faces']):
            if idx not in face['edges']:continue
            pairs=set()
            for e in m['regions'][i]:
                tri=elems[e]
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    if a in members and b in members:
                        pairs.add(tuple(sorted((a,b))))
            ends=[m['mapping']['point'][j][0] for j in g['edges'][idx]]
            audit_chain(pairs,members,ends)
            require(chain is None or chain==pairs,'adjacent shell node mismatch')
            chain=pairs
        require(chain,'missing shell edge')
        graph={n:set() for n in members}
        for a,b in chain:
            graph[a].add(b)
            graph[b].add(a)
        labels=[]
        n=ends[0]
        while n!=ends[1]:
            nxt,=graph[n]
            graph[nxt].remove(n)
            label=top+len(added)+1
            labels.append(label)
            added.append([label,n,nxt])
            n=nxt
        zones.append(labels)
    out=dict(m,wires=ext['wires'],elements=m['elements']+added,regions=m['regions']+zones)
    check_mesh(ext,out)
    return out


def validate(parts,draft,action):
    fields(draft,'items ties couplings')
    require(action in ('save','layout','mesh'),'action')
    for name,limit in [('items',12),('ties',32),('couplings',32)]:
        require(type(draft[name])==list and len(draft[name])<=limit,'assembly limits')
    geos={}
    graph={}
    for item in draft['items']:
        fields(item,'id source t axis angle hidden size local attrs'+(' ribs' if 'ribs' in item else '')+(' mass' if 'mass' in item else '')+(' quad' if 'quad' in item else ''))
        name=item['id']
        require(type(name)==str and re.fullmatch(r'I[1-9][0-9]{0,5}',name)
                and name not in geos and type(item['hidden'])==bool,'invalid instance')
        require(type(item['source'])==str and item['source'] in parts,'unknown part')
        g=geos[name]=with_ribs(parts[item['source']],item)
        graph[name]=set()
        vec(item['axis'],True)
        vec(item['t'])
        number(item['angle'],-3600,3600)
        k=g['kind']
        if 'quad' in item:require(k=='shell' and type(item['quad'])==bool,'shell mesh mode')
        if 'mass' in item:
            from deck28 import mass_faces
            require(k=='shell','shell mass only')
            mass_faces(item,len(g['faces']))
        n={'solid':1,'shell':len(g['faces'])+len(g.get('wires',[])),'wire':len(g['edges'])}[k]
        require(type(item['attrs'])==list and len(item['attrs'])==n,'region count')
        for i,s in enumerate(item['attrs']):
            if s is None:
                require(action=='save','assign all regions')
            else:
                check_props(g,i,s)
                if "edgeRef" in s:edge_axis(g,item,i)
                if "discrete" in s:frames29.check(g,item,i)
        span=np.linalg.norm(np.ptp(np.array(sum(g['samples'],[])),axis=0))
        low=max(.001,span/{'wire':400,'shell':64,'solid':15}[k])
        size=number(item['size'],low,1e5)
        require(type(item['local'])==list and len(item['local'])<=len(g['edges']),'local seeds')
        seen=set()
        for e in item['local']:
            fields(e,'edge size')
            edge=index(e['edge'],len(g['edges']))
            require(edge not in seen and number(e['size'],low,size)<size,'local seed must be finer')
            seen.add(edge)
    def region(r,allowed):
        require(type(r)==list and len(r)==3 and r[0] in geos and r[1] in allowed,'invalid reference')
        g=geos[r[0]]
        require(g['kind']!='solid','no solid joints')
        index(r[2],len(g[r[1]+'s']))
        return r[0]
    slaves=set()
    for tie in draft['ties']:
        fields(tie,'master slave' + ''.join(' '+k for k in ('adjust','side','faces') if k in tie))
        a=region(tie['master'],('face',))
        b=region(tie['slave'],('edge',))
        if 'faces' in tie:
            ids=tie['faces']
            require(type(ids)==list and all(index(j,len(geos[a]['faces']))>=0 for j in ids)
                    and ids==sorted(set(ids)) and tie['master'][2] in ids,'master faces')
        require(tie.get('side','SPOS') in ('SPOS','SNEG') and type(tie.get('adjust',False))==bool,'tie settings')
        r=tuple(tie['slave'])
        require(a!=b and r not in slaves,'duplicate or self tie')
        slaves.add(r)
        graph[a].add(b)
        graph[b].add(a)
    rps=set()
    for c in draft['couplings']:
        fields(c,'rp region dofs'+(' radius' if 'radius' in c else '')+(' control' if 'control' in c else '')+(' join' if 'join' in c else ''))
        if 'radius' in c:
            target,kind,j=c['region']
            require(target in geos and geos[target]['kind']!='solid' and kind=='sphere' and
                    type(j)==int and j==0,'sphere target')
            number(c['radius'],.0001,1e6)
        else:
            target=region(c['region'],('edge','face'))
        if 'control' in c:
            source=region(c['control'],('point',))
            require(source!=target,'control instance')
            graph[source].add(target)
            graph[target].add(source)
        dofs=c['dofs']
        require(type(dofs)==list and dofs and all(type(v)==int and 1<=v<=6 for v in dofs)
                and sorted(set(dofs))==dofs,'invalid DOFs')
        p=tuple(vec(c['rp']))
        r=tuple(c['region'])+(p if 'radius' in c else ())
        require((p not in rps or c.get('join')) and r not in slaves,'duplicate RP or dependent region')
        rps.add(p)
        slaves.add(r)
    from deck28 import point_pairs
    for i,j in point_pairs(draft['couplings']):
        a,b=[draft['couplings'][q-1]['region'][0] for q in (i,j)]
        graph[a].add(b)
        graph[b].add(a)
    if action!='save':
        require(graph,'empty assembly')
    if action=='mesh':
        found=set()
        stack=[next(iter(graph))]
        while stack:
            node=stack.pop()
            if node not in found:
                found.add(node)
                stack.extend(graph[node]-found)
        require(len(found)==len(graph),'missing ties between parts')


def audit_chain(pairs,ids,ends):
    links={n:set() for n in ids}
    for a,b in pairs:
        require(a!=b and a in links and b in links and a not in links[b],'invalid edge pair')
        links[a].add(b)
        links[b].add(a)
    terminal=set(ends) if ends[0]!=ends[1] else set()
    require(links and set(ends)<=links.keys() and all(len(v)==(1 if n in terminal else 2)
            for n,v in links.items()),'edge chain')
    seen=set()
    queue=[ends[0]]
    while queue:
        n=queue.pop()
        if n not in seen:
            seen.add(n)
            queue.extend(links[n]-seen)
    require(seen==links.keys(),'disconnected edge')


def check_mesh(g,m):
    """Rebuild region memberships independently from connectivity and native sets."""
    nodes=m['nodes']
    el=m['elements']
    k=g['kind']
    require(1<len(nodes)<=20000 and 0<len(el)<=40000,'mesh limits')
    xyz={i:np.asarray(p) for i,*p in nodes}
    elems={i:v for i,*v in el}
    require(len(xyz)==len(nodes) and len(elems)==len(el) and
            set(xyz)=={i for row in elems.values() for i in row},'duplicate or dangling labels')
    wires=g.get('wires',[])
    require(wires==m.get('wires',[]),'beam region drift')
    beam_ids=set()
    if wires:
        require(k=='shell' and len(m['regions'])==len(g['faces'])+len(wires),'mixed regions')
        for edge,ids in zip(wires,m['regions'][len(g['faces']):]):
            chain=[elems[e] for e in ids]
            audit_chain(chain,m['mapping']['edge'][edge],
                        [m['mapping']['point'][j][0] for j in g['edges'][edge]])
            require(all(np.linalg.norm(xyz[a]-xyz[b])>1.e-12 for a,b in chain),'degenerate beam')
            beam_ids.update(ids)
    n={'shell':3,'wire':2,'solid':4}[k]
    cells=[row for e,row in elems.items() if e not in beam_ids]
    if k=='shell':
        from deck28 import shell_triangles
        cells=[tri for row in cells for tri in shell_triangles(row,xyz)]
    x=np.array([[xyz[i] for i in row] for row in cells])
    require(x.shape==(len(cells),n,3) and len(x)>0 and np.isfinite(x).all(),'connectivity')
    d=x[:,1:]-x[:,:1]
    if k=='wire':
        q=np.linalg.norm(d[:,0],axis=1)
    elif k=='shell':
        q=np.linalg.norm(np.cross(d[:,0],d[:,1]),axis=1)/2
    else:
        q=np.linalg.det(d)/6
    require(q.min()>1.e-12,'degenerate or inverted')
    maps=m['mapping']
    for dim,num in [('point',len(g['points'])),('edge',len(g['edges'])),
                    ('face',len(g['faces'])),('body',int(k=='solid'))]:
        require(len(maps[dim])==num and all(a and len(a)==len(set(a)) and set(a)<=xyz.keys()
                for a in maps[dim]),'incomplete mapping')
    for p,ids in zip(g['points'],maps['point']):
        require(len(ids)==1 and np.allclose(xyz[ids[0]],p,rtol=2e-7,atol=1e-5),'vertex drift')
    for edge,ids in zip(g['edges'],maps['edge']):
        require(all(set(maps['point'][j])<=set(ids) for j in edge),'edge endpoints')
    for f,ids in zip(g['faces'],maps['face']):
        require(all(set(maps['edge'][j])<=set(ids) for j in f['edges']),'face boundaries')
    sets=m['regions']
    assigned=maps[DOMAIN[k]]+[maps['edge'][j] for j in wires]
    require(len(sets)==len(assigned) and sum(map(len,sets))==len(el) and
            {i for a in sets for i in a}==set(elems),'element partition')
    for i,r in enumerate(sets):
        require({j for e in r for j in elems[e]}==set(assigned[i]),'wrong region')
        if k=='shell' and i<len(g['faces']):
            sides={}
            for label in r:
                tri=elems[label]
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    pair=tuple(sorted((a,b)))
                    sides[pair]=sides.get(pair,0)+1
            rim=[pair for pair,count in sides.items() if count==1]
            require(max(sides.values())<=2,'nonmanifold face')
            expected=set()
            for edge in g['faces'][i]['edges']:
                ids=set(maps['edge'][edge])
                subset={pair for pair in rim if set(pair)<=ids}
                audit_chain(subset,ids,[maps['point'][j][0] for j in g['edges'][edge]])
                expected.update(subset)
            require(expected==set(rim),'unexpected rim')
    return float(q.min())


def native(folder,exe,src,fmt,expected,**options):
    raw=clean(src).read_bytes()
    require(digest(raw)==expected,'source changed')
    if fmt=='stp':
        check_step(raw)
    with (folder/('source.'+fmt)).open('xb') as f:
        f.write(raw)
    write(folder/'settings.json',dict(format=fmt,**options),create=True)
    launch(exe,folder,WORKER)
    g=read(folder/'geometry.json')
    require(g['counts']==[0,0] and g['kind'] in DOMAIN,'not pure geometry')
    return g


def register(lib,exe,source,expected):
    require(source.suffix.lower() in ('.cae','.stp','.step') and
            0<source.stat().st_size<=32000000 and fingerprint(source)==expected,'source')
    root=lib/'geometry28'
    root.mkdir(exist_ok=True)
    root=clean(root)/'parts'
    root.mkdir(exist_ok=True)
    require(len(list(clean(root).iterdir()))<16,'part limit')
    folder=root/expected
    folder.mkdir()
    fmt='cae' if source.suffix.lower()=='.cae' else 'stp'
    path=folder/('original.'+fmt)
    path.write_bytes(source.read_bytes())
    g=native(folder,exe,path,fmt,expected)
    require(fingerprint(source)==expected==fingerprint(path),'source drift')
    record=dict(geo=g,worker=fingerprint(WORKER),format=fmt,label=source.name,source=expected)
    write(folder/'registered.json',record,create=True)
    return record


def checked_positions(rows, mapping):
    from deck28 import _world
    require(1<=len(rows)<=12,'assembly instance limit')
    result=[]
    for r in rows:
        p=index(r['part'],len(mapping))
        count=sum(len(mapping[p][k]) for k in ('points','edges','faces'))
        a,b=[np.asarray(r[k],float) for k in ('local','world')]
        require(a.shape==b.shape==(count,3) and count>0,'incomplete pose')
        axis=vec(r['axis'])
        angle=number(r['angle'],-3600,3600)
        if angle==0:
            axis=np.array([0.,0.,1.])
        require(np.linalg.norm(axis)>1e-9,'rotation axis')
        item=dict(axis=(axis/np.linalg.norm(axis)).tolist(),angle=angle,t=[0,0,0])
        # CAE returns rounded axis angles. Resolve only the signed angle about
        # that same axis, then test every landmark against the original limit.
        if angle:
            n=np.asarray(item['axis'])
            x,y=a-a.mean(0),b-b.mean(0)
            radial=x-np.outer(x@n,n)
            if np.linalg.norm(radial)>1.e-6:
                fitted=float(np.degrees(np.arctan2(np.sum(np.cross(n,x)*y),np.sum(radial*y))))
                require(abs((fitted-angle+180)%360-180)<2.e-6,'rotation evidence mismatch')
                item['angle']=fitted
        mesh=dict(nodes=[[i]+v.tolist() for i,v in enumerate(a)])
        shift=b-np.array(list(_world(item,mesh).values()))
        item['t']=np.mean(shift,axis=0).tolist()
        vec(item['t'])
        err=np.linalg.norm(b-np.array(list(_world(item,mesh).values())),axis=1)
        require(np.max(err)<1.e-5,'inconsistent CAE pose')
        result.append(dict(part=p,pose=item,count=count,error=float(max(err))))
    return result


def extraction_manifest(dest):
    names=['source.cae','input.cae','positions.json','mapping.json','worker.py']
    names+=['Part%d.cae'%(i+1) for i in range(len(read(clean(dest/'mapping.json'))))]
    require(fingerprint(dest/'worker.py')==fingerprint(HERE/'cae_parts29.py'),'wrong extraction worker')
    return {name:fingerprint(clean(dest/name)) for name in names}


def bind_positions(lib,dest):
    source=clean(dest/'source.cae')
    require(read(clean(dest/'extracted.json'))==extraction_manifest(dest),'extracted files changed')
    poses=checked_positions(read(clean(dest/'positions.json')),read(clean(dest/'mapping.json')))
    space=Workspace(lib)
    require(not any(len(f.name)==64 for f in space.root.iterdir()),'use a fresh library')
    order=[]
    for row in poses:
        stamp=fingerprint(clean(dest/('Part%d.cae'%(row['part']+1))))
        match=[rev for rev,(_,m) in space.files.items() if m['source']==stamp]
        require(len(match)==1,'register all extracted parts before placement')
        order.append(dict(source=match[0],**row['pose']))
    record=dict(source=fingerprint(source),order=order)
    suppressed=[i for i,r in enumerate(read(dest/'positions.json'),1) if r.get('suppressed')]
    if suppressed:
        print('含原先抑制的实例，请逐项确认 / Includes suppressed instances',suppressed)
    print('实例姿态 / Reviewed placements',record)
    confirm(key(record))
    write(space.root/'poses.json',record,create=True)


def seeds(item):
    return dict(size=item['size'],local=item['local'],**({'orientations':frames29.grouped(item)} if frames29.specs(item) else {}),**({'quad':True} if item.get('quad') else {}))


def support_screen(draft,meshes):
    """Membership intersections for a hypothetical full clamp, never a BC edit."""
    import deck28
    world={x['id']:deck28._world(x,meshes[x['id']]) for x in draft['items']}
    result={name:[] for name in world}
    for i,tie in enumerate(draft['ties'],1):
        name,kind,slot=tie['slave']
        result[name].append(dict(source='Tie '+str(i),nodes=meshes[name]['mapping'][kind][slot],
                                 dofs=[1,2,3,4,5,6]))
    for i,c in enumerate(draft['couplings'],1):
        result[c['region'][0]].append(dict(source='RP '+str(i),
            nodes=deck28.targets(c,meshes,world),dofs=c['dofs']))
    return result


class Workspace:
    def __init__(self,lib):
        self.root=clean(lib/'geometry28')
        self.parts={}
        self.files={}
        self.entries=[]
        for folder in sorted(clean(self.root/'parts').iterdir()):
            file=clean(folder)/'registered.json'
            if not file.exists():
                continue
            m=read(clean(file))
            rev=key(m)
            self.files[rev]=(folder,m)
            self.parts[rev]=m['geo']
            self.entries.append(dict(id=rev,name=m['label'],geo=m['geo']))
        require(0<len(self.parts)<=16,'no registered sources')
        poses=self.root/'poses.json'
        self.placements=read(clean(poses)) if poses.exists() else None
        if self.placements:
            order=self.placements['order']
            require(1<=len(order)<=12,'instance count')
            for i,x in enumerate(order,1):
                fields(x,'source axis angle t')
                vec(x['t'])
                vec(x['axis'],True)
                number(x['angle'],-3600,3600)
                entry,=[e for e in self.entries if e['id']==x['source']]
                entry.setdefault('poses',[]).append(dict(seq=i,**x))
        self.verify()
        self.catalog=key([list(self.parts),self.placements,fingerprint(HERE/'assembly28.py'),fingerprint(HERE/'deck28.py')])

    def verify(self):
        path=self.root/'poses.json'
        require((read(clean(path)) if path.exists() else None)==self.placements,'placement record changed')
        for rev,(folder,m) in self.files.items():
            require(re.fullmatch('[0-9a-f]{64}',folder.name) and
                    m['format'] in ('cae','stp') and fingerprint(WORKER)==m['worker'] and
                    key(read(clean(folder/'registered.json')))==rev and
                    fingerprint(folder/('original.'+m['format']))==folder.name==m['source'] and
                    read(clean(folder/'geometry.json'))==m['geo'],'registered geometry drift')

    def folder(self,owner):
        require(re.fullmatch('[0-9a-f]{64}',owner),'device')
        return clean(self.root/owner)

    def current(self,owner):
        self.verify()
        device=self.folder(owner)
        version=key([owner,self.catalog])
        state=dict(draft=EMPTY,version=version,pending=False,failed=False,run=0)
        if not device.is_dir():
            return state,None
        dirs=[f for f in device.iterdir() if f.is_dir()]
        require(len(dirs)<=100,'history limit')
        for i in range(1,len(dirs)+1):
            path=clean(device/str(i))
            req=read(clean(path/'request.json'))
            require(req==dict(owner=owner,base=version,run=i,action=req['action'],
                              draft=req['draft']),'revision mismatch')
            version=key(req)
            require(clean(path/'revision').read_text('ascii')==version,'request drift')
            state=dict(version=version,run=i,draft=req['draft'],pending=False,failed=False)
            if i==len(dirs):
                validate(self.parts,req['draft'],req['action'])
            if req['action']!='save':
                done=path/'done.json'
                failed=path/'failed.json'
                if done.exists() or failed.exists():
                    require(not (done.exists() and failed.exists()) and
                            clean(path/'started').read_text('ascii')==version,'review mismatch')
                    receipt=read(clean(done if done.exists() else failed))
                    require(receipt['request']==version,'result drift')
                    if i==len(dirs):
                        if failed.exists():
                            state.update(failed=True,reason=receipt['reason'])
                        else:
                            state.update(self.readback(path,req,receipt))
                else:
                    require(i==len(dirs),'overlapping requests')
                    state.update(pending=True,started=(path/'started').exists())
                    return state,req
        if static29.gravity_scope(state):
            static29.restore_copy(path,state,'gravity','Gravity.inp',static29.inspect_gravity)
            import study28
            static29.restore_copy(path,state,'stress','Stress.inp',study28.check)
            state['stressToken']=key(state.get('stressCopy',{}))
            state['gravityToken']=key(state.get('gravityCopy',{}))
        if static29.review_scope(state):
            static29.restore_copy(path,state,'diagnostic','Diagnostic.inp',static29.inspect_review)
            state['diagnosticToken']=key(state.get('diagnosticCopy',{}))
        if state.get('readOnlyStudy'):
            if static29.mixed(state):
                static29.restore_copy(path,state,'mixed','Mixed.inp',static29.inspect_mixed)
                state['mixedToken']=key(state.get('mixedCopy',{}))
            static29.restore(path,state)
            state['staticToken']=key(state.get('staticCopy',{}))
        return state,None

    def study_source(self,device,source):
        import deck28
        fields(source,'assembly proof')
        state,pending=self.current(key(device))
        require(not pending and state.get('proof') and state['proof']==source['proof']
                and source['assembly']==state['version'],'stale or unreviewed assembly')
        draft=state['draft']
        require(not any(frames29.specs(x) for x in draft['items']),'discrete field preview only')
        meshes=state['meshes']
        require(all(m['kind'] in ('wire','shell') for m in meshes.values()),'beam/shell only')
        require(digest(deck28.generate(draft,meshes))==state['proof'],'assembly changed')
        # Rebuild relationships from signed-off geometry references through Study.
        # Do not import arbitrary input text, or duplicate the original surfaces.
        base=deck28.generate(draft,meshes,base_only=True)
        return base,draft

    def page(self,device,q):
        import shutil
        import tempfile
        try:
            owner=key(device)
            state,pending=self.current(owner)
            if q=={}:
                seed=self.root/'assembly-draft.json'
                if not state['run'] and seed.exists():
                    require(clean(seed).stat().st_size<=200000,'draft size')
                    candidate=read(clean(seed))
                    validate(self.parts,candidate,'save')
                    state['templateDraft']=candidate
                return state
            if q.get('action')=='diagnosticExport':
                fields(q,'base proof previous action settings')
                require(not pending and state.get('diagnosticEditor'),'diagnostic unavailable')
                static29.export(self.folder(owner)/str(state['run']),state,q,'diagnostic','Diagnostic.inp',
                                static29.review_input,static29.inspect_review)
                return self.current(owner)[0]
            if q.get('action')=='regionalExport':
                import study28,support29
                fields(q,'base proof previous action settings')
                r=state.get('diagnosticCopy')
                require(not pending and state.get('gravityEditor') and r and
                        q['settings']=={'source':key(r)},'stale diagnostic')
                sel=support29.selection(state,r['settings']['regions'])
                settings=dict(r['settings'],regional=dict(source=key(r),stamp=sel['stamp']))
                static29.export(self.folder(owner)/str(state['run']),state,dict(q,settings=settings),
                                'stress','Stress.inp',study28.build,study28.check)
                return self.current(owner)[0]
            if q.get('action')=='stressExport':
                import study28
                fields(q,'base proof previous action settings')
                require(not pending and state.get('gravityEditor') and 'regional' not in q['settings'],'study unavailable')
                static29.export(self.folder(owner)/str(state['run']),state,q,'stress','Stress.inp',study28.build,study28.check)
                return self.current(owner)[0]
            if q.get('action')=='gravityExport':
                fields(q,'base proof previous action settings')
                require(not pending and state.get('gravityEditor'),'gravity editor unavailable')
                static29.export(self.folder(owner)/str(state['run']),state,q,'gravity','Gravity.inp',
                                static29.gravity_input,static29.inspect_gravity)
                return self.current(owner)[0]
            if q.get('action')=='mixedExport':
                fields(q,'base proof previous action settings')
                require(not pending and state.get('mixedEditor'),'mixed editor unavailable')
                static29.export(self.folder(owner)/str(state['run']),state,q,'mixed','Mixed.inp',
                                static29.mixed_input,static29.inspect_mixed)
                return self.current(owner)[0]
            if q.get('action')=='staticExport':
                fields(q,'base proof previous action settings')
                require(not pending and state.get('staticEditor'),'static editor unavailable')
                static29.export(self.folder(owner)/str(state['run']),state,q)
                return self.current(owner)[0]
            fields(q,'base draft action')
            if pending:
                require(all(q[k]==pending[k] for k in q),'review pending')
                return state
            require(q['base']==state['version'] and state['run']<100,'stale revision')
            validate(self.parts,q['draft'],q['action'])
            require(q['action']=='save' or state.get('failed') or not state.get('proof')
                    or state['draft']!=q['draft'],'no changes')
            # A client cannot silently attach previous index references to replacement geometry.
            before={x['id']:x['source'] for x in state['draft']['items']}
            for item in q['draft']['items']:
                require(before.get(item['id'],item['source'])==item['source'],
                        'save removal before replacing source')
            device=self.folder(owner)
            device.mkdir(exist_ok=True)
            run=state['run']+1
            req=dict(q,owner=owner,run=run)
            tmp=Path(tempfile.mkdtemp(dir=self.root,prefix='stage-'))
            try:
                write(tmp/'request.json',req,create=True)
                (tmp/'revision').write_text(key(req),'ascii')
                tmp.rename(device/str(run))
            finally:
                if tmp.exists():
                    shutil.rmtree(tmp)
            return self.current(owner)[0]
        except ValueError as exc:
            message=str(exc)
            return dict(error=message if re.fullmatch('[a-zA-Z0-9 ]{1,60}',message)
                        else 'invalid assembly')
        except (IndexError,TypeError,KeyError,OSError,OverflowError,AttributeError):
            return dict(error='check revision and geometry')

    def pending(self):
        for device in sorted(self.root.iterdir()):
            if device.is_dir() and re.fullmatch('[a-f0-9]{64}',device.name):
                state,req=self.current(device.name)
                if req:
                    yield req,state

    def readback(self,path,req,receipt):
        import deck28
        draft=req['draft']
        meshes={}
        minima={}
        for item in draft['items']:
            name=item['id']
            folder=clean(path/name)
            g=self.parts[item['source']]
            fmt=self.files[item['source']][1]['format']
            require(read(clean(folder/'geometry.json'))==g and
                    read(clean(folder/'settings.json'))==dict(geometry=g,settings=seeds(item),format=fmt)
                    and fingerprint(folder/'worker.py')==fingerprint(WORKER),'native input drift')
            file=folder/'mesh.json'
            require(fingerprint(file)==receipt['hashes'][name],'native output drift')
            m=read(file)
            minima[name]=check_mesh(g,m)
            if frames29.specs(item):
                require(receipt.get('fields',{}).get(name)==fingerprint(clean(folder/'FrameProbe.inp')),
                        'direction file drift')
            frames29.attach(item,m,folder)
            remesh_axes(g,item,m)
            meshes[name]=dict(reinforce(g,item,m),kind=g['kind'])
        require(minima==receipt['minima'],'quality drift')
        data=dict(meshes=meshes,minima=minima)
        if req['action']=='mesh':
            raw=clean(path/'Assembly.inp').read_bytes()
            require(digest(raw)==receipt['proof'] and
                    deck28.audit(raw,draft,meshes)==receipt['audit'],'export mismatch')
            data.update(proof=receipt['proof'],audit=receipt['audit'],supportScreen=support_screen(draft,meshes))
            if any(frames29.specs(x) for x in draft['items']):
                snapshot=clean(path/'StudyPreview.inp').read_bytes()
                preview=frames29.inspect_study(snapshot,raw,draft,meshes,key(req))
                require(preview==receipt.get('readOnlyStudy'),'stale study copy')
                data.update(readOnlyStudy=preview)
        else:
            require(not (path/'Assembly.inp').exists(),'preview only')
        return data

    def execute(self,exe,req,token):
        import deck28
        owner=req['owner']
        state,actual=self.current(owner)
        require(key(req)==token==state['version'] and actual==req,'changed request')
        validate(self.parts,req['draft'],req['action'])
        path=self.folder(owner)/str(req['run'])
        with (path/'started').open('x',encoding='ascii') as f:
            f.write(token)
        try:
            receipt=dict(request=token,hashes={},minima={})
            meshes={}
            for item in req['draft']['items']:
                name=item['id']
                folder,m=self.files[item['source']]
                work=path/name
                work.mkdir()
                g=native(work,exe,folder/('original.'+m['format']),m['format'],m['source'],
                         geometry=m['geo'],settings=seeds(item))
                require(g==m['geo'],'topology changed')
                mesh=read(work/'mesh.json')
                receipt['minima'][name]=check_mesh(g,mesh)
                frames29.attach(item,mesh,work)
                if frames29.specs(item):
                    receipt.setdefault('fields',{})[name]=fingerprint(clean(work/'FrameProbe.inp'))
                remesh_axes(g,item,mesh)
                receipt['hashes'][name]=fingerprint(work/'mesh.json')
                meshes[name]=dict(reinforce(g,item,mesh),kind=g['kind'])
            require(len(json.dumps(meshes))<=6000000,'mobile view limit')
            if req['action']=='mesh':
                raw=deck28.generate(req['draft'],meshes)
                receipt.update(proof=digest(raw),audit=deck28.audit(raw,req['draft'],meshes))
                with (path/'Assembly.inp').open('xb') as f:
                    f.write(raw)
                draft=req['draft']
                if any(frames29.specs(x) for x in draft['items']):
                    snapshot=frames29.study_copy(raw,draft,meshes,token)
                    with (path/'StudyPreview.inp').open('xb') as f:
                        f.write(snapshot)
                    receipt['readOnlyStudy']=frames29.inspect_study(
                        (path/'StudyPreview.inp').read_bytes(),raw,draft,meshes,token)
            self.readback(path,req,receipt)
            require(self.current(owner)[1]==req,'changed during processing')
            write(path/'done.json',receipt,create=True)
            return receipt
        except Exception as exc:
            reason=str(exc)
            if not re.fullmatch('[a-zA-Z0-9 ]{1,60}',reason):
                reason='check PC logs'
            write(path/'failed.json',dict(request=token,reason=reason),create=True)
            raise


def main():
    print('多件纯几何 · mm · 仅前处理 / Geometry · preprocessing only')
    choice=input('1 创建样件 / Samples   2 追加单件 / Register   3 审核划分 / Review   4 拆出零网格梁壳零件 / Extract unmeshed parts  5 核对登记姿态 / Bind placements: ')
    require(choice in ('1','2','3','4','5'),'cancelled')
    exe=local(input('Abaqus/CAE 2022 · abq2022.bat: '))
    lib=local(input('独立目录 / Dedicated library: '),True)
    require(str(lib).isascii() and not lib.is_relative_to(HERE.parents[1]) and
            lib not in (Path.home(),lib.parent),'dedicated ASCII folder')
    if choice=='3':
        space=Workspace(lib)
        for req,state in space.pending():
            print('设备及设置 / Device and settings',req)
            for item in req['draft']['items']:
                print(item['id'],space.files[item['source']][1]['label'])
            require(not state.get('started'),'check interrupted run on PC')
            confirm(state['version'])
            print(space.execute(exe,req,state['version']))
        return
    if choice=='5':
        bind_positions(lib,local(input('拆件目录 / extraction folder: '),True))
        return
    if choice=='4':
        require(not any(lib.iterdir()),'use an empty private staging directory outside any shared library')
        src=local(input('可信零网格 .cae 工作副本 / Trusted unmeshed .cae copy: '))
        require(src.suffix.lower()=='.cae' and 0<src.stat().st_size<=32000000,'CAE source')
        stamp=fingerprint(src)
        print('仅保留几何，移除属性、实例、连接与分析。核对后用 2 登记到另一目录。')
        print('Geometry only. No assignments, placement, links or steps. Review before registering separately.')
        print(src,stamp)
        confirm(stamp)
        dest=lib/'extraction'
        dest.mkdir()
        for name in ('source.cae','input.cae'):
            with (dest/name).open('xb') as f:f.write(src.read_bytes())
            require(fingerprint(dest/name)==stamp,'copy drift')
        require(fingerprint(dest/'input.cae')==stamp,'changed input')
        launch(exe,dest,HERE/'cae_parts29.py')
        require(fingerprint(src)==stamp,'source changed')
        require(fingerprint(dest/'source.cae')==stamp,'archive changed')
        write(dest/'extracted.json',extraction_manifest(dest),create=True)
        for i,mapping in enumerate(read(dest/'mapping.json'),1):
            f=dest/('Part%d.cae'%i)
            print(f.name,fingerprint(f),{k:len(v) for k,v in mapping.items()})
        return
    if choice=='1':
        require(not any(lib.iterdir()),'choose an empty folder')
        script=HERE/'sample28.py'
        print('创建无网格样件 / Generate unmeshed parts')
        confirm(fingerprint(script))
        dest=lib/'samples'
        dest.mkdir()
        launch(exe,dest,script)
        sources=sorted(p for p in dest.iterdir() if p.suffix.lower() in ('.cae','.stp','.step'))
        require(sources,'no samples')
        stamps=[fingerprint(s) for s in sources]
        for source,stamp in zip(sources,stamps):
            print(source.name,stamp)
        print('整批登记 / Register listed parts')
        confirm(key(stamps))
    else:
        sources=[local(input('可信纯几何 / Trusted part (.cae .stp .step): '))]
        stamps=[fingerprint(sources[0])]
        print(sources[0])
        confirm(stamps[0])
    for src,stamp in zip(sources,stamps):
        m=register(lib,exe,src,stamp)
        print(src.name,m['geo']['kind'],m['geo']['counts'])
    print('打开 abaqus.cmd 选择此目录 / Restart station with',lib)


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('停止 / Stopped',type(exc).__name__,str(exc))
        sys.exit(1)
