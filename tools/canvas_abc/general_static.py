"""Restricted solver language. Validate every keyword, option, field and reference in order."""
import re
import numpy as np
from sol101 import require
from general_geometry import number
from assembly_inventory import blocks


def validate(raw,view):
    # Do not reuse the survey parser for lexical validation: it ignores empty fields.
    text=raw.decode('ascii')
    records=[]
    for line in text.splitlines():
        s=line.strip()
        if not s or s.startswith('**'):continue
        require(len(line)<=240 and re.fullmatch(r'[A-Za-z0-9_., =+*-]+',s),'unsupported characters')
        fields=[z.strip() for z in s.split(',')]
        require(all(fields),'empty field outside execution subset')
        if s.startswith('*'):
            opts={}
            for field in fields[1:]:
                k,eq,v=field.partition('=')
                if field.upper()=='FIELD' and fields[0].upper()=='*OUTPUT':
                    opts['FIELD']=''
                    continue
                require(eq and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,39}',v),'simple identifiers required')
                opts[k.strip().upper()]=v.upper()
            records.append((fields[0][1:].upper(),opts,[]))
        else:
            require(records,'unexpected line')
            records[-1][2].append([a.upper() for a in fields])
    require(records==blocks(text),'parser disagreement')
    stream=iter(records)
    current=next(stream,None)
    def take(kind,keys='',count=0):
        nonlocal current
        require(current and current[0]==kind and set(current[1])==set(keys.split()) and
                (len(current[2])==count if count>=0 else len(current[2])>0),'expected '+kind+' within static subset')
        _,a,data=current
        current=next(stream,None)
        return a,data
    def at(k):return current and current[0]==k
    def real(s):
        require(re.fullmatch(r'[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:E[+-]?[0-9]+)?',s),'numeric field')
        return number(float(s),-1e8,1e8)
    def label(s):
        require(s.isdigit() and 0<int(s)<=99999999,'label')
        return int(s)
    if at('HEADING'):take('HEADING')
    materials=set()
    parts={}
    while at('PART'):
        part=take('PART','NAME')[0]['NAME']
        pts={}
        for row in take('NODE','',-1)[1]:
            n=label(row[0])
            require(len(row)==4 and n not in pts,'node')
            pts[n]=np.array(list(map(real,row[1:])))
        require(2<=len(pts)<=5000,'execution limit 5000 nodes')
        groups={}
        elements=set()
        adjacency={i:set() for i in pts}
        while at('ELEMENT'):
            a,r=take('ELEMENT','TYPE ELSET',-1)
            typ,g=a['TYPE'],a['ELSET']
            require(g not in groups and typ in ('B31','S3','S4R'),'element group')
            groups[g]=typ,r
            for row in r:
                e,*ns=map(label,row)
                require(e not in elements and len(set(ns))==len(ns)=={'B31':2,'S3':3,'S4R':4}[typ],'element')
                elements.add(e)
                for i in ns:adjacency[i].update(ns)
        todo=[next(iter(pts))]
        seen=set()
        while todo:
            i=todo.pop()
            if i in seen:continue
            seen.add(i)
            todo.extend(adjacency[i]-seen)
        require(seen==pts.keys() and len(elements)<=8000,'orphan node or disconnected mesh')
        while at('SHELL SECTION') or at('BEAM SECTION'):
            shell=at('SHELL SECTION')
            a,r=take('SHELL SECTION','ELSET MATERIAL',1) if shell else take('BEAM SECTION','ELSET MATERIAL SECTION',2)
            typ,elems=groups.pop(a['ELSET'])
            materials.add(a['MATERIAL'])
            if shell:
                require(typ in ('S3','S4R') and len(r[0])==1 and 0<real(r[0][0])<=10000,'shell thickness')
            else:
                require(typ=='B31' and a['SECTION']=='RECT' and len(r[0])==2 and
                        all(0<real(v)<=10000 for v in r[0]) and len(r[1])==3,'beam')
                axis=np.array(list(map(real,r[1])))
                for e,i,j in elems:
                    require(np.linalg.norm(np.cross(pts[int(i)]-pts[int(j)],axis))>1e-8,'beam orientation')
        require(not groups,'missing section')
        take('END PART')
        require(part not in parts,'duplicate part')
        parts[part]=pts
    take('ASSEMBLY','NAME')
    placed={}
    used_parts=set()
    while at('INSTANCE'):
        rows=len(current[2])
        require(rows<=1,'translation only')
        inst,tr=take('INSTANCE','NAME PART',rows)
        name=inst['NAME']
        part=inst['PART']
        require(name not in placed and part in parts and (not tr or len(tr[0])==3),'placement')
        shift=np.array([real(z) for z in tr[0]]) if tr else np.zeros(3)
        placed[name]={n:x+shift for n,x in parts[part].items()}
        used_parts.add(part)
        take('END INSTANCE')
    require(1<=len(placed)<=12 and used_parts==parts.keys() and sum(map(len,placed.values()))<=5000,
            'incomplete or oversized assembly')
    sets={}
    while at('NSET'):
        a,r=take('NSET','NSET INSTANCE',-1)
        ids=[label(z) for row in r for z in row]
        name=a['INSTANCE']
        require(a['NSET'] not in sets and set(ids)<=placed[name].keys() and len(ids)==len(set(ids)),'set')
        sets[a['NSET']]=[(name,i) for i in ids]
    def reference(k):
        name,i=k.split('.')
        n=label(i)
        require(n in placed[name],'unknown node')
        return name,n
    slaves={}
    masters=set()
    graph={k:{k} for k in placed}
    while at('EQUATION'):
        count,terms=take('EQUATION','',2)[1]
        x,d,c,y,e,f=terms
        a,b=reference(x),reference(y)
        require(count==['2'] and a[0]!=b[0] and real(c)==1 and real(f)==-1 and
                d==e and d in ('1','2','3','4','5','6'),'unit equation only')
        require(a not in masters and b not in slaves and
                np.linalg.norm(placed[a[0]][a[1]]-placed[b[0]][b[1]])<1e-8,'noncoincident or chained constraint')
        owner,dofs=slaves.setdefault(a,(b,set()))
        require(owner==b and d not in dofs,'duplicate constraint')
        dofs.add(d)
        masters.add(b)
        graph[a[0]].add(b[0])
        graph[b[0]].add(a[0])
    require(all(len(dofs)==6 for _,dofs in slaves.values()),'incomplete rigid joint')
    reach={next(iter(placed))}
    for _ in placed:reach=set.union(*(graph[n] for n in reach))
    require(reach==placed.keys(),'disconnected instances')
    take('END ASSEMBLY')
    while at('MATERIAL'):
        materials.remove(take('MATERIAL','NAME')[0]['NAME'])
        e,nu=take('ELASTIC','',1)[1][0]
        require(real(e)>0 and -.95<real(nu)<.499,'material')
    require(not materials,'missing material')
    step=take('STEP','NAME')[0]['NAME']
    dt,total=take('STATIC','',1)[1][0]
    require(.05<=real(dt)<=1 and real(total)==1,'static duration')
    constrained=set()
    for region,lo,hi in take('BOUNDARY','',-1)[1]:
        ns=sets[region]
        require(lo=='1' and hi=='6' and not constrained.intersection(ns) and not set(ns).intersection(slaves),'fixed DOFs 1..6 only')
        constrained.update(ns)
    force=np.zeros(3)
    used=set()
    for region,d,v in take('CLOAD','',-1)[1]:
        nodes=sets[region]
        require(d in ('1','2','3') and not constrained.intersection(nodes) and not set(nodes).intersection(slaves),'load conflicts with support')
        for i in nodes:
            require((i,d) not in used,'duplicate force')
            used.add((i,d))
        force[int(d)-1]+=len(nodes)*real(v)
    require(np.linalg.norm(force)>0,'nonzero resultant required')
    # Single explicit field output request. No file/restart controls.
    require(current==('OUTPUT',{'FIELD':''},[]),'field output')
    take('OUTPUT','FIELD')
    require(take('NODE OUTPUT','',1)[1]==[['U','RF','UR','RM']],'field variables')
    take('END STEP')
    require(current is None,'trailing keyword')
    order={o['name']:o['labels'] for o in view['objects']}
    require(order=={n:list(pts) for n,pts in placed.items()},'mesh labels')
    return order,[force.tolist()],step
