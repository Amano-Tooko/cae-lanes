"""Independent planar perimeter sensitivity audit. No edits to any mesh."""
from collections import Counter, defaultdict
import numpy as np
from sol101 import require
from rebuild29 import transfer


def on_drawing(points,cells,edges):
    """For diagnosis only, project perimeter samples to their drawing segments.

    Determine side membership by whole boundary segments. At a transition
    require a shared endpoint. Do not treat a successful projection as approval.
    """
    lines=np.asarray(edges,float)
    require(lines.ndim==3 and lines.shape[1:]==(2,3) and np.isfinite(lines).all(),'straight edges only')
    count=Counter(tuple(sorted(pair)) for ns in cells.values() for pair in zip(ns,ns[1:]+ns[:1]))
    require(count and max(count.values())<=2,'nonmanifold')
    a=lines[:,0]
    u=lines[:,1]-a
    dd=np.sum(u*u,axis=1)
    require(min(dd)>0,'zero length edge')
    targets={}
    lengths={}
    used=defaultdict(list)
    for i,j in count:
        if count[i,j]!=1:continue
        for n in (i,j):
            if n in targets:continue
            f=np.clip(np.sum((points[n]-a)*u,axis=1)/dd,0,1)
            targets[n]=a+f[:,None]*u
            lengths[n]=np.linalg.norm(points[n]-targets[n],axis=1)
        scores=np.maximum(lengths[i],lengths[j])
        e=int(np.argmin(scores))
        require(np.count_nonzero(scores==scores[e])==1,'ambiguous rim')
        for n in (i,j):used[n].append(e)
    require({e for row in used.values() for e in row}==set(range(len(lines))),'missing rim edge')
    result=dict(points)
    for n,row in used.items():
        require(len(row)==2,'open rim')
        i,j=row
        if i==j:result[n]=targets[n][i]
        else:
            common=set(map(tuple,lines[i]))&set(map(tuple,lines[j]))
            require(len(common)==1,'disconnected rim')
            result[n]=np.array(next(iter(common)))
    return {e:[result[n] for n in ns] for e,ns in cells.items()},max(float(np.linalg.norm(points[n]-result[n])) for n in used)


def rim_sensitivity(old,new,edges,axes,normal):
    before,d0=on_drawing(*old,edges)
    after,d1=on_drawing(*new,edges)
    labels,flags=transfer(before,after,axes,normal)
    return labels,flags,d0,d1
