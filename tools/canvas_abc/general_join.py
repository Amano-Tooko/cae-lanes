"""Small-displacement MPC for beam/shell nodes matched to shell edges and faces."""
import numpy as np
from sol101 import require


def weights(p,x):
    # 2-node edge, 3-node triangle, or bilinear quadrilateral in global coordinates
    if len(x)==2:
        t=np.linalg.lstsq((x[1]-x[0])[:,None],p-x[0],rcond=None)[0][0]
        return np.array([1-t,t])
    if len(x)==3:
        a,b=np.linalg.lstsq((x[1:]-x[0]).T,p-x[0],rcond=None)[0]
        return np.array([1-a-b,a,b])
    a=b=0.
    u=np.array([-1,1,1,-1])
    v=np.array([-1,-1,1,1])
    for _ in range(12):
        w=(1+a*u)*(1+b*v)/4
        if np.linalg.norm(w@x-p)<1e-9:break
        J=np.stack([u*(1+b*v),v*(1+a*u)])@x/4
        da,db=np.linalg.lstsq(J.T,p-w@x,rcond=None)[0]
        a+=da
        b+=db
        if max(abs(a),abs(b))>10:break
    return w


def match(a,ka,b,kb):
    nodes=sorted(a.ids(ka))
    ids=sorted(b.ids(kb))
    require(a!=b and set(nodes)<=a.rot and set(ids)<=b.rot,'beam/shell regions on different instances')
    faces=[ns for _,_,ns in b.faces.get(kb,[]) if len(ns)>2]
    if not faces and len(ids)==2:
        require(any(t.startswith('S') and any({ns[i-1],ns[i]}==set(ids) for i in range(len(ns)))
                    for t,*ns in b.elements.values()),'not a shell edge')
        faces=[ids]
    require(len(nodes)*len(ids)<500000,'select smaller connection regions')
    dst=np.array([b.X[j] for j in ids])
    pairs=[]
    for i in nodes:
        p=a.X[i]
        same=np.flatnonzero(np.linalg.norm(dst-p,axis=1)<1e-7)
        require(len(same)<=1,'ambiguous coincident nodes')
        if len(same):
            pairs.append((i,[(ids[same[0]],1.)]))
            continue
        options=[]
        for ns in faces:
            x=np.array([b.X[j] for j in ns])
            w=weights(p,x)
            if min(w)>=-1e-9 and np.linalg.norm(w@x-p)<1e-7:
                terms=sorted((j,round(float(c),11)) for j,c in zip(ns,w) if abs(c)>1e-10)
                if terms not in options:options.append(terms)
        require(len(options)==1,'no unique projection on selected face/edge')
        pairs.append((i,options[0]))
    return pairs
