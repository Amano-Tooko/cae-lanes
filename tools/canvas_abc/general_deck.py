"""Only emit normalized geometry, never pass through user keywords or names."""
import numpy as np
from general_constraints import select,components,selected,rp_key
from general_geometry import key
from general_join import match
from sol101 import require


def line(*items):
    return ', '.join(format(float(x),'.14g') if isinstance(x,(np.floating,float)) else str(x) for x in items)


def ranges(values):
    first=prev=values[0]
    for i in values[1:]:
        if i!=prev+1:
            yield first,prev
            first=i
        prev=i
    yield first,prev


def generate(bodies,rows,steps,marker,info=None):
    deck=['*Heading','Assembly '+marker]
    add=deck.append
    if info:add('** Step settings '+key(info))
    materials=[]
    order={}
    for name,b in bodies.items():
        order[name]=b.nodes
        add('*Part,name='+name)
        add('*Node,nset=EVERY')
        for n,x in b.X.items():
            add(line(n,*x))
        groups={}
        for e,(t,*ids) in b.elements.items():
            p=b.prop[e]
            k=(t,tuple(p[a] for a in ('E','nu','b','h','t')),*p['direction'],p.get('offset',0),p.get('density'))
            groups.setdefault(k,[]).append(e)
        require(len(groups)<=100,'property count')
        for k,items in groups.items():
            t,(E,nu,width,height,thick),*direction=k
            rho=direction.pop()
            offset=direction.pop()
            idx=str(len(materials)+1)
            materials.append(['*Material,name=M'+idx,'*Elastic',line(E,nu)])
            if rho:materials[-1].extend(['*Density',line(rho*1e-12)])
            add('*Element,type='+t+',elset=G'+idx)
            for e in items:
                add(line(e,*b.elements[e][1:]))
            attr=',elset=G'+idx+',material=M'+idx
            if t=='B31':
                add('*Beam Section,section=RECT'+attr)
                add(line(width,height))
                add(line(*(b.R@direction)))
            elif t.startswith('S'):
                add('*Shell Section'+attr+(',offset='+line(offset) if offset else ''))
                add(line(thick,5))
            else:
                add('*Solid Section'+attr)
                add(',')
        add('*End Part')
    add('*Assembly,name=BUILD')
    for name in bodies:
        add('*Instance,name='+name+',part='+name)
        add('*End Instance')
    rps={}
    for i,c in enumerate(rows):
        if c['active'] and c['type']=='couple':
            if rp_key(c) in rps:continue
            rps[rp_key(c)]='R'+str(i)
            add('*Node,nset=R'+str(i))
            add(line(100000+i,*c['rp']))
    links=[]
    contact=[]
    steps_data=[dict(bc=[],force=[],pressure=[],net=np.zeros(3)) for _ in range(steps)]
    def nodes(b,k,label):
        add('*Nset,nset='+label+',instance='+b.name)
        for n in sorted(b.ids(k)):
            add(str(n))
    def surface(b,k,label):
        add('*Surface,type=ELEMENT,name='+label)
        for e,j,_ in b.faces[k]:
            add(line(b.name+'.'+str(e),'S'+str(j)))
    for i,c in enumerate(rows):
        if not c['active']:
            continue
        t=c['type']
        a,k=select(bodies,c['a'])
        idx=str(i)
        label='BC'+idx
        if t in ('weld','pin'):
            b,l=select(bodies,c['b'])
            for node,terms in match(a,k,b,l):
                for dof in range(1,7 if t=='weld' else 4):
                    links.extend(['*Equation',str(len(terms)+1)])
                    data=[line(a.name+'.'+str(node),dof,1.)]+[line(b.name+'.'+str(n),dof,-w) for n,w in terms]
                    links.extend(', '.join(data[j:j+4]) for j in range(0,len(data),4))
            continue
        if t in ('tie','contact'):
            b,l=select(bodies,c['b'])
            surface(a,k,'A'+idx)
            surface(b,l,'B'+idx)
            if t=='tie':
                links.extend(['*Tie,name=JOIN'+idx+',type=NODE TO SURFACE,adjust=NO,position tolerance=0.00002',
                              'A'+idx+',B'+idx])
            else:
                contact.extend(['*Contact Pair,interaction=DRY,type=SURFACE TO SURFACE,small sliding','A'+idx+',B'+idx])
            continue
        if t=='couple':
            nodes(a,k,label)
            add('*Surface,type=NODE,name=S'+idx)
            add(label+',1.')
            links.extend(['*Coupling,constraint name=LINK'+idx+',ref node='+rps[rp_key(c)]+',surface=S'+idx,
                          '*Kinematic',*[line(u,v) for u,v in ranges(selected(c))]])
            continue
        if t.startswith('rp'):
            label=rps[rp_key(c)]
        elif t=='gravity':
            mass=a.mass(k)
            add('*Elset,elset='+label+',instance='+a.name)
            for e in sorted(a.es[k.removeprefix('EL_')]):add(str(e))
        elif t!='pressure':
            nodes(a,k,label)
        for si,step in enumerate(steps_data,1):
            if c['step'] not in (si,0):
                continue
            if t=='gravity':
                accel=np.zeros(3)
                for dof,value in components(a,c).items():accel[dof-1]=value
                mag=np.linalg.norm(accel)
                step['pressure'].append(line(label,'GRAV',mag,*(accel/mag)))
                step['net']+=mass*accel
            elif t=='pressure':
                for e,j,ids in a.faces[k]:
                    x=np.array([a.X[n] for n in ids])
                    area=np.linalg.norm(np.cross(x,np.roll(x,-1,axis=0)).sum(axis=0))/2
                    step['pressure'].append(line(a.name+'.'+str(e),'P'+str(j),c['value']))
                    step['net']-=area*a.normal((e,j,ids))*c['value']
            elif t=='fix':
                for n in sorted(a.ids(k)):
                    active=[d for d in selected(c) if d<=3 or n in a.rot]
                    for lo,hi in ranges(active):
                        step['bc'].append(line(a.name+'.'+str(n),lo,hi,0.))
            else:
                for dof,value in components(a,c).items():
                    if t in ('u','rpU','ur','rpUR'):
                        step['bc'].append(line(label,dof,dof,value))
                    else:
                        step['force'].append(line(label,dof,value/(1 if t.startswith('rp') else len(a.ids(k)))))
                        if dof<=3:step['net'][dof-1]+=value
    deck.extend(links)
    add('*End Assembly')
    for m in materials:
        deck.extend(m)
    if contact:
        deck.extend(['*Surface Interaction,name=DRY','*Surface Behavior,pressure-overclosure=HARD',*contact])
    for i,d in enumerate(steps_data,1):
        deck.extend(['*Step,name=S'+str(i)+marker,'*Static',line(1/(info[i-1]['increments'] if info else 4),1.)])
        for label,k in [('Boundary','bc'),('Cload','force'),('Dload','pressure')]:
            if d[k] or (i>1 and steps_data[i-2][k]):
                add('*'+label+',op=NEW')
                deck.extend(d[k])
        fields='U,RF,UR,RM' if rps or any(b.rot for b in bodies.values()) else 'U,RF'
        deck.extend(['*Output,field,frequency=1','*Node Output',fields,'*End Step'])
    return ('\n'.join(deck)+'\n').encode('ascii'),order,[d['net'].tolist() for d in steps_data]
