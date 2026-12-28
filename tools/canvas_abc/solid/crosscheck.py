"""Re-run the offline X-end traction patch on exactly the exported tetrahedra with CCX."""
import argparse
import json
from pathlib import Path
import uuid

import numpy as np

import volume as v


def compare(source):
    data=json.loads(source.read_bytes())
    req=data['params']
    v.validate(req)
    v.need(data['schema']=='cae-volume-1' and data['source']=='wasm' and
           [q['level'] for q in data['levels']]==list(v.LEVELS),'需要导出的完整本机场。')
    V=np.asarray(req['v']).reshape(-1,3)
    B=np.asarray(req['t']).reshape(-1,3)
    for key,x in [('fix',V[:,0].min()),('load',V[:,0].max())]:
        v.need(np.all(V[B[req[key]],0]==x),'本对照仅限 X 两端面。')
    root=v.ROOT/'build/abc/solid'/uuid.uuid4().hex
    root.mkdir(parents=True)
    results=[]
    for index,r in enumerate(data['levels']):
        dest=root/str(index)
        dest.mkdir()
        X=np.asarray(r['X'],float)
        T=np.asarray(r['T'])
        v.need(X.ndim==2 and X.shape[1]==3 and len(X)<=1750 and np.isfinite(X).all() and
               T.ndim==2 and T.shape[1]==4 and len(T)<20000 and T.dtype.kind=='i' and
               np.min(T)>=0 and np.max(T)<len(X),'请核对导出网格。')
        vols,G,_=v.geometry(X,T,req['volume'])
        hold=np.where(X[:,0]==V[:,0].min())[0]
        # In a nondegenerate tetrahedron at most three vertices lie in a supporting plane.
        mask=X[T,0]==V[:,0].max()
        tri=T[mask.sum(axis=1)==3]
        surface=tri[X[tri,0]==V[:,0].max()].reshape(-1,3)
        a,b,c=X[surface].transpose(1,0,2)
        areas=v.norm(np.cross(b-a,c-a))/2
        assert abs(areas.sum()/r['area']-1)<1e-7
        w=np.zeros(len(X))
        np.add.at(w,surface,(areas/areas.sum()/3)[:,None])
        (dest/'solid.inp').write_text('\n'.join(v.deck(req,X,T,hold,w[:,None]*req['force']))+'\n','ascii')
        v.calculix.run_ccx(dest,v.calculix.solver(strict=True),'solid')
        U,R,S=v.read(dest/'solid.dat',len(X),len(T),hold)
        m=v.verify(req,X,T,hold,w,vols,G,U,R,S)
        du=float(abs(U-r['U']).max()/abs(U).max())
        ds=float(abs(S-r['S']).max()/abs(S).max())
        de=abs(m['energy']/r['energy']-1)
        result=dict(level=r['level'],nodes=len(X),tetra=len(T),U_inf_relative=du,S_inf_relative=ds,
                    energy_relative=de,checks=m['errors'])
        print(json.dumps(result),flush=True)
        assert max(du,ds,de)<1.e-6
        results.append(result)
    v.save(root/'comparison.json',results)
    print('SAME_MESH_OK',root.name)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('source',type=Path)
    compare(cli.parse_args().source)
