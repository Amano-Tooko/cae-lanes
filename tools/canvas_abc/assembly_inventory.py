"""Offline explicit-unit inventory of a reviewed CAE-exported INP. Never execute input."""
import csv
import hashlib
import json
import sys
from pathlib import Path


def names(row):
    return [x.strip().replace('"','').upper() for x in next(csv.reader([row],skipinitialspace=True)) if x.strip()]


def blocks(text):
    result=[]
    for line in text.splitlines():
        line=line.strip()
        if not line or line.startswith('**'):
            continue
        if line.startswith('*'):
            key,*opts=names(line[1:])
            if key in ('INCLUDE','SYSTEM','USER ELEMENT') or any(x.startswith(('FILE=','INPUT=')) for x in opts):
                raise ValueError('single self-contained deck required')
            data=[]
            result.append((key,{o.partition('=')[0]:o.partition('=')[2].strip('"') for o in opts},data))
        elif result:
            data.append(names(line))
    return result


def labels(attr,data):
    for row in data:
        if 'GENERATE' in attr:
            first,last,step=map(int,row)
            if not 0<first<=last or step<1 or last-first>1000000:
                raise ValueError('range')
            yield from range(first,last+1,step)
        else:
            yield from map(int,row)


def inspect(raw, *, support=None):
    """Local audit only. Unresolved sets must never become editable."""
    items=blocks(raw.decode('latin1'))
    part=''; inst=''; instances={}; sets={}; surfaces={}; ties=[]; links=[]; fixed=[]
    profiles=[]; mass=[]; points={}; orientations=[]; issues=[]; reference={}
    for i,(k,a,r) in enumerate(items):
        if k=='PART':
            part=a['NAME']
        elif k=='END PART':
            part=''
        elif k=='INSTANCE':
            inst=a['NAME']
            instances[inst]=dict(part=a['PART'],transform=r)
        elif k=='END INSTANCE':
            inst=''
        elif k=='NODE' and not part and not inst:
            points.update({int(row[0]):row[1:] for row in r})
        elif k=='NSET':
            key=(part or inst,a['NSET'])
            prefix=a.get('INSTANCE',inst)
            try:
                sets.setdefault(key,set()).update((prefix,n) for n in labels(a,r))
            except ValueError:
                issues.append('Unresolved set '+str(key))
        elif k=='SURFACE':
            surfaces[(part,a['NAME'])]=(a.get('TYPE','ELEMENT'),r)
        elif k=='BOUNDARY':
            fixed.extend(row[0] for row in r if 'ENCASTRE' in row)
        elif k=='TIE':
            ties.append(dict(name=a.get('NAME'),secondary=r[0][0],main=r[0][1]))
        elif k=='COUPLING':
            method,_,dof=items[i+1]
            links.append(dict(rp=a['REF NODE'],surface=a['SURFACE'],kind=method,dof=dof))
        elif k in ('SHELL SECTION','BEAM SECTION'):
            profiles.append(dict(part=part,kind=k,attributes=a,section=r))
        elif k in ('ORIENTATION','DISTRIBUTION'):
            orientations.append(dict(part=part,attributes=a,rows=r))
        elif k=='NONSTRUCTURAL MASS':
            mass.append(dict(part=part,attributes=a,rows=r))
    def resolve(name):
        if ('',name) in sets:
            return sets['',name]
        pre,_,local=name.partition('.')
        if pre in instances and (instances[pre]['part'],local) in sets:
            return {(pre,n) for _,n in sets[instances[pre]['part'],local]}
        issues.append('Unresolved reference '+name)
        return set()
    for link in links:
        key=link['rp']
        reference[key]=[dict(instance=owner,node=n,assemblyPosition=points.get(n) if not owner else None) for owner,n in sorted(resolve(key))]
        if ('',link['surface']) not in surfaces:
            issues.append('Unknown coupling surface')
    constrained=set().union(*(resolve(name) for name in fixed))
    if support is not None:
        support.update(fixed=sorted(constrained),secondary=[],names=sorted(set(fixed)))
        support['partial']=any(k=='BOUNDARY' and (a or any(row[1:]!=['ENCASTRE'] for row in rows))
                               for k,a,rows in items)
        rules=[a for k,a,_ in items if k=='TIE']
    overlap=set()
    for index,t in enumerate(ties):
        owner,_,local=t['main'].partition('.')
        if (('',t['main']) not in surfaces and
                (owner not in instances or (instances[owner]['part'],local) not in surfaces)):
            issues.append('Unknown main surface')
        kind,rows=surfaces.get(('',t['secondary']),('',[]))
        if kind!='NODE':
            issues.append('Secondary not resolved as node set')
            continue
        nodes=set().union(*(resolve(row[0]) for row in rows))
        overlap.update(constrained.intersection(nodes))
        if support is not None:
            support['secondary'].append(dict(name=t['name'],nodes=sorted(nodes),
                                             rotation='NO ROTATION' not in rules[index]))
    if support is not None:
        support['partial'] |= bool(issues)
    return dict(schema=1,revision=hashlib.sha256(raw).hexdigest(),units='mm,t,s,N,MPa (operator declaration)',
                instances=instances,referencePoints=reference,sections=profiles,orientations=orientations,
                nodeSets=[dict(scope=k[0],name=k[1],size=len(v)) for k,v in sets.items()],
                surfaces=[dict(scope=k[0],name=k[1],type=v[0],members=v[1]) for k,v in surfaces.items()],
                ties=ties,couplings=links,nonstructuralMass=mass,encastreNodes=len(constrained),
                overlap=sorted(overlap),issues=issues,editable=False)


if __name__=='__main__':
    if len(sys.argv)!=3 or sys.argv[2]!='--mm-t-s-N':
        raise SystemExit('assembly_inventory.py reviewed.inp --mm-t-s-N')
    print(json.dumps(inspect(Path(sys.argv[1]).read_bytes()),indent=2))
