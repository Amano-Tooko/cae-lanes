"""Read-only partition index for bounded Abaqus journals. Never authorize a run here."""
import hashlib
import json
import math
import re
from sol101 import require,digest


class Rows:
    def __init__(self,path):
        self.path=path
        self.pages=[]
        self.count=0

    def __len__(self):
        return self.count

    def __iter__(self):
        with self.path.open('rb') as f:
            for off,size,stamp in self.pages:
                f.seek(off)
                raw=f.read(size)
                require(digest(raw)==stamp,'changed page')
                yield from json.loads(raw)[1]


def journal(path,expected=None,*,plan=None):
    # A27 is a sealed read-only import. Existing A25 limits remain unchanged.
    large=plan is not None
    limit=180000
    components=('S','E')
    if large:
        from resource27 import budget
        limit=budget(plan)
        require(expected and plan['journal']==expected,'unsealed')
        if not plan['strain']:components=('S',)
    require(path.stat().st_size<=(192000000 if large else 64000000),'size')
    sha=hashlib.sha256()
    with path.open('rb') as f:
        def take(limit=131072):
            raw=f.readline(limit+1)
            require(raw.endswith(b'\n') and len(raw)<=limit,'truncated')
            sha.update(raw)
            return raw,json.loads(raw)
        _,(magic,version,mesh)=take(8000000)
        if large:
            require(magic=='A27' and version==plan['version'],'version')
        else:require(magic=='A25' and version=='Abaqus/Standard 2022','version')
        cells={}
        groups={}
        nodes=[]
        for name,m in mesh.items():
            require(re.fullmatch('I[1-9][0-9]*',name),'instance')
            nodes.extend((name,n[0]) for n in m['nodes'])
            zones=m['zones']
            assignment={}
            for z,ids in zones.items():
                require(re.fullmatch('R[0-9]+',z) and ids,'region')
                for e in ids:
                    require(type(e) is int and e not in assignment,'overlap')
                    assignment[e]=z
            for e,*ids in m['cells']:
                z=assignment.pop(e)
                kind={2:'B31',3:'S3',4:'S4R'}[len(ids)]
                tag=kind+'@'+name+'.'+z
                groups.setdefault(tag,[]).append((name,e))
                cells[name,e]=(z,tag)
            require(not assignment,'unknown element')
        require(nodes and groups and len(groups)<=256 and len(nodes)==len(set(nodes))<=32768,'scope')
        if large:
            from resource27 import validate_mesh
            validate_mesh(plan,mesh,groups,nodes)
        steps=[]
        modes=[]
        count=0
        sections={}
        channels={}
        section_ids={}
        active=None
        while True:
            pos=f.tell()
            raw,obj=take()
            k=obj[0]
            if k=='end':
                require(obj==['end',count] and not f.read(1),'end')
                break
            if k=='static':
                _,name,t,inc=obj
                active=len(steps)
                require(not modes and active<2 and name==(plan['stepNames'][active] if large and 'stepNames' in plan else 'GRAV'+str(active+1)) and t==1 and inc>0,'step')
                v={q:Rows(path) for q in ('U','RF','RM','S','E')}
                steps.append(dict(step=name,time=t,increment=inc,S=v['S'],E=v['E'],
                                  fields={q:v[q] for q in ('U','RF','RM')}))
                for q in ('U','RF','RM'):channels[str(active)+'/'+q]=v[q]
                continue
            if k=='mode':
                _,i,hz=obj
                require(len(steps)==2 and i==len(modes)+1<=20 and math.isfinite(hz) and hz>0,'mode')
                active='M'+str(i)
                v={'U':Rows(path)}
                modes.append((i,hz,v['U']))
                channels['M/'+str(i)]=v['U']
                continue
            _,batch=obj
            step,q,name,z,sp=k
            require((not large or q!='E' or plan['strain']) and step==active and q in v and name in mesh and 0<len(batch)<=64,'scope')
            page=(pos,len(raw),digest(raw))
            part={}
            for row in batch:
                require(row[0]==name and type(row[1]) is int and row[-1] and
                        all(type(x) in (float,int) and math.isfinite(x) for x in row[-1]),'row')
                if q in ('S','E'):
                    _,e,ip,n,desc,x=row
                    zone,tag=cells[name,e]
                    require(z==zone and ip==1 and type(n) is int and n==sp>0 and
                            isinstance(desc,str) and 0<len(desc)<=96,'section')
                    require(sections.setdefault(tag,{}).setdefault(n,desc)==desc,'description')
                    key=f'{step}/{q}/{tag}/{n}'
                    part[key]=part.get(key,0)+1
                    section_ids[key]=tag
                else:require(z=='' and sp==0 and len(row)==3 and len(row[-1])==3,'node')
            for key,num in part.items():
                r=channels.setdefault(key,Rows(path))
                r.pages.append(page)
                r.count+=num
            v[q].pages.append(page)
            v[q].count+=len(batch)
            count+=len(batch)
            require(count<=limit,'rows')
    require(len(steps)==2 and modes and sections.keys()==groups.keys(),'coverage')
    stamp=sha.hexdigest()
    require(expected is None or expected==stamp,'journal changed')
    for tag,pts in sections.items():
        for n in pts:
            for step in (0,1):
                for q in components:
                    require(len(channels.get(f'{step}/{q}/{tag}/{n}',()))==len(groups[tag]),'coverage')
    if large:
        require(count==limit and len(modes)==plan['modes'] and
                {k:sorted(v) for k,v in sections.items()}==plan['points'],'channel plan')
        # Check one scalar at a time. Reject duplicate or missing labels even
        # in fields the phone has not requested. No full result object.
        for key,source in channels.items():
            ids=groups[section_ids[key]] if key in section_ids else nodes
            pending=set(ids)
            for row in source:
                identity=tuple(row[:2])
                if key in section_ids and cells[identity][1]!=section_ids[key]:continue
                require(identity in pending,'unexpected member')
                pending.remove(identity)
            require(not pending,'missing member')
    return dict(version=version,mesh=mesh,steps=steps,modes=modes,stamp=stamp,
                zones={tag:sorted(pts) for tag,pts in sections.items()},channels=channels,
                groups=groups,nodes=nodes,cells=cells,sections=sections)


def bind(data,state):
    require(set(data['mesh'])==set(state['meshes']),'instances')
    for name,m in data['mesh'].items():
        zones=state['meshes'][name]['regions']
        require(len(m['zones'])==len(zones) and
                all(sorted(m['zones']['R'+str(i)])==sorted(ids) for i,ids in enumerate(zones)),'region members')


def project(data,selector):
    root,last=selector.rsplit('/',1)
    element=selector in data['channels'] and '@' in selector
    if element:
        _,q,tag,n=selector.split('/')
        ids=data['groups'][tag]
        desc=data['sections'][tag][int(n)]
        source=data['channels'][selector]
    else:
        require(last in ('0','1','2') and root in data['channels'] and '@' not in root,'field')
        ids=data['nodes']
        desc=''
        source=data['channels'][root]
    values={}
    for row in source:
        identity=tuple(row[:2])
        if element and data['cells'][identity][1]!=tag:continue
        require(identity not in values,'duplicate')
        values[identity]=row[-1][0 if element else int(last)]
    require(len(values)==len(ids) and values.keys()==set(ids),'field membership')
    return ids,values,desc
