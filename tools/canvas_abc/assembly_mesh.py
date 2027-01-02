"""Self-contained CAE decks only. Visualization has no execution authority."""
import json
from math import radians, cos, sin
import numpy as np
from assembly_inventory import blocks, inspect
from sol101 import require

# Local faces ordered outward, preserving the solver's face index.
SIDES={'C3D8':[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],
       'C3D4':[(0,2,1),(0,1,3),(1,2,3),(2,0,3)],
       'S4R':[(0,1,2,3)],'S3':[(0,1,2)],'B31':[(0,1)]}


def transform(points,rows):
    x=np.array(points,float)
    require(x.ndim==2 and x.shape[1]==3 and len(rows)<=2,'placement')
    if rows and len(rows[0])==3:
        x+=np.array(rows[0],float)
        rows=rows[1:]
    if rows:
        require(len(rows)==1 and len(rows[0])==7,'rotation')
        v=np.array(rows[0],float)
        a=v[:3]
        axis=v[3:6]-a
        require(np.linalg.norm(axis)>0,'axis')
        axis/=np.linalg.norm(axis)
        t=radians(v[6])
        x-=a
        x=a+x*cos(t)+np.cross(axis,x)*sin(t)+np.outer(x@axis,axis)*(1-cos(t))
    require(np.isfinite(x).all(),'coordinate')
    return x


def mesh(data):
    info=inspect(data)
    parts={}
    info['elementSets']=[]
    info['definitions']=[]
    seen=set()
    part=None
    for k,a,rows in blocks(data.decode('latin1')):
        if k=='INSTANCE':
            require(a['NAME'] not in seen,'duplicate instance')
            seen.add(a['NAME'])
        if k=='ELSET':
            info['elementSets'].append(dict(scope=part or a.get('INSTANCE',''),name=a['ELSET'],rows=len(rows)))
        if k in ('MATERIAL','DENSITY','ELASTIC','BOUNDARY','CLOAD','DLOAD','STEP','FREQUENCY'):
            info['definitions'].append(dict(keyword=k,options=a,values=rows))
        if k=='ELEMENT' and not part:
            raise ValueError('Assembly-only elements unsupported')
        if k=='PART':
            part=a['NAME']
            require(part not in parts,'duplicate')
            nodes,elems={},{}
            parts[part]=(nodes,elems)
        elif k=='END PART':
            part=None
        elif part and k in ('NODE','ELEMENT'):
            for row in rows:
                i=int(row[0])
                group=nodes if k=='NODE' else elems
                require(i not in group,'duplicate label')
                if k=='NODE':
                    require(len(row)==4,'xyz')
                    nodes[i]=list(map(float,row[1:]))
                else:
                    typ=a['TYPE']
                    require(typ in SIDES,'unsupported element '+typ)
                    require(len(row)==2+max(max(face) for face in SIDES[typ]),'connectivity')
                    elems[i]=(typ,list(map(int,row[1:])))
    objects=[]
    for label,inst in info['instances'].items():
        nodes,elems=parts[inst['part']]
        xyz=transform(list(nodes.values()),inst['transform'])
        ids={n:i for i,n in enumerate(nodes)}
        faces={}
        for e,(typ,conn) in elems.items():
            for j,face in enumerate(SIDES[typ],1):
                v=[ids[conn[k]] for k in face]
                key=tuple(sorted(v))
                require(len(set(v))==len(v),'collapsed')
                if key in faces:
                    require(faces[key] and typ.startswith('C3D'),'nonmanifold')
                    faces[key]=None
                    continue
                if len(v)>2:
                    t=xyz[v]
                    normal=np.cross(t[1]-t[0],t[2]-t[0])
                    require(np.linalg.norm(normal)>1e-12,'zero area')
                    if typ.startswith('C3D'):
                        require(normal@(t.mean(0)-xyz[[ids[n] for n in conn]].mean(0))>0,'inverted')
                faces[key]=[e,j,v]
        objects.append(dict(name=label,part=inst['part'],xyz=xyz.tolist(),labels=list(nodes),
                            faces=[row for row in faces.values() if row]))
    require(objects,'no part instances')
    return dict(revision=info['revision'],objects=objects,info=info)


def validate(model,selection,expected):
    require(type(selection) is list and len(selection)==2 and all(isinstance(x,str) for x in selection),'scope')
    require(len(set(selection))==2 and set(selection)==set(expected),'face pair')
    require(not model['info']['overlap'] and not model['info']['issues'],'constraint conflict')
    require(not set(selection).intersection(model['info'].get('supports',[])),'overlap')
    xyz=[]
    for ref in selection:
        inst,e,s=ref.split('.')
        obj=next(x for x in model['objects'] if x['name']==inst)
        face=next(v for n,j,v in obj['faces'] if n==int(e) and s=='S'+str(j))
        xyz.append(np.array(obj['xyz'])[face])
    a,b=xyz
    normal=lambda x:np.cross(x[1]-x[0],x[2]-x[0])
    require(normal(a)@normal(b)<0 and all(np.min(np.linalg.norm(b-x,axis=1))<1e-8 for x in a),'orientation')
