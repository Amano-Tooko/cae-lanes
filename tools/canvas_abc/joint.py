"""Registered two-block C3D8 experiment. Positive displacement opens the interface."""
import json
import re
import numpy as np
from sol101 import require,digest
from pathlib import Path

PAIR=['LOW.HIGH','UP.LOW']
STROKES=(-4,-2,2)
POINTS=[(0,0,0),(10,0,0),(10,10,0),(0,10,0),(0,0,10),(10,0,10),(10,10,10),(0,10,10)]

def source(kind,um,marker):
    require(kind in ('contact','tie') and type(um) is int and um in STROKES and
            re.fullmatch('[A-Z0-9]{1,20}',marker),'catalog')
    parts=[]
    for name,z in [('LOW',0),('UP',10)]:
        parts.extend([f'*Instance, name={name}, part=BLOCK',f'0.,0.,{z}.','*End Instance'])
    nodes='\n'.join(f'{i},{x},{y},{z}' for i,(x,y,z) in enumerate(POINTS,1))
    joint=('*Tie, name=Bond, adjust=no\nUP.LOW, LOW.HIGH' if kind=='tie' else
           '*Contact Pair, interaction=Hard, type=SURFACE TO SURFACE, small sliding\nUP.LOW, LOW.HIGH')
    interaction='' if kind=='tie' else '*Surface Interaction, name=Hard\n*Surface Behavior, pressure-overclosure=HARD\n'
    instances='\n'.join(parts)
    return f"""*Heading
Pocket {marker}
*Preprint,echo=yes
*Part,name=BLOCK
*Node
{nodes}
*Element,type=C3D8,elset=SOLID
1,1,2,3,4,5,6,7,8
*Solid Section,elset=SOLID,material=TEST
,
*Surface,type=ELEMENT,name=LOW
SOLID,S1
*Surface,type=ELEMENT,name=HIGH
SOLID,S2
*End Part
*Assembly,name=ASSEMBLY
{instances}
*Nset,nset=BASE,instance=LOW
1,2,3,4
*Nset,nset=HEAD,instance=UP
5,6,7,8
{joint if kind=='tie' else '**'}
*End Assembly
*Material,name=TEST
*Elastic
200000.,0.
{interaction}{joint if kind=='contact' else '**'}
*Boundary
BASE,1,3
HEAD,1,2
*Step,name=AX_{marker}
*Static
1.,1.
*Boundary
HEAD,3,3,{um/1000}
*Output,field
*Node Output
U,RF
*Node Print,nset=BASE,totals=yes
RF3
*Node Print,nset=HEAD,totals=yes
RF3
*End Step
""".encode('ascii')


def files(j,marker):
    return {'axial.inp':source(j['joint'],j['um'],marker),
            'read_odb.py':Path(__file__).with_name('joint_odb.py').read_bytes().replace(b'\r\n',b'\n')}


def signature(j):
    return digest(b'\0'.join(files(j,'BASE').values()))


def catalog():
    from assembly_inventory import inspect
    inventory=inspect(source('contact',-2,'BASE'))
    require(set(inventory['instances'])=={'LOW','UP'} and not inventory['issues'] and
            {s['name'] for s in inventory['surfaces']}=={'LOW','HIGH'},'inventory')
    for kind in ('contact','tie'):
        for um in STROKES:
            j=dict(engine='abaqus',projectId='guided-blocks',revision=1,caseId=f'{kind}-{um}',
                   joint=kind,um=um,faces=list(PAIR),nodes=16,instances=inventory['instances'])
            yield dict(j,digest=signature(j))


def parse(folder,j):
    from native_axial import clean,read
    require(j['digest']==signature(j) and j['faces']==PAIR,'changed')
    for name,data in files(j,j['marker']).items():
        require((folder/name).read_bytes()==data,'changed')
    dat=read(folder,'axial.dat')
    msg=read(folder,'axial.msg')
    log=read(folder,'solve.log')
    sta=read(folder,'axial.sta')
    clean('\n'.join([dat,msg,log,sta]))
    require(sta.strip().endswith('COMPLETED SUCCESSFULLY') and
            log.strip().endswith('Abaqus JOB axial COMPLETED') and
            'THE ANALYSIS HAS BEEN COMPLETED' in msg and
            re.findall(r'(\d+)\s+ERROR MESSAGES',msg)==['0'],'status')
    d=json.loads(read(folder,'odb.json'))
    require(d['version']=='Abaqus/Standard 2022' and d['step']=='AX_'+j['marker'] and
            d['step'] in dat and abs(d['time']-1)<1e-9,'round')
    def array(k):
        values=sorted(d[k])
        require([row[:2] for row in values]==[[part,i] for part in ('LOW','UP') for i in range(1,9)],'shape')
        v=np.array([row[2:] for row in values],float)
        require(v.shape==(16,3) and np.isfinite(v).all(),'shape')
        return v
    u=array('U')
    rf=array('RF')
    stroke=j['um']/1000
    opened=stroke>0 and j['joint']=='contact'
    z=np.repeat([0,0,stroke,stroke] if opened else [0,stroke/2,stroke/2,stroke],4)
    expected=0 if opened else -200000*100*stroke/20
    base,head=rf[:4,2].sum(),rf[-4:,2].sum()
    totals=[]
    for name in ['BASE','HEAD']:
        table=dat.rsplit('NODE SET ASSEMBLY_'+name,1)
        require(len(table)==2,'missing')
        body=table[1].split('THE FOLLOWING TABLE')[0]
        total=re.search(r'(?m)^ TOTAL\s+([-0-9.+E]+)',body)
        require(total or 'ALL VALUES IN THIS TABLE ARE ZERO' in body,'missing')
        totals.append(float(total[1]) if total else 0.)
    require(len(totals)==2 and np.isfinite(totals).all(),'shape')
    err=max(abs(base-expected),abs(head+expected),abs(base+head),abs(base-totals[0]),abs(head-totals[1]),np.abs(rf.sum(0)).max())
    du=max(abs(u[:,2]-z).max(),abs(u[:,:2]).max())
    lower,upper=u[4:8,2].mean(),u[8:12,2].mean()
    result=dict(base=float(base),head=float(head),gap=float(upper-lower),lower=float(lower),upper=float(upper),
                dat=totals,referenceN=expected,maxErrorN=float(err),maxErrorMm=float(du),passed=bool(err<=.01 and du<=1e-7))
    return result,dict(uz=u[:,2].tolist()),d['version'],2
