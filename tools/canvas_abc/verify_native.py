"""Read only the explicit synthetic job folder. Independent of station and solver readers."""
from hashlib import sha256
from itertools import combinations
import argparse
import json
from pathlib import Path
import re

import numpy as np


def check(ok):
    if not ok:
        raise ValueError('independent check failed')


def dat(folder):
    data=(folder/'axial.dat').read_text('ascii',errors='replace')
    def table(label,start):
        body=data.split('FOOT-  '+label)[-1].split('MAXIMUM')[0]
        nums=[row.split()[:4] for row in body.splitlines() if re.match(r'^\s*\d+\s+[-+\d.]',row)]
        a=np.asarray(nums,float)
        check(a.shape==(15,4) and np.array_equal(a[:,0],np.arange(start,start+15)))
        return a[:,1:]
    force=table('RF1',1).sum(0)
    check(max(abs(force[1:]))<1e-5)
    u=table('U1',181)
    # Composite trapezoidal weights on the regular 4 x 2 end-face partition.
    weights=np.outer([1,2,2,2,1],[1,2,1]).ravel()/32
    check(np.ptp(u[:,0])<1e-7 and np.max(abs(u[:,1:]))<1e-7)
    return float(u[:,0]@weights),float(force[0])


def bulk(folder):
    src,=folder.glob('bulk*.txt')
    groups={}
    for line in src.read_text('utf8').splitlines():
        if line.startswith('%'):
            items=groups[line[2:].strip()]=[]
        elif line.strip():
            items.append(line.split())
    x=np.asarray(groups['Coordinates'],float)
    cells=np.asarray(groups['Elements (tetrahedra)'],int)-1
    u=np.asarray(groups['Data (u (m))'],float).flatten()
    s=np.asarray(groups['Data (solid.sx (N/m^2))'],float).flatten()
    check(len(u)==len(s)==len(x) and cells.shape[1]==4)
    check(np.isfinite(x).all() and np.isfinite(u).all() and np.isfinite(s).all())
    check(cells.min()==0 and cells.max()==len(x)-1)
    check(np.allclose(x.min(0),0) and np.allclose(x.max(0),[.06,.02,.01]))
    def integrate(plane,data):
        tri=np.concatenate([cells[:,idx] for idx in combinations(range(4),3)])
        tri=tri[(abs(x[tri,0]-plane)<1e-10).all(1)]
        a,b,c=x[tri].transpose(1,0,2)
        weights=np.linalg.norm(np.cross(b-a,c-a),axis=1)*.5
        check(abs(sum(weights)-.0002)<1e-12)
        return float(data[tri].mean(1)@weights)
    return 1000*integrate(.06,u)/.0002,-integrate(0,s)


def verify(folder,force):
    # The operator supplies the expected sign independently.
    if (folder/'status.json').is_file():
        job=json.loads((folder/'status.json').read_bytes())
        check(job['state']=='completed' and job['verdict']=='passed' and job['force']==force)
        summary=job['summary']
        for k,h in job['hashes'].items():
            check(k==Path(k).name and sha256((folder/k).read_bytes()).hexdigest()==h)
    else:
        summary=json.loads((folder/'check.json').read_bytes())['summary']
    if (folder/'axial.dat').exists():
        check('THE ANALYSIS HAS COMPLETED SUCCESSFULLY' in (folder/'axial.sta').read_text())
        tip,rx=dat(folder)
    else:
        status,=folder.glob('*.status')
        check(status.name=='axial_'+job['marker']+'.mph.status')
        check(re.fullmatch(r'[0-9]{13}\s+Done',status.read_text().strip()))
        tip,rx=bulk(folder)
    reference=force*60/(200000*20*10)
    print('mean Ux mm',tip,'Rx N',rx,'diff from adapter',tip-summary['tip'],rx-summary['rx'])
    check(max(abs(tip-reference),abs(tip-summary['tip']))<1e-7)
    check(max(abs(rx+force),abs(rx-summary['rx']))<.01)
    print('INDEPENDENT_NATIVE_OK')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('job',type=Path)
    p.add_argument('force',type=int,choices=(2000,-1000))
    args=p.parse_args()
    verify(args.job,args.force)
