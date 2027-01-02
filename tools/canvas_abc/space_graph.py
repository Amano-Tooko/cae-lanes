"""Opt-in bounded gravity dynamics subset. No template or project identities."""
from collections import defaultdict
import numpy as np
from series_graph import num,name,label,reader,add
from assembly_mesh import transform
from sol101 import require


def vector(row):
    require(len(row)==3,'vector')
    return np.array(list(map(num,row)))


def component(at,take,tables):
    nodes={}
    for i,*xyz in take('NODE','',-1)[1]:
        add(nodes,label(i),vector(xyz))
    groups={}
    elements={}
    while at('ELEMENT'):
        a,rows=take('ELEMENT','TYPE ELSET',-1)
        kind=a['TYPE']
        require(kind in ('B31','S4R','S3'),'type')
        ids=[]
        for k,*ns in rows:
            i=label(k)
            ns=list(map(label,ns))
            require(len(ns)==len(set(ns))=={'B31':2,'S4R':4,'S3':3}[kind] and set(ns)<=nodes.keys(),'element')
            add(elements,i,ns)
            ids.append(i)
        add(groups,name(a['ELSET']),(kind,ids))
    axes={}
    while at('DISTRIBUTION'):
        a,r=take('DISTRIBUTION','NAME LOCATION TABLE',-1)
        require(a['LOCATION']=='ELEMENT' and len(r)>1,'distribution')
        tables.add(name(a['TABLE']))
        directions={}
        for i,row in enumerate(r):
            v=row if not i else row[1:]
            x,y=vector(v[:3]),vector(v[3:])
            require(np.linalg.norm(np.cross(x,y))>1e-7,'collinear directions')
            add(directions,label(row[0]) if i else None,(x,y))
        o,q=take('ORIENTATION','NAME SYSTEM',2)
        require(o['SYSTEM']=='RECTANGULAR' and q[0]==[name(a['NAME'])] and len(q[1])==2
                and q[1][0]=='3' and num(q[1][1])==0,'orientation')
        add(axes,name(o['NAME']),directions)
    sections={}
    used=set()
    while at('SHELL SECTION') or at('BEAM SECTION'):
        if at('BEAM SECTION'):
            a,r=take('BEAM SECTION','ELSET MATERIAL SECTION',2)
            section=a['SECTION']
            dims=[num(x,.001,1000) for x in r[0]]
            if section=='CIRC':
                radius,=dims
                area=np.pi*radius**2
            else:
                w,h,*t=dims
                require(section=='BOX' and len(t)==4 and len(set(t))==1 and 10*t[0]<=min(w,h),'uniform BOX')
                area=w*h-(w-2*t[0])*(h-2*t[0])
            axis=vector(r[1])
            kind,ids=groups[a['ELSET']]
            require(kind=='B31','beam elset')
            for e in ids:
                i,j=elements[e]
                require(np.linalg.norm(np.cross(nodes[i]-nodes[j],axis))>1e-6,'beam orientation')
            layers=[(area,name(a['MATERIAL']))]
        else:
            a,r=take('SHELL SECTION',None,-1)
            kind,ids=groups[a['ELSET']]
            require(kind in ('S4R','S3'),'skin elset')
            if 'COMPOSITE' in a:
                require(set(a) in ({'ELSET','COMPOSITE','ORIENTATION'},{'ELSET','COMPOSITE','ORIENTATION','LAYUP'})
                        and not a['COMPOSITE'] and len(r)<=32,'laminate')
                if 'LAYUP' in a:name(a['LAYUP'])
                direction=axes[a['ORIENTATION']]
                used.add(a['ORIENTATION'])
                require(set(direction)-{None}<=set(ids),'axis labels')
                for e in ids:
                    x,y,z=[nodes[n] for n in elements[e][:3]]
                    normal=np.cross(y-x,z-x)
                    require(normal@np.cross(*direction.get(e,direction[None]))>1e-6,'axis normal')
                stack={}
                for t,q,m,angle,p in r:
                    require(q in ('3','5','7','9'),'section integration')
                    num(angle,-360,360)
                    add(stack,name(p),(num(t,.001,100),name(m)))
                layers=list(stack.values())
            else:
                require(set(a)=={'ELSET','MATERIAL'} and len(r)==len(r[0])==1,'shell')
                layers=[(num(r[0][0],.001,100),name(a['MATERIAL']))]
        add(sections,a['ELSET'],layers)
    require(used==axes.keys() and sections.keys()==groups.keys(),'section coverage')
    masses={}
    while at('NONSTRUCTURAL MASS'):
        a,r=take('NONSTRUCTURAL MASS','ELSET UNITS DISTRIBUTION',1)
        require(a['UNITS']=='TOTAL MASS' and a['DISTRIBUTION']=='VOLUME PROPORTIONAL' and
                groups[a['ELSET']][0]!='B31' and len(r[0])==1,'NSM')
        add(masses,a['ELSET'],num(r[0][0],1e-12,10))
    take('END PART')
    return nodes,elements,groups,sections,masses


def material(take):
    rho,=take('DENSITY','',1)[1][0]
    a,rows=take('ELASTIC',None,-1)
    values=[num(x,-1,1e6) for row in rows for x in row]
    if not a:
        e,nu=values
        require(len(rows)==1 and e>0 and -1<nu<.5,'isotropic')
    elif a=={'TYPE':'LAMINA'}:
        x,y,v,g,h,k=values
        require(len(rows)==1 and min(x,y,g,h,k)>0 and x>v*v*y,'lamina')
    else:
        require(a=={'TYPE':'ENGINEERING CONSTANTS'} and list(map(len,rows))==[8,1],'engineering constants')
        x,y,z,v,w,t,g,h,k=values
        require(min(x,y,z,g,h,k)>0 and np.linalg.eigvalsh([[1/x,-v/x,-w/x],[-v/x,1/y,-t/y],[-w/x,-t/y,1/z]])[0]>0,'unstable')
    return num(rho,1e-13,1e-5),a.get('TYPE','ISO')


def measure(x):
    if len(x)==2:return np.linalg.norm(x[1]-x[0]),x.mean(axis=0)
    areas=[]
    points=[]
    for i in range(1,len(x)-1):
        t=x[[0,i,i+1]]
        normal=np.cross(t[1]-t[0],t[2]-t[0])
        areas.append(np.linalg.norm(normal)/2)
        require(areas[-1]>1e-9 and np.max(abs((x-x[0])@normal))<areas[-1]*1e-5,'nonplanar facet')
        points.append(t.mean(axis=0))
    return sum(areas),np.average(points,axis=0,weights=areas)


def validate_space(raw,view):
    at,take,end=reader(raw)
    if at('HEADING'):take('HEADING')
    parts={}
    tables=set()
    while at('PART'):
        add(parts,name(take('PART','NAME')[0]['NAME']),component(at,take,tables))
    name(take('ASSEMBLY','NAME')[0]['NAME'])
    inst={}
    order={}
    index={}
    xyz=[]
    while at('INSTANCE'):
        a,tr=take('INSTANCE','NAME PART',None)
        key=name(a['NAME'])
        add(inst,key,a['PART'])
        pts=parts[a['PART']][0]
        require(len(tr)<=2 and (not tr or list(map(len,tr)) in ([3],[7],[3,7])),'placement')
        coords=transform(list(pts.values()),[list(map(num,row)) for row in tr])
        order[key]=list(pts)
        for n,p in zip(pts,coords):
            index[key,n]=len(xyz)
            xyz.append(p)
        take('END INSTANCE')
    xyz=np.array(xyz)
    require(set(inst.values())==parts.keys() and 1<=len(inst)<=24 and len(xyz)<=5000 and
            list(order.items())==[(o['name'],o['labels']) for o in view['objects']] and
            np.array_equal(xyz,np.vstack([o['xyz'] for o in view['objects']])),'placement or size')
    graph=defaultdict(set)
    for owner,part in inst.items():
        for ns in parts[part][1].values():
            chosen={index[owner,i] for i in ns}
            for i in chosen:graph[i].update(chosen)
    ref={}
    while at('NODE'):
        for n,*pos in take('NODE','',-1)[1]:add(ref,label(n),vector(pos))
    sets={}
    rp={}
    while at('NSET'):
        a,r=take('NSET',None,-1)
        group=name(a['NSET'])
        require(group not in sets and group not in rp,'set collision')
        ns=[label(v) for row in r for v in row]
        if set(a)=={'NSET'}:
            node,=ns
            add(rp,group,node)
        else:
            require(set(a)=={'NSET','INSTANCE'} and len(ns)==len(set(ns)),'nset')
            add(sets,group,[index[a['INSTANCE'],v] for v in ns])
    require(len(rp)==len(ref)<=24 and set(rp.values())==ref.keys(),'unresolved RP')
    faces={}
    while at('SURFACE'):
        a,r=take('SURFACE','NAME TYPE',-1)
        ids=[]
        for region,side in r:
            if a['TYPE']=='NODE':
                require(num(side)==1,'weight')
                ids.extend(sets[region])
            else:
                owner,es=region.split('.')
                _,els,groups,_,_=parts[inst[owner]]
                kind,nums=groups[es]
                require(a['TYPE']=='ELEMENT' and kind!='B31' and side in ('SPOS','SNEG'),'surface')
                ids.extend(index[owner,n] for e in nums for n in els[e])
        add(faces,name(a['NAME']),(a['TYPE'],sorted(set(ids))))
    take_dofs=set()
    main_nodes=set()
    pairs=[]
    links={}
    while at('TIE'):
        a,r=take('TIE',None,1)
        require(set(a) in ({'NAME','ADJUST'},{'NAME','ADJUST','TYPE'}) and
                a.get('TYPE','NODE TO SURFACE')=='NODE TO SURFACE' and a['ADJUST'] in ('NO','YES'),'tie')
        add(links,name(a['NAME']),True)
        source,dest=r[0]
        kind,slaves=faces[source]
        typ,master=faces[dest]
        require(kind=='NODE' and typ=='ELEMENT' and not set(slaves)&(take_dofs|main_nodes|set(master))
                and not take_dofs.intersection(master),'dependent overlap')
        main_nodes.update(master)
        take_dofs.update(slaves)
        for i in slaves:
            matches=np.where(np.linalg.norm(xyz[master]-xyz[i],axis=1)<1e-7)[0]
            require(len(matches)==1,'noncoincident or ambiguous tie')
            j=master[int(matches[0])]
            graph[i].add(j)
            graph[j].add(i)
            pairs.append((i,j))
    grips={}
    while at('COUPLING'):
        a,_=take('COUPLING','CONSTRAINT_NAME REF_NODE SURFACE')
        add(links,name(a['CONSTRAINT NAME']),True)
        kind,ids=faces[a['SURFACE']]
        key=a['REF NODE']
        require(kind=='NODE' and key in rp and len(ids)>=3 and not take_dofs.intersection(ids) and
                np.linalg.matrix_rank(xyz[ids]-xyz[ids[0]])>=2,'coupling')
        add(grips,key,ids)
        take_dofs.update(ids)
        require(take('KINEMATIC','',None)[1] in ([],[['1','6']]),'DOF')
    require(grips.keys()==rp.keys() and len(rp)>=2 and pairs,'connection coverage')
    take('END ASSEMBLY')
    defined={}
    while at('DISTRIBUTION TABLE'):
        a,r=take('DISTRIBUTION TABLE','NAME',1)
        require(r==[['COORD3D','COORD3D']],'direction table')
        add(defined,name(a['NAME']),True)
    require(defined.keys()==tables,'table resolution')
    mats={}
    while at('MATERIAL'):
        add(mats,name(take('MATERIAL','NAME')[0]['NAME']),material(take))
    masses=[]
    points=[]
    for owner,part in inst.items():
        _,els,groups,sections,nsm=parts[part]
        for group,(kind,ids) in groups.items():
            layers=sections[group]
            require(all(mats[m][1]=='ISO' if kind=='B31' else True for _,m in layers),'beam elasticity')
            rho=sum(q*mats[m][0] for q,m in layers)
            measures=[measure(xyz[[index[owner,n] for n in els[e]]]) for e in ids]
            total=sum(v for v,_ in measures)
            for v,p in measures:
                points.append(p)
                masses.append(v*(rho+nsm.get(group,0)/total))
    mass=float(sum(masses))
    cg=np.average(points,axis=0,weights=masses)
    fixed,kind=take('BOUNDARY','',1)[1][0]
    require(fixed in rp and kind=='ENCASTRE','one fixed RP required')
    seen=set()
    todo=grips[fixed].copy()
    while todo:
        i=todo.pop()
        if i in seen:continue
        seen.add(i)
        todo.extend(graph[i]-seen)
    require(len(seen)==len(xyz),'unattached components')
    steps=[]
    net=[]
    for _ in range(2):
        steps.append(name(take('STEP','NAME')[0]['NAME']))
        inc,total=take('STATIC','',1)[1][0]
        require(.1<=num(inc)<=1 and num(total)==1,'time')
        a,r=take('DLOAD','OP',1)
        load,mag,*d=r[0]
        vec=vector(d)
        require(a['OP']=='NEW' and load=='GRAV' and abs(np.linalg.norm(vec)-1)<1e-6,'gravity')
        net.append((mass*num(mag,1,1e5)*vec).tolist())
        require(take('OUTPUT','FIELD')[0]=={'FIELD':''} and take('NODE OUTPUT','',1)[1]==[['U','RF','UR','RM']],'fields')
        if at('ELEMENT OUTPUT'):
            require(take('ELEMENT OUTPUT','DIRECTIONS',1)==({'DIRECTIONS':'YES'},[['S']]),'stress')
        take('END STEP')
    a,_=take('STEP','NAME PERTURBATION')
    steps.append(name(a['NAME']))
    require(len(set(steps))==3 and not a['PERTURBATION'],'steps')
    require(take('FREQUENCY','EIGENSOLVER',1)==({'EIGENSOLVER':'LANCZOS'},[['20']]),'modes')
    require(take('OUTPUT','FIELD')[0]=={'FIELD':''} and take('NODE OUTPUT','',1)[1]==[['U']],'mode fields')
    take('END STEP')
    require(end(),'extra records')
    view['series']=dict(space=True,steps=steps,mass=mass,position=cg.tolist(),fixed=grips[fixed],
                        pairs=pairs,rp=next(k for k in rp if k!=fixed))
    return order,net,'/'.join(steps)
