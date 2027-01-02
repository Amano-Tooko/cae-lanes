"""Explicit mm-N-t enrolments only. Mass is local to one checked job, never a design verdict."""
import math
import re
from collections import Counter
from assembly_inventory import blocks, labels
from sol101 import digest


def positive(x):
    x=float(x)
    if not math.isfinite(x) or x<=0:
        raise ValueError('invalid dimension or density')
    return x


def dat_tonnes(text):
    values=re.findall(r'(?m)^\s*TOTAL MASS OF MODEL\s*\n\s*([0-9.Ee+-]+)\s*$',text)
    if len(values)!=1:
        raise ValueError('ambiguous DAT mass')
    return positive(values[0])


def integrate(deck):
    """Supported CAE part-level B31, S3, S4R. Unknown contributors invalidate coverage."""
    import numpy as np
    units={'B31':2,'S3':3,'S4R':4}
    parts={}
    instances={}
    rho={}
    p=material=None
    contributions=[]
    neutral=set('HEADING;PREPRINT;ASSEMBLY;END ASSEMBLY;END INSTANCE;NSET;SURFACE;COUPLING;KINEMATIC;TIE;DISTRIBUTION;DISTRIBUTION TABLE;ORIENTATION;ELASTIC;STEP;STATIC;END STEP;FREQUENCY;DLOAD;BOUNDARY;RESTART;OUTPUT;ELEMENT OUTPUT;NODE OUTPUT;CLOAD'.split(';'))
    def check(b):
        if not b:raise ValueError('incomplete or unsupported mass assignment')
    for k,a,r in blocks(deck.decode('latin1')):
        if k=='PART':
            check(not p and a['NAME'] not in parts)
            p=parts[a['NAME']]=dict(x={},e={},sets={},sections=[])
        elif k=='END PART':
            check(p)
            p=None
        elif k=='INSTANCE':
            check(a['NAME'] not in instances and set(a)=={'PART','NAME'})
            instances[a['NAME']]=a['PART']
        elif k=='MATERIAL':
            material=a['NAME']
        elif k=='DENSITY':
            check(material and not a and len(r)==len(r[0])==1 and material not in rho)
            rho[material]=positive(r[0][0])
        elif k=='NODE':
            if not p:continue  # assembly reference nodes, no independent mass
            check(not a)
            for row in r:
                i=int(row[0])
                check(i not in p['x'] and len(row)==4)
                p['x'][i]=np.array(list(map(float,row[1:])))
        elif k=='ELEMENT':
            check(p and set(a) in ({'TYPE'},{'TYPE','ELSET'}))
            if 'ELSET' in a:
                check(a['ELSET'] not in p['sets'])
                p['sets'][a['ELSET']]=[int(row[0]) for row in r]
            for row in r:
                i=int(row[0])
                check(i not in p['e'] and len(row)==units[a['TYPE']]+1)
                p['e'][i]=list(map(int,row[1:]))
        elif k=='ELSET':
            if not p:continue
            name=a['ELSET']
            check(name not in p['sets'])
            p['sets'][name]=list(labels(a,r))
        elif k in ('BEAM SECTION','SHELL SECTION','NONSTRUCTURAL MASS'):
            check(p and not set(a).difference({'ELSET','SECTION','TEMPERATURE','MATERIAL','COMPOSITE','LAYUP','ORIENTATION','DISTRIBUTION','UNITS'}))
            p['sections'].append((k,a,r))
        elif k not in neutral:
            raise ValueError('unknown keyword')
    copies=Counter(instances.values())
    check(p is None and parts and set(parts)==set(copies))
    for name,part in parts.items():
        used=set()
        for k,a,r in part['sections']:
            ids=part['sets'][a['ELSET']]
            check(ids and len(set(ids))==len(ids) and set(ids)<=part['e'].keys())
            if k=='NONSTRUCTURAL MASS':
                check(a['UNITS']=='TOTAL MASS' and len(r)==len(r[0])==1)
                contributions.append(copies[name]*positive(r[0][0]))
                continue
            check(not used.intersection(ids))
            used.update(ids)
            if k=='BEAM SECTION':
                if a['SECTION']=='CIRC':
                    radius,=r[0]
                    area=math.pi*positive(radius)**2
                elif a['SECTION']=='RECT':
                    w,h=map(positive,r[0])
                    area=w*h
                else:
                    check(a['SECTION']=='BOX')
                    w,h,t,b,u,v=map(positive,r[0])
                    check(t==b==u==v and 2*t<min(w,h))
                    area=w*h-(w-2*t)*(h-2*t)
                coeff=area*rho[a['MATERIAL']]
            elif 'COMPOSITE' in a:
                check(all(len(row) in (3,4,5) and row[1].isdigit() for row in r))
                coeff=sum(positive(row[0])*rho[row[2]] for row in r)
            else:
                check(len(r)==1 and len(r[0]) in (1,2))
                coeff=positive(r[0][0])*rho[a['MATERIAL']]
            for i in ids:
                points=[part['x'][j] for j in part['e'][i]]
                if k=='BEAM SECTION':
                    x,y=points
                    measure=np.linalg.norm(y-x)
                else:
                    check(len(points) in (3,4))
                    x,y,z=points[:3]
                    measure=np.linalg.norm(np.cross(z-x,(points[-1] if len(points)==4 else x)-y))/2
                contributions.append(copies[name]*positive(measure)*coeff)
        check(used and used==part['e'].keys())
    return positive(math.fsum(contributions))


def assess(deck, dat, hashes):
    """DAT and INP bytes must be bound by the same trusted workstation receipt."""
    if hashes['inp']!=digest(deck) or hashes['dat']!=digest(dat):
        raise ValueError('wrong job')
    result=dict(state='unchecked',unit='t')
    try:
        actual=result['total']=dat_tonnes(dat.decode('latin1'))
        calc=result['integrated']=integrate(deck)
    except (ArithmeticError,KeyError,ValueError,IndexError,ImportError):
        return result
    result['relative']=abs(actual/calc-1)
    result['state']='consistent' if result['relative']<1e-5 else 'mismatch'
    return result
