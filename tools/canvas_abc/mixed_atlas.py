"""One disposable, job-scoped field store. No approval, run or journal writes."""
import base64
import gzip
import json
import math
import tempfile
from pathlib import Path

from mixed_pages import encode, field_rows, MAX_ROWS
from sol101 import require, digest

BLOCK = 84000
MAX_IMPORT = 128 * 1024**2


def scope(j):
    return [j[k] for k in ('jobId','requestId','digest','proof','fieldHash')]


def stamps(folder,j):
    out=[]
    for name in sorted(j['hashes']):
        s=(folder/name).stat()
        require(s.st_mtime_ns==j['stamps'][name],'source changed')
        out.append((name,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns))
    return out


def order(mesh):
    groups={'node':[], 'S3':[], 'B31':[], 'S4R':[]}
    for name,m in mesh.items():
        nodes=set()
        for n,x,y,z in m['nodes']:
            require(n not in nodes and all(math.isfinite(t) for t in (x,y,z)),'node')
            nodes.add(n)
            groups['node'].append((name,n))
        for e,*ids in m['cells']:
            require(len(ids) in (2,3,4) and len(ids)==len(set(ids)) and nodes.issuperset(ids),'cell')
            groups[{2:'B31',3:'S3',4:'S4R'}[len(ids)]].append((name,e))
    for ids in groups.values():
        require(len(ids)<=MAX_ROWS and len(ids)==len(set(ids)),'scope')
    return groups


def write_fields(path,job_id,proof,mesh,plan,extract):
    """Stage a new stream only. An interrupted file is never a sealed result.
    extract(key) yields (instance, label, exact section description, scalar).
    """
    from hashlib import sha256
    from itertools import zip_longest
    groups=order(mesh)
    h=sha256()
    with path.open('xb') as f:
        def emit(row):
            raw=encode(row).encode()+b'\n'
            require(len(raw)<=48000,'block')
            h.update(raw)
            f.write(raw)
        emit([job_id,proof,digest(encode(mesh).encode())])
        seen=set()
        total=0
        for key,group,description in plan:
            require(key not in seen and key!='mesh' and len(seen)<256 and
                    groups.get(group) and len(description)<=96,'channel')
            seen.add(key)
            emit([key,group,description])
            total+=len(groups[group])
            require(total<=4_000_000,'import budget')
            block=[]
            for expected,row in zip_longest(groups[group],extract(key)):
                require(expected and row and len(row)==4,'missing or extra row')
                name,n,desc,x=row
                require((name,n)==expected and type(n) is int and desc==description and
                        type(x) in (float,int) and math.isfinite(x),'wrong section or row')
                block.append([name,n,x])
                if len(block)==256:
                    emit(block)
                    block=[]
            if block:emit(block)
        require(total,'empty')
    return h.hexdigest()


class Atlas:
    def __init__(self,folder,j):
        self.temp=tempfile.TemporaryDirectory(prefix='pocket-fields-')
        self.root=Path(self.temp.name)
        self.owner=j['owner']
        self.identity=scope(j)
        self.stamps=stamps(folder,j)
        self.summary=encode(j['summary'])
        self.records={}
        self.tables={}
        src=folder/'preview.json'
        require(src.stat().st_size<=MAX_IMPORT,'import size')
        raw=src.read_bytes()
        require(digest(raw)==j['hashes']['preview.json']==j['fieldHash'],'source')
        d=json.loads(raw)
        del raw
        require(d['sourceJob']==j['jobId'] and d['inp']==j['proof']==j['summary']['inp'],'wrong result')
        if 'journal25' in d:
            import partition25
            require(d['journal25']==j['hashes']['odb.json'],'journal')
            plan=d.get('read27')
            if plan is not None:
                require(plan['input']==j['proof'] and plan['source']==j['hashes']['axial.odb']
                        and plan['strain']==j['summary']['strain27'],'source')
            self.index=partition25.journal(folder/'odb.json',d['journal25'],plan=plan)
            require(self.index['zones']==j['summary']['zones25'] and
                    [m[1] for m in self.index['modes']]==j['summary']['freq'] and
                    [s['step'] for s in self.index['steps']]==[s['name'] for s in j['summary']['steps']],'channels')
            order(self.index['mesh'])
            self.put('mesh',self.index['mesh'],'')
            return
        groups=order(d['mesh'])
        import laminate23
        rib='laminate23' in j['summary']
        require(rib or not groups['S4R'],'unknown quad profile')
        sections=laminate23.POINTS.items() if rib else [('S3',(1,3,4,6)),('B31',(3,7,11,15))]
        self.put('mesh',d['mesh'],'')
        require(1<=len(d['steps'])==len(j['summary']['steps'])<=2 and
                len(d['modes'])==len(j['summary']['freq'])<=20,'steps')
        for i in range(len(d['steps'])):
            for k in ('U','RF','RM'):
                for c in range(3):
                    self.add(d,j,f'{i}/{k}/{c}',groups['node'])
            for k in ('S','E'):
                for kind,points in sections:
                    if groups[kind]:
                        for sp in points:
                            self.add(d,j,f'{i}/{k}/{kind}/{sp}',groups[kind])
        for i in range(len(d['modes'])):
            for c in range(3):
                self.add(d,j,f'M/{i+1}/{c}',groups['node'])
        require(self.matches(folder,j),'source changed')

    @classmethod
    def streamed(cls,folder,j,mesh,plan):
        """Read an independently sealed stream against the trusted extraction plan.
        This is a read-only import, never a way to qualify a solver job.
        """
        from hashlib import sha256
        require(j['artifacts']=='complete' and j['state']=='completed' and
                j['proof']==j['summary']['inp'] and j['fieldHash']==j['hashes']['fields.ndjson'],'seal')
        self=cls.__new__(cls)
        self.owner=j['owner']
        self.identity=scope(j)
        self.stamps=stamps(folder,j)
        self.summary=encode(j['summary'])
        self.temp=tempfile.TemporaryDirectory(prefix='pocket-stream-')
        self.root=Path(self.temp.name)
        self.records={}
        self.tables={}
        groups=order(mesh)
        self.put('mesh',mesh,'')
        h=sha256()
        try:
            with (folder/'fields.ndjson').open('rb') as f:
                def take(limit=4096):
                    raw=f.readline(limit+1)
                    require(0<len(raw)<=limit and raw.endswith(b'\n'),'record')
                    h.update(raw)
                    return json.loads(raw)
                require(take()==[j['jobId'],j['proof'],digest(encode(mesh).encode())],'scope')
                total=0
                for key,group,description in plan:
                    require(key not in self.records and len(self.records)<=256 and
                            group in groups and groups[group] and len(description)<=96 and
                            take()==[key,group,description],'channel')
                    ids=groups[group]
                    total+=len(ids)
                    require(total<=4_000_000,'import budget')
                    values={}
                    for start in range(0,len(ids),256):
                        block=take(48000)
                        expected=ids[start:start+256]
                        require(len(block)==len(expected),'count')
                        for identity,row in zip(expected,block):
                            name,n,x=row
                            require((name,n)==identity and type(n) is int and
                                    type(x) in (int,float) and math.isfinite(x),'field')
                            values[identity]=x
                    self._store(key,ids,values,description)
                    del values
                require(total and not f.read(1) and h.hexdigest()==j['fieldHash'] and
                        self.matches(folder,j),'integrity')
            return self
        except Exception:
            self.temp.cleanup()
            raise

    def matches(self,folder,j):
        return (self.identity==scope(j) and self.owner==j['owner'] and
                self.summary==encode(j['summary']) and self.stamps==stamps(folder,j))

    def add(self,d,j,k,ids):
        values={}
        for (name,n,value),desc in field_rows(d,j['summary'],k):
            values[name,n]=value
        require(len(values)==len(ids)>0,'empty')
        self._store(k,ids,values,desc)

    def _store(self,k,ids,values,desc):
        self.put(k,[values[r] for r in ids],desc)
        file=self.root/f'table-{len(self.tables)}'
        parts=[]
        with file.open('xb') as out:
            for i in range(0,len(ids),256):
                raw=encode([[name,label,values[name,label]] for name,label in ids[i:i+256]]).encode()
                parts.append((out.tell(),len(raw),digest(raw)))
                out.write(raw)
        manifest=encode([*self.identity,k,len(ids),desc,[r[2] for r in parts]])
        self.tables[k]=(file,parts,manifest,digest(manifest.encode()))

    def table(self,k,index,previous):
        require(type(k) is str and k in self.tables,'field')
        file,parts,manifest,stamp=self.tables[k]
        require(type(index) is int and 0<=index<len(parts) and previous==(stamp if index else ''),'sequence')
        offset,size,checksum=parts[index]
        with file.open('rb') as f:
            f.seek(offset)
            raw=f.read(size)
        require(digest(raw)==checksum,'table')
        return dict(manifest=manifest,manifestHash=stamp,pageIndex=index,rows=raw.decode())


    def put(self,k,data,desc):
        raw=encode(data).encode()
        require(len(raw)<=8000000,'view size')
        stream=gzip.compress(raw,compresslevel=2,mtime=0)
        require(len(stream)<=48*BLOCK,'view size')
        # One authenticated round trip per block. Only reseal a large mesh if
        # it saves a request, after enforcing the original compressed limit.
        if k=='mesh' and len(stream)>BLOCK:
            compact=gzip.compress(raw,compresslevel=5,mtime=0)
            if (len(compact)-1)//BLOCK < (len(stream)-1)//BLOCK:
                stream=compact
        files=[]
        hashes=[]
        for i in range(0,len(stream),BLOCK):
            chunk=stream[i:i+BLOCK]
            file=self.root/f'{len(self.records)}-{i}'
            file.write_bytes(chunk)
            files.append(file)
            hashes.append(digest(chunk))
        manifest=encode([*self.identity,k,len(raw),desc,hashes])
        self.records[k]=(manifest,digest(manifest.encode()),files)

    def fetch(self,k,index,previous):
        require(type(k) is str and k in self.records,'field')
        manifest,stamp,files=self.records[k]
        require(type(index) is int and 0<=index<len(files) and
                previous==(stamp if index else ''),'sequence')
        with files[index].open('rb') as f:
            raw=f.read(BLOCK+1)
        require(digest(raw)==json.loads(manifest)[-1][index],'corrupt field')
        return dict(manifest=manifest,manifestHash=stamp,pageIndex=index,
                    payload=base64.b64encode(raw).decode('ascii'))


def serve(desk,owner,q):
    from sol101 import FIELDS
    key='view' if 'view' in q else 'selector'
    require(set(q)=={*FIELDS,'requestId','op','jobId','proof','mixedHash',key,'pageIndex','previous'}
            and type(q['jobId']) is str and type(q['revision']) is int,'scope')
    j=desk.jobs.get(q['jobId'])
    require(j and j['owner']==owner and owner in desk.station.devices and desk.matches(j)
            and all(j[k]==q[k] for k in (*FIELDS,'requestId','proof','jobId'))
            and j['fieldHash']==q['mixedHash'] and j['phase']=='done'
            and j['state']=='completed' and j['exitCode']==0 and j['artifacts']=='complete','identity')
    folder=desk.root/j['jobId']
    # Opening a view revalidates the live input and original job. Subsequent blocks
    # read only the sealed field, check source metadata and recheck the device.
    atlas=getattr(desk,'_field_store',None)
    if not atlas or atlas.identity!=scope(j):
        desk.check_output(j)
        require(j['state']=='completed' and j['artifacts']=='complete','changed')
        atlas=Atlas(folder,j)
        desk._field_store=atlas
    elif not q['pageIndex']:
        require(desk.input_digest(j)==j['digest'],'changed input')
    require(atlas.matches(folder,j) and owner in desk.station.devices,'stale')
    if hasattr(atlas,'index'):
        import partition25
        k=q[key]
        require(isinstance(k,str) and len(k)<=96,'channel')
        if k not in atlas.records:
            require(q['pageIndex']==0 and q['previous']=='','sequence')
            ids,values,desc=partition25.project(atlas.index,k)
            atlas._store(k,ids,values,desc)
    read=atlas.fetch if key=='view' else atlas.table
    return read(q[key],q['pageIndex'],q['previous'])
