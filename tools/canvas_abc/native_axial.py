"""Two trusted linear patch studies, no user supplied geometry or scripts."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time

import numpy as np

from sol101 import require, digest, assess, preview, Desk
from fem.channel import put
from verify_native import bulk, dat

HERE = Path(__file__).resolve().parent
CELLS = (12,4,2)
ABQ_READER = HERE/'read_axial_odb.py'
JAVA = HERE/'Axial.java'


def grid():
    return np.indices((13,5,3)).reshape(3,-1).T*5.


def abq_input(force, marker):
    require(force in (-1000,2000) and re.fullmatch('[A-Z0-9]{1,20}',marker), 'catalog')
    lines=['*Heading','Pocket axial '+marker,'*Node']
    for i,(x,y,z) in enumerate(grid(),1):
        lines.append(f'{i},{x},{y},{z}')
    lines.append('*Element, type=C3D8, elset=SOLID')
    elem=0
    for i in range(12):
        for j in range(4):
            for k in range(2):
                elem+=1
                a=1+15*i+3*j+k
                lines.append(','.join(map(str,[elem,a,a+15,a+18,a+3,a+1,a+16,a+19,a+4])))
    lines.extend(['*Solid Section, elset=SOLID, material=ELASTIC',',',
                  '*Material, name=ELASTIC','*Elastic','200000., 0.',
                  '*Nset,nset=BASE,generate','1,15,1','*Nset,nset=ENDCAP,generate','181,195,1',
                  '*Boundary','BASE,1,3,0.','*Step,name=AX_'+marker+',nlgeom=NO','*Static',
                  '1.,1.,1.e-6,1.','*Cload'])
    for j in range(5):
        for k in range(3):
            w=(1 if j in (0,4) else 2)*(1 if k in (0,2) else 2)
            lines.append(f'{181+3*j+k},1,{force*w/32}')
    lines.extend(['*Output,field,frequency=1','*Node Output','U,RF',
                  '*Node Print,nset=BASE,totals=YES','RF',
                  '*Node Print,nset=ENDCAP','U','*End Step'])
    return ('\n'.join(lines)+'\n').encode('ascii')


def launch(folder, name, argv, timeout, env=None):
    with (folder/name).open('xb') as stream:
        result=subprocess.run(argv,cwd=folder,env=env,stdin=subprocess.DEVNULL,stdout=stream,stderr=subprocess.STDOUT,
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=timeout)
    return result.returncode


def read(folder,name):
    p=folder/name
    require(p.is_file() and 0<p.stat().st_size<32000000, 'missing')
    raw=p.read_bytes()
    try:
        return raw.decode('utf8')
    except UnicodeError:
        return raw.decode('gb18030',errors='replace')


def clean(text):
    if re.search(r'license checkout failed|failed to check out|license manager error|license.{0,100}(?:fail|denied|error|unavailable|not available)|no valid license|cannot check out|许可证.{0,60}(?:失败|错误|不可用)',text,re.I):
        raise ValueError('license')
    require(not re.search(r'^\s*(?:error\b|\*+\s*error\b|错误)|\b[1-9]\d*\s+ERROR MESSAGES|\*\*\*ERROR|\bFATAL\b|exited with errors|exception in thread|failed to find a solution|运行 Java 类时出错|\*{2,}错误|Traceback \(most recent call',text,re.I|re.M),'fatal')


def template(path):
    # Canonicalize the shipped template only, never a recorded job artifact.
    return path.read_bytes().replace(b'\r\n',b'\n')


def abaqus_input_files(c, marker):
    return {'axial.inp':abq_input(c['force'],marker),'read_odb.py':template(ABQ_READER)}


def solve_abq(folder,exe,timeout,progress):
    rc=launch(folder,'solve.log',[str(exe),'job=axial','cpus=1','interactive'],timeout)
    progress(rc)
    clean(read(folder,'solve.log'))
    require(rc==0,'process')
    require('THE ANALYSIS HAS COMPLETED SUCCESSFULLY' in read(folder,'axial.sta'),'truncated')
    require((folder/'axial.odb').is_file() and not (folder/'axial.lck').exists(),'missing')
    require(launch(folder,'extract.log',[str(exe),'python','read_odb.py'],timeout)==0,'extract')
    if (folder/'extract.log').stat().st_size:
        clean(read(folder,'extract.log'))


def parse_abq(folder,j):
    clean('\n'.join(read(folder,f) for f in ['solve.log','axial.sta','axial.msg','axial.dat']))
    require('THE ANALYSIS HAS COMPLETED SUCCESSFULLY' in read(folder,'axial.sta'),'truncated')
    require('Abaqus JOB axial COMPLETED' in read(folder,'solve.log') and
            'THE ANALYSIS HAS BEEN COMPLETED' in read(folder,'axial.msg'),'truncated')
    require('AX_'+j['marker'] in read(folder,'axial.dat'),'round')
    d=json.loads(read(folder,'odb.json'))
    require(d['step']=='AX_'+j['marker'] and abs(d['time']-1)<1e-9,'round')
    def ordered(key):
        a=np.array(sorted(d[key]),dtype=float)
        require(a.shape==(195,4) and np.isfinite(a).all() and np.array_equal(a[:,0],np.arange(1,196)),'shape')
        return a[:,1:]
    require(d['elements']==96 and np.array_equal(ordered('nodes'),grid()),'shape')
    u,r=ordered('U'),ordered('RF')
    return assess(j,u,r),preview(j,u),str(d['version']),96

def java_input(c,marker,out):
    require(c['force'] in (2000,-1000) and re.fullmatch('[A-Z0-9]{1,20}',marker), 'catalog')
    return template(JAVA).decode('utf8').replace('__OUT__',out.as_posix()).replace(
        '__PA__',str(c['force']*5000)).replace('__STAMP__',marker).encode('utf8')


def solve_comsol(folder,engine,timeout,progress,j):
    batch,compiler,plugins=engine
    source=folder/'Axial.java'
    require(launch(folder,'compile.log',[compiler,'-proc:none','-encoding','UTF-8','-cp',plugins,str(source)],timeout)==0,'compile')
    lib=Path(batch).parents[2]/'lib'/'win64'
    env=dict(os.environ,PATH=str(lib)+os.pathsep+os.environ.get('PATH',''))
    java=Path(compiler).with_name('java.exe')
    stamp=j['marker']
    def api(stage):
        rc=launch(folder,stage+'.log',[java,'-XX:ActiveProcessorCount=1','-cp',
                  str(plugins)+os.pathsep+str(folder),'Axial',stage],timeout,env)
        log=read(folder,stage+'.log')
        clean(log)
        require(rc==0 and log.splitlines().count('PATCH|'+stage+' '+stamp)==1,stage)
    # No running Java classes as batch studies. Only the MPH batch owns the solve.
    api('prepare')
    src=folder/('input_'+stamp+'.mph')
    out=folder/('axial_'+stamp+'.mph')
    require(src.is_file() and not out.exists() and not list(folder.glob('*.status')),'stale')
    before=hashes(folder,[src.name])
    rc=launch(folder,'console.log',[batch,'-np','1','-inputfile',src,'-outputfile',out,
                                  '-study','std','-batchlog',folder/'solve.log'],timeout)
    progress(rc)
    if (folder/'console.log').stat().st_size:
        clean(read(folder,'console.log'))
    clean(read(folder,'solve.log'))
    require(rc==0,'process')
    native_done(folder,j)
    require(out.is_file() and out.stat().st_size>0,'missing')
    require(hashes(folder,[src.name])==before,'changed')
    api('extract')


def native_done(folder,j):
    name='axial_'+j['marker']+'.mph'
    status=name+'.status'
    require([p.name for p in folder.glob('*.status')]==[status],'status')
    require(re.fullmatch(r'[0-9]{13}\s+Done',read(folder,status).strip()),'status')
    log=read(folder,'solve.log')
    require('input_'+j['marker']+'.mph' in log and name in log,'round')
    require(re.search(r'100\s*%\s*-\s*(完成|Done|Completed)\s*$',log,re.M|re.I),'truncated')


def comsol_files(j):
    name='axial_'+j['marker']+'.mph'
    return ['Axial.java','prepare.log','input_'+j['marker']+'.mph','solve.log',name,name+'.status',
            'extract.log','bulk_'+j['marker']+'.txt']


def parse_comsol(folder,j):
    log=read(folder,'extract.log')
    prep=read(folder,'prepare.log')
    clean(prep+'\n'+read(folder,'solve.log')+'\n'+log)
    native_done(folder,j)
    require(prep.splitlines().count('PATCH|prepare '+j['marker'])==1,'round')
    def lines(name):
        prefix='PATCH|'+name+' '
        return [l[len(prefix):] for l in log.splitlines() if l.startswith(prefix)]
    require(lines('extract')==[j['marker']],'round')
    count=int(lines('mesh')[0])
    end,area,net=map(float,lines('end')[0].split())
    reaction=np.array(list(map(float,lines('support')[0].split())))
    samples=np.array([[float(x) for x in row.split()] for row in lines('u')])
    require(samples.shape==(195,4) and np.array_equal(samples[:,0],np.arange(195)) and
            np.isfinite(samples).all() and area>0 and reaction.shape==(3,) and
            np.isfinite([end,area,net,*reaction]).all(),'shape')
    u=samples[:,1:]*1000
    tip=1000*end/area
    ref=j['force']*60/(200000*200)
    du=u.copy()
    du[:,0]-=grid()[:,0]*ref/60
    err=float(abs(du).max())
    dr=float(np.max(abs(reaction+[j['force'],0,0])))
    text=read(folder,comsol_files(j)[-1])
    version=re.search(r'% Version:\s+COMSOL ([\d.]+)',text).group(1)
    require('axial_'+j['marker']+'.mph' in text and count>0 and
            int(re.search(r'% Elements:\s+(\d+)',text).group(1))==count,'round')
    result=dict(tip=tip,reference=ref,rx=float(reaction[0]),maxError=err,maxReactionError=dr,
                sectionN=net,passed=bool(dr<=.01 and err<=1e-7 and abs(area-.0002)<=1e-10
                                      and abs(net-j['force'])<=.01 and abs(tip-ref)<=1e-7))
    return result,preview(j,u),version,count


def inputs(c,marker,folder):
    if c.get('projectId')=='four-blocks':
        import multi
        return multi.files(c,marker)
    if c.get('projectId')=='guided-blocks':
        import joint
        return joint.files(c,marker)
    if c['engine']=='abaqus':
        return abaqus_input_files(c,marker)
    require(c['engine']=='comsol','catalog')
    return {'Axial.java':java_input(c,marker,folder)}


def signature(c):
    return digest(b'\0'.join(inputs(c,'BASE',Path('LOCAL')).values()))


def catalog(engine,force):
    c=dict(projectId=engine+'-axial',revision=1,caseId='tension' if force>0 else 'compression',
           cells=list(CELLS),force=force,nodes=195,engine=engine)
    c['digest']=signature(c)
    return c


def hashes(folder,names):
    results={}
    for name in names:
        path=folder/name
        require(path.is_file() and path.stat().st_size>0,'missing')
        with path.open('rb') as f:
            h=hashlib.sha256()
            for chunk in iter(lambda:f.read(1<<20),b''):
                h.update(chunk)
            results[name]=h.hexdigest()
    return results


def warning_groups(folder, expected):
    """Only export counts. Never forward paths, identifiers or DAT text."""
    path = folder/'axial.dat'
    try:
        if path.stat().st_size > 8_000_000:
            return None
        groups = {}
        with path.open('rb') as log:
            for row in log:
                row = row.lstrip().upper()
                if not row.startswith(b'***WARNING:'):
                    continue
                category = 'other'
                if b'SECONDARY SURFACE' in row and b'NODE-BASED' in row:
                    category = 'nodal'
                elif b'FOR *TIE PAIR' in row:
                    category = 'tie'
                elif b'OVERCONSTRAINT CHECKS' in row:
                    category = 'constraint'
                elif b'BEAM ELEMENT' in row:
                    category = 'beam'
                elif b'DISTORT' in row:
                    category = 'distortion'
                groups[category] = groups.get(category, 0)+1
        return groups if sum(groups.values()) == expected else None
    except OSError:
        return None


class NativeDesk(Desk):
    file_prefix=''

    def __init__(self,station,root,abaqus=None,comsol=None,timeout=300):
        self.station=station
        self.lock=station.lock
        self.timeout=timeout
        self.mode='native-axial'
        self.engines={}
        if abaqus:
            require(abaqus.is_absolute() and abaqus.is_file() and
                    re.fullmatch(r'(abaqus|abq[0-9]+)\.bat',abaqus.name.lower()),'Local Abaqus launcher required')
            self.engines['abaqus']=abaqus.resolve()
        if comsol:
            require(all(Path(x).is_absolute() and Path(x).is_file() for x in comsol[:2]),'Missing COMSOL tools')
            self.engines['comsol']=comsol
        require(self.engines and root.is_absolute() and root.is_dir() and root.as_posix().isascii()
                and re.fullmatch(r'[A-Za-z0-9_./: -]+',root.as_posix()),'Select a dedicated local ASCII directory')
        self.cases=[catalog(engine,force) for engine in self.engines for force in (2000,-1000)]
        self.archive=None
        self.prep=None
        self.model=None
        if abaqus and abaqus.name.lower()=='abq2022.bat':
            import joint
            self.cases.extend(joint.catalog())
            import multi
            self.model=multi.registered()
            self.cases.extend(multi.catalog())
        self.root=root/('station-'+station.room)
        self.reload()

    def save(self,j,**fields):
        # A short read lock on Windows can transiently block an atomic replacement.
        # Retry only the same journal rename, never the operation or the solver.
        path=self.root/j['jobId']/'status.json'
        payload=json.dumps(dict(j,**fields),allow_nan=False)
        temp=path.with_suffix('.'+os.urandom(12).hex()+'.pending')
        with temp.open('x',encoding='ascii') as f:
            f.write(payload)
        try:
            for delay in (0,.01,.03,.06,.12,.24,.48):
                if delay:
                    time.sleep(delay)
                try:
                    temp.replace(path)
                except PermissionError:
                    if delay==.48:
                        raise
                else:
                    j.update(fields)
                    return
        finally:
            temp.unlink(missing_ok=True)

    def handle(self,owner,d):
        require(type(d) is dict and owner in self.station.devices,'device')
        project=d.get('projectId')
        if d.get('op') in ('layout','survey','page','preflight'):
            require(hasattr(self.prep,'layout'),'scope')
            return self.prep.page(owner,d)
        if d.get('op')=='prepare':
            require(self.prep is not None,'scope')
            return self.prep.submit(self,owner,d)
        if project=='rib-panel' and d.get('op')=='submit':
            raise ValueError('scope')
        if d=={'op':'list'}:
            result=super().handle(owner,d)
            result['cases']=[c for c in result['cases'] if c['projectId']!='rib-panel']
            if self.prep:
                result['geometry']=self.prep.geometry
                result['draft']=self.prep.draft
            if self.model:
                result['model']=self.model
            return result
        if project=='rib-panel' and d.get('caseId')=='mixed' and d.get('op')=='field':
            import base64
            q=dict(d)
            if 'view' in q or 'selector' in q:
                from mixed_atlas import serve
                return serve(self,owner,q)
            index=q.pop('mixedChunk',None)
            stamp=q.pop('mixedHash',None)
            require(type(index) is int and 0<=index<96 and type(stamp) is str,'scope')
            current=super().handle(owner,dict(q,op='get'))
            require(current['state']=='completed' and current['artifacts']=='complete'
                    and current['exitCode']==0 and current['phase']=='done','missing')
            job=self.jobs[current['jobId']]
            require(stamp==job['fieldHash'] and job['proof']==current['summary']['inp'],'changed')
            preview=self.root/job['jobId']/'preview.json'
            require(0<preview.stat().st_size<=96*90000,'shape')
            payload=preview.read_bytes()
            require(digest(payload)==stamp,'changed')
            count=(len(payload)+89999)//90000
            require(index<count,'scope')
            return dict(jobId=job['jobId'],requestId=job['requestId'],digest=job['digest'],
                        proof=job['proof'],mixedHash=stamp,mixedChunk=index,count=count,
                        payload=base64.b64encode(payload[index*90000:(index+1)*90000]).decode('ascii'))
        if project=='rib-panel' and d.get('op')=='field' and 'chunk' in d:
            import base64
            if d.get('revision')==4:
                require(hasattr(self.prep,'chunk'),'registration')
                return self.prep.chunk(self,owner,d)
            q=dict(d)
            part,chunk=q.pop('part'),q.pop('chunk')
            require(type(part)==type(chunk)==int and 0<=part<=(36 if d.get("revision")==5 else 6) and 0<=chunk<250,'scope')
            if 'snapshot' in q:
                return self.snapshot_chunk(owner, q, part, chunk)
            result=super().handle(owner,q)
            model=result.pop('field')
            count=model.get('staticCount') if d.get('revision')==5 else 6
            if model.get('registered'):count=2*count+len(model['modes'])
            elif count==2 and len(model.get('modes',[]))==20:count=22
            require('hashes' in model and type(count)==int and (1<=count<=8 or count==22 or model.get('registered') and count<=36) and len(model['hashes'])==count and part<=count,'shape')
            if part:
                data=(self.root/result['jobId']/('u%d.bin'%(part-1))).read_bytes()
                require(digest(data)==model['hashes'][part-1],'changed')
            else:
                data=json.dumps(model,separators=(',',':')).encode()
            size=32768
            require(chunk*size<len(data),'scope')
            return dict(result,part=part,chunk=chunk,total=(len(data)+size-1)//size,
                        payload=base64.b64encode(data[chunk*size:(chunk+1)*size]).decode())
        if project=='review-only' and d.get('op')=='field':
            require(self.archive is not None,'changed')
            return self.archive.chunk(self,owner,d)
        if project=='four-blocks' and d.get('op')=='submit':
            from assembly_mesh import validate
            from multi import selection
            c=next((x for x in self.cases if x['projectId']==project and x['caseId']==d.get('caseId')),None)
            require(c and d.get('mesh')==self.model['revision'] and d.get('joint')==c['joint']
                    and type(d.get('um')) is int and d['um']==c['um'],'scope')
            validate(self.model,d.get('faces'),selection(c['side']))
            d={k:v for k,v in d.items() if k not in ('faces','joint','um','mesh')}
        # The two blocks share coordinates at the interface, never node identities.
        if isinstance(d,dict) and d.get('op')=='field' and 'part' in d:
            q=dict(d)
            part=q.pop('part')
            import multi
            names=multi.NAMES if project==multi.PROJECT else ('LOW','UP')
            require(type(part) is int and 0<=part<len(names) and project in ('guided-blocks',multi.PROJECT),'scope')
            result=super().handle(owner,q)
            values=result['field']['uz']
            require(len(values)==8*len(names),'shape')
            result['field']=dict(part=part,instance=names[part],unit='mm',
                                 uz=values[8*part:8*part+8])
            return result
        if isinstance(d,dict) and d.get('projectId')=='guided-blocks' and d.get('op')=='submit':
            c=next((x for x in self.cases if x['projectId']=='guided-blocks' and x['caseId']==d.get('caseId')),None)
            require(c and d.get('faces')==c['faces'] and d.get('joint')==c['joint']
                    and type(d.get('um')) is int and d['um']==c['um'],'scope')
            d={k:v for k,v in d.items() if k not in ('faces','joint','um')}
        result=super().handle(owner,d)
        if project=='rib-panel' and d.get('op')=='get' and self.snapshot_ready(result):
            j=self.jobs[result['jobId']]
            result['snapshotV1']=j['fieldHash']
            result['warningGroups']=warning_groups(self.root/j['jobId'],j['summary']['warnings'])
        return result

    @staticmethod
    def snapshot_ready(data):
        return (data.get('revision')==5 and data.get('caseId') in ('study','registered')
                and data.get('state')=='completed' and data.get('exitCode')==0
                and data.get('artifacts')=='complete' and (data.get('summary') or {}).get('registered')
                and data['summary'].get('inp')==data.get('proof') and bool(data.get('proof')))

    def snapshot_chunk(self,owner,q,part,chunk):
        """Reauthorize every chunk, including probes before reusing client memory."""
        import base64
        import gzip
        expected=q.pop('snapshot')
        codec=q.pop('codec',None)
        probe=q.pop('probe',False)
        require(codec in ('gzip','raw') and type(probe)==bool and (not probe or not chunk),'scope')
        # Same device, case, request, stamps and preview digest checks as legacy field reads.
        public=super().handle(owner,dict(q,op='get'))
        require(self.snapshot_ready(public),'missing')
        j=self.jobs[public['jobId']]
        require(expected==j['fieldHash'],'changed')
        folder=self.root/j['jobId']
        key=(owner,j['jobId'],j['digest'],j['proof'],expected,codec)
        cached=getattr(self,'_snapshot',None)
        if not cached or cached[0]!=key:
            path=folder/'preview.json'
            require(0<path.stat().st_size<=12*1024*1024,'shape')
            raw=path.read_bytes()
            require(digest(raw)==expected,'changed')
            m=json.loads(raw)
            count=2*m['staticCount']+len(m['modes'])
            require(m['registered'] and m['sourceJob']==j['jobId'] and m['inp']==j['proof']
                    and 0<count<=36 and count==len(m['hashes']),'shape')
            cached=(key,tuple(m['hashes']),gzip.compress(raw,compresslevel=1,mtime=0) if codec=='gzip' else raw)
            self._snapshot=cached  # One immutable preview per station, no disk cache.
        _,hashes,data=cached
        require(part<=len(hashes),'scope')
        checksum=expected
        if part:
            data=(folder/('u%d.bin'%(part-1))).read_bytes()
            checksum=hashes[part-1]
            require(digest(data)==checksum,'changed')
        size=96*1024
        require(chunk*size<len(data)<=size*250,'scope')
        return dict(jobId=j['jobId'],requestId=j['requestId'],digest=j['digest'],inp=j['proof'],
                    snapshot=expected,checksum=checksum,codec=codec if not part else 'raw',
                    part=part,chunk=chunk,total=(len(data)+size-1)//size,probe=probe,
                    payload='' if probe else base64.b64encode(data[chunk*size:(chunk+1)*size]).decode())

    def _review_snapshot(self,j):
        """Only completed reads. Never cache a submission, approval or execution check."""
        from native_review09 import key
        db=self.prep.multi
        db.verify()
        root=db.folder(key(j['owner']))
        # Compare bytes, not file dates. Include directories (even empty new revisions)
        # and validation sources. Large archives fall back to full reconstruction.
        entries=[]
        budget=64*1024**2
        def visit(path,depth):
            nonlocal budget
            if depth>10 or len(entries)>=1024 or path.is_symlink() or path.resolve()!=path.absolute():
                raise ValueError('uncacheable review path')
            if path.is_dir():
                entries.append((str(path),None))
                for child in sorted(path.iterdir()):visit(child,depth+1)
            else:
                if not path.is_file() or path.stat().st_size>budget:
                    raise ValueError('uncacheable review file')
                with path.open('rb') as f:raw=f.read(budget+1)
                budget-=len(raw)
                require(budget>=0,'review cache budget')
                entries.append((str(path),digest(raw)))
        visit(root,0)
        for name in ('regional30','support29','study28','atlas_odb27','resource27',
                     'mixed_run29','static29','partition25','four26','deck28','mechanics22','shell_run29'):
            visit(HERE/(name+'.py'),0)
        return key([j,self.prep.geometry,db.catalog,db.parts,db.placements,entries])

    def _review_inputs(self,j):
        """Bind the existing before/after candidate checks to a disposable read cache."""
        if not (j.get('projectId')=='rib-panel' and j.get('caseId')=='mixed'
                and j.get('revision')==5 and 'review28' in j.get('settings',{})):
            return None
        try:
            from general import token
            if j['digest']!=token(self.prep.geometry,j['settings']):
                return None
            return self._review_snapshot({k:j[k] for k in (
                'jobId','owner','requestId','proof','digest','settings','geometry','review')})
        except (OSError,ValueError,KeyError,AttributeError,TypeError):
            return None

    def _completed_digest(self,j):
        if not (j.get('projectId')=='rib-panel' and j.get('caseId')=='mixed' and
                j.get('revision')==5 and 'review28' in j.get('settings',{}) and
                j.get('state')=='completed' and j.get('artifacts')=='complete' and j.get('phase')=='done'):
            return self._rebuild_digest(j)
        try:
            before=self._review_snapshot(j)
        except (OSError,ValueError,KeyError,AttributeError,TypeError):
            return self._rebuild_digest(j)
        if before==getattr(self,'_verified_review',None):
            return j['digest']
        hint=getattr(self,'_verified_inputs',None)
        if (hint and j.get('exitCode')==0 and j.get('hashes',{}).get('axial.inp')==j['proof']
                and self._review_inputs(j)==hint):
            self._verified_review=before
            self._verified_inputs=None
            return j['digest']
        result=self._rebuild_digest(j)
        if result==j['digest']:
            require(before==self._review_snapshot(j),'review changed during validation')
            self._verified_review=before
        return result

    def input_digest(self,j):
        if j.get('state')=='approval':
            # Always run the full live check. Only a later completed read of this
            # exact job can reuse the validated inputs. No authorization is cached.
            return self._prime_review(j)
        return self._completed_digest(j)

    def _prime_review(self,j):
        before=self._review_inputs(j)
        result=self._rebuild_digest(j)
        if before and result==j['digest'] and before==self._review_inputs(j):
            self._verified_inputs=before
        return result

    def _rebuild_digest(self,j):
        if j['projectId']=='rib-panel':
            if j['revision']==5:
                if j.get('caseId') in ('mixed','shell'):
                    if j['caseId']=='mixed':
                        from mixed_run29 import candidate
                    else:
                        from shell_run29 import candidate
                    try:
                        _,state=candidate(self.prep,j['owner'],j['settings'],j['proof'])
                        if state['stressCopy' if 'review28' in j['settings'] else 'gravityCopy' if 'gravity' in j['settings'] else 'mixedCopy' if j['caseId']=='mixed' else 'staticCopy']!=j['review']:return None
                    except (ValueError,TypeError,KeyError,IndexError,OSError,ArithmeticError,AttributeError):
                        return None
                if j.get('caseId')=='study':
                    from study20 import candidate
                    try:
                        _,_,spec=candidate(self.prep,j['owner'],j['settings'],j['proof'])
                        if spec['file']!=j['reviewFile']:return None
                    except (ValueError,TypeError,KeyError,IndexError,OSError,ArithmeticError,AttributeError):
                        return None
                from general import token
                return token(self.prep.geometry,j['settings'])
            return None
        if j['projectId']=='review-only':
            return self.archive.digest if self.archive else None
        return signature(j)

    def visible(self,j):
        data={k:v for k,v in super().visible(j).items() if k!='cells'}
        if j.get('projectId')=='rib-panel' and j.get('revision')==5:
            data.pop('settings',None)
        if j.get('caseId')=='mixed' and j['state']=='completed' and j['artifacts']=='complete':
            data['mixedHash']=j['fieldHash']
            data['mixedPages']=1
            data['mixedAtlas']=1
        return data

    def check_output(self,j):
        if j['state']=='completed' and j.get('caseId') in ('mixed','shell'):
            from shell_run29 import FILES
            if 'review28' in j.get('settings',{}):
                FILES=list(FILES)+['controls.json','request27.json']
            try:
                require(self.input_digest(j)==j['digest'] and hashes(self.root/j['jobId'],FILES)==j['hashes']
                        and j['hashes']['axial.inp']==j['proof'],'changed')
            except (OSError,KeyError,ValueError):
                self.save(j,artifacts='invalid',summary=None)
                self.finish(j,'changed')
                return
        if j['state']=='completed' and j['engine']=='comsol':
            try:
                native_done(self.root/j['jobId'],j)
            except (OSError,ValueError):
                self.save(j,artifacts='invalid',summary=None)
                self.finish(j,'status')
                return
        super().check_output(j)

    def run(self,j):
        if j['projectId']=='rib-panel':
            return self.prep.run(self,j)
        if j['projectId']=='review-only':
            return self.archive.grant(self,j)
        folder=self.root/j['jobId']
        start=time.monotonic()
        def progress(rc):
            with self.lock:
                self.save(j,exitCode=rc,phase='read')
        try:
            engine=j['engine']
            require(not any(p.name!='status.json' for p in folder.iterdir()),'stale')
            sources=inputs(j,j['marker'],folder)
            for name,data in sources.items():
                with (folder/name).open('xb') as f:
                    f.write(data)
            with self.lock:
                require(not self.station.stop.is_set() and j['owner'] in self.station.devices,'denied')
                self.save(j,phase='solve')
            if engine=='abaqus':
                solve_abq(folder,self.engines[engine],self.timeout,progress)
                files=['axial.inp','read_odb.py','solve.log','axial.odb','axial.msg','axial.sta','axial.dat','odb.json']
                parse=parse_abq
            else:
                solve_comsol(folder,self.engines[engine],self.timeout,progress,j)
                files=comsol_files(j)
                parse=parse_comsol
            raw=hashes(folder,files)
            require(all(raw[k]==digest(data) for k,data in sources.items()),'changed')
            stamps={name:(folder/name).stat().st_mtime_ns for name in files}
            require(min(stamps[k] for k in files if k not in sources)>=max(stamps[k] for k in sources),'stale')
            if j['projectId']=='four-blocks':
                import multi
                result,field,version,count=multi.parse(folder,j)
            elif j['projectId']=='guided-blocks':
                import joint
                result,field,version,count=joint.parse(folder,j)
            else:
                result,field,version,count=parse(folder,j)
                mean,rx=(dat if engine=='abaqus' else bulk)(folder)
                result['passed'] &= bool(abs(mean-result['tip'])<=1e-7 and abs(rx-result['rx'])<=.01
                                         and abs(mean-result['reference'])<=1e-7 and abs(rx+j['force'])<=.01)
            require(re.fullmatch(r'[A-Za-z0-9/. -]{1,55}',version),'version')
            put(folder/'preview.json',field)
            with self.lock:
                self.save(j,state='completed',phase='done',artifacts='complete',summary=result,
                          elapsedMs=round(1000*(time.monotonic()-start)),version=version,elements=count,
                          verdict='passed' if result['passed'] else 'failed',
                          reason='' if result['passed'] else 'numerical',hashes=raw,stamps=stamps,
                          fieldHash=digest((folder/'preview.json').read_bytes()))
        except Exception as exc:
            reason='timeout' if isinstance(exc,subprocess.TimeoutExpired) else str(exc)
            with self.lock:
                self.save(j,phase='done',artifacts='invalid',elapsedMs=round(1000*(time.monotonic()-start)))
                self.finish(j,reason if reason in {'timeout','license','fatal','round','denied','stale',
                        'compile','prepare','status','extract','missing','shape','process','truncated','changed'} else 'invalid')
