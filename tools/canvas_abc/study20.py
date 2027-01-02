"""Build, read back and revalidate a locked, local Standard study. No phone-supplied input text."""
from pathlib import Path
import math
import re

import numpy as np

from assembly_inventory import blocks, labels
from general_survey import decode
from general_geometry import key
from sol101 import digest, require
from condition_studio import identifier, schema
from condition_readback import study_cards

OUTPUT=b'*Output, field, variable=PRESELECT\n'
HERE=Path(__file__).resolve().parent


def inherited(raw,study):
    """Offer a copy of supported relationships only after explicit selection. Never an input template."""
    from registered_analysis import describe
    from general_survey import report
    if not study.removed['STEP']:return None
    info=report(raw)['info']
    existing=describe(raw,info)
    def region(tag,kind='node'):
        if tag in study.rp_names:
            require(kind=='node','point')
            return dict(rp=tag)
        if '.' in tag:
            who,tag=tag.split('.',1)
            pick=(who,kind,'part/'+tag)
            require(pick in study.groups,'membership')
        else:
            pick,=[k for k in study.groups if k[1:]==(kind,'instance/'+tag)]
        return dict(instance=pick[0],mesh=study.revs[pick[0]],kind=kind+'Set',ids=pick[2])
    def surface(name):
        who,_,tag=name.rpartition('.')
        scope=study.objects[who]['part'] if who else ''
        row,=[v for v in info['surfaces'] if v['name']==tag and v['scope']==scope]
        (ref,side),=row['members']
        ref=who+'.'+ref if who else ref
        if row['type']=='NODE':
            require(float(side)==1.,'weight')
            return region(ref),'POINT'
        require(side in ('SNEG','SPOS'),'side')
        return region(ref,'face'),side
    rows=[]
    for i,tie in enumerate(info['ties']):
        main,side=surface(tie['main'])
        secondary,slave_side=surface(tie['secondary'])
        require(slave_side=='POINT','secondary')
        rows.append(dict(kind='tie',name='Tie'+str(i+1),main=main,secondary=secondary,
                         side=side,adjust=existing['adjust'][i]))
    for i,c in enumerate(info['couplings']):
        nodes,side=surface(c['surface'])
        require(side=='POINT','coupling surface')
        rows.append(dict(kind='couple',name='Link'+str(i+1),anchor=region(c['rp']),region=nodes,
                         dofs=list(range(1,7 if existing['kinematic'][i] else 4))))
    fixed,=[r[0] for k,a,r in blocks(decode(raw)[0]) if k=='BOUNDARY']
    steps=[]
    for i,step in enumerate(existing['steps'][:-1],1):
        steps.append(identifier(step['name']))
        mag,*v=step['gravity']
        rows.extend([dict(kind='fix',name='Hold'+str(i),region=region(fixed[0]),step=i,
                          dofs=list(range(1,7 if fixed[1]=='ENCASTRE' else 4))),
                     dict(kind='gravity',name='Body'+str(i),step=i,value=mag,xyz=v)])
    require(len(rows)<=128,'size')
    last=existing['steps'][-1]
    return dict(rows=rows,steps=steps,points=[],analysis=dict(name=identifier(last['name']),modes=last['modes'],layers=False))



def materials(study):
    """Require explicit supported section coverage. Derive mid-ply requests from the mesh."""
    scope=''
    material=None
    elastic=set()
    dense=set()
    refs=set()
    layers=[]
    assigned=set()
    for k,a,rows in blocks(decode(study.base)[0]):
        if k=='PART':scope=a['NAME']
        if k=='END PART':scope=''
        if k=='MATERIAL':
            material=a['NAME']
            require(material not in elastic,'material')
        if k=='ELASTIC':
            require(material and material not in elastic and
                    a.get('TYPE','ISOTROPIC') in ('ISOTROPIC','ENGINEERING CONSTANTS','LAMINA')
                    and float(rows[0][0])>0,'elastic')
            elastic.add(material)
        if k=='DENSITY':
            require(material and material not in dense and len(rows)==1 and len(rows[0])==1
                    and 0<float(rows[0][0])<1.e9,'density')
            dense.add(material)
        if k not in ('BEAM SECTION','SHELL SECTION'):continue
        members=[o for o,v in study.objects.items() if v['part']==scope]
        require(scope and members,'section scope')
        is_beam=k=='BEAM SECTION'
        if is_beam:
            require(a['SECTION'] in ('CIRC','RECT','BOX','PIPE') and
                    all(0<float(x)<1e9 for x in rows[0]),'beam')
        if 'COMPOSITE' in a:
            require(not is_beam and 1<=len(rows)<=16,'layup')
            points=[];offset=0
            for r in rows:
                require(len(r) in (4,5) and 0<float(r[0])<1e9 and int(r[1]) in (1,3,5,7,9),'layup')
                refs.add(r[2])
                pts=int(r[1])
                points.append(offset+(pts+1)//2)
                offset+=pts
            for who in members:
                region=who+'.'+a['ELSET']
                require(re.fullmatch(r'[A-Z0-9_-]{1,80}\.[A-Z0-9_-]{1,80}',region),'layer region')
                layers.append([region,points])
        else:
            require(is_beam or 0<float(rows[0][0])<1e9,'thickness')
            refs.add(a['MATERIAL'])
        for who in members:
            for e in study.groups[who,'face','part/'+a['ELSET']]:
                require((who,e) not in assigned and (len(study.cells[who][e])==2)==is_beam,'section overlap')
                assigned.add((who,e))
    require(len(assigned)==sum(map(len,study.cells.values())) and refs and refs<=elastic,'sections')
    return layers,refs<=dense


def extend(study,buf,state,options,result):
    schema(options,'modes name layers')
    n=options['modes']
    require(type(n) is int and 0<=n<=20 and type(options['layers']) is bool,'frequency')
    name=identifier(options['name']) if n else ''
    require((n or options['name']=='') and name not in result['steps'],'frequency name')
    layers,has_mass=materials(study)
    require(has_mass or not (n or any(r['kind']=='gravity' for r in state['rows'])),'density')
    if not options['layers']:layers=[]
    else:require(layers,'no composite')
    extras=[]
    if layers:
        extras.append('*Output, field')
        for label,pts in layers:
            extras.extend(['*Element Output, elset='+label+', directions=YES',', '.join(map(str,pts)),'S,'])
    require(buf.count(OUTPUT)==len(state['steps']),'output')
    if extras:
        buf=buf.replace(OUTPUT,('\n'.join(extras)+'\n').encode('ascii')+OUTPUT)
    tail=[]
    if n:
        tail=['*Step, name='+name+', nlgeom=NO, perturbation',
              '*Frequency, eigensolver=Lanczos, sim, normalization=mass',str(n)+',',
              '*Output, field, variable=PRESELECT','*End Step']
        buf+=('\n'.join(tail)+'\n').encode('ascii')
    require(len(buf)<=10000000,'size')
    preview=[]
    for line in result['preview']:
        if line==OUTPUT.decode().strip():preview.extend(extras)
        preview.append(line)
    result.update(proof=digest(buf),bytes=len(buf),preview=preview+tail)
    result['readback'].update(staticOnly=not n,modes=n,layers=layers,fields=['U','RF','S'])
    spec=audit(study,buf,result['steps'],name,n,layers)
    result.update(plan=spec)
    return buf,result


def resultant(study,owner,ids,pressure):
    # Signed shell P along the connectivity normal. Only planar small-displacement facets.
    net=np.zeros(3)
    for e in ids:
        points=study.points_of((owner,study.cells[owner][e]))
        a,b,c=points[:3]
        normal=np.cross(b-a,c-a)
        require(np.linalg.norm(normal)>1e-12,'normal')
        if len(points)==4:
            d=points[-1]
            require(abs(float((d-a)@normal))<=1e-7*np.linalg.norm(normal),'warped pressure')
            normal+=np.cross(c-a,d-a)
        net+=normal*(pressure/2.)
    return net


def connected(study,groups,links,steps):
    # One graph per mesh component. Joining elements alone never joins different instances.
    parent={}
    def find(x):
        parent.setdefault(x,x)
        while parent[x]!=x:
            parent[x]=parent[parent[x]]
            x=parent[x]
        return x
    def join(nodes):
        root=find(next(iter(nodes)))
        for p in nodes:parent[find(p)]=root
    for who,cells in study.cells.items():
        for ids in cells.values():join([(who,i) for i in ids])
    for left,right in links:join(groups[left]+groups[right])
    for s in steps:
        supports={}
        for tag,axis in s.pop('fixed'):
            for p in groups[tag]:supports.setdefault(find(p),set()).add(axis)
        for tag in s.pop('loaded'):
            require(all(p in parent for p in groups[tag]),'isolated load')
        require(all({1,2,3}<=supports.get(find(p),set()) for p in parent),'missing support')


def audit(study,buf,names,modal,count,layers):
    """Reconstruct external forces and requests from actual bytes, not from the form."""
    groups={};surfaces={};links=[]
    phases=[];outputs=[];step=None
    freq=[];points=[]
    cards=study_cards(decode(buf)[0])
    for i,(k,a,r) in enumerate(cards):
        if k in ('NSET','ELSET') and a[k].startswith('CPX19'):
            groups[a[k]]=[(a.get('INSTANCE',''),p) for p in labels(a,r)]
        if k=='SURFACE' and a['NAME'].startswith('CPX19'):surfaces[a['NAME']]=r[0][0]
        if k=='TIE':
            slave,main=r[0]
            target=surfaces[main]
            if target not in groups:raise ValueError('surface')
            if groups[target][0][0]:
                groups[target]=[(o,n) for o,e in groups[target] for n in study.cells[o][e]]
            links.append([surfaces[slave],target])
        if k=='COUPLING':
            links.append([surfaces[a['SURFACE']],a['REF NODE']])
        if k=='STEP':
            step=a['NAME']
            require(a.get('NLGEOM')=='NO','nlgeom')
        if k=='STATIC':
            require(r==[['1.','1.']],'time')
            phases.append(dict(name=step,kind='STATIC',period=1.,net=np.zeros(3),gravity=None,fixed=[],loaded=[]))
        if k=='OUTPUT' and a.get('VARIABLE')=='PRESELECT':outputs.append(step)
        if k=='ELEMENT OUTPUT':points.append([step,a['ELSET'],list(map(int,r[0])),r[1]])
        if k=='FREQUENCY':
            require('PERTURBATION' in cards[i-1][1] and a.get('NORMALIZATION')=='MASS','frequency')
            freq.append((step,int(r[0][0])))
        if k not in ('BOUNDARY','CLOAD','DLOAD'):continue
        s=phases[-1]
        require(s['name']==step and a=={'OP':'NEW'},'history')
        for row in r:
            tag=row[0]
            if k=='BOUNDARY':
                s['fixed'].append((tag,int(row[1])))
            elif k=='CLOAD':
                s['net'][int(row[1])-1]+=len(groups[tag])*float(row[2])
                s['loaded'].append(tag)
            elif tag=='GRAV':
                require(s['gravity'] is None,'gravity')
                s['gravity']=list(map(float,row[1:]))
            else:
                require(row[1]=='P','load')
                owner=groups[tag][0][0]
                s['net']+=resultant(study,owner,[p for _,p in groups[tag]],float(row[2]))
    require([s['name'] for s in phases]==names and freq==([(modal,count)] if count else [])
            and outputs==names+([modal] if count else []) and
            points==[[n,tag,ids,['S']] for n in names for tag,ids in layers],'output profile')
    connected(study,groups,links,phases)
    for s in phases:s['net']=s['net'].tolist()
    return dict(study=True,steps=phases,modes=count,modal=modal,layers=layers,inp=digest(buf),
                links=len(links),mesh=digest(study.base),source=study.proof)


def candidate(project,owner,settings,proof):
    from condition_studio import handle
    require(project.studies and not getattr(getattr(project,'review',None),'pin',None),'disabled')
    schema(settings,'study')
    req=settings['study']
    schema(req,'source revision state proof')
    require(proof==req['proof'] and 'analysis' in req['state'],'receipt')
    return handle(project,owner,dict(action='preview',source=req['source'],revision=req['revision'],
                  state=req['state']),locked=proof)


def locked_copy(project,identity,proof,buf,result,study):
    require(result['proof']==proof and 'plan' in result,'changed')
    root=project.catalog.root.resolve()
    folder=root/'condition-copies'
    name=key([identity,proof])+'.inp'
    path=folder/name
    require(folder.resolve()==folder and not folder.is_symlink() and not path.is_symlink() and
            path.resolve()==path and path.is_file() and path.stat().st_size==len(buf) and
            path.read_bytes()==buf,'locked file')
    spec=result['plan']
    spec.update(file=name,identity=identity)
    return buf,study.view,spec

