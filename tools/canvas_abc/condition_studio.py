"""Typed, export-only static conditions for paired, PC-authorized assemblies."""
import math
import re
from collections import defaultdict

import numpy as np

from assembly_inventory import blocks, labels
from condition_readback import study_cards
from general_copy import safe_headers
from general_survey import report, decode
from region_audit09 import projection
from sol101 import digest, require


def schema(obj, fields):
    require(type(obj) is dict and set(obj)==set(fields.split()), 'schema')


def scalar(x):
    require(type(x) in (int, float) and abs(x)<=1e9 and math.isfinite(x), 'number')
    return x


def printed(x):
    scalar(x)
    return str(int(x)) if x==int(x) else repr(x)


def vector(v):
    require(type(v) is list and len(v)==3, 'vector')
    return tuple(map(scalar,v))


def identifier(x):
    require(type(x) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_-]{0,31}', x), 'name')
    return x.upper()


def unique(seq):
    require(len(seq)==len(set(seq)), 'duplicate')
    return seq


def integers(values):
    require(type(values) is list and 1<=len(values)<=80000 and all(type(i) is int and i>0 for i in values), 'empty')
    return unique(values)


def blank(raw):
    """Explicit exercise fork. Preserve the model, drop the entire old analysis or refuse."""
    text=decode(raw)[0]
    safe_headers(text)
    cards=study_cards(text)
    names=[k for k,_,_ in cards]
    require(names.count('ASSEMBLY')==names.count('END ASSEMBLY')==1 and
            not set(names)&{'EQUATION','CLOAD'}, 'profile')
    require(not re.search(r'(?i)\bCPX19',text), 'reserved')
    if 'STEP' in names:
        from registered_analysis import describe
        describe(raw,report(raw)['info'])
        allowed={'STEP','STATIC','FREQUENCY','DLOAD','RESTART','OUTPUT','NODE OUTPUT','ELEMENT OUTPUT','END STEP'}
        require(not set(names[:names.index('STEP')])&(allowed-{'STEP'}),'history before step')
        require(names[-1]=='END STEP' and set(names[names.index('STEP'):])<=allowed,'profile')
    else:
        require(not set(names)&{'STATIC','FREQUENCY','DLOAD','RESTART','OUTPUT','NODE OUTPUT',
                                'ELEMENT OUTPUT','END STEP','BOUNDARY','COUPLING','TIE','KINEMATIC'}, 'profile')
    markers=list(re.finditer(rb'(?m)^[ \t]*\*(?!\*)[^\r\n]+',raw))
    require(len(markers)==len(names), 'headers')
    buf=[raw[:markers[0].start()]]
    for i,tag in enumerate(names):
        if tag=='STEP':
            break
        if tag not in ('TIE','COUPLING','KINEMATIC','BOUNDARY'):
            buf.append(raw[markers[i].start():markers[i+1].start() if i+1<len(markers) else len(raw)])
    return b''.join(buf),{k:names.count(k) for k in ('STEP','BOUNDARY','TIE','COUPLING','DLOAD')}


class Study:
    def __init__(self, raw):
        self.proof=digest(raw)
        self.base,self.removed=blank(raw)
        self.view=report(self.base)
        self.objects={o['name']:o for o in self.view['objects']}
        self.coords={}
        self.cells={}
        self.groups={}
        self.points={}
        self.rp_names={}
        self.revs={}
        for name,o in self.objects.items():
            self.coords[name]=dict(zip(o['labels'],map(tuple,o['xyz'])))
            self.cells[name]={e:tuple(o['labels'][i] for i in ids) for e,_,ids in o['faces']}
            self.revs[name]=digest((self.proof+'\n'+name).encode())
        scope=''
        inst=''
        assembly_sets=defaultdict(set)
        for k,a,rows in blocks(decode(self.base)[0]):
            if k=='PART':scope=a['NAME']
            if k=='END PART':scope=''
            if k=='INSTANCE':inst=a['NAME']
            if k=='END INSTANCE':inst=''
            if k=='NODE':
                require(not inst and (not a or scope and set(a)=={'NSET'}), 'implicit')
                if not scope:
                    for n,*xyz in rows:
                        i=int(n)
                        require(0<i<999999999 and i not in self.points, 'rp')
                        self.points[i]=vector(list(map(float,xyz)))
            # Include memberships defined directly on part *Node / *Element blocks.
            # A second definition of the same set is deliberately unsupported.
            implicit={'NODE':'NSET','ELEMENT':'ELSET'}.get(k)
            if implicit and implicit in a:
                require(scope and not inst,'implicit')
                k=implicit
                members={int(r[0]) for r in rows}
            elif k in ('NSET','ELSET'):
                members=set(labels(a,rows))
            else:
                continue
            if not scope:
                # A multi-instance assembly set is exposed as separate, named instance slices.
                previous=assembly_sets[k,a[k]]
                owner=a.get('INSTANCE')
                require(not previous or (owner and None not in previous and owner not in previous),
                        'duplicate assembly set')
                previous.add(owner)
            require(not inst and not (scope and 'INSTANCE' in a),'scope')
            kind='node' if k=='NSET' else 'face'
            who=[n for n,o in self.objects.items() if o['part']==scope] if scope else [a.get('INSTANCE')]
            for owner in who:
                if not owner:
                    require(kind=='node' and members and members<=self.points.keys(), 'assembly set')
                    if len(members)==1:
                        require(a[k] not in self.rp_names, 'rp')
                        self.rp_names[a[k]]=next(iter(members))
                    continue
                require(owner in self.objects and members and
                        members<=(self.coords if kind=='node' else self.cells)[owner].keys(),'members')
                key=(owner,kind,('part/' if scope else 'instance/')+a[k])
                require(key not in self.groups,'duplicate set')
                self.groups[key]=sorted(members)
        self.next_id=max(self.points,default=0)+1
        self.claims={}
        self.conflicts=[]
        self.budget=0

    def model(self):
        return dict(revision=self.proof,removed=self.removed,objects=self.view['objects'],
                    info=dict(overlap=[],issues=[]),refs=self.revs,
                    sets=[list(k)+[v] for k,v in self.groups.items()],
                    points=[dict(name=g,xyz=self.points[n]) for g,n in self.rp_names.items()])

    def region(self,ref,faces=False):
        require(type(ref) is dict,'region')
        if 'rp' in ref:
            schema(ref,'rp')
            require(not faces and ref['rp'] in self.rp_names,'rp')
            return '',[self.rp_names[ref['rp']]]
        schema(ref,'instance mesh kind ids')
        who,kind,ids=ref['instance'],ref['kind'],ref['ids']
        require(who in self.objects and self.revs[who]==ref['mesh'],'stale instance')
        xyz,elems=self.coords[who],self.cells[who]
        if kind in ('nodeSet','faceSet'):
            kind=kind[:-3]
            require(type(ids) is str and (who,kind,ids) in self.groups,'unknown set')
            ids=self.groups[who,kind,ids]
        require(type(ids) is list,'selection')
        self.budget+=len(ids)
        require(self.budget<=250000,'selection limit')
        if kind=='node':
            result=set(integers(ids))
            require(not faces and result<=xyz.keys(),'node')
        elif kind=='edge':
            require(not faces and type(ids) is list and ids,'edge')
            result=set()
            for pair in ids:
                require(type(pair) is list and len(pair)==2 and all(type(i) is int for i in pair),'edge')
                e,i=pair
                require(e in elems and 0<=i<(1 if len(elems[e])==2 else len(elems[e])),'edge')
                nodes=elems[e]
                result.update((nodes[i],nodes[(i+1)%len(nodes)]))
        else:
            require(kind=='face' and set(integers(ids))<=elems.keys() and
                    all(len(elems[e])>=3 for e in ids),'face')
            result=set(ids) if faces else {i for e in ids for i in elems[e]}
        require(result,'empty')
        return who,sorted(result)

    def points_of(self,region):
        who,ids=region
        table=self.coords[who] if who else self.points
        return np.array([table[i] for i in ids])

    def claim(self,reg,dofs,name,step=0):
        for n in reg[1]:
            for dof in dofs:
                k=(reg[0],n,dof)
                prior=self.claims.setdefault(k,{})
                if prior and (not step or 0 in prior or step in prior):
                    if len(self.conflicts)<16:
                        self.conflicts.append(dict(instance=k[0],node=n,dof=dof,step=step,
                            first=prior.get(0,prior.get(step,next(iter(prior.values())))),second=name))
                prior[step]=name

    def build(self,state):
        if isinstance(state,dict) and 'analysis' in state:
            from study20 import extend
            body={k:v for k,v in state.items() if k!='analysis'}
            buf,result=self.build(body)
            if buf is None:return buf,result
            return extend(self,buf,body,state['analysis'],result)
        schema(state,'steps points rows')
        steps,points,rows=state['steps'],state['points'],state['rows']
        for seq,limit in [(steps,8),(points,64),(rows,128)]:
            require(type(seq) is list and len(seq)<=limit,'size')
        steps=unique(list(map(identifier,steps)))
        require(steps,'steps')
        unique([identifier(r['name']) for r in rows])
        head=[];links=[]
        output=[dict(BOUNDARY=[],CLOAD=[],DLOAD=[]) for _ in steps]
        manifest=[]
        for point in points:
            schema(point,'name xyz')
            tag=identifier(point['name'])
            require(tag not in self.rp_names and self.next_id<1000000000,'rp')
            p=self.next_id
            self.rp_names[tag]=p
            self.next_id+=1
            self.points[p]=vector(point['xyz'])
            head.extend(['*Node',str(p)+', '+', '.join(map(printed,self.points[p]))])
        def group(region,tag,face=False):
            instance,ids=region
            prefix='Elset' if face else 'Nset'
            head.append('*'+prefix+', '+prefix+'='+tag+(', instance='+instance if instance else ''))
            for j in range(0,len(ids),12):
                head.append(', '.join(map(str,ids[j:j+12])))
            manifest.append([tag,instance,face,ids])
            return tag
        def surface(tag,reg,side=None):
            name=tag+'S'
            group(reg,tag,side is not None)
            head.extend(['*Surface, type='+('ELEMENT' if side else 'NODE')+', name='+name,tag+', '+(side or '1.')])
            return name
        force=set()
        used=set()
        dependencies=[]
        def dependent(src,dst,dofs):
            # Store group edges. Avoid materializing the all-to-all node graph.
            dependencies.append((src,dst,set(dofs)))
        for i,r in enumerate(rows):
            name=identifier(r['name'])
            t=r['kind']
            label='CPX19R'+str(i+1)
            title='** '+label+' '+name
            if t=='tie':
                schema(r,'name kind main secondary side adjust')
                side=r['side']
                require(type(r['adjust']) is bool and side in ('SPOS','SNEG','POINT'),'tie')
                main=self.region(r['main'],side!='POINT')
                slave=self.region(r['secondary'])
                pts=self.points_of(slave)
                if side=='POINT':
                    require(not main[0] and not slave[0] and main!=slave and
                            np.linalg.norm(pts-self.points_of(main))<=1e-6,'point tie')
                else:
                    require(main[0]!=slave[0] and slave[0],'self tie')
                    tri=[]
                    for eid in main[1]:
                        p=self.cells[main[0]][eid]
                        xyz=self.points_of((main[0],p))
                        tri.append(xyz[:3])
                        if len(p)==4:tri.append(xyz[[0,2,3]])
                    check=projection(pts,tri)
                    require(not check['outside'] and check['maxGap']<=.001,'projection')
                main_nodes=main if side=='POINT' else self.region(r['main'])
                dependent(slave,main_nodes,range(1,7))
                self.claim(slave,range(1,7),name)
                a=surface(label+'A',main,None if side=='POINT' else side)
                b=surface(label+'B',slave)
                options=', type=NODE TO SURFACE, no thickness, position tolerance=0.00001' if getattr(self,'midsurface',False) and not r['adjust'] and side!='POINT' else ''
                links.extend([title,'*Tie, name='+label+', adjust='+('YES' if r['adjust'] else 'NO')+options,b+', '+a])
            elif t=='couple':
                schema(r,'name kind anchor region dofs')
                anchor=self.region(r['anchor'])
                dep=self.region(r['region'])
                require(len(anchor[1])==1 and dep[0] and
                        (anchor[0]!=dep[0] or anchor[1][0] not in dep[1]),'anchor')
                dofs=sorted(integers(r['dofs']))
                require(max(dofs)<=6 and (anchor[0],anchor[1][0]) not in used,'coupling')
                used.add((anchor[0],anchor[1][0]))
                dependent(dep,anchor,dofs)
                self.claim(dep,dofs,name)
                a=group(anchor,label+'A')
                b=surface(label+'B',dep)
                links.extend([title,'*Coupling, constraint name='+label+', ref node='+a+', surface='+b,
                              '*Kinematic',*[str(k)+', '+str(k) for k in dofs]])
            else:
                idx=r['step']
                require(type(idx) is int and 1<=idx<=len(steps),'step')
                out=output[idx-1]
                if t=='gravity':
                    schema(r,'name kind step value xyz')
                    v=vector(r['xyz'])
                    require(0<scalar(r['value'])<1e6 and abs(math.hypot(*v)-1)<2e-5,'direction')
                    require((idx,'GRAV') not in force,'duplicate gravity')
                    force.add((idx,'GRAV'))
                    out['DLOAD'] += [title,', GRAV, '+printed(r['value'])+', '+', '.join(map(printed,v))]
                    continue
                reg=self.region(r['region'],t=='pressure')
                g=group(reg,label,t=='pressure')
                if t in ('fix','move'):
                    schema(r,'name kind step region dofs'+(' value' if t=='move' else ''))
                    dofs=sorted(integers(r['dofs']))
                    require(max(dofs)<=6 and (t!='move' or len(dofs)==1),'dof')
                    val=0 if t=='fix' else scalar(r['value'])
                    self.claim(reg,dofs,name,idx)
                    out['BOUNDARY'] += [title,*[f'{g}, {k}, {k}, {printed(val)}' for k in dofs]]
                elif t=='force':
                    schema(r,'name kind step region xyz')
                    v=vector(r['xyz'])
                    require(any(v),'force')
                    for k,x in enumerate(v,1):
                        if not x:continue
                        for n in reg[1]:
                            key=(idx,reg[0],n,k)
                            require(key not in force,'duplicate force')
                            force.add(key)
                    out['CLOAD'] += [title,*[f'{g}, {k}, {printed(x)}' for k,x in enumerate(v,1) if x]]
                else:
                    require(t=='pressure','type')
                    schema(r,'name kind step region value')
                    require(scalar(r['value'])!=0,'pressure')
                    for n in reg[1]:
                        key=(idx,reg[0],n,'P')
                        require(key not in force,'duplicate pressure')
                        force.add(key)
                    out['DLOAD'] += [title,f"{g}, P, {printed(r['value'])}"]
        for dof in range(1,7):
            source={}
            for i,(slave,_,keys) in enumerate(dependencies):
                if dof in keys:
                    for n in slave[1]:source[slave[0],n]=i
            edges={}
            for i,(_,main,keys) in enumerate(dependencies):
                if dof in keys:
                    edges[i]={source[main[0],n] for n in main[1] if (main[0],n) in source}
            while edges:
                leaves={i for i,d in edges.items() if not d}
                require(leaves,'cycle')
                edges={i:d-leaves for i,d in edges.items() if i not in leaves}
        if self.conflicts:
            return None,dict(error='conflict',conflicts=self.conflicts)
        require(not any(o['bad'] for o in self.view['objects']),'quality')
        tail=[]
        prior=set()
        for step,items in zip(steps,output):
            require(items['BOUNDARY'] and (items['CLOAD'] or items['DLOAD']),'incomplete')
            tail.extend(['*Step, name='+step+', nlgeom=NO','*Static','1., 1.'])
            for kw,values in items.items():
                if values or kw in prior:
                    tail.append('*'+kw+', op=NEW')
                    tail.extend(values)
            prior={k for k,v in items.items() if v}
            tail.extend(['*Output, field, variable=PRESELECT','*End Step'])
        marker,=re.finditer(rb'(?im)^[ \t]*\*END ASSEMBLY[ \t]*\r?$',self.base)
        def encode(lines):return ('\n'.join(lines)+'\n').encode('ascii')
        # A second newline is a data record for the preceding keyword, even
        # across ** comments. Keep all original bytes, including a CRLF ending.
        separator=b'' if self.base.endswith(b'\n') else b'\n'
        buf=self.base[:marker.start()]+encode(head+links)+self.base[marker.start():]+separator+encode(tail)
        require(len(buf)<=10000000,'size')
        from condition_readback import verify
        data=verify(buf,manifest,state,steps,self.points)
        return buf,dict(proof=digest(buf),steps=steps,readback=data,preview=links+tail,eligible=False,
                        original=self.proof,bytes=len(buf))


def assembly_links(study,draft):
    def region(ref,main=False):
        name,kind,index=ref
        ids='part/'+('R' if main else kind.upper())+str(index)
        require((name,'face' if main else 'node',ids) in study.groups,'missing assembly region')
        return dict(instance=name,mesh=study.revs[name],kind='faceSet' if main else 'nodeSet',ids=ids)
    links=[]
    points=[]
    for i,tie in enumerate(draft['ties'],1):
        main=region(tie['master'],True)
        if 'faces' in tie:
            sets=[region([tie['master'][0],'face',f],True) for f in tie['faces']]
            main=dict(main,kind='face',ids=sorted(n for s in sets for n in study.region(s,True)[1]))
        links.append(dict(kind='tie',name='Bond'+str(i),main=main,
                          secondary=region(tie['slave']),side=tie.get('side','SPOS'),adjust=tie.get('adjust',False)))
    for i,c in enumerate(draft['couplings'],1):
        name='RP'+str(i)
        if 'control' in c:
            control=region(c['control'])
        else:
            points.append(dict(name=name,xyz=c['rp']))
            control=dict(rp=name)
        target=region([c['region'][0],'ball',i] if 'radius' in c else c['region'])
        links.append(dict(kind='couple',name='Link'+str(i),anchor=control,
                          region=target,dofs=c['dofs']))
    from deck28 import point_pairs
    for j,i in point_pairs(draft['couplings']):
        links.append(dict(kind='tie',name='Pair'+str(i),main=dict(rp='RP'+str(j)),
                          secondary=dict(rp='RP'+str(i)),side='POINT',adjust=True))
    return links,points


def handle(project, owner, request, *, locked=None):
    """Separate exercise documents. This RPC has no execution or approval operation."""
    import copy
    from general_geometry import key
    from native_review09 import read
    action=request['action']
    require(action in ('open','preview','export'),'operation')
    schema(request,'source action' if action=='open' else
           'source action revision state'+(' expected' if action=='export' else ''))
    src=request['source']
    remesh=None
    assembly=None
    if 'assembly' in src:
        require(hasattr(project,'multi'),'no assembly workspace')
        raw,assembly=project.multi.study_source(owner,src)
        remesh=src['proof']
    elif 'deck' in src:
        schema(src,'deck')
        require(src['deck'] in project.catalog.decks,'scope')
        raw=project.source(src['deck'])
    else:
        schema(src,'native')
        require(hasattr(project,'review') and src['native']==project.review.rev,'scope')
        session=project.review
        session.review.check()
        session.link(owner)
        require(read(session.root/'source.json')==session.inputs and
                read(session.root/'edges.json')==session.edges,'registration')
        record=session.root/'latest.json'
        require(record.is_file() and not record.is_symlink(),'save native assembly first')
        saved=read(record)
        remesh=saved.get('mesh')
        raw=session.on_mesh(remesh).restored(saved)
    identity=key(['static-19',owner,src,digest(raw)]+([remesh] if remesh else []))
    # Never cache an authorization decision. Cache only the unmodified parsed mesh.
    cached=getattr(project,'condition_model',None)
    if cached is None or cached[0]!=identity:
        cached=(identity,Study(raw))
        project.condition_model=cached
    study=copy.copy(cached[1])
    if assembly is not None:
        links,anchors=assembly_links(study,assembly)
        study.midsurface=True
        if action=='open':
            return dict(study.model(),revision=identity,studies=project.studies,mesh=remesh,
                        assemblyLinks=dict(rows=links,points=anchors))
        state=request['state']
        require([r for r in state['rows'] if r['kind'] in ('tie','couple')]==links
                and state['points']==anchors,'edit links in geometry and remesh')
    if action=='open':
        from study20 import inherited
        try:previous=inherited(raw,study)
        except (ValueError,TypeError,IndexError,KeyError):previous=None
        return dict(study.model(),revision=identity,studies=project.studies,inherit=previous,mesh=remesh)
    require(request['revision']==identity,'stale')
    study.rp_names=study.rp_names.copy()
    study.points=study.points.copy()
    study.claims={}
    study.conflicts=[]
    deck,result=study.build(request['state'])
    if locked is not None:
        from study20 import locked_copy
        require(deck is not None,'conflict')
        return locked_copy(project,identity,locked,deck,result,study)
    if deck is None or action=='preview':
        return result
    require(request['expected']==result['proof'],'stale preview')
    root=project.catalog.root.resolve()
    folder=root/'condition-copies'
    folder.mkdir(exist_ok=True)
    require(not folder.is_symlink() and folder.resolve()==folder,'unsafe output')
    path=folder/(key([identity,result['proof']])+'.inp')
    if not path.exists():
        require(len(list(folder.iterdir()))<64,'export limit')
        with path.open('xb') as f:f.write(deck)
    require(not path.is_symlink() and path.resolve()==path and path.stat().st_size==len(deck)
            and path.read_bytes()==deck,'copy mismatch')
    return dict(result,exported=path.name,requestable=project.studies and 'plan' in result)
