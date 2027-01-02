"""Static input authoring only. No submission capability or job identifiers."""
import re
from assembly_inventory import blocks, labels
from sol101 import digest, require
from native_review09 import key, read, write
from pure_geo import clean, number


def supported(state):
    items=state['draft']['items']
    if len(items)!=1 or not state.get('readOnlyStudy'):
        return False
    m=state['meshes'][items[0]['id']]
    return (m['kind']=='shell' and not state['draft']['couplings'] and not state['draft']['ties']
            and len(m['frames'])==len(m['elements']))


def resolve(state,settings):
    require(supported(state),'single discrete shell required')
    require(type(settings)==dict and set(settings)=={'step','edge','point','force','strain'},'static fields')
    require(type(settings['step'])==str and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,39}',settings['step'])
            and type(settings['strain'])==bool,'invalid step or output')
    v=settings['force']
    require(type(v)==list and len(v)==3 and all(type(x) in (float,int) and abs(number(x))<=1e6 for x in v)
            and any(v),'invalid force')
    name=state['draft']['items'][0]['id']
    m=state['meshes'][name]
    def region(kind):
        idx=settings[kind]
        groups=m['mapping'][kind]
        require(type(idx)==int and 0<=idx<len(groups),'expired region')
        return sorted(groups[idx])
    edge,point=region('edge'),region('point')
    members={n for _,*ns in m['elements'] for n in ns}
    require(len(set(edge))==len(edge)>=2 and len(point)==1 and point[0] not in edge
            and set(edge+point)<=members,'invalid or overlapping regions')
    return name,edge,point


def generate(raw,state,settings):
    name,edge,point=resolve(state,settings)
    require(digest(raw)==state['proof'] and raw.count(b'*End Assembly')==1,'source drift')
    rows=[]
    for title,ids in [('CLAMP',edge),('TIP',point)]:
        rows.append('*Nset, nset='+title+', instance='+name)
        rows.extend(', '.join(map(str,ids[i:i+16])) for i in range(0,len(ids),16))
    body=raw.replace(b'*End Assembly',('\n'.join(rows)+'\n*End Assembly').encode('ascii'))
    step=['*Step, name='+settings['step'],'*Static','1., 1.','*Boundary','CLAMP, 1, 6, 0.','*Cload']
    step.extend('TIP, %d, %s'%(j,float(f)) for j,f in enumerate(settings['force'],1) if f)
    step+=['*Output, field, frequency=1','*Node Output','U, RF','*Element Output, directions=YES',
           'S, E' if settings['strain'] else 'S','*End Step']
    return body.rstrip(b'\r\n')+('\n'.join(['']+step+[''])).encode('ascii')


def inspect(data,raw,state,settings):
    name,edge,point=resolve(state,settings)
    require(digest(raw)==state['proof'],'model hash')
    base=blocks(raw.decode('ascii'))
    parsed=blocks(data.decode('ascii'))
    pos=next(i for i,r in enumerate(base) if r[0]=='END ASSEMBLY')
    require(parsed[:pos]+parsed[pos+2:len(base)+2]==base,'model or ply drift')
    for row,title,ids in zip(parsed[pos:pos+2],['CLAMP','TIP'],[edge,point]):
        kind,opts,records=row
        require(kind=='NSET' and opts==dict(INSTANCE=name.upper(),NSET=title)
                and sorted(labels(opts,records))==ids,'region mismatch')
    tail=parsed[len(base)+2:]
    require([k for k,_,_ in tail]==['STEP','STATIC','BOUNDARY','CLOAD','OUTPUT','NODE OUTPUT',
            'ELEMENT OUTPUT','END STEP'],'step structure')
    require(tail[0][1]==dict(NAME=settings['step'].upper()) and tail[2][2]==[['CLAMP','1','6','0.']]
            and tail[5][2]==[['U','RF']] and tail[6][2]==[['S','E'] if settings['strain'] else ['S']],
            'static readback')
    require([(n,int(i),float(f)) for n,i,f in tail[3][2]]==
            [('TIP',j,x) for j,x in enumerate(settings['force'],1) if x],'load mismatch')
    require(data==generate(raw,state,settings),'static byte drift')
    return dict(settings=settings,instance=name,clamped=len(edge),tip=point[0],proof=digest(data),
                revision=state['version'],source=state['proof'],eligible=False)


def restore(path,state):
    if not supported(state):
        return
    restore_copy(path,state,'static','Static.inp',inspect)


def restore_copy(path,state,kind,filename,check):
    state[kind+'Editor']=True
    copies=sorted(p for p in path.iterdir() if re.fullmatch(kind+'-[0-9]{3}',p.name))
    if not copies:
        return
    require([p.name for p in copies]==[kind+'-%03d'%i for i in range(1,len(copies)+1)],'study history')
    folder=clean(copies[-1])
    record=read(clean(folder/'record.json'))
    data=clean(folder/filename).read_bytes()
    raw=clean(path/'Assembly.inp').read_bytes()
    if kind=='gravity' and check is inspect_gravity:
        check=restore_gravity
    result=check(data,raw,state,record['settings'])
    require(record==dict(result,sequence=len(copies)),'stale study copy')
    state[kind+'Copy']=record


def export(path,state,q,kind='static',filename='Static.inp',build=generate,check=inspect):
    from tempfile import TemporaryDirectory
    from pathlib import Path
    old=state.get(kind+'Copy',{})
    seq=old.get('sequence',0)+1
    require(seq<=50 and q['base']==state['version'] and q['proof']==state.get('proof')
            and q['previous']==key(old),'stale study request')
    raw=clean(path/'Assembly.inp').read_bytes()
    data=build(raw,state,q['settings'])
    require(digest(data)!=old.get('proof'),'unchanged study')
    with TemporaryDirectory(dir=path) as temp:
        stage=Path(temp)/'copy'
        stage.mkdir()
        dest=stage/filename
        dest.write_bytes(data)
        record=check(dest.read_bytes(),raw,state,q['settings'])
        write(stage/'record.json',dict(record,sequence=seq),create=True)
        stage.rename(path/(kind+'-%03d'%seq))


def mixed(state):
    draft=state['draft']
    return (bool(state.get('readOnlyStudy') and draft['ties'] and draft['couplings'])
            and {m['kind'] for m in state['meshes'].values()}=={'shell','wire'}
            and all(not c.get('join') and 'control' not in c and c['dofs']==[1,2,3,4,5,6]
                    for c in draft['couplings']))


def mixed_regions(state,s):
    import deck28
    require(mixed(state) and type(s)==dict and set(s)=={'instance','edge','rp','forces','modes'},
            'mixed study scope')
    meshes=state['meshes']
    draft=state['draft']
    name=s['instance']
    require(type(name)==str and name in meshes and meshes[name]['kind']=='shell','shell support')
    i=s['edge']
    edges=meshes[name]['mapping']['edge']
    require(type(i)==int and 0<=i<len(edges),'stale edge')
    clamp=sorted(edges[i])
    world={x['id']:deck28._world(x,meshes[x['id']]) for x in draft['items']}
    require(len(set(clamp))==len(clamp)>=2 and any(
        abs(a-b)>1e-8 for n in clamp for a,b in zip(world[name][n],world[name][clamp[0]])),
        'degenerate clamp')
    require(type(s['rp'])==int and 1<=s['rp']<=len(draft['couplings']),'invalid RP')
    for tie in draft['ties']:
        if tie['slave'][0]==name:
            require(set(clamp).isdisjoint(deck28._members(meshes,tie['slave'],('edge',))),
                    'clamp on Tie slave')
    for c in draft['couplings']:
        members=deck28.targets(c,meshes,world)
        require(len(set(members))>=2,'empty or single-node coupling')
        if c['region'][0]==name:
            require(set(clamp).isdisjoint(members),'clamp overlaps coupling')
    require(type(s['modes'])==int and 1<=s['modes']<=20,'mode count')
    require(type(s['forces'])==list and len(s['forces'])==2,'two static steps required')
    for v in s['forces']:
        require(type(v)==list and len(v)==3 and all(
            type(x) in (float,int) and abs(number(x))<=1e6 for x in v) and any(v),'invalid force')
    return name,clamp


def section_requests(state):
    # Request the two outer faces of every ply, not just the laminate envelope.
    for item in state['draft']['items']:
        for j,a in enumerate(item['attrs']):
            ref=item['id']+'.R'+str(j)
            count=len(a.get('plies',[]))
            points=[3*k+n for k in range(count) for n in (1,3)]
            import laminate23
            if laminate23.topology(state):
                import four26
                points=four26.points(a) if four26.enabled(state) else laminate23.region_points(a)
            yield ref,points


def mixed_input(raw,state,s):
    import deck28
    name,clamp=mixed_regions(state,s)
    require(digest(raw)==state['proof'] and raw.count(b'*End Assembly')==1,'source drift')
    deck28.audit(raw,state['draft'],state['meshes'])
    nset=['*Nset, nset=SUPPORT, instance='+name,*deck28._chunks(clamp)]
    model=raw.replace(b'*End Assembly',('\n'.join(nset)+'\n*End Assembly').encode('ascii'))
    rows=['*Boundary','SUPPORT, 1, 6, 0.']
    for step,v in enumerate(s['forces'],1):
        rows+=['*Step, name=STATIC%d'%step,'*Static','1., 1.','*Cload, op=NEW']
        rows+=['RP%d, %d, %s'%(s['rp'],j,float(x)) for j,x in enumerate(v,1) if x]
        rows+=['*Output, field, frequency=1','*Node Output','U, RF']
        for ref,points in section_requests(state):
            rows.append('*Element Output, directions=YES, elset='+ref)
            if points:
                rows.append(', '.join(map(str,points)))
            rows.append('S, E')
        rows.append('*End Step')
    rows+=['*Step, name=MODES, perturbation','*Frequency, eigensolver=LANCZOS',
           str(s['modes'])+',','*Output, field','*Node Output','U','*End Step']
    return model+('\n'.join(rows)+'\n').encode('ascii')


def inspect_mixed(data,raw,state,s):
    name,clamp=mixed_regions(state,s)
    base=blocks(raw.decode('ascii'))
    rows=blocks(data.decode('ascii'))
    n=next(i for i,b in enumerate(base) if b[0]=='END ASSEMBLY')
    require(rows[:n]+rows[n+1:len(base)+1]==base,'model changed')
    k,opt,records=rows[n]
    require(k=='NSET' and opt=={'NSET':'SUPPORT','INSTANCE':name.upper()}
            and sorted(labels(opt,records))==clamp,'support mismatch')
    tail=rows[len(base)+1:]
    require(tail[0]==('BOUNDARY',{},[['SUPPORT','1','6','0.']]),'restraint mismatch')
    sections=list(section_requests(state))
    tail=tail[1:]
    for v in s['forces']:
        width=6+len(sections)
        part,tail=tail[:width],tail[width:]
        require([r[0] for r in part]==['STEP','STATIC','CLOAD','OUTPUT','NODE OUTPUT']+
                ['ELEMENT OUTPUT']*len(sections)+['END STEP'] and part[2][1]=={'OP':'NEW'}
                and part[4][2]==[['U','RF']],'output mismatch')
        for (ref,points),block in zip(sections,part[5:-1]):
            records=([list(map(str,points))] if points else [])+[['S','E']]
            require(block[1]==dict(DIRECTIONS='YES',ELSET=ref) and block[2]==records,
                    'section output mismatch')
        require([(ref,int(dof),float(x)) for ref,dof,x in part[2][2]]==
                [('RP%d'%s['rp'],j,x) for j,x in enumerate(v,1) if x],'RP force mismatch')
    require([r[0] for r in tail]==['STEP','FREQUENCY','OUTPUT','NODE OUTPUT','END STEP']
            and tail[1][2]==[[str(s['modes'])]] and tail[3][2]==[['U']],'frequency mismatch')
    require(data==mixed_input(raw,state,s),'mixed study drift')
    return dict(settings=s,clamped=len(clamp),proof=digest(data),source=state['proof'],
                revision=state['version'],eligible=False)

# Geometry-stage diagnostic only. No job or execution lock is issued here.
def gravity_scope(state):
    import laminate23
    if laminate23.topology(state):return True
    return bool(state.get('proof') and len(state['meshes']) > 1 and
                {m['kind'] for m in state['meshes'].values()} == {'shell', 'wire'})


def gravity_regions(state, settings):
    import deck28
    require(gravity_scope(state) and type(settings) is dict and
            set(settings)=={'supports','steps','modes'}, 'gravity scope')
    ms, draft = state['meshes'], state['draft']
    world = {i['id']: deck28._world(i, ms[i['id']]) for i in draft['items']}
    blocked = set()
    for tie in draft['ties']:
        r = tie['slave']
        blocked.update((r[0], n) for n in deck28._members(ms, r, ('edge',)))
    for c in draft['couplings']:
        nodes = deck28.targets(c, ms, world)
        require(len(nodes) >= 2, 'single node coupling')
        blocked.update((c['region'][0], n) for n in nodes)
        if 'control' in c:
            r = c['control']
            blocked.update((r[0], n) for n in deck28._members(ms, r, ('point',)))
    result = {}
    supports = settings['supports']
    require(type(supports) is list and 1 <= len(supports) <= 64, 'select fixed edges')
    for r in supports:
        require(type(r) is list and len(r)==3 and type(r[0]) is str and
                r[0] in ms and r[1]=='edge' and type(r[2]) is int and
                0 <= r[2] < len(ms[r[0]]['mapping']['edge']), 'invalid fixed edge')
        name = r[0]
        nodes = deck28._members(ms, r, ('edge',))
        group = result.setdefault(name, set())
        require(len(nodes)>=2 and group.isdisjoint(nodes), 'duplicate support')
        require(not any((name, n) in blocked for n in nodes), 'support overlaps connection')
        group.update(nodes)
    require(type(settings['modes']) is int and 1 <= settings['modes'] <= 20, 'mode count')
    steps = settings['steps']
    require(type(steps) is list and len(steps)==2, 'two gravity steps')
    for v in steps:
        require(type(v) is list and len(v)==4 and all(type(x) in (int,float) and
                abs(x)<=1e7 for x in v) and v[0]>0 and
                abs(sum(x*x for x in v[1:])-1)<1e-10, 'unit gravity direction required')
    return {name:sorted(group) for name,group in result.items()}


def gravity_input(raw,state,s,*,legacy=False):
    import deck28
    groups = gravity_regions(state,s)
    require(digest(raw)==state['proof'] and raw.count(b'*End Assembly')==1,'source drift')
    deck28.audit(raw,state['draft'],state['meshes'])
    if not legacy:
        from frames29 import project_shell_axes
        raw=project_shell_axes(raw,state['draft'],state['meshes'])
    sets, rows = [], ['*Boundary']
    for name,nodes in groups.items():
        tag = 'FIX'+name
        sets.extend(['*Nset, nset='+tag+', instance='+name, *deck28._chunks(nodes)])
        rows.append(tag+', 1, 6, 0.')
    model=raw.replace(b'*End Assembly', ('\n'.join(sets)+'\n*End Assembly').encode('ascii'))
    for i,v in enumerate(s['steps'],1):
        rows += ['*Step, name=GRAV%d'%i, '*Static','1., 1.','*Dload, op=NEW',
                 ', GRAV, '+', '.join(str(float(x)) for x in v),
                 '*Output, field','*Node Output','U, RF, RM']
        for ref, points in section_requests(state):
            rows.append('*Element Output, directions=YES, elset='+ref)
            if points:
                rows.append(', '.join(map(str,points)))
            rows.append('S, E')
        rows.append('*End Step')
    rows += ['*Step, name=MODES, perturbation','*Frequency, eigensolver=LANCZOS',
             str(s['modes'])+',','*Output, field','*Node Output','U','*End Step']
    return model+('\n'.join(rows)+'\n').encode('ascii')


def restore_gravity(data,raw,state,s):
    # Preserve earlier exports for review only. Never issue a new execution lock for them.
    legacy=data==gravity_input(raw,state,s,legacy=True) and data!=gravity_input(raw,state,s)
    if legacy:
        state['gravityLegacy']=True
    return inspect_gravity(data,raw,state,s,legacy=legacy)


def inspect_gravity(data,raw,state,s,*,legacy=False):
    require(data==gravity_input(raw,state,s,legacy=legacy),'gravity study drift')
    groups = gravity_regions(state,s)
    rows = blocks(data.decode('ascii'))
    for name,nodes in groups.items():
        found = [r for k,o,r in rows if k=='NSET' and o==dict(NSET='FIX'+name,INSTANCE=name)]
        require(len(found)==1 and [int(x) for line in found[0] for x in line]==nodes,'support mismatch')
    loads = [r for k,o,r in rows if k=='DLOAD' and o=={'OP':'NEW'}]
    require(len(loads)==2 and all(len(r)==1 and r[0][:1]==['GRAV'] and
            list(map(float,r[0][1:]))==v for r,v in zip(loads,s['steps'])), 'gravity mismatch')
    require([r for k,o,r in rows if k=='FREQUENCY']==[[[str(s['modes'])]]],'frequency mismatch')
    return dict(settings=s,clamped=sum(map(len,groups.values())),proof=digest(data),
                source=state['proof'],revision=state['version'],eligible=False)

def review_scope(state):
    # Shell parts can carry their own beam edges. This is never an execution gate.
    return bool(state.get('proof') and len(state['meshes'])>1 and
                {m['kind'] for m in state['meshes'].values()} in ({'shell'},{'shell','wire'}))


def review_regions(state,s):
    """Review-only per-DOF candidate set. Never part of the solver lock protocol."""
    import math
    require(review_scope(state) and type(s) is dict and
            set(s)=={'regions','exclude','steps','modes'} and type(s['exclude']) is bool,'review scope')
    require(type(s['regions']) is list and 1<=len(s['regions'])<=64,'select supports')
    require(type(s['modes']) is int and 1<=s['modes']<=20,'mode count')
    require(type(s['steps']) is list and len(s['steps'])==2,'two steps required')
    for v in s['steps']:
        require(type(v) is list and len(v)==4 and all(type(x) in (int,float) and abs(x)<=1e7 for x in v)
                and v[0]>0 and math.hypot(*v[1:])>0,'invalid gravity')
    occupied=set()
    groups=[]
    conflicts=set()
    for r in s['regions']:
        require(type(r) is list and len(r)==4,'support format')
        name,kind,i,mask=r
        require(type(name) is str and name in state['meshes'] and kind in ('all','point','edge','face')
                and type(i) is int and i>=0 and type(mask) is list and mask
                and all(type(d) is int and 1<=d<=6 for d in mask) and mask==sorted(set(mask)),'invalid support')
        m=state['meshes'][name]
        if kind=='all':
            require(i==0,'instance reference')
            ids=[v[0] for v in m['nodes']]
        else:
            require(i<len(m['mapping'][kind]),'stale support')
            ids=m['mapping'][kind][i]
        require(ids and len(ids)==len(set(ids)),'empty or duplicate region')
        for dof in mask:
            keys={(name,n,dof) for n in ids}
            require(keys.isdisjoint(occupied),'duplicate support')
            occupied.update(keys)
            hits=set()
            for link in state['supportScreen'][name]:
                if dof in link['dofs']:
                    hits.update(link['nodes'])
            hits.intersection_update(ids)
            conflicts.update((name,n,dof) for n in hits)
            kept=sorted(set(ids)-hits)
            require(kept,'no independent support remaining')
            groups.append((name,dof,kept))
    require(s['exclude']==bool(conflicts),'support overlap or stale exclusion')
    return groups,conflicts


def review_input(raw,state,s):
    import deck28
    groups,_=review_regions(state,s)
    require(digest(raw)==state['proof'] and raw.count(b'*End Assembly')==1,'assembly mismatch')
    deck28.audit(raw,state['draft'],state['meshes'])
    sets=['** Diagnostic only - no execution lock']
    rows=['*Boundary']
    for j,(name,dof,nodes) in enumerate(groups):
        tag='PREVIEW%d'%j
        sets+=['*Nset, nset='+tag+', instance='+name,*deck28._chunks(nodes)]
        rows.append('%s, %d, %d, 0.'%(tag,dof,dof))
    for k,v in enumerate(s['steps'],1):
        rows+=['*Step, name=REVIEW%d'%k,'*Static','1., 1., 1E-05, 1.','*Dload, op=NEW',
               ', GRAV, '+', '.join(str(float(x)) for x in v),'*Output, field','*Node Output','U, RF, RM']
        for item in state['draft']['items']:
            for i,a in enumerate(item['attrs']):
                rows.append('*Element Output, directions=YES, elset=%s.R%d'%(item['id'],i))
                if 'plies' in a:
                    rows.append(', '.join(str(3*j+2) for j in range(len(a['plies']))))
                rows.append('S')
        rows.append('*End Step')
    rows+=['*Step, name=MODES, perturbation','*Frequency, eigensolver=LANCZOS',
           str(s['modes'])+',','*Output, field','*Node Output','U','*End Step']
    return raw.replace(b'*End Assembly', ('\n'.join(sets)+'\n*End Assembly').encode('ascii'))+('\n'.join(rows)+'\n').encode('ascii')


def inspect_review(data,raw,state,s):
    import math
    require(data==review_input(raw,state,s),'review drift')
    groups,hits=review_regions(state,s)
    rows=blocks(data.decode('ascii'))
    for j,(name,dof,nodes) in enumerate(groups):
        found=[r for k,o,r in rows if k=='NSET' and o==dict(NSET='PREVIEW%d'%j,INSTANCE=name)]
        require(len(found)==1 and [int(n) for row in found[0] for n in row]==nodes,'support drift')
    return dict(settings=s,source=state['proof'],revision=state['version'],proof=digest(data),
                eligible=False,excluded=len(hits),excludedNodes=len({p[:2] for p in hits}),
                supported=len({(name,n) for name,dof,nodes in groups for n in nodes}),
                norms=[math.hypot(*v[1:]) for v in s['steps']])
