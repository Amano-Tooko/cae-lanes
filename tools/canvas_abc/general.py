"""Paired, opt-in small static assembly lab for a PC-authorized folder."""
import json
import base64
import gzip
from collections import OrderedDict
from pathlib import Path
import numpy as np
from general_geometry import Catalog,key,position
from general_constraints import select,check,selected
from general_deck import generate
from sol101 import require,Desk,FIELDS,digest,put
from native_axial import solve_abq,clean,read,template

HERE=Path(__file__).resolve().parent


def token(identity,state):
    return key([identity,state])


def inspect(catalog,state,marker='PREVIEW'):
    require(set(state)-{'stepInfo'}=={'items','rows','steps'} and 1<=len(state['items'])<=48,'add 1–48 instances')
    require(type(state['steps'])==int and 1<=state['steps']<=8,'1–8 static steps')
    info=state.get('stepInfo')
    if 'stepInfo' in state:
        require(type(info)==list and len(info)==state['steps'],'step count')
        for it in info:
            require(type(it)==dict and set(it)=={'name','increments'} and type(it['name'])==str and
                    1<=len(it['name'])<=32 and it['name'].strip()==it['name'] and it['name'].isprintable()
                    and type(it['increments'])==int and 1<=it['increments']<=20,'static step name or increment')
        require(len({it['name'].casefold() for it in info})==len(info),'duplicate step name')
    bs={}
    for x in state['items']:
        bs[x['id']]=catalog.describe(x)
        require(sum(len(b.nodes) for b in bs.values())<=80000,'80k node limit')
        require(sum(len(b.elements) for b in bs.values())<=80000,'80k element limit')
    require(len(bs)==len(state['items']),'duplicate instance')
    findings=check(bs,state['rows'],state['steps'])
    if state['rows'] and not any(x['level']=='block' for x in findings):
        for step in range(1,state['steps']+1):
            if not any(c['active'] and c['step'] in (0,step) and
                       (c['type'] in ('u','rpU') or c['type']=='fix' and min(selected(c))<=3)
                       for c in state['rows']):
                findings.append(dict(level='block',source=None,step=step,message='step without translation support'))
    for b in bs.values():
        if b.bad:
            findings.append(dict(level='block',source=None,instance=b.name,node=b.elements[b.bad[0]][1],
                                 message='quality / element '+str(b.bad[0])))
    body=None
    view=dict(objects=[b.view() for b in bs.values()],info=dict(overlap=[],issues=[]),findings=findings)
    if info:view['stepNames']=[i['name'] for i in info]
    if not any(x['level']!='review' for x in findings):
        body=generate(bs,state['rows'],state['steps'],marker,info)
        view['preview']=[l for l in body[0].decode().splitlines() if l.startswith('*')][:120]
        view['net']=body[-1]
        view['inp']=digest(body[0])
    else:
        view['preview']=[]
    return bs,view,body


def verify(folder,view,job,net,step=None):
    o=json.loads((folder/'odb.json').read_bytes())
    require(o['version']=='Abaqus/Standard 2022' and len(o['results'])==len(net),'round')
    logs='\n'.join(read(folder,k) for k in ('axial.dat','axial.msg','axial.sta'))
    clean(logs)
    hashes=[]
    for i,r in enumerate(o['results']):
        require(r['time']==1 and (r['name'].upper()==(step.split('/')[i] if 'series' in view else step) if step else r['name']=='S'+str(i+1)+job['marker']),'round')
        buf=(folder/('u%d.bin'%i)).read_bytes()
        u=np.frombuffer(buf,'<f4').reshape(-1,3)
        require(len(u)==sum(len(x['xyz']) for x in view['objects']) and np.isfinite(u).all(),'shape')
        hashes.append(digest(buf))
        err=float(np.linalg.norm(np.array(r['rf'])+net[i]))
        require(np.isfinite(err),'shape')
        if 'stepNames' in view:r['label']=view['stepNames'][i]
        r.update(peak=float(np.linalg.norm(u,axis=1).max()),balance=err<.01,net=net[i],err=err)
    view.update(hashes=hashes,staticCount=len(net),sourceJob=job['jobId'])
    if 'series' in view:
        from general_series import check_results
        check_results(folder,view,o,logs)
    else:require(not o.get('modal'),'round')
    o['warnings']=logs.upper().count('***WARNING')
    return o


class Project:
    def __init__(self,desk,root,native_copy=False,study_pin=None,*,studies=False):
        require(not(study_pin and studies),'do not replace a pinned study')
        self.studies=studies
        require(desk.engines['abaqus'].name.lower()=='abq2022.bat','engine')
        self.catalog=Catalog(root)
        self.geometry=key([self.catalog.identity,*[digest(template(HERE/f)) for f in
            ('general.py','general_constraints.py','general_geometry.py','general_import.py','general_deck.py','general_odb.py','general_join.py','general_survey.py','general_copy.py','general_static.py','general_series.py','series_graph.py','space_graph.py','orbit_geometry.py','condition_studio.py','condition_readback.py','study20.py','edge_review14.py','assembly_copy.py','reference_proof.py','registered_odb.py','registered_results.py')]])
        self.draft=dict(library=self.catalog.entries,errors=self.catalog.errors)
        self.pages=OrderedDict()
        self.draft['decks']=[dict(id=k,name=f.name,**({'orbit':self.catalog.orbits[k]} if f.suffix.lower()=='.orbit' else {})) for k,(f,_) in self.catalog.decks.items()]
        folder=self.catalog.root/'native09'
        if native_copy and (self.catalog.root/'geometry28').exists():
            from assembly28 import Workspace
            require(not study_pin and not folder.exists() and
                    not (self.catalog.root/'bare18').exists() and not (self.catalog.root/'geometry27').exists(),
                    'separate assembly library required')
            self.multi=Workspace(self.catalog.root)
            self.draft['assembly28']=True
            self.geometry=key([self.geometry,self.multi.catalog,studies,*[digest(template(HERE/f)) for f in
                ('mixed_run29.py','mixed_odb29.py','shell_run29.py','shell_odb29.py','static29.py','frames29.py')]])
        elif native_copy and (self.catalog.root/'geometry27').exists():
            from pure_geo import Library
            require(not study_pin and not studies and not folder.exists() and
                    not (self.catalog.root/'bare18').exists(),'separate geometry library required')
            self.pure=Library(self.catalog.root)
            self.draft['pure']=self.pure.entries
            self.geometry=key([self.geometry,self.pure.entries,digest(template(HERE/'pure_geo.py'))])
        elif native_copy:
            from native_review09 import Review
            from assembly_copy import AssemblyCopy
            if (self.catalog.root/'bare18').exists():
                from bare18 import Parts, ready
                self.parts18=Parts(self.catalog.root)
                if (self.parts18.root/'receipt.json').exists():
                    self.review=ready(self.parts18)
                else:
                    require(study_pin is None,'mesh first, then restart and pin the reviewed input')
                self.draft['native']=dict(id=self.parts18.rev,bare=True)
            else:
                self.review=AssemblyCopy(Review(folder))
                self.draft['native']=dict(id=self.review.rev)
            if study_pin is not None:
                import re
                require(re.fullmatch('[a-f0-9]{64}',study_pin),'expected reviewed SHA256')
                self.review.pin=study_pin
            self.geometry=key([self.geometry,self.draft['native']['id'],study_pin,*[digest(template(HERE/f)) for f in
                ('registered_analysis.py','registered_odb.py','registered_results.py','assembly_copy.py','edge_review14.py','region_audit09.py')]])
        desk.prep=self
        for j in desk.jobs.values():
            if j.get('geometry')==self.geometry:
                desk.cases.append(dict(self.case(j['settings']),proof=j['proof']))

    def case(self,s):
        return dict(projectId='rib-panel',caseId='mixed' if 'mixed' in s or 'gravity' in s or 'review28' in s else 'shell' if 'shell' in s else 'study' if 'study' in s else 'registered' if 'native' in s else 'copy' if 'source' in s else 'assembly',revision=5,engine='abaqus',settings=s,
                    geometry=self.geometry,digest=token(self.geometry,s))

    def source(self,uid):
        f,_=self.catalog.decks[uid]
        require(not f.is_symlink() and f.resolve().parent==self.catalog.root and
                f.stat().st_size<=8000000,'invalid source')
        raw=f.read_bytes()
        require(digest(raw)==self.catalog.files[f],'changed')
        return raw

    def candidate(self,s):
        from general_copy import assess
        require(set(s)=={'source','edits'},'copy request')
        raw=self.source(s['source'])
        if self.catalog.decks[s['source']][0].suffix.lower()=='.orbit':
            from orbit_geometry import candidate
            return candidate(raw,s['edits'])
        return assess(raw,s['edits'])

    def page(self,owner,q):
        require(q.get('geometry')==self.geometry,'stale catalog')
        if q['op']=='preflight':
            require(set(q)=={'op','geometry','settings'},'copy request')
            return self.candidate(q['settings'])[2]
        if q['op']=='page':
            require(set(q)=={'op','geometry','token','index'},'page')
            data=self.pages.get((owner,q['token']))
            require(data is not None,'expired, reload')
            index=q['index']
        else:
            index=0
            if q['op']=='survey':
                require(set(q)=={'op','geometry','source'},'scope')
                if isinstance(q['source'],dict) and set(q['source'])=={'assembly28'}:
                    require(hasattr(self,'multi'),'geometry assembly unavailable')
                    data=q['source']['assembly28']
                    if data=={'files':True}:
                        self.multi.verify()
                        view=dict(files=self.multi.entries)
                    else:
                        import review21
                        try:
                            view=review21.handle(self.multi,owner,data)
                        except (ValueError,OSError,KeyError,TypeError,AttributeError):
                            view=dict(error='review unavailable or stale')
                        if self.studies and view.get('stressCopy'):
                            import study28
                            try:view['lock28']=study28.lock(view)
                            except (ValueError,KeyError) as exc:view['block28']=str(exc)
                        if self.studies and view.get('gravityCopy'):
                            from mixed_run29 import execution_lock as gravity_lock
                            try:view['gravityLock']=gravity_lock(view)
                            except (ValueError,KeyError) as exc:view['gravityBlock']=str(exc)
                        if self.studies and view.get('mixedCopy'):
                            from mixed_run29 import lock
                            try:view['mixedLock']=lock(view)
                            except (ValueError,KeyError):pass
                        if self.studies and view.get('staticCopy'):
                            from shell_run29 import lock
                            try:view['shellLock']=lock(view)
                            except (ValueError,KeyError):pass
                    f=None
                elif isinstance(q['source'],dict) and set(q['source'])=={'pure'}:
                    require(hasattr(self,'pure'),'pure geometry unavailable')
                    view=self.pure.page(owner,q['source']['pure'])
                    f=None
                elif isinstance(q['source'],dict) and set(q['source'])=={'conditions'}:
                    from condition_studio import handle
                    try:
                        view=handle(self,owner,q['source']['conditions'])
                    except (ValueError,KeyError,IndexError,TypeError,OverflowError,OSError,AttributeError) as exc:
                        return dict(error=str(exc) if isinstance(exc,ValueError) and
                                    str(exc).replace(' ','').isalpha() and len(str(exc))<48 else 'invalid condition')
                    f=None
                elif isinstance(q['source'],dict) and 'native' in q['source']:
                    s=q['source']
                    if hasattr(self,'parts18') and s.get('native')==self.parts18.rev:
                        if not (self.parts18.root/'receipt.json').exists():
                            view=self.parts18.page(owner,s)
                        else:
                            from bare18 import ready
                            require(s==dict(native=self.parts18.rev,edits={},queue=False),'reload global mesh')
                            if not hasattr(self,'review'):
                                self.review=ready(self.parts18)
                            self.parts18.check()
                            view=self.review.page(owner,dict(s,native=self.review.rev))
                            view=dict(view,registration=self.review.rev,fromBare=True)
                    else:
                        require(hasattr(self,'review'),'no native source')
                        view=self.review.page(owner,s)
                    if hasattr(self,'parts18') and 'objects' in view:
                        from quality18 import screen
                        view=dict(view,shellScreen=screen(view))
                    f=None
                elif isinstance(q['source'],dict):
                    require(self.catalog.decks[q['source']['source']][0].suffix.lower()=='.orbit','geometry only')
                    _,view,_=self.candidate(q['source'])
                    f=self.catalog.decks[q['source']['source']][0]
                else:
                    f,view=self.catalog.decks[q['source']]
                    require(f.suffix.lower()!='.orbit','geometry settings required')
                if f is not None:
                    require(not f.is_symlink() and f.resolve().parent==self.catalog.root and
                            f.stat().st_size<=8000000 and digest(f.read_bytes())==self.catalog.files[f],'changed')
            else:
                view=self.layout(q)
            data=json.dumps(view,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
            if len(data)<90000:return view
            require(len(data)<48000000,'preview size')
            data=gzip.compress(data,compresslevel=2,mtime=0)
            require(len(data)<=8000000,'preview exceeds 8 MB')
            q=dict(token=digest(data))
            self.pages[owner,q['token']]=data
            while len(self.pages)>4:self.pages.popitem(last=False)
        size=78000
        require(type(index)==int and 0<=index*size<len(data),'invalid chunk')
        return dict(token=q['token'],index=index,total=(len(data)+size-1)//size,
                    blob=base64.b64encode(data[index*size:(index+1)*size]).decode())

    def layout(self,q):
        try:
            require(set(q)=={'op','geometry','state','align'} and q['geometry']==self.geometry,'catalog changed')
            bodies,v,_=inspect(self.catalog,q['state'])
            if q['align']:
                a,b,offset,axis=q['align']
                v=dict(pose=position(*select(bodies,a),*select(bodies,b),offset,axis))
            return v
        except (TypeError,ValueError,IndexError,KeyError,ArithmeticError,AttributeError,OSError,np.linalg.LinAlgError) as exc:
            return dict(error=str(exc)[:100] if isinstance(exc,ValueError) else 'Invalid geometry or reference')

    def submit(self,desk,owner,q):
        require(set(q)=={'op','geometry','settings','parent','requestId'} and q['geometry']==self.geometry,'scope')
        c=self.case(q['settings'])
        if c['caseId'] in ('mixed','shell'):
            if c['caseId']=='mixed':
                from mixed_run29 import candidate
            else:
                from shell_run29 import candidate
            inp,state=candidate(self,owner,q['settings'],q['parent'])
            c['review']=state['stressCopy' if 'review28' in c['settings'] else 'gravityCopy' if 'gravity' in c['settings'] else 'mixedCopy' if c['caseId']=='mixed' else 'staticCopy']
            deck,v=True,dict(inp=digest(inp))
        elif c['caseId']=='study':
            from study20 import candidate
            inp,_,plan=candidate(self,owner,q['settings'],q['parent'])
            deck,v=True,dict(inp=digest(inp))
            c['reviewFile']=plan['file']
        elif c['caseId']=='registered':
            from registered_analysis import candidate
            require(hasattr(self,'review') and self.review.pin,'mesh and local input review required')
            raw,_,_=candidate(self.review,owner,q['settings'],self.review.pin)
            deck,v=True,dict(inp=digest(raw))
        elif c['caseId']=='copy':
            _,_,r=self.candidate(q['settings'])
            require(r['eligible'],'not eligible')
            deck,v=True,dict(inp=r['copy'])
        else:
            _,v,deck=inspect(self.catalog,q['settings'])
            require(any(c['active'] and c['type'] in ('fix','u','rpU') for c in q['settings']['rows']),'support required')
        require(deck and q['parent']==v['inp'] and len(desk.cases)<256,'review changes')
        c['proof']=q['parent']
        with desk.lock:
            if c['caseId'] in ('registered','study','shell','mixed'):
                for old in desk.jobs.values():
                    if old.get('proof')==c['proof'] and old.get('caseId') in ('registered','study','shell','mixed'):
                        require(old['owner']==owner and old['digest']==c['digest'],'already submitted')
                        desk.check_output(old)
                        return desk.visible(old)
            if c not in desk.cases:
                desk.cases.append(c)
            return Desk.handle(desk,owner,dict(op='submit',requestId=q['requestId'],**{k:c[k] for k in FIELDS}))

    def run(self,desk,j):
        folder=desk.root/j['jobId']
        try:
            def alive():
                require(j['owner'] in desk.station.devices and not desk.station.stop.is_set(),'denied')
            alive()
            require([x.name for x in folder.iterdir()]==['status.json'],'stale')
            if j['caseId'] in ('mixed','shell'):
                from shell_run29 import run
                return run(self,desk,j)
            step=None
            if j['caseId'] in ('registered','study'):
                from registered_results import verify as check_study
                if j['caseId']=='study':
                    from study20 import candidate
                    inp,view,spec=candidate(self,j['owner'],j['settings'],j['proof'])
                    require(spec['file']==j['reviewFile'],'changed')
                else:
                    from registered_analysis import candidate
                    inp,view,spec=candidate(self.review,j['owner'],j['settings'],self.review.pin)
                require(digest(inp)==j['proof'],'changed')
                with (folder/'axial.inp').open('xb') as f:f.write(inp)
                put(folder/'order.json',[[x['name'],x['labels']] for x in view['objects']])
                put(folder/'approval.json',dict(input=j['proof'],source=spec['source'] if spec.get('study') else digest(self.review.raw),spec=spec,
                    meshBase=spec.get('mesh') or digest(self.review.raw),
                    settings=j['settings'] if spec.get('study') else json.loads((self.review.root/'latest.json').read_bytes()),request=j['requestId']))
                (folder/'read_odb.py').write_bytes(template(HERE/'registered_odb.py'))
                alive()
                require((folder/'axial.inp').read_bytes()==inp,'changed')
                solve_abq(folder,desk.engines['abaqus'],desk.timeout,lambda rc:desk.save(j,exitCode=rc,phase='read'))
                require((folder/'axial.inp').read_bytes()==inp,'changed')
                o,v=check_study(folder,view,spec,j)
            elif j['caseId']=='copy':
                from general_copy import execution
                inp,v,r=self.candidate(j['settings'])
                require(r['eligible'] and r['copy']==j['proof'],'changed')
                put(folder/'changes.json',r)
                with (folder/'axial.inp').open('xb') as f:f.write(inp)
                saved=(folder/'axial.inp').read_bytes()
                require(inp==saved,'changed')
                order,net,step=execution(saved,v)
            else:
                bs,v,body=inspect(self.catalog,j['settings'])
                require(body and v['inp']==j['proof'],'changed')
                inp,order,net=generate(bs,j['settings']['rows'],j['settings']['steps'],j['marker'],j['settings'].get('stepInfo'))
                (folder/'axial.inp').write_bytes(inp)
            if j['caseId'] not in ('registered','study'):
                put(folder/'order.json',list(order.items()))
                if 'series' in v:put(folder/'series.json',v['series'])
                (folder/'read_odb.py').write_bytes(template(HERE/'general_odb.py'))
                alive()
                solve_abq(folder,desk.engines['abaqus'],desk.timeout,lambda rc:desk.save(j,exitCode=rc,phase='read'))
                require((folder/'axial.inp').read_bytes()==inp,'changed')
                o=verify(folder,v,j,net,step)
                if step:
                    require(self.source(j['settings']['source']),'changed')
                    require(not o['warnings'],'solver warning')
                    o['original']=r['original']
                o['inp']=digest(inp)
            put(folder/'preview.json',v)
            with desk.lock:
                alive()
                names=['axial.inp','axial.dat','axial.sta','axial.odb','odb.json','order.json']+['u%d.bin'%i for i in range(len(v['hashes']))]
                desk.save(j,state='completed',summary=o,artifacts='complete',fieldHash=digest((folder/'preview.json').read_bytes()),
                          stamps={n:(folder/n).stat().st_mtime_ns for n in names},
                          verdict='unchecked' if all(x['balance'] for x in o['results']) else 'failed')
        except Exception as exc:
            with desk.lock:
                desk.save(j,artifacts='invalid')
                desk.finish(j,str(exc) if str(exc) in ('license','fatal','changed','shape','denied','round','missing','stale','solver warning') else 'invalid')
