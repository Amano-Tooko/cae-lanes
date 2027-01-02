"""Executable subset of Abaqus decks. Resolve mesh edges and connections in assembly coordinates."""
import re
import numpy as np
from assembly_inventory import blocks
from sol101 import require


def num(x,lo=-1e6,hi=1e6):
    require(re.fullmatch(r'[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:E[+-]?[0-9]{1,2})?',x)
            and lo<=float(x)<=hi,'numeric range')
    return float(x)


def label(x):
    require(re.fullmatch('[1-9][0-9]{0,7}',x),'label')
    return int(x)


def name(x):
    require(re.fullmatch('[A-Z][A-Z0-9_]{0,39}',x),'simple identifier required')
    return x


def add(d,k,v):
    require(k not in d,'duplicate '+str(k)[:48])
    d[k]=v


def reader(raw):
    require(len(raw)<=1500000 and raw.isascii(),'bounded ASCII deck required')
    text=raw.decode()
    require(not re.search(r'[^ -~\r\n]|\r(?!\n)',text),'control character')
    records=[]
    for line in text.splitlines():
        s=line.strip().upper()
        if not s or s.startswith('**'):continue
        require(len(line)<=240 and re.fullmatch(r'[A-Z0-9_., =+*-]+',s),'syntax')
        row=[x.strip() for x in s.split(',')]
        if s.startswith('*'):
            kw=row.pop(0)[1:]
            opts={}
            for x in row:
                k,eq,v=x.partition('=')
                require(eq and v or x in ('FIELD','PERTURBATION','COMPOSITE'),'option')
                add(opts,k,v)
            records.append((kw,opts,[]))
        else:
            require(records and '*' not in s,'data')
            k,_,data=records[-1]
            if not row[0] and k=='DISTRIBUTION' and not data:row.pop(0)
            elif k=='DISTRIBUTION' and not data:raise ValueError('missing default')
            if k=='DLOAD' and not row[0]:row.pop(0)
            elif k=='DLOAD':raise ValueError('global gravity only')
            if k=='FREQUENCY' and not row[-1]:row.pop()
            require(all(row),'ambiguous field')
            data.append(row)
    require(records==blocks(text),'parser disagreement')
    it=iter(records)
    current=next(it,None)
    def at(k):return current and current[0]==k
    def take(k,keys='',count=0):
        nonlocal current
        require(at(k),'expected '+k)
        _,a,r=current
        require((keys is None or set(a)=={x.replace('_',' ') for x in keys.split()}) and (count is None or (len(r)==count if count>=0 else r)),'layout '+k)
        current=next(it,None)
        return a,r
    return at,take,lambda:current is None


def panel(at,take):
    pts={}
    for i,*xyz in take('NODE','',-1)[1]:
        require(len(xyz)==3,'xyz')
        add(pts,label(i),tuple(map(num,xyz)))
    groups={}
    elems={}
    while at('ELEMENT'):
        a,rows=take('ELEMENT','TYPE ELSET',-1)
        kind=a['TYPE']
        require(kind in ('S4R','B31'),'element')
        ids=[]
        for k,*ns in rows:
            ids.append(label(k))
            require(len(ns)==(4 if kind=='S4R' else 2),'nodes')
            add(elems,ids[-1],tuple(pts[label(v)] for v in ns))
        add(groups,name(a['ELSET']),(kind,ids))
    require(len(set(pts.values()))==len(pts)<=5000 and len(elems)<=8000,'duplicate or oversized')
    a,rows=take('DISTRIBUTION','NAME LOCATION TABLE',-1)
    require(a['LOCATION']=='ELEMENT' and len(rows)>1,'explicit element direction required')
    axes={}
    for i,row in enumerate(rows):
        key=label(row[0]) if i else None
        v=tuple(map(num,row[1:] if i else row))
        require(v in ((1,0,0,0,1,0),(0,1,0,-1,0,0)),'planar axes')
        add(axes,key,int(v[1]))
    ori,r=take('ORIENTATION','NAME SYSTEM',2)
    require(ori['SYSTEM']=='RECTANGULAR' and r[0]==[name(a['NAME'])] and len(r[1])==2
            and r[1][0]=='3' and num(r[1][1])==0,'orientation')
    sh,r=take('SHELL SECTION','ELSET COMPOSITE ORIENTATION',-1)
    require(sh['ORIENTATION']==name(ori['NAME']) and not sh['COMPOSITE'] and len(r)<=32,'composite')
    sk=sh['ELSET']
    kind,ids=groups.pop(sk)
    require(kind=='S4R' and set(axes)-{None}<=set(ids),'distribution reference')
    layers={}
    for t,p,mat,angle,ply in r:
        require(p in ('3','5','7','9') and num(angle) in (0,90),'ply angle or integration')
        add(layers,name(ply),(num(t,.01,10),name(mat),int(float(angle)/90)))
    beam,r=take('BEAM SECTION','ELSET MATERIAL SECTION',2)
    bk,rails=groups.pop(beam['ELSET'])
    require(not groups and bk=='B31' and beam['SECTION']=='RECT' and len(r[0])==2 and
            tuple(map(num,r[1]))==(0,0,1),'beam section')
    area=np.prod([num(x,.01,30) for x in r[0]])
    ns,r=take('NONSTRUCTURAL MASS','ELSET UNITS DISTRIBUTION',1)
    require(ns=={'ELSET':sk,'UNITS':'TOTAL MASS','DISTRIBUTION':'VOLUME PROPORTIONAL'} and len(r[0])==1,'NSM')
    mass=num(r[0][0],1e-12,.01)
    take('END PART')
    xs,ys,z=[sorted(set(axis)) for axis in zip(*pts.values())]
    require(len(z)==1 and 2<=len(xs) and len(ys)>=2 and len(xs)*len(ys)==len(pts),'planar grid')
    ix={v:i for i,v in enumerate(xs)}
    iy={v:i for i,v in enumerate(ys)}
    cells={}
    for e in ids:
        p=elems[e]
        i=min(ix[q[0]] for q in p)
        j=min(iy[q[1]] for q in p)
        require([(ix[x],iy[y]) for x,y,_ in p]==[(i,j),(i+1,j),(i+1,j+1),(i,j+1)],'cell winding')
        add(cells,(i,j),axes.get(e,axes[None]))
    require(len(cells)==(len(xs)-1)*(len(ys)-1),'shell coverage')
    edges={}
    for e in rails:
        (x,y,_),(xx,yy,_)=elems[e]
        require(ix[xx]==ix[x]+1 and y==yy,'axial stiffener')
        add(edges,(ix[x],y),area)
    require(len(edges)==(len(xs)-1)*len({y for i,y in edges}),'broken stiffener')
    return dict(points=pts,skin=sk,axes=cells,plies=list(layers.values()),steel=name(beam['MATERIAL']),
                rails=edges,table=name(a['TABLE']),nsm=mass,x=xs,y=ys)


def properties(p,mats):
    E,rho=mats[p['steel']]
    require(len(E)==1,'beam material')
    xs,ys=p['x'],p['y']
    mass=p['nsm']
    response=[]
    for i,dx in enumerate(np.diff(xs)):
        stiffness=moment=0.
        for (k,y),area in p['rails'].items():
            if k==i:
                stiffness+=area*E[0]
                moment+=area*E[0]*y
                mass+=area*dx*rho
        for j,dy in enumerate(np.diff(ys)):
            h=-sum(t for t,_,_ in p['plies'])/2
            coupling=0.
            for t,mat,angle in p['plies']:
                mod,density=mats[mat]
                require(len(mod)==2,'lamina material')
                ea=mod[angle^p['axes'][i,j]]*t*dy
                stiffness+=ea
                moment+=ea*(ys[j]+dy/2)
                coupling+=ea*(h+t/2)
                mass+=dx*dy*t*density
                h+=t
            require(abs(coupling)<1e-7*stiffness,'extension-bending coupling unsupported')
        require(abs(moment/stiffness-(ys[0]+ys[-1])/2)<1e-7,'eccentric reinforcement')
        response.append(float(dx/stiffness))
    return float(mass),sum(response)


def validate_series(raw,view):
    at,take,end=reader(raw)
    if at('HEADING'):take('HEADING')
    parts={}
    while at('PART'):
        add(parts,name(take('PART','NAME')[0]['NAME']),panel(at,take))
    name(take('ASSEMBLY','NAME')[0]['NAME'])
    instances={}
    xyz={}
    order={}
    coords=[]
    boundaries={}
    while at('INSTANCE'):
        a,r=take('INSTANCE','NAME PART',None)
        inst=name(a['NAME'])
        add(instances,inst,a['PART'])
        p=parts[a['PART']]
        require(not r or len(r)==1 and len(r[0])==3,'translation only')
        v=np.array(list(map(num,r[0]))) if r else np.zeros(3)
        order[inst]=list(p['points'])
        for n,pos in p['points'].items():
            xyz[inst,n]=len(coords)
            coords.append(np.array(pos)+v)
        for side,k in enumerate((0,-1)):
            boundaries[inst,side]={(inst,n) for n,pos in p['points'].items() if pos[0]==p['x'][k]}
        take('END INSTANCE')
    require(set(instances.values())==parts.keys() and 2<=len(instances)<=12 and len(coords)<=5000,'assembly size')
    require(list(order.items())==[(o['name'],o['labels']) for o in view['objects']]
            and np.array_equal(coords,np.vstack([o['xyz'] for o in view['objects']])),'placement disagreement')
    point,=take('NODE','',1)[1]
    rp=label(point[0])
    require(len(point)==4,'RP')
    rp_xyz=np.array(list(map(num,point[1:])))
    drive,r=take('NSET','NSET',1)
    require(r==[[str(rp)]],'RP reference')
    drive=name(drive['NSET'])
    sets={}
    while at('NSET'):
        a,r=take('NSET','NSET INSTANCE',-1)
        group=name(a['NSET'])
        nodes=[(a['INSTANCE'],label(i)) for row in r for i in row]
        require(group!=drive and len(nodes)==len(set(nodes)) and set(nodes)<=xyz.keys(),'node reference')
        add(sets,group,set(nodes))
    faces={}
    while at('SURFACE'):
        a,r=take('SURFACE','NAME TYPE',1)
        ref,side=r[0]
        if a['TYPE']=='NODE':
            require(num(side)==1,'node surface weight')
            face=sets[ref]
        else:
            inst,group=ref.split('.')
            require(a['TYPE']=='ELEMENT' and side=='SPOS' and parts[instances[inst]]['skin']==group,'primary face')
            face=inst
        add(faces,name(a['NAME']),face)
    pairs=[]
    links={}
    secondary=set()
    used=set()
    while at('TIE'):
        a,r=take('TIE','NAME ADJUST TYPE',1)
        require(a['ADJUST']=='NO' and a['TYPE']=='NODE TO SURFACE','tie')
        left,right=r[0]
        slave,main=faces[left],faces[right]
        require(isinstance(slave,set) and isinstance(main,str),'tie roles')
        target=next(iter(slave))[0]
        require(target!=main and slave==boundaries[target,0] and target not in secondary and main not in links,'duplicate or partial tie')
        master={tuple(coords[xyz[k]]):xyz[k] for k in boundaries[main,1]}
        require(master.keys()=={tuple(coords[xyz[k]]) for k in slave},'nonmatching joint')
        pairs.extend((master[tuple(coords[xyz[k]])],xyz[k]) for k in sorted(slave))
        links[main]=target
        secondary.add(target)
        require(name(a['NAME']) not in used,'duplicate tie')
        used.add(a['NAME'])
    a,_=take('COUPLING','CONSTRAINT_NAME REF_NODE SURFACE')
    require(a['REF NODE']==drive and name(a['CONSTRAINT NAME']) not in used,'RP coupling')
    load=faces[a['SURFACE']]
    require(take('KINEMATIC','',1)[1]==[['1','6']],'kinematic DOFs')
    take('END ASSEMBLY')
    tables={}
    while at('DISTRIBUTION TABLE'):
        a,r=take('DISTRIBUTION TABLE','NAME',1)
        require(r==[['COORD3D','COORD3D']],'orientation columns')
        add(tables,name(a['NAME']),True)
    require(set(tables)=={p['table'] for p in parts.values()},'distribution table reference')
    mats={}
    while at('MATERIAL'):
        material=name(take('MATERIAL','NAME')[0]['NAME'])
        density,=take('DENSITY','',1)[1][0]
        a,r=take('ELASTIC',None,1)
        if a:
            require(a=={'TYPE':'LAMINA'} and len(r[0])==6,'lamina constants')
            e1,e2,nu,*shear=r[0]
            for g in shear:num(g,1,1e7)
            mod=[num(e1,1,1e7),num(e2,1,1e7)]
        else:
            e,nu=r[0]
            mod=[num(e,1,1e7)]
        require(num(nu)==0,'nonzero Poisson ratio outside axial reference')
        add(mats,material,(mod,num(density,1e-13,1e-5)))
    base,kind=take('BOUNDARY','',1)[1][0]
    fixed=sets[base]
    first=next(iter(fixed))[0]
    require(kind=='ENCASTRE' and first not in secondary and fixed==boundaries[first,0],'support')
    path=[]
    inst=first
    while inst is not None:
        require(inst not in path,'cycle')
        path.append(inst)
        inst=links.get(inst)
    require(set(path)==instances.keys() and load==boundaries[path[-1],1],'missing load path')
    tip=[xyz[k] for k in sorted(load)]
    tipxyz=np.array(coords)[tip]
    require(np.allclose(rp_xyz,(tipxyz.min(0)+tipxyz.max(0))/2,atol=1e-8,rtol=0),'RP location')
    mass,compliance=map(sum,zip(*(properties(parts[instances[i]],mats) for i in path)))
    net=[]
    steps=[]
    for _ in range(2):
        steps.append(name(take('STEP','NAME')[0]['NAME']))
        inc,total=take('STATIC','',1)[1][0]
        require(.1<=num(inc)<=1 and num(total)==1,'static time')
        dest,d,f=take('CLOAD','',1)[1][0]
        require(dest==drive and d=='1' and .1<=abs(num(f))<=5000,'load')
        net.append([num(f),0,0])
        require(take('OUTPUT','FIELD')[0]=={'FIELD':''} and take('NODE OUTPUT','',1)[1]==[['U','RF','UR','RM']],'static fields')
        take('END STEP')
    a,_=take('STEP','NAME PERTURBATION')
    steps.append(name(a['NAME']))
    require(len(set(steps))==3 and not a['PERTURBATION'],'step names')
    require(take('FREQUENCY','EIGENSOLVER',1)==({'EIGENSOLVER':'LANCZOS'},[['20']]),'frequency')
    require(take('OUTPUT','FIELD')[0]=={'FIELD':''} and take('NODE OUTPUT','',1)[1]==[['U']],'modal fields')
    take('END STEP')
    require(end(),'extra input')
    view['series']=dict(mass=mass,compliance=compliance,length=float(rp_xyz[0]-coords[xyz[next(iter(fixed))]][0]),
                        rp=drive,position=rp_xyz.tolist(),pairs=pairs,tip=tip,fixed=sorted(xyz[k] for k in fixed),steps=steps)
    return order,net,'/'.join(steps)
