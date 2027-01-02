"""CAE discrete orientation export. No submission interface."""
import numpy as np
from sol101 import require


def specs(item):
    return [s['discrete'] for s in item['attrs'] if s and 'discrete' in s]


def grouped(item):
    rows=[]
    for r in specs(item):
        faces=r.get('faces',[r['face']])
        if faces[0]==r['face']:rows.append(dict(r,faces=faces))
    return rows


def check(g,item,i):
    s=item['attrs'][i]
    r=s['discrete']
    require(type(r)==dict and set(r)-{'faces'}=={'face','source','normal','edges','ends','reverse','flip'}
            and type(r['face'])==int and r['face']==i and r['source']==item['source']
            and type(r['reverse'])==type(r['flip'])==bool,'stale orientation source')
    f=g['faces'][i]
    faces=r.get('faces',[i])
    require(type(faces)==list and 1<=len(faces)<=128 and i in faces
            and all(type(j)==int and 0<=j<len(g['faces']) for j in faces)
            and sorted(set(faces))==faces,'invalid normal group')
    for j in faces:
        require(j<len(item['attrs']),'missing normal group face')
        z=item['attrs'][j]
        require(z and z.get('discrete')==dict(r,face=j,normal=g['faces'][j]['normal']),
                'incomplete normal group')
    allowed={e for j in faces for e in g['faces'][j]['edges']}
    ids=r['edges']
    require(type(ids)==list and 1<=len(ids)<=64 and all(type(e)==int and e in allowed for e in ids)
            and ids==sorted(set(ids)) and r['normal']==f['normal'],'invalid orientation face or edge')
    ends=[g['samples'][e] for e in ids]
    require(ends==r['ends'] and all(len(v)==2 and np.linalg.norm(np.subtract(*v))>0 for v in ends),
            'changed orientation edge')
    u=np.subtract(*ends[0])*(-1 if not r['reverse'] else 1)
    require(np.linalg.norm(u/np.linalg.norm(u)-s['axis'])<1e-12,'reference edge drift')


def attach(item,m,folder):
    from native_review09 import blocks
    rows=specs(item)
    if not rows:return
    path=folder/'FrameProbe.inp'
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<32000000,'missing CAE field')
    cells={}
    data={}
    for k,opt,records in blocks(path.read_bytes().decode('latin1')):
        if k=='ELEMENT':
            for e,*ns in records:
                require(int(e) not in cells,'repeated element')
                cells[int(e)]=list(map(int,ns))
        if k=='DISTRIBUTION':
            require(opt['LOCATION']=='ELEMENT','unsupported distribution')
            for label,*values in records[1:]:
                v=np.array(values,float)
                require(int(label) not in data and len(v)==6 and np.isfinite(v).all()
                        and abs(np.linalg.norm(v[:3])-1)<1e-5 and abs(np.linalg.norm(v[3:])-1)<1e-5
                        and abs(v[:3]@v[3:])<1e-5,'invalid orientation')
                data[int(label)]=v.tolist()
    require(cells=={e:ns for e,*ns in m['elements']},'different orientation mesh')
    expected={e for r in rows for e in m['regions'][r['face']]}
    require(set(data)==expected,'incomplete discrete direction field')
    m['frames']={str(e):data[e] for e in sorted(data)}


def extend(raw,draft,meshes):
    from deck28 import _nums
    text=raw.decode('ascii')
    tables=[]
    for item in draft['items']:
        name=item['id']
        m=meshes[name]
        used=set()
        for r in specs(item):
            j=r['face']
            start=text.index('*Part, name=P'+name+'\n')
            end=text.index('*End Part',start)
            ref='*Orientation, name=DIR%d, system=RECTANGULAR\n'%j
            pos=text.index(ref,start,end)
            tail=text.index('\n',pos+len(ref),end)
            tag='AX%sR%d'%(name,j)
            rows=['*Distribution, name='+tag+', location=ELEMENT, table=T'+tag,', 1.,0.,0.,0.,1.,0.']
            for e in sorted(m['regions'][j]):
                used.add(str(e))
                rows.append(_nums([e]+m['frames'][str(e)]))
            tables.extend(['*Distribution Table, name=T'+tag,'COORD3D, COORD3D'])
            text=text[:pos]+'\n'.join(rows)+'\n'+ref+tag+text[tail:]
        require(used==set(m.get('frames',{})),'unexpected direction labels')
    return (text+'\n'.join(tables)+'\n').encode('ascii') if tables else raw


def verify(raw,base,draft,meshes):
    from native_review09 import blocks
    require(raw==extend(base,draft,meshes),'discrete export drift')
    scope=None
    seen={}
    for k,o,data in blocks(raw.decode('ascii')):
        if k=='PART':scope=o['NAME']
        if k=='DISTRIBUTION':
            require((scope,o['NAME']) not in seen,'duplicate distribution')
            seen[scope,o['NAME']]={int(i):list(map(float,v)) for i,*v in data[1:]}
    for x in draft['items']:
        name=x['id']
        m=meshes[name]
        for r in specs(x):
            i=r['face']
            require(seen.pop(('P'+name,'AX%sR%d'%(name,i)))==
                    {e:m['frames'][str(e)] for e in m['regions'][i]},'direction member drift')
    require(not seen,'unexpected distributions')


def study_copy(raw,draft,meshes,revision):
    """A versioned model include for inspection only. No analysis or job request."""
    import re
    import deck28
    from sol101 import digest
    require(re.fullmatch('[a-f0-9]{64}',revision) and any(specs(x) for x in draft['items']),
            'wrong study revision')
    require(raw==deck28.generate(draft,meshes),'study source drift')
    return ('** READ ONLY - NO ANALYSIS STEP\n** Revision '+revision+
            '\n** Source '+digest(raw)+'\n').encode('ascii')+raw


def inspect_study(data,raw,draft,meshes,revision):
    from native_review09 import blocks
    from sol101 import digest
    require(data==study_copy(raw,draft,meshes,revision),'study copy drift')
    inspected=blocks(data.decode('ascii'))
    parts={}
    rows=[]
    distributions={}
    sections={}
    orientations={}
    part=None
    for k,opt,records in inspected:
        require(k not in ('STEP','END STEP','INCLUDE','BOUNDARY','DLOAD','CLOAD'),'analysis disabled')
        if k=='PART':
            part=opt['NAME']
            parts[part]=set()
        elif k=='END PART':part=None
        elif k=='ELEMENT':
            parts[part].update(int(r[0]) for r in records)
        elif k=='DISTRIBUTION':
            distributions[part,opt['NAME']]={int(e):list(map(float,v)) for e,*v in records[1:]}
        elif k=='ORIENTATION' and len(records[0])==1:
            orientations[part,opt['NAME']]=records[0][0]
        elif k=='SHELL SECTION' and 'ORIENTATION' in opt:
            sections[part,opt['ELSET']]=(opt['ORIENTATION'],len(records))
    for item in draft['items']:
        name=item['id']
        part='P'+name
        mesh=meshes[name]
        require(parts[part]=={e[0] for e in mesh['elements']},'study element drift')
        for spec in specs(item):
            i=spec['face']
            ori,plies=sections[part,'R'+str(i)]
            assigned=distributions.pop((part,orientations[part,ori]))
            require(assigned=={e:mesh['frames'][str(e)] for e in mesh['regions'][i]} and
                    plies==len(item['attrs'][i]['plies']),'study assignment drift')
            rows.append(dict(instance=name,face=i,plies=plies,elements=len(assigned),
                             axes=len(set(map(tuple,assigned.values())))))
    require(rows and not distributions,'unused study field')
    return dict(revision=revision,source=digest(raw),proof=digest(data),regions=rows,
                readOnly=True,eligible=False,steps=0)
def project_shell_axes(raw,draft,meshes):
    """Use part-local S3 normals, leaving native discrete frames and ply angles intact."""
    from deck28 import _nums,basis
    text=raw.decode('ascii')
    headers=[]
    for item in draft['items']:
        name=item['id']
        mesh=meshes[name]
        if mesh['kind']!='shell':
            continue
        xyz={i:np.asarray(v,float) for i,*v in mesh['nodes']}
        conn={e:v for e,*v in mesh['elements']}
        for j,a in enumerate(item['attrs']):
            if 'plies' not in a or 'axis' not in a or 'discrete' in a:
                continue
            u=np.array(basis(a)[:3])
            tag='FACET%sR%d'%(name,j)
            ref='*Orientation, name=DIR%d, system=RECTANGULAR\n'%j
            start=text.index('*Part, name=P'+name+'\n')
            pos=text.index(ref,start,text.index('*End Part',start))
            tail=text.index('\n',pos+len(ref))
            rows=['*Distribution, name='+tag+', location=ELEMENT, table=T'+tag,', 1.,0.,0.,0.,1.,0.']
            for e in sorted(mesh['regions'][j]):
                pts=[xyz[i] for i in conn[e]]
                require(len(pts) in (3,4),'shell orientation')
                x,y,z=pts[:3]
                n=np.cross(y-x,z-x)
                if len(pts)==4:
                    require(abs(n@(pts[3]-x))<=1e-8*np.linalg.norm(n),'nonplanar projected S4R')
                require(np.linalg.norm(n)>0,'zero facet')
                n/=np.linalg.norm(n)
                v=np.cross(n,u)
                require(np.linalg.norm(v)>1e-4,'axis normal to facet')
                v/=np.linalg.norm(v)
                rows.append(_nums([e]+np.cross(v,n).tolist()+v.tolist()))
            headers.extend(['*Distribution Table, name=T'+tag,'COORD3D, COORD3D'])
            text=text[:pos]+'\n'.join(rows)+'\n'+ref+tag+text[tail:]
    return (text+'\n'.join(headers)+'\n').encode('ascii') if headers else raw
