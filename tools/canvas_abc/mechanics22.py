"""Independent rigid-component screen and mass moments. mm, kg, N."""
import numpy as np
import deck28
from sol101 import require


def rigid_row(x, dof):
    a,b,c=x
    return np.array([[1,0,0,0,c,-b],[0,1,0,-c,0,a],[0,0,1,b,-a,0],
                     [0,0,0,1,0,0],[0,0,0,0,1,0],[0,0,0,0,0,1]],float)[dof-1]


def surface(p):
    if len(p)==3:
        return np.linalg.norm(np.cross(p[1]-p[0],p[2]-p[0]))/2, p.mean(axis=0)
    require(len(p)==4,'shell')
    # Bilinear surface mapping. This is an independent quadrature estimate for warped faces.
    r=np.array([-1,1,1,-1])
    s=np.array([-1,-1,1,1])
    a=0.
    first=np.zeros(3)
    for u in (-1/np.sqrt(3),1/np.sqrt(3)):
        for v in (-1/np.sqrt(3),1/np.sqrt(3)):
            da=np.linalg.norm(np.cross((r*(1+v*s))@p,(s*(1+u*r))@p))/16
            a+=da
            first+=da*((1+u*r)*(1+v*s))@p/4
    require(a>0,'zero area')
    return a,first/a


def evaluate(state,groups,steps):
    ms=state['meshes']
    d=state['draft']
    world={x['id']:deck28._world(x,ms[x['id']]) for x in d['items']}
    parent={(a,n):(a,n) for a,ns in world.items() for n in ns}
    def root(k):
        while parent[k]!=k:
            parent[k]=parent[parent[k]]
            k=parent[k]
        return k
    total=np.zeros(4)
    added=np.zeros(4)
    parts={}
    for x in d['items']:
        a=x['id']
        m=ms[a]
        cells={e:ids for e,*ids in m['elements']}
        extra=set(deck28.mass_ids(x,m)) if 'mass' in x else set()
        vol=np.zeros(4)
        body=np.zeros(4)
        seen=set()
        for reg,prop in zip(m['regions'],x['attrs']):
            for e in reg:
                require(e not in seen,'duplicate section')
                seen.add(e)
                ids=cells[e]
                for n in ids[1:]:
                    parent[root((a,n))]=root((a,ids[0]))
                p=np.array([world[a][i] for i in ids])
                if len(p)==2:
                    if 'box' in prop:
                        b,h,*t=prop['box']
                        require(len(t)==4 and len(set(t))==1,'unequal wall centroid unsupported')
                        area=b*h-(b-2*t[0])*(h-2*t[0])
                    else:
                        area=np.pi*prop['radius']**2
                    mass=area*np.linalg.norm(p[1]-p[0])*prop['density']
                    center=p.mean(axis=0)
                else:
                    area,center=surface(p)
                    layers=prop.get('plies',[prop])
                    # Mid-surface shell estimate; do not accept unbalanced first moments.
                    thickness=sum(l['thickness'] for l in layers)
                    z=-thickness/2
                    moment=0.
                    for l in layers:
                        t=l['thickness']
                        moment+=t*l['density']*(z+t/2)
                        z+=t
                    require(abs(moment)<1e-6,'offset mass not supported')
                    mass=area*sum(l['thickness']*l['density'] for l in layers)
                    if e in extra:vol+=area*thickness*np.r_[1.,center]
                require(mass>0,'mass')
                body+=mass*1e-9*np.r_[1.,center]
        require(seen==set(cells),'section coverage')
        if extra:
            require(vol[0]>0,'empty mass')
            vol*=x['mass']['kg']/vol[0]
        parts[a]=[float(body[0]),float(vol[0])]
        added+=vol
        total+=body+vol
    roots=sorted(set(map(root,parent)))
    require(0<len(roots)<=64,'rigid component budget')
    cols=6*len(roots)
    offsets={k:6*i for i,k in enumerate(roots)}
    equations=[]
    def constrain(k,xyz,dofs,other=None):
        for dof in dofs:
            row=np.zeros(cols)
            v=rigid_row(xyz,dof)
            for i,j in [(k,1),(other,-1)]:
                if i is not None:
                    pos=offsets[root(i)]
                    row[pos:pos+6]+=j*v
            equations.append(row)
    for a,dof,ids in groups:
        for i in ids:constrain((a,i),world[a][i],[dof])
    for tie in d['ties']:
        a,b=tie['master'][0],tie['slave'][0]
        masters={root((a,i)) for f in deck28.main_faces(tie,ms[a]) for i in ms[a]['mapping']['face'][f]}
        require(len(masters)==1,'ambiguous master component')
        for i in deck28._members(ms,tie['slave'],('edge',)):
            constrain((b,i),world[b][i],range(1,7),next(iter(masters)))
    patches=[]
    for c in d['couplings']:
        a=c['region'][0]
        ids=list(deck28.targets(c,ms,world))
        require(len({root((a,i)) for i in ids})==1,'split RP')
        patch=(a,ids[0])
        patches.append(patch)
        if 'control' in c:
            r=c['control']
            i,=deck28._members(ms,r,('point',))
            constrain(patch,c['rp'],c['dofs'],(r[0],i))
    for i,j in deck28.point_pairs(d['couplings']):
        constrain(patches[i-1],d['couplings'][i-1]['rp'],range(1,7),patches[j-1])
    rank=int(np.linalg.matrix_rank(np.array(equations))) if equations else 0
    def load(g):
        return [(total[0]*g).tolist(),np.cross(total[1:],g).tolist()]
    loads=[]
    for mag,*v in steps:
        length=float(np.linalg.norm(v))
        g=.001*mag*np.array(v)
        loads.append(dict(length=length,raw=load(g),unit=load(g/length)))
    return dict(rank=rank,columns=cols,parts=parts,structural=float(total[0]-added[0]),
                extra=float(added[0]),kg=float(total[0]),center=(total[1:]/total[0]).tolist(),loads=loads)
