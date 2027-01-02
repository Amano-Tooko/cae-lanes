"""SI-derived mm N MPa; references are instance and mesh scoped."""
from collections import defaultdict
import json
import math
import threading
import re
import numpy as np
from scipy.spatial.transform import Rotation
from general_import import step, read_inp
from assembly_mesh import SIDES
from sol101 import digest, require

POSE=[0,0,0,1,0,0,0,1,0,0,0,1]
DEFAULT=dict(E=200000,nu=0,t=1,b=2,h=2,direction=[0,0,1])


def key(v):
    return digest(json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode())


def number(x,lo=-1e6,hi=1e6):
    require(type(x) in (float,int) and lo<=x<=hi,'number outside range')
    return x


def unit(v):
    m=np.linalg.norm(v)
    require(m>1e-10,'zero direction')
    return v/m


def properties(m):
    require(set(m)-{'offset','density'}==DEFAULT.keys(),'property schema')
    if 'density' in m:number(m['density'],1e-6,1e6)
    number(m.get('offset',0),-.5,.5)
    number(m['E'],.001,1e8)
    number(m['nu'],-.95,.499)
    for k in ('t','b','h'):
        number(m[k],.001,1e4)
    require(len(m['direction'])==3,'orientation')
    return unit(np.array([number(x) for x in m['direction']]))


class Catalog:
    def __init__(self,root):
        self.root=root.resolve(strict=True)
        self.files={}
        self.sources={}
        self.cache={}
        self.lock=threading.Lock()
        self.entries=[]
        self.errors=[]
        self.decks={}
        self.orbits={}
        for f in sorted(self.root.iterdir()):
            if f.suffix.lower() not in ('.stp','.step','.inp','.orbit'):
                continue
            try:
                require(f.is_file() and not f.is_symlink() and f.resolve().parent==self.root and
                        0<f.stat().st_size<=8000000,'regular local file <=8 MB')
                raw=f.read_bytes()
                ident=digest(f.name.encode()+raw)
                if f.suffix.lower()=='.orbit':
                    from orbit_geometry import generate
                    from general_survey import report
                    require(len(raw)<1024,'geometry limit')
                    import json as codec
                    self.decks[ident]=(f,report(generate(raw)))
                    self.orbits[ident]=codec.loads(raw)
                    self.files[f]=digest(raw)
                    continue
                solid=f.suffix.lower()!='.inp'
                if not solid and re.search(rb'(?im)^\s*\*(?:BEAM SECTION|SHELL SECTION|TIE|STEP|MATERIAL)\s*(?:,|$)',raw):
                    from general_survey import report
                    data=report(raw)
                    self.decks[ident]=(f,data)
                    self.files[f]=digest(raw)
                    continue
                parts,instances=({'SOLID':None},{}) if solid else read_inp(raw)
                if not instances:
                    instances={n:dict(part=n,pose=POSE,ns={},es={}) for n in parts}
                items=[]
                for name,inst in instances.items():
                    p=parts[inst['part']]
                    uid=key([ident,name])
                    self.sources[uid]=(f,inst,p)
                    items.append(dict(source=uid,name=name,part=inst['part'],pose=inst['pose'],solid=solid))
                self.files[f]=digest(raw)
                self.entries.append(dict(name=f.name,items=items))
            except (ValueError,KeyError,IndexError,TypeError,OSError,OverflowError) as exc:
                self.errors.append(f.name+' · '+str(exc)[:100])
        self.identity=key([self.entries,list(self.decks)]) if self.decks else key(self.entries)

    def describe(self,d):
        require(set(d)=={'id','source','pose','seed','scale','props','overrides'} and
                re.fullmatch('I[1-9][0-9]{0,5}',d['id']),'instance schema')
        f,inst,p=self.sources[d['source']]
        require(not f.is_symlink() and f.resolve().parent==self.root and f.stat().st_size<=8000000,'source changed')
        raw=f.read_bytes()
        require(digest(raw)==self.files[f],'source changed')
        if p is None:
            size=number(d['seed'],.1,10000)
            require(d['scale']==1,'STEP already in mm')
            with self.lock:
                k=(d['source'],size)
                if k not in self.cache:
                    if len(self.cache)>=10:
                        self.cache.pop(next(iter(self.cache)))
                    self.cache[k]=step(raw,size)
                p=self.cache[k]
        else:
            require(d['seed']==0 and d['scale'] in (1,25.4,1000),'INP is mesh only')
        return Body(d,p,inst)


class Body:
    def __init__(self,d,p,inst):
        self.name=d['id']
        self.d=d
        self.nodes=list(p['nodes'])
        self.elements=p['elements']
        require(0<len(self.nodes)<=50000 and 0<len(self.elements)<=60000,'part limit: 50000 nodes / 60000 elements')
        require(len(d['pose'])==12,'pose')
        pose=np.array([number(v) for v in d['pose']],float)
        self.R=R=pose[3:].reshape(3,3)
        require(np.allclose(R.T@R,np.eye(3),rtol=0,atol=1e-8) and np.linalg.det(R)>0,'rotation')
        self.X={i:pose[:3]+R@np.array(pt)*d['scale'] for i,pt in p['nodes'].items()}
        require(np.max(np.abs(list(self.X.values())))<=1e6,'coordinate')
        self.ref=key([d['source'],d['scale'],d['seed'],d['pose'],p])
        self.ns={'ALL':set(self.nodes)}
        self.es={'ALL':set(self.elements)}
        for typ,out in [('ns',self.ns),('es',self.es)]:
            for source in (p,inst):
                for k,ids in source[typ].items():
                    require(set(ids) and set(ids)<=out['ALL'],'invalid set '+k)
                    name='SET_'+k
                    require(name not in out,'ambiguous set '+k)
                    out[name]=set(ids)
        for k,ids in self.es.items():
            if k!='ALL':
                require('EL_'+k not in self.ns,'set')
                self.ns['EL_'+k]={i for e in ids for i in self.elements[e][1:]}
        self.prop={e:d['props'] for e in self.elements}
        properties(d['props'])
        used=set()
        for k,m in d['overrides'].items():
            properties(m)
            require(not used.intersection(self.es[k]),'overlapping section assignments')
            used.update(self.es[k])
            for e in self.es[k]:
                self.prop[e]=m
        self.rot=set()
        self.bad=[]
        self.quality={}
        seen={}
        touched=set()
        for e,(t,*ids) in self.elements.items():
            require(len(ids)==len(set(ids)),'duplicate node')
            touched.update(ids)
            a=np.array([self.X[n] for n in ids])
            if t.startswith('C3D'):
                if t=='C3D4':
                    v=(a[1:]-a[0])
                    value=np.linalg.det(v)/np.max(np.linalg.norm(a[:,None]-a,axis=2))**3
                else:
                    values=[]
                    for off,i,j,k in [(0,1,3,4),(1,2,0,5),(2,3,1,6),(3,0,2,7),
                                      (4,7,5,0),(5,4,6,1),(6,5,7,2),(7,6,4,3)]:
                        values.append(np.linalg.det([unit(a[n]-a[off]) for n in (i,j,k)]))
                    value=min(values)
            else:
                self.rot.update(ids)
                axis=R@properties(self.prop[e])
                if t=='B31':
                    value=np.linalg.norm(a[1]-a[0])
                    require(np.linalg.norm(np.cross(unit(a[1]-a[0]),axis))>1e-5,'beam direction parallel')
                else:
                    normal=unit(np.cross(a[1]-a[0],a[2]-a[0]))
                    value=min(np.cross(unit(a[(i+1)%len(a)]-a[i]),unit(a[i-1]-a[i]))@normal for i in range(len(a)))
            limit={'C3D4':.002,'B31':.001}.get(t,.1)
            stats=self.quality.setdefault(t,dict(count=0,minimum=1e30,limit=limit))
            stats['count']+=1
            stats['minimum']=min(float(value),stats['minimum'])
            if value<limit:
                self.bad.append(e)
            for side,indices in enumerate(SIDES[t],1):
                face=[ids[i] for i in indices]
                tag=tuple(sorted(face))
                if tag in seen:
                    require(seen[tag] and t.startswith('C3D'),'nonmanifold')
                    seen[tag]=None
                else:
                    seen[tag]=(e,side,face)
        require(touched==set(self.nodes),'unused nodes')
        self.faces={}
        self.links={}
        groups=defaultdict(list)
        for item in seen.values():
            if not item:
                continue
            e,side,ids=item
            k='E%d.S%d'%(e,side)
            self.ns[k]=set(ids)
            self.faces[k]=[item]
            self.links[k]=k
            if len(ids)>=3 and (len(seen)<5000 or self.elements[e][0].startswith('C3D')):
                n=self.normal(item)
                group=tuple(np.round([*n,n@self.X[ids[0]]],6))
                groups[group].append(item)
        for ix,(g,items) in enumerate(groups.items()):
            n=np.array(g[:3])
            axis=int(np.argmax(abs(n)))
            keyname='PLANE%d'%(ix+1)
            if abs(n[axis])==1:
                keyname='XYZ'[axis]+('+' if n[axis]>0 else '-')
                if keyname in self.ns:
                    keyname+='_'+str(ix+1)
            self.ns[keyname]={i for _,_,ids in items for i in ids}
            self.faces[keyname]=items
            for e,j,_ in items:
                self.links['E%d.S%d'%(e,j)]=keyname
        for name in p['faces']:
            name='SET_'+name
            self.faces[name]=[a for a in seen.values() if a and set(a[2])<=self.ns[name]]
        self.cylinders=['SET_'+n for n,v in p['faces'].items() if v=='Cylinder']

    def mass(self,k):
        """tonnes, with user density in kg/m³. No nodal or nonstructural mass."""
        region='ALL' if k=='ALL' else k.removeprefix('EL_')
        require(k=='ALL' or (k.startswith('EL_SET_') and region in self.es),
                'gravity requires an instance or element set')
        total=0.
        for e in self.es[region]:
            p=self.prop[e]
            require('density' in p,'gravity requires density in kg/m³')
            t,*ids=self.elements[e]
            x=np.array([self.X[n] for n in ids])
            if t=='B31':
                volume=np.linalg.norm(x[1]-x[0])*p['b']*p['h']
            elif t in ('S3','S4R'):
                normal=self.normal((e,1,ids))
                require(max(abs((x-x[0])@normal))<1e-6,'warped shell gravity unsupported')
                volume=p['t']*np.linalg.norm(np.cross(x,np.roll(x,-1,axis=0)).sum(axis=0))/2
            elif t=='C3D4':
                volume=np.linalg.det(x[1:]-x[0])/6
            else:
                require(t=='C3D8','gravity element')
                signs=np.array([[-1,-1,-1],[1,-1,-1],[1,1,-1],[-1,1,-1],
                                [-1,-1,1],[1,-1,1],[1,1,1],[-1,1,1]],float)
                volume=0.
                for point in signs/np.sqrt(3):
                    factors=1+signs*point
                    grad=signs*np.roll(factors,1,1)*np.roll(factors,2,1)/8
                    jac=np.linalg.det(x.T@grad)
                    require(jac>0,'invalid gravity Jacobian')
                    volume+=jac
            total+=p['density']*1e-12*volume
        require(total>0,'gravity mass')
        return total

    def normal(self,item):
        e,_,ids=item
        a,b,c=[self.X[i] for i in ids[:3]]
        n=unit(np.cross(b-a,c-a))
        t,*allnodes=self.elements[e]
        if t.startswith('C3D') and n@(a-np.mean([self.X[i] for i in allnodes],axis=0))<0:
            n=-n
        return n

    def center(self,k):
        return np.mean([self.X[n] for n in self.ids(k)],axis=0)

    def ids(self,k):
        if re.fullmatch('N[0-9]+',k):
            i=int(k[1:])
            require(i in self.X,'node')
            return {i}
        require(k in self.ns,'region')
        return self.ns[k]

    def axis(self,k,cylinder=False):
        require(k in self.faces and self.faces[k],'face')
        normals=np.array([self.normal(item) for item in self.faces[k]])
        if not cylinder:
            require(np.max(np.abs(normals-normals[0]))<1e-5,'planar faces only')
            area=0.
            moment=np.zeros(3)
            for _,_,ids in self.faces[k]:
                x=[self.X[i] for i in ids]
                for a,b in zip(x[1:],x[2:]):
                    weight=np.linalg.norm(np.cross(a-x[0],b-x[0]))
                    area+=weight
                    moment+=weight*(x[0]+a+b)/3
            require(area>0,'planar area')
            return moment/area,normals[0]
        require(k in self.cylinders,'select cylindrical STEP surface')
        _,_,vt=np.linalg.svd(normals,full_matrices=False)
        e,f,u=vt
        pts=np.array([self.X[i] for i in self.ids(k)])
        x,y=pts@e,pts@f
        a,b,c=np.linalg.lstsq(np.stack([2*x,2*y,np.ones(len(x))],axis=1),x*x+y*y,rcond=None)[0]
        radius=np.hypot(x-a,y-b)
        require(np.ptp(radius)<.02*radius.mean(),'uncertain cylindrical fit')
        return a*e+b*f+u*np.mean(pts@u),u

    def view(self):
        index={n:i for i,n in enumerate(self.nodes)}
        faces=[[e,j,[index[n] for n in ns]] for k,f in self.faces.items() if k in self.links for e,j,ns in f]
        return dict(name=self.name,part=self.name,labels=self.nodes,xyz=np.array(list(self.X.values())).tolist(),
                    faces=faces,links=self.links,bad=self.bad,quality=self.quality,ref=self.ref,
                    groups={k:sorted(v) for k,v in self.ns.items() if k not in self.links and k!='ALL'},
                    rotations=sorted(self.rot),
                    sectionTypes={k:sorted({self.elements[e][0] for e in v}) for k,v in self.es.items()},
                    sectionElements={k:sorted(v) for k,v in self.es.items() if k!='ALL'},
                    surfaceKeys=[k for k,v in self.faces.items() if v and all(
                        self.elements[e][0].startswith('C3D') for e,_,_ in v)],
                    regions=[k for k in self.ns if k not in self.links],sections=list(self.es),axes=self.cylinders)


def position(a,ka,b,kb,offset,coaxial):
    require(a!=b and type(coaxial)==bool,'different instances required')
    ca,na=a.axis(ka,coaxial)
    cb,nb=b.axis(kb,coaxial)
    target=na if coaxial and na@nb>=0 else -na
    v=np.cross(nb,target)
    if np.linalg.norm(v)<1e-9:
        R=np.eye(3) if nb@target>0 else Rotation.from_rotvec(
            np.pi*unit(np.cross(nb,np.eye(3)[np.argmin(abs(nb))]))).as_matrix()
    else:
        R=Rotation.from_rotvec(math.acos(np.clip(nb@target,-1,1))*unit(v)).as_matrix()
    t=ca+number(offset)*na+R@(np.array(b.d['pose'][:3])-cb)
    return [*t,*(R@b.R).flatten()]
