"""Generate the public 20 x 8 x 4 mm split-end bar. Optional real CCX checks."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

import gmsh

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from solid import coupled


def bar(folder):
    path=folder/'block.step'
    gmsh.initialize([],readConfigFiles=False,interruptible=False)
    try:
        gmsh.option.setNumber('General.Terminal',0)
        gmsh.model.add('bar')
        gmsh.model.occ.addBox(0,-4,-2,20,8,4)
        gmsh.model.occ.synchronize()
        gmsh.write(str(path))
    finally:
        gmsh.finalize()
    c=dict(source=str(path),sha256=sha256(path.read_bytes()).hexdigest(),
           splits=[[[x,0,-2],[x,0,2]] for x in (0,20)],floor=.75,sizes=[2,3],
           walls=[],boxes=[[[0,-4,-2],[1,4,2]]],blend=2,fine=1,local=1)
    with coupled.geometry(c,3) as (_,faces,_,_):
        def end(x):
            return [int(i) for i,f in faces.items() if abs(f['center'][0]-x)<1.e-8]
        fix=end(0);move=end(20)
    assert len(fix)==len(move)==2
    c.update(areas=dict(fix=32,move=32),preset=dict(fix=fix,move=move,axis=0,delta=.02,
             rp=[20,0,0],E=1000,nu=0,nonlinear=False,holes=False,grip=True,size=2))
    c['source']=path.name
    out=folder/'bar.json'
    out.write_text(json.dumps(c))
    return out


def verify(config):
    registration=coupled.prepare(config)
    for nl in (False,True):
        run=config.parent/('nonlinear' if nl else 'linear')
        run.mkdir()
        params=dict(registration['model']['preset'],nonlinear=nl)
        (run/'registered.json').write_text(json.dumps(registration),encoding='utf8')
        (run/'request.json').write_text(json.dumps(dict(params=params)),encoding='utf8')
        subprocess.run([sys.executable,'-B',Path(coupled.__file__).resolve()],
                       cwd=run,env=os.environ.copy(),timeout=780,check=True)
        stats=json.loads((run/'0/field.json').read_bytes())['stats']
        if not nl and (abs(stats['R']-32)>1e-4 or abs(stats['peak']-1)>1e-4):
            raise ValueError('Uniform bar analytical check failed')
        print(run.name,{k:stats[k] for k in ('R','refU','peak','balance','rigiderr','elements')})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='New output directory')
    parser.add_argument('--verify',action='store_true',help='Also solve linear and NLGEOM cases')
    args=parser.parse_args()
    folder=args.output.resolve()
    folder.mkdir(parents=True,exist_ok=False)
    config=bar(folder)
    print('Fixture:',config)
    if args.verify:
        verify(config)
