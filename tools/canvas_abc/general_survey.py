"""Preservation-first inventory of self-contained analysis INPs. Never execute raw decks."""
from collections import Counter
import hashlib
import re
import numpy as np
from assembly_inventory import blocks,labels
from assembly_mesh import mesh
from sol101 import require

KNOWN=set('EQUATION HEADING PREPRINT PART NODE ELEMENT NSET ELSET ASSEMBLY INSTANCE SURFACE TIE COUPLING KINEMATIC ORIENTATION DISTRIBUTION MATERIAL DENSITY ELASTIC BOUNDARY CLOAD DLOAD STEP STATIC FREQUENCY RESTART OUTPUT'.split())
KNOWN.update(['END INSTANCE','END PART','END ASSEMBLY','END STEP','BEAM SECTION','SHELL SECTION',
              'DISTRIBUTION TABLE','NONSTRUCTURAL MASS','ELEMENT OUTPUT','NODE OUTPUT'])


def decode(raw):
    try:return raw.decode('utf-8-sig'),'UTF-8'
    except UnicodeDecodeError:return raw.decode('gb18030'),'GB18030'


def quality(o):
    xyz=np.array(o['xyz'])
    require(np.isfinite(xyz).all(),'invalid coordinates')
    o['quality']={}
    o['bad']=[]
    for n in [2,3,4]:
        group=[(eid,ids) for eid,_,ids in o['faces'] if len(ids)==n]
        if not group:continue
        e,ix=zip(*group)
        a=xyz[list(ix)]
        d=np.roll(a,-1,axis=1)-a
        length=np.linalg.norm(d,axis=2)
        if n==2:
            values=length[:,0]
            lim=.001
        else:
            v=d/np.maximum(length[:,:,None],1e-20)
            normals=np.cross(v,np.roll(v,-1,axis=1))
            direction=normals.sum(axis=1)
            direction/=np.maximum(np.linalg.norm(direction,axis=1)[:,None],1e-20)
            values=(normals*direction[:,None,:]).sum(axis=2).min(axis=1)
            lim=.1
        o['bad'].extend(int(i) for i,x in zip(e,values) if x<lim)
        o['quality'][str(n)]=dict(count=len(group),minimum=float(values.min()),limit=lim)


def report(raw):
    text,encoding=decode(raw)
    parsed=blocks(text)
    kinds=Counter(k for k,_,_ in parsed)
    require(set(kinds)<=KNOWN,'Unknown keywords: '+','.join(sorted(set(kinds)-KNOWN)))
    require(all(a.get('TYPE') in ('S3','S4R','B31') for k,a,_ in parsed if k=='ELEMENT'),
            'survey supports shell/beam elements only')
    require(kinds['INSTANCE']<=48,'48 instances maximum')
    parts={}
    current=None
    expanded=np.zeros(2,dtype=int)
    for k,a,r in parsed:
        if k=='PART':
            current=a['NAME']
            parts[current]=np.zeros(2,dtype=int)
        elif k=='END PART':current=None
        elif current and k in ('NODE','ELEMENT'):
            parts[current][int(k=='ELEMENT')]+=len(r)
        elif k=='INSTANCE':
            expanded+=parts[a['PART']]
            require(max(expanded)<=80000,'80k survey limit')
    # Existing inventory uses a one-byte codec. Reject unsupported identifier encodings.
    core='\n'.join(l for l in text.splitlines() if not l.strip().startswith('**'))
    require(core.isascii(),'non-ASCII deck identifiers unsupported')
    view=mesh(core.encode())
    info=view['info']
    info['revision']=hashlib.sha256(raw).hexdigest()
    info['encoding']=encoding
    info['keywords']=dict(kinds)
    info['extra']=[dict(keyword=k,attributes=a,rows=r) for k,a,r in parsed if k in
                   ('EQUATION','KINEMATIC','STATIC','TIE','COUPLING','ELEMENT OUTPUT','NODE OUTPUT','DISTRIBUTION TABLE')]
    info['counts']=[sum(len(o[k]) for o in view['objects']) for k in ('xyz','faces')]
    require(max(info['counts'])<=80000,'80k survey limit')
    groups={}
    owner=''
    for k,a,r in parsed:
        if k=='PART':owner=a['NAME']
        if k=='END PART':owner=''
        if k=='NSET' and owner:
            groups.setdefault(owner,{}).setdefault(a['NSET'],[]).extend(labels(a,r))
    for o in view['objects']:
        quality(o)
        o['sets']=groups.get(o['part'],{})
    info['orientationRows']=sum(len(x['rows']) for x in info['orientations'])
    # Keep the original byte stream at the workstation. No normalized keyword is executable.
    info['sectionsPreview']=[]
    lines=text.splitlines()
    section=None
    for i,line in enumerate(lines):
        if line.strip().startswith('**') or not line.strip():continue
        if line.strip().startswith('*'):
            section=line if re.match(r'^\*shell section\s*,',line.strip(),re.I) else None
        elif section:
            vals=line.split(',')
            try:x=float(vals[0])
            except ValueError:continue
            if x>0 and np.isfinite(x):
                info['sectionsPreview'].append(dict(line=i+1,thickness=x,section=section[:220],before=','.join(vals)))
    view['revision']=info['revision']
    return view
