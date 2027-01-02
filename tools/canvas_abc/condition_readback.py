"""Independent readback of typed practice copy cards. No execution or job registration."""
from assembly_inventory import blocks, labels
from general_survey import decode
from sol101 import require


def study_cards(text):
    """Check physical material rows before blocks() drops blanks and empty fields."""
    table=None
    for number,raw in enumerate(text.splitlines(),1):
        line=raw.strip()
        if line.startswith('**'):
            continue  # Comments do not close the preceding table.
        if line.startswith('*'):
            key=line[1:].partition(',')[0].strip().upper()
            table=key if key in ('ELASTIC','DENSITY') else None
        elif table:
            require(line.strip(' ,\t'),f'empty *{table} record at line {number}')
    cards=blocks(text)
    for key,options,rows in cards:
        if key in ('ELASTIC','DENSITY'):
            require(rows,f'missing *{key} data')
            if key=='ELASTIC' and options.get('TYPE')=='ENGINEERING CONSTANTS':
                require(len(rows)%2==0,'incomplete *ELASTIC engineering constants')
    return cards


def verify(raw,manifest,state,steps,points):
    def number(x):
        return str(int(x)) if int(x)==x else str(x)
    sets={}
    surfaces={}
    methods={}
    anchors={}
    ties={}
    real={}
    plan={}
    part=step=None
    last=None
    for k,a,rows in study_cards(decode(raw)[0]):
        if k=='PART':part=a['NAME']
        if k=='END PART':part=None
        if part:continue
        if k=='NODE':
            for i,*coord in rows:real[int(i)]=tuple(map(float,coord))
        if k in ('NSET','ELSET') and a[k].startswith('CPX19'):
            require(a[k] not in sets,'readback set')
            sets[a[k]]=[a.get('INSTANCE',''),k=='ELSET',list(labels(a,rows))]
        if k=='SURFACE' and a['NAME'].startswith('CPX19'):
            surfaces[a['NAME']]=(a['TYPE'],rows)
        if k=='TIE':
            ties[a['NAME']]=(a['ADJUST'],rows)
        if k=='COUPLING':
            last=a['CONSTRAINT NAME']
            anchors[last]=(a['REF NODE'],a['SURFACE'])
        if k=='KINEMATIC':
            require(last and all(len(r)==2 and r[0]==r[1] for r in rows),'readback range')
            methods[last]=[int(r[0]) for r in rows]
            last=None
        if k=='STEP':
            step=a['NAME']
            require(step not in plan and a['NLGEOM']=='NO','readback step')
            plan[step]={}
        if k in ('BOUNDARY','DLOAD','CLOAD'):
            require(step and a=={'OP':'NEW'} and k not in plan[step],'readback history')
            plan[step][k]=rows
        if k=='END STEP':step=None
    require(points==real and sets=={t:v for t,*v in manifest},'readback membership')
    require(list(plan)==steps,'readback steps')
    operations={s:{} for s in steps}
    def surface(tag,side=None):
        return surfaces.pop(tag+'S')==('ELEMENT' if side else 'NODE',[[tag,side or '1.']])
    for i,r in enumerate(state['rows']):
        name='CPX19R'+str(i+1)
        t=r['kind']
        require(('** '+name+' '+r['name'].upper()+'\n').encode() in raw,'readback label')
        if t=='tie':
            require(ties.pop(name)==('YES' if r['adjust'] else 'NO',[[name+'BS',name+'AS']]) and
                    surface(name+'A',None if r['side']=='POINT' else r['side']) and surface(name+'B'),
                    'readback tie')
        elif t=='couple':
            require(anchors.pop(name)==(name+'A',name+'BS') and methods.pop(name)==sorted(r['dofs'])
                    and surface(name+'B'),'readback coupling')
        else:
            body=operations[steps[r['step']-1]]
            if t in ('fix','move'):
                body.setdefault('BOUNDARY',[]).extend([[name,str(k),str(k),number(r.get('value',0))]
                                                       for k in sorted(r['dofs'])])
            if t=='force':
                body.setdefault('CLOAD',[]).extend([[name,str(k+1),number(x)] for k,x in enumerate(r['xyz']) if x])
            if t=='pressure':
                body.setdefault('DLOAD',[]).append([name,'P',number(r['value'])])
            if t=='gravity':
                body.setdefault('DLOAD',[]).append(['GRAV',number(r['value']),*map(number,r['xyz'])])
    previous=set()
    for body in operations.values():
        current=set(body)
        for k in previous-current:body[k]=[]
        previous=current
    require(not (methods or anchors or ties or surfaces) and
            {s:{k:[[x.upper() for x in row] for row in v] for k,v in d.items()} for s,d in operations.items()}==plan,
            'readback analysis')
    return dict(sets=len(sets),members=sum(len(v[-1]) for v in sets.values()),points=len(points),
                conditions=len(state['rows']),steps=len(steps),staticOnly=True)
