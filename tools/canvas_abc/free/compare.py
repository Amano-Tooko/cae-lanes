"""Independent CalculiX comparison of the offset, partially loaded two-hole benchmark."""
from pathlib import Path
import argparse
import json
import math
import subprocess
import sys
from collections import defaultdict

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from cae_lanes import calculix,plate


def require(condition,label):
    if not condition:
        raise ValueError(label)


def deck(r):
    xy={i+1:p for i,p in enumerate(r['X'])}
    tri={}
    loads=defaultdict(float)
    mids={}
    for e,nodes in enumerate(r['tri'],1):
        v=[i+1 for i in nodes]
        mid=[]
        for a,b in zip(v,v[1:]+v[:1]):
            k=tuple(sorted((a,b)))
            if k not in mids:
                x,y=xy[a],xy[b]
                c=len(xy)+1
                mids[k]=c
                xy[c]=[(s+t)/2 for s,t in zip(x,y)]
                if abs(x[0]-120)<1e-7 and abs(y[0]-120)<1e-7 and min(x[1],y[1])>=8-1e-7 and max(x[1],y[1])<=26+1e-7:
                    w=abs(y[1]-x[1])*20/6
                    for i,f in [(a,w),(c,4*w),(b,w)]:
                        loads[i]+=f
            mid.append(mids[k])
        tri[e]=v+mid
    require(abs(sum(loads.values())-360)<1e-6,'force')
    require(abs(sum(xy[n][1]*v for n,v in loads.items())-6120)<1e-6,'moment')
    n0=next(i for i,p in xy.items() if math.hypot(*p)<1e-8)
    text=['*HEADING','Full two-hole plate','*NODE,NSET=ALLN']
    text+=[f'{i},{x:.12g},{y:.12g}' for i,(x,y) in xy.items()]
    text+=['*ELEMENT,TYPE=CPS6,ELSET=PLATE']
    text+=[','.join(map(str,[i]+v)) for i,v in tri.items()]
    text+=['*NSET,NSET=XSYM']+[str(i) for i,p in xy.items() if abs(p[0])<1e-7]
    text+=['*MATERIAL,NAME=MAT','*ELASTIC','200000,0.3','*SOLID SECTION,ELSET=PLATE,MATERIAL=MAT','2',
           '*BOUNDARY','XSYM,1,1',f'{n0},2,2','*STEP','*STATIC','*CLOAD']
    text+=[f'{i},1,{f:.12g}' for i,f in sorted(loads.items())]
    text+=['*NODE PRINT,NSET=ALLN','U','*NODE PRINT,NSET=XSYM','RF','*EL PRINT,ELSET=PLATE','S','*END STEP']
    return {'xy':xy,'tri':tri},'\n'.join(text)+'\n'


def evaluate(r,folder,command):
    grid,inp=deck(r)
    if command:
        folder.mkdir(parents=True,exist_ok=False)
        (folder/'part.inp').write_text(inp,encoding='ascii')
        calculix.run_ccx(folder,command,'part')
    require((folder/'part.inp').read_text('ascii')==inp,'deck changed')
    require('Job finished' in (folder/'solver.log').read_text(errors='replace'),'solver missing or failed')
    out=plate.parse((folder/'part.dat').read_text('ascii'),grid)
    node=next(i for i,p in enumerate(r['X']) if math.dist(p,(120,0))<1e-7)
    rx=sum(v[0] for v in out['RF'].values())
    left=sum(v[0] for p,v in zip(r['X'],r['reactions']) if abs(p[0])<1e-7)
    area=local=external=0
    for i,t in enumerate(r['tri']):
        a,b,c=[r['X'][v] for v in t]
        x,y=[sum(q)/3 for q in zip(a,b,c)]
        if 15<=x<=27 and 12<=y<=28:
            A=((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2
            area+=A
            local+=r['stress'][i][0]*A
            external+=sum(out['S'][i+1,j][0] for j in range(1,10))*A/9
    require(area>0 and abs(rx+360)<.36 and abs(left+360)<.36,'equilibrium')
    values=[r['u'][node][0],left,local/area]
    ccx=[out['U'][node+1][0],rx,external/area]
    errors=[abs(a/b-1) for a,b in zip(values,ccx)]
    require(all(math.isfinite(v) for v in errors),'invalid')
    return dict(level=r['level'],mobile=values,ccx=ccx,error=errors,area=area,
                within=all(e<=t for e,t in zip(errors,(.03,.001,.05))))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('folder',type=Path)
    parser.add_argument('--solve',action='store_true')
    args=parser.parse_args()
    subprocess.run(['node',str(Path(__file__).with_name('verify.cjs')),'--offset',
                    str(args.source.resolve())],check=True)
    data=json.loads(args.source.read_bytes())
    m=data['model']
    require(m['holes']==[[42,14,6],[78,27,4]] and (m['E'],m['nu'],m['t'])==(200000,.3,2),'benchmark')
    require([r['level'] for r in data['results']]==[12,20,32,48],'sequence')
    cmd=calculix.solver(strict=True) if args.solve else None
    if args.solve:
        require(cmd,'CalculiX unavailable')
    rows=[]
    for r in data['results']:
        result=evaluate(r,args.folder/str(r['level']),cmd)
        print(result,flush=True)
        rows.append(result)
    if args.solve:
        (args.folder/'comparison.json').write_text(json.dumps(rows,indent=2),encoding='utf8')
    require(rows[-1]['within'],'finest numerical comparison failed')
