"""Restricted offline copy editor for an enrolled native assembly. Never queues jobs."""
import re
import math
import numpy as np

from assembly_inventory import blocks
from general_survey import report
from native_review09 import annotated, key, read, write, mapping
from sol101 import require, digest
import json

def once(path,value):
    with path.open('x',encoding='utf8') as f:json.dump(value,f,allow_nan=False)
from registered_analysis import describe, edit_links
from support_history import excluding, split


def spans(raw, kind):
    pattern=rb'(?ims)^\*'+kind+rb',.*?^\*END '+kind+rb'[ \t]*\r?\n'
    return list(re.finditer(pattern,raw))


def region_input(raw,groups):
    out=[]
    mats=[]
    for k,a,r in blocks(raw.decode('latin1')):
        if k=='MATERIAL':
            mat=a['NAME']
        if k=='ELASTIC' and a.get('TYPE','ISOTROPIC')=='ISOTROPIC':
            mats.append(mat)
    for p in spans(raw,b'PART'):
        part=blocks(p[0].splitlines()[0].decode())[0][1]['NAME']
        for m in re.finditer(rb'(?im)^\*(SHELL|BEAM) SECTION,([^\r\n]*)\r?\n((?:[ \t]*[^*\r\n][^\r\n]*\r?\n)+)',p[0]):
            kind,a,_=blocks(m[0].splitlines()[0].decode())[0]
            ids=sorted(groups[part,'ELSET',a['ELSET'],''])
            if 'MATERIAL' in a:
                first=re.match(rb'[ \t]*([0-9.eE+-]+)',m[3])
                material=re.search(rb'(?i)\bmaterial=([^,\r\n]+)',m[2])
                base=p.start()+m.start(3)
                header=p.start()+m.start(2)
                options=mats if a['MATERIAL'] in mats else [a['MATERIAL']]
                out.append(dict(kind=kind.split()[0],part=part,ids=ids,value=float(first[1]),profile=a.get('SECTION'),
                    span=[base+i for i in first.span(1)],material=a['MATERIAL'],options=options,
                    matspan=[header+i for i in material.span(1)]))
            else:
                require('COMPOSITE' in a,'unsupported section')
                for j,row in enumerate(re.finditer(rb'(?m)^[^\r\n]+',m[3])):
                    data=row[0].split(b',')
                    start=p.start()+m.start(3)+row.start()+sum(len(x)+1 for x in data[:3])
                    out.append(dict(kind='PLY',part=part,ids=ids,value=float(data[3]),profile=j+1,
                        span=[start,start+len(data[3])],material=data[2].decode().strip().upper(),options=[]))
    return out


def loads(raw):
    return [[float(n) for n in x.split(b',')] for x in re.findall(rb'(?mi)^[ \t]*,[ \t]*GRAV,[ \t]*([^\r\n]+)',raw)]


def apply_edits(raw,s,regions):
    require(set(s)=={'gravity','clamp','trim','adjust','kinematic','sections'},'edit schema')
    for name in ('clamp','trim'):
        require(type(s[name]) is bool,'flag')
    def val(v):
        require(type(v) in (float,int) and math.isfinite(v),'finite')
        return v
    def fmt(v):return ('%.13g'%v).encode()
    data=raw
    replacements=[]
    require(type(s['sections']) is dict and len(s['sections'])<=len(regions),'region list')
    for i,pair in s['sections'].items():
        require(i.isdecimal() and str(int(i))==i and int(i)<len(regions),'region')
        r=regions[int(i)]
        dim,mat=pair
        require((r['kind']=='PLY' and abs(val(dim))<=180) or
                (r['kind']!='PLY' and .9*r['value']<=val(dim)<=1.1*r['value']),'section limits')
        if dim!=r['value']:replacements.append((*r['span'],fmt(dim)))
        if mat!=r['material']:
            require(mat in r['options'],'material')
            replacements.append((*r['matspan'],mat.encode()))
    for a,b,text in sorted(replacements,reverse=True):data=data[:a]+text+data[b:]
    def change(rx,i,replacement):
        nonlocal data
        ms=list(re.finditer(rx,data,re.M|re.I))
        require(i<len(ms),'reference')
        m=ms[i]
        data=data[:m.start(1)]+replacement(m[1])+data[m.end(1):]
    if s['trim']:
        (a,b,inst,group),fixed=split(data)
        overlap=report(data)['info']['overlap']
        data=excluding(data,sorted(set(fixed)-{n for i,n in overlap if i==inst}))
    if not s['clamp']:
        change(rb'^\*BOUNDARY[ \t]*\r?\n[^,\r\n]+,\s*(ENCASTRE)[ \t]*\r?$',0,lambda x:b'1, 3, 0.')
    data=edit_links(data,s)
    require(len(s['gravity'])==len(loads(data)),'steps')
    for k,row in enumerate(s['gravity']):
        require(len(row)==4 and 0<val(row[0])<1e6 and abs(np.linalg.norm(list(map(val,row[1:])))-1)<2e-5,'unit direction')
        change(rb'^[ \t]*,[ \t]*GRAV,[ \t]*([^\r\n]+)',k,
               lambda x:x if [float(u) for u in x.split(b',')]==row else b', '.join(map(fmt,row)))
    return data


def anchors(view,groups):
    info=view['info']
    def patch(name):
        inst,_,surf=name.rpartition('.')
        scope=info['instances'][inst]['part'] if inst else ''
        surface,=[s for s in info['surfaces'] if s['scope']==scope and s['name']==surf]
        result=[]
        for ref,*_ in surface['members']:
            who,_,region=ref.rpartition('.')
            obj=who or inst
            if not obj:
                require(region in info['referencePoints'],'reference point')
                continue
            part=info['instances'][obj]['part']
            kind='NSET' if surface['type']=='NODE' else 'ELSET'
            result.append([obj,kind,sorted(groups[part,kind,region,''])])
        return result
    return dict(ties=[[patch(t['main']),patch(t['secondary'])] for t in info['ties']],
                links=[patch(c['surface']) for c in info['couplings']])


class AssemblyCopy:
    def __init__(self,review):
        self.review=review
        self.root=review.root/'editor'
        require(self.root.is_dir() and not self.root.is_symlink() and self.root.resolve().parent==review.root.resolve(),'copy root')
        self.inputs=read(self.root/'source.json')
        self.raw=(review.base/'Review.inp').read_bytes()
        self.edges=read(self.root/'edges.json')
        self.rev=review.rev
        require(self.inputs==dict(native=review.rev,inp=digest(self.raw),edges=key(self.edges)),'untrusted exercise')
        self.mesh=None
        self.guide=key(self.inputs)
        self.pose=digest(self.raw)
        self.configure(review.base,self.edges)
        self.source_parts=self.parts

    def configure(self,folder,wires):
        self.parts=spans(self.raw,b'PART')
        self.instances=spans(self.raw,b'INSTANCE')
        self.view=annotated(folder,self.review.rows)
        info=self.view['info']
        require(len(self.parts)>1 and len(info['instances'])==len(self.instances) and not info['issues'],'assembly')
        self.names=[blocks(m[0].splitlines()[0].decode())[0][1]['NAME'] for m in self.parts]
        self.inventory=[blocks(i[0].decode())[0] for i in self.instances]
        require(len(set(self.names))==len(self.parts) and all(x['PART'] in self.names and
                x['NAME'] in info['instances'] and info['instances'][x['NAME']]['transform']==r for k,x,r in self.inventory),'instances')
        self.regions=region_input(self.raw,mapping(self.raw)[1])
        self.spec=describe(self.raw,info)
        self.defaults=dict(gravity=loads(self.raw),clamp=True,trim=False,
                           adjust=self.spec['adjust'],kinematic=self.spec['kinematic'],sections={})
        self.pin=None
        self.anchors=anchors(self.view,mapping(self.raw)[1])
        require(apply_edits(self.raw,self.defaults,self.regions)==self.raw,'round trip')
        self.store=self.root/'parts'
        self.store.mkdir(exist_ok=True)
        require(self.store.resolve().parent==self.root.resolve() and not self.store.is_symlink(),'part directory')
        self.view.update(guided=self.guide,editor=dict(study=self.spec,parts=self.names,default=self.defaults,marks=self.anchors,
            movable=[i for i,(_,a,r) in enumerate(self.inventory) if len(r)==1 and len(r[0])==3],
            regions=[{k:v for k,v in r.items() if not k.endswith('span')} for r in self.regions],
            wires=[dict(part=e['part'].upper(),ids=e['ids'],length=e['length']) for e in wires]))

    def on_mesh(self,mesh):
        # The phone can name a local receipt, never a path, set of IDs or input bytes.
        if mesh is None:return self
        from copy import copy
        from edge_review14 import check,path_for
        receipt=read(self.root/'edge-result.json')
        require(mesh==receipt['proof'] and check(self)==receipt,'stale local mesh')
        dst=path_for(self.root,receipt)
        variant=copy(self)
        variant.mesh=mesh
        variant.guide=key([self.inputs,mesh])
        variant.raw=(dst/('Review.inp' if receipt.get('repair') else 'Local.inp')).read_bytes()
        require(digest(variant.raw)==mesh,'local input drift')
        variant.configure(dst,[read(dst/('beam.json' if receipt.get('repair') else 'refined.json'))])
        require(variant.spec==self.spec and variant.defaults==self.defaults,'analysis drift')
        variant.pin=self.pin
        variant.view['editor']['local']=receipt
        return variant

    def restored(self,record):
        require(read(self.root/'pose.json')['proof']==self.pose,'placement not restored')
        raw=apply_edits(self.raw,record['settings'],self.regions)
        require(digest(raw)==record['proof'] and
                raw==(self.root/(record['proof']+'.inp')).read_bytes(),'saved input drift')
        return raw

    def eligible(self,proof,v,info):
        return bool(self.pin==proof and not info['overlap'] and info['encastreNodes'] and
                    v['clamp'] and all(v['adjust']) and all(v['kinematic']) and
                    not any(o['bad'] for o in self.view['objects']))

    def link(self,owner):
        file=self.root/'observer.json'
        if not file.exists():once(file,key(owner))
        require(read(file)==key(owner),'other binding')

    def save(self,raw):
        sha=digest(raw)
        target=self.root/(sha+'.inp')
        if not target.exists():
            with target.open('xb') as stream:stream.write(raw)
        require(target.read_bytes()==raw,'changed')
        return sha

    def page(self,owner,q):
        self.review.check()
        require(q.get('native')==self.rev,'wrong version')
        self.link(owner)
        require(self.inputs==read(self.root/'source.json') and self.edges==read(self.root/'edges.json'),'changed registration')
        saved=self.root/'latest.json'
        record=read(saved) if saved.exists() else None
        active=self.on_mesh(record.get('mesh') if record else None)
        if q==dict(native=self.rev,queue=False,edits={}):
            if not record:return active.view
            raw=active.restored(record)
            record['eligible']=active.eligible(record['proof'],record['settings'],report(raw)['info'])
            return dict(active.view,editor=dict(active.view['editor'],saved=record))
        require(set(q)=={'native','editor','task','value'} and q['editor']==active.guide,'restricted')
        task,v=q['task'],q['value']
        if task=='mesh':
            require(record and type(v) is dict and set(v)=={'from','to'} and v['from']==record['proof']
                    and v['to']!=active.mesh and record['settings']==active.defaults,'restore edits first')
            active.restored(record)
            target=self.on_mesh(v['to'])
            receipt=target.action(owner,'draft',target.defaults)
            return dict(target.view,editor=dict(target.view['editor'],saved=receipt))
        require(not active.mesh or task=='draft','switch to source mesh first')
        return active.action(owner,task,v)

    def action(self,owner,task,v):
        if task=='add':
            require(type(v) is int and 0<=v<len(self.parts),'part')
            body=self.parts[v][0]
            dest=self.store/(str(v)+'.part')
            if not dest.exists():
                with dest.open('xb') as f:f.write(body)
            require(dest.read_bytes()==body,'part changed')
            return dict(added=v,proof=digest(body))
        if task=='create':
            require(type(v) is int and 0<=v<len(self.instances),'instance')
            ordinal=self.names.index(self.inventory[v][1]['PART'])
            require((self.store/(str(ordinal)+'.part')).read_bytes()==self.parts[ordinal][0],'wrong source')
            f=self.store/(str(v)+'.instance')
            body=self.instances[v][0]
            if not f.exists():
                with f.open('xb') as w:w.write(body)
            require(f.read_bytes()==body,'instance drift')
            return dict(instance=v,source=ordinal,proof=digest(body))
        require(all((self.store/(str(i)+'.instance')).read_bytes()==m[0] for i,m in enumerate(self.instances)),'incomplete assembly')
        items=[(self.store/(str(i)+'.part')).read_bytes() for i in range(len(self.source_parts))]
        require(items==[p[0] for p in self.source_parts],'part drift')
        pieces=list(zip(self.parts,items))
        if task=='position':
            turn=0
            if isinstance(v,dict):
                require(set(v)=={'index','dx','angle'} and type(v['index']) is int and
                        v['index'] in self.view['editor']['movable'],'invalid placement')
                turn=v['angle']
                require(type(turn) in (int,float) and abs(turn)<=180,'angle')
                selected=v['index']
                v=[v['dx'] if j==selected else 0 for j in range(len(self.instances))]
            require(type(v) is list and len(v)==len(self.instances) and all(type(x) in (float,int) and abs(x)<=500 for x in v),'pose')
            for i,(m,(_,attrs,rows)) in enumerate(zip(self.instances,self.inventory)):
                data=m[0]
                if v[i] or turn and i==selected:
                    xyz=np.array(rows[0],dtype=float)
                    require(xyz.shape==(3,),'no prior translation')
                    shift=np.array([v[i],0,0])
                    parts=data.splitlines(True)
                    for n,r in enumerate(rows):
                        x=np.array(r,dtype=float)
                        require(len(x)==(3 if n==0 else 7),'transform')
                        x[:3]+=shift
                        if n:x[3:6]+=shift
                        parts[n+1]=(', '.join('%.15g'%val for val in x)+'\r\n').encode()
                    if turn and i==selected:
                        origin=xyz+shift
                        row=[*origin,*(origin+[1,0,0]),turn]
                        parts.insert(2,(', '.join('%.15g'%z for z in row)+'\r\n').encode())
                    data=b''.join(parts)
                pieces.append((m,data))
            raw=self.raw
            for span,data in reversed(sorted(pieces,key=lambda x:x[0].start())):
                raw=raw[:span.start()]+data+raw[span.end():]
            new=report(raw)
            offsets={a['NAME']:x for (_,a,r),x in zip(self.inventory,v)}
            worst=0.
            for src,dst in zip(self.view['objects'],new['objects']):
                require(src['name']==dst['name'] and src['labels']==dst['labels'],'mismatched instances')
                err=np.array(dst['xyz'])-src['xyz']-[offsets[src['name']],0,0]
                if turn and src['name']==self.inventory[selected][1]['NAME']:
                    y,z=(np.array(src['xyz'])-np.array(self.inventory[selected][2][0],float))[:,1:].T
                    c=math.cos(math.radians(turn))-1
                    sn=math.sin(math.radians(turn))
                    err[:,1]-=c*y-sn*z
                    err[:,2]-=sn*y+c*z
                worst=max(worst,float(abs(err).max()))
            require(worst<1e-6 and (turn or any(v) or raw==self.raw),'pose drift')
            proof=self.save(raw)
            write(self.root/'pose.json',dict(proof=proof,maxError=worst,translation=v,angle=turn))
            return dict(proof=proof,maxError=worst,translation=v,angle=turn,
                        moved={obj['name']:obj['xyz'] for obj in new['objects'] if offsets[obj['name']] or
                               turn and obj['name']==self.inventory[selected][1]['NAME']})
        require(read(self.root/'pose.json')['proof']==self.pose,'restore registered transforms')
        if task=='draft':
            raw=apply_edits(self.raw,v,self.regions)
            info=report(raw)['info']
            before=self.view['info']
            require(not info['issues'] and all(info[k]==before[k] for k in ('instances','referencePoints','surfaces','counts'))
                    and len(info['ties'])==len(before['ties']) and len(info['couplings'])==len(before['couplings']),'reference drift')
            proof=self.save(raw)
            actual=describe(raw,info)
            require(actual['adjust']==v['adjust'] and actual['kinematic']==v['kinematic'],'link flags')
            require(loads(raw)==v['gravity'] and info['ties']==before['ties'] and
                    [dict(c,dof=[]) for c in info['couplings']]==[dict(c,dof=[]) for c in before['couplings']],'connection drift')
            updated=region_input(raw,mapping(raw)[1])
            for i,r in enumerate(self.regions):
                z=updated[i]
                require([z['value'],z['material']]==v['sections'].get(str(i),[r['value'],r['material']]) and
                        (r['part'],r['ids'])==(z['part'],z['ids']),'section mapping')
            receipt=dict(proof=proof,original=raw==self.raw,mesh=self.mesh,
                         eligible=self.eligible(proof,v,info),settings=v,overlap=len(info['overlap']))
            write(self.root/(proof+'.json'),receipt)
            write(self.root/'latest.json',receipt)
            return receipt
        require(task=='edge' and type(v) is int and 0<=v<len(self.edges) and read(self.root/'latest.json')['original'],'restore first')
        request=dict(pin=key(self.inputs),binding=key(owner),edge=v,count=2*len(self.edges[v]['ids']))
        file=self.root/'edge-request.json'
        if not file.exists():once(file,request)
        require(read(file)==request,'different request')
        if not (self.root/'edge-result.json').exists():return dict(pending=True)
        receipt=read(self.root/'edge-result.json')
        from edge_review14 import check,path_for
        require(check(self)==receipt,'unverified remesh')
        raw=(path_for(self.root,receipt)/('Review.inp' if receipt.get('repair') else 'Local.inp')).read_bytes()
        require(receipt['request']==key(request) and digest(raw)==receipt['proof'],'receipt')
        return dict(delta=receipt,objects=report(raw)['objects'])
