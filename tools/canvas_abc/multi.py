"""Four instances, independently guided columns. Fixed reviewed template only."""
import json
import re

import numpy as np

import joint
from sol101 import require, digest

PROJECT='four-blocks'
NAMES=('AL','AT','BL','BT')


def pair(side):
    require(side in ('A','B'),'scope')
    return [side+'L.S2',side+'T.S1']


def deck(side,kind,um,marker):
    pair(side)
    src=joint.source(kind,um,marker).decode()
    prefix=src.split('*Instance,')[0]
    inst=[]
    bonds=[]
    conditions=[]
    motions=[]
    output=[]
    for col,x in [('A',0),('B',16)]:
        for suffix,z in [('L',0),('T',10)]:
            inst.extend([f'*Instance,name={col}{suffix},part=BLOCK',f'{x}.,0.,{z}.'])
            if suffix=='T':
                inst.append(f'{x+5}.,5.,0.,{x+5}.,5.,1.,90.')
            inst.append('*End Instance')
        inst.extend([f'*Nset,nset={col}BASE,instance={col}L','1,2,3,4',
                     f'*Nset,nset={col}HEAD,instance={col}T','5,6,7,8'])
        if col!=side or kind=='tie':
            bonds.extend([f'*Tie,name=Bond{col},adjust=no',f'{col}T.LOW,{col}L.HIGH'])
        conditions.extend([f'{col}BASE,1,3',f'{col}HEAD,1,2'])
        motions.append(f'{col}HEAD,3,3,{um/1000 if col==side else -0.002}')
        for k in ('BASE','HEAD'):
            output.extend([f'*Node Print,nset={col}{k},totals=yes','RF3'])
    interface=[] if kind=='tie' else ['*Surface Interaction,name=Hard','*Surface Behavior,pressure-overclosure=HARD',
        '*Contact Pair,interaction=Hard,type=SURFACE TO SURFACE,small sliding',f'{side}T.LOW,{side}L.HIGH']
    lines=[*inst,*bonds,'*End Assembly','*Material,name=TEST','*Elastic','200000.,0.',*interface,
           '*Boundary',*conditions,'*Step,name=AX_'+marker,'*Static','1.,1.','*Boundary',*motions,
           '*Output,field','*Node Output','U,RF',*output,'*End Step','']
    return (prefix+'\n'.join(lines)).encode('ascii')


def files(j,marker):
    require(j['faces']==pair(j['side']),'scope')
    src=joint.files(j,marker)
    src['axial.inp']=deck(j['side'],j['joint'],j['um'],marker)
    return src


def catalog():
    for col in ('A','B'):
        for kind in ('contact','tie'):
            for um in joint.STROKES:
                c=dict(projectId=PROJECT,revision=1,caseId=f'{col}-{kind}-{um}',
                       side=col,engine='abaqus',faces=pair(col),joint=kind,um=um,nodes=32)
                yield dict(c,digest=digest(b'\0'.join(files(c,'BASE').values())))


def registered():
    from assembly_mesh import mesh
    m=mesh(deck('A','tie',-2,'BASE'))
    require(len(m['info']['ties'])==2 and m['info']['issues']==['Secondary not resolved as node set']*2,'registration')
    # Both element-type interfaces are resolved explicitly by element and side.
    m['info']['issues']=[]
    m['info']['supports']=['AL.1.S1','BL.1.S1','AT.1.S2','BT.1.S2']
    return m


def selection(side):
    return [x.replace('.S','.1.S') for x in pair(side)]


def parse(folder,j):
    from native_axial import clean,read,signature
    require(signature(j)==j['digest'],'digest')
    for name,data in files(j,j['marker']).items():
        require((folder/name).read_bytes()==data,'changed')
    dat,msg,sta,log=[read(folder,k) for k in ('axial.dat','axial.msg','axial.sta','solve.log')]
    clean('\n'.join((dat,msg,sta,log)))
    require('THE ANALYSIS HAS BEEN COMPLETED' in msg and re.findall(r'(\d+)\s+ERROR MESSAGES',msg)==['0']
            and sta.strip().endswith('COMPLETED SUCCESSFULLY') and log.strip().endswith('Abaqus JOB axial COMPLETED'),'status')
    d=json.loads(read(folder,'odb.json'))
    require(d['version']=='Abaqus/Standard 2022' and d['step']=='AX_'+j['marker'] and
            d['step'] in dat and abs(d['time']-1)<1e-9,'round')
    def field(key):
        rows=sorted(d[key])
        require([row[:2] for row in rows]==[[name,i] for name in NAMES for i in range(1,9)],'shape')
        a=np.array([v[2:] for v in rows],float)
        require(a.shape==(32,3) and np.isfinite(a).all(),'shape')
        return a
    u=field('U')
    rf=field('RF')
    reports={}
    for i,col in enumerate(('A','B')):
        active=col==j['side']
        delta=j['um']/1000 if active else -.002
        gap=max(delta,0) if active and j['joint']=='contact' else 0.
        ref=-1.e6*(delta-gap)
        v=u[16*i:16*i+16]
        r=rf[16*i:16*i+16]
        base=float(r[:4,2].sum())
        head=float(r[-4:,2].sum())
        totals=[]
        for label in ('BASE','HEAD'):
            table=dat.rsplit('NODE SET ASSEMBLY_'+col+label,1)
            require(len(table)==2,'missing')
            total=re.search(r'(?m)^ TOTAL\s+([-0-9.+E]+)',table[1].split('THE FOLLOWING TABLE')[0])
            require(total,'missing')
            totals.append(float(total[1]))
        lower=float(v[4:8,2].mean())
        upper=float(v[8:12,2].mean())
        z=np.repeat([0,(delta-gap)/2,(delta+gap)/2,delta],4)
        du=float(max(abs(v[:,2]-z).max(),abs(v[:,:2]).max()))
        err=float(max(abs(base-ref),abs(head+ref),abs(r.sum(0)).max(),abs(base-totals[0]),abs(head-totals[1])))
        reports[col]=dict(base=base,head=head,lower=lower,upper=upper,gap=upper-lower,
                          dat=totals,maxErrorN=err,maxErrorMm=du,passed=err<=.01 and du<=1e-7)
    out=dict(reports[j['side']],columns=reports)
    out['passed']=all(r['passed'] for r in reports.values())
    return out,dict(uz=u[:,2].tolist()),d['version'],4
