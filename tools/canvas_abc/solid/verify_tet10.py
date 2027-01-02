"""Independent public patch check. Reconstruct quadratic polynomials from the ten coordinates."""
from pathlib import Path
import json
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

qa=Path(__file__).resolve().parents[3]/'build/tet-qa'


def check(r,load):
    x,t,u=(np.array(r[k]) for k in ('X','T','U'))
    assert t.shape[1]==10 and r['element']=='TET10'
    origin=x.min(0)
    x=x-origin
    assert np.allclose(x.max(0),[60,20,10])
    assert np.allclose(np.array(r['momentOrigin'])-origin,[0,10,5])
    count=len(t)
    corners=x[t[:,:4]]
    volume=np.linalg.det(corners[:,1:]-corners[:,0,None])/6
    assert volume.min()>0 and abs(volume.sum()-12000)<1e-6
    # Monomials in a shifted Cartesian frame, no barycentric gradients from JS.
    q=x[t]-x[t[:,0],None]
    a,b,c=q.transpose(2,0,1)
    inv=np.linalg.inv(np.stack([np.ones_like(a),a,b,c,a*a,b*b,c*c,a*b,b*c,c*a],axis=-1))
    co=np.full((4,4),.1381966011250105)
    np.fill_diagonal(co,.5854101966249685)
    xyz=co@q[:,:4]
    C=np.diag([2,2,2,1,1,1])*200000/2.6
    C[:3,:3]+=200000*.30/(1.3*.4)
    ke=np.zeros((count,30,30))
    stress=[]
    for a,b,c in xyz.transpose(1,2,0):
        o=np.zeros_like(a)
        e=np.ones_like(a)
        deriv=np.stack([[o,e,o,o,2*a,o,o,b,o,c],[o,o,e,o,o,2*b,o,a,c,o],
                        [o,o,o,e,o,o,2*c,o,b,a]]).transpose(2,0,1)
        dx,dy,dz=(deriv@inv).transpose(1,0,2)
        B=np.zeros((count,6,30))
        B[:,0,0::3],B[:,1,1::3],B[:,2,2::3]=dx,dy,dz
        B[:,3,0::3],B[:,3,1::3]=dy,dx
        B[:,4,0::3],B[:,4,2::3]=dz,dx
        B[:,5,1::3],B[:,5,2::3]=dz,dy
        ke+=(B.transpose(0,2,1)@C@B)*volume[:,None,None]/4
        stress.append((C@B@u[t].reshape(count,30,1))[:,:,0])
    ip=np.stack(stress,axis=1).reshape(-1,6)
    ds=abs(ip-np.array(r['S'])).max()
    assert ds<1e-7
    dof=(t[:,:,None]*3+np.arange(3)).reshape(count,30)
    K=coo_matrix((ke.ravel(),(dof.repeat(30,axis=1).ravel(),np.tile(dof,(1,30)).ravel())),
                 shape=(x.size,x.size)).tocsr()
    weights=np.zeros(len(x))
    for row in t:
        face=row[x[row,0]==60]
        if len(face)==6:
            a,b,c=x[face[:3]]
            weights[face[3:]]+=np.linalg.norm(np.cross(b-a,c-a))/6
    assert abs(weights.sum()-200)<1e-8
    F=np.zeros_like(x)
    F[:,2]=weights*load/200
    keep=np.repeat(x[:,0]>0,3)
    ref=np.zeros(x.size)
    ref[keep]=spsolve(K[keep][:,keep],F.ravel()[keep])
    du=abs(ref-u.ravel()).max()
    R=(K@ref).reshape(-1,3)-F
    M=np.cross(x-[0,10,5],R).sum(0)
    tip=weights@u[:,2]/200
    assert du<1e-9 and abs(R-np.array(r['R'])).max()<1e-6
    assert abs(M-[0,60*load,0]).max()<1e-5 and abs(M-r['reactionMoment']).max()<1e-5
    assert abs(tip-r['probes'][0][2])<1e-10 and abs(r['energy']-.5*load*tip)<1e-7
    print(load,r['level'],len(x),tip,'max |du| mm',du,'max |dS| MPa',ds)
    return tip


def read(p):
    return json.loads(p.read_bytes())


if __name__=='__main__':
    for locale in ('zh','en'):
        for name,load in [('half',-50),('full',-100)]:
            d=read(qa/f'{locale}-{name}.json')
            assert d['schema']=='cae-mechanics-2' and d['assessment']['ok']
            tips=[check(r,load) for r in d['levels']]
            assert len(tips)==3 and max(abs(np.diff(tips)/tips[1:]))<=.02
    print('INDEPENDENT_TET10_OK')
    if len(sys.argv)>1:
        folder=Path(sys.argv[1])
        h=read(folder/'hexa.json')['bending']
        assert h[-1]['cells']==[24,8,4]
        q2=h[-1]['probe'][2]
        assert abs(h[-2]['probe'][2]/q2-1)<.001
        assert abs(tips[-1]/q2-1)<=.01
        for tip,row in zip(tips,read(folder/'reference.json')['bending']['rows'],strict=True):
            assert abs(tip-row['quadratic']['probe'][2])<1e-9
        print('Q2',q2,'TET4 relative difference',abs(read(qa/'node.json')['TET4']/q2-1),
              'TET10 relative difference',abs(tips[-1]/q2-1))
