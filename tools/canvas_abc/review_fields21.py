"""Read-only field slices for diagnostic fixtures. No station job or ODB launcher."""
import hashlib
import json
import math
import os


def require(ok,msg):
    if not ok:raise ValueError(msg)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finite(x):
    return not math.isnan(x) and not math.isinf(x)


def rows(field,stress=False):
    # Keep instance-local labels and shell section points distinct across layers.
    for v in field.values:
        name=str(v.instance.name)
        values=list(map(float,v.data))
        require(0<len(values)<=6 and all(map(finite,values)),'invalid result')
        if stress:
            sp=v.sectionPoint
            yield [name,v.elementLabel,v.integrationPoint,sp.number if sp else 0,
                   str(sp.description) if sp else '',values]
        else:
            yield [name,v.nodeLabel,values]


def extract(db,folder,binding,steps):
    """Caller owns the read-only handle. Publish a manifest only on complete extraction."""
    require(len(steps)==2 and list(db.steps.keys())==list(steps)+['MODES'],'step mismatch')
    folder=str(folder)
    os.mkdir(folder)
    manifest={'binding':binding,'fields':{}}
    def store(name,field):
        chunks=[]
        count=0
        chunk=[]
        def publish():
            raw=json.dumps(chunk,allow_nan=False,separators=(',',':')).encode()
            require(len(raw)<=78000,'field page size')
            name='%d-%d.json'%(len(manifest['fields']),len(chunks))
            with open(os.path.join(folder,name),'wb') as out:out.write(raw)
            chunks.append([name,len(chunk),digest(raw)])
            del chunk[:]
        for v in rows(field,name.endswith('.S')):
            count+=1
            require(count<=3000000,'field budget')
            chunk.append(v)
            if len(chunk)==192:publish()
        if chunk:publish()
        require(count,'missing field')
        manifest['fields'][name]=chunks
    for i,name in enumerate(steps):
        frame=db.steps[name].frames[-1]
        require(frame.incrementNumber>0 and abs(frame.frameValue-1.)<1.e-9,'incomplete static')
        for k in ('U','RF','RM','S'):store(str(i)+'.'+k,frame.fieldOutputs[k])
    freq={}
    for frame in db.steps['MODES'].frames:
        if not frame.mode:continue
        require(1<=frame.mode<=20 and frame.mode not in freq and finite(frame.frequency)
                and frame.frequency>0,'invalid mode')
        freq[frame.mode]=frame.frequency
        store('M%d'%frame.mode,frame.fieldOutputs['U'])
    require(len(freq)==20,'incomplete modes')
    manifest['Hz']=[freq[i] for i in range(1,21)]
    raw=json.dumps(manifest,sort_keys=True,allow_nan=False).encode('ascii')
    with open(os.path.join(folder,'index.json'),'wb') as out:out.write(raw)
    return digest(raw)


def retrieve(folder,binding,token,name,index):
    from pure_geo import clean
    meta=clean(folder/'index.json').read_bytes()
    require(digest(meta)==token,'index changed')
    m=json.loads(meta)
    require(m['binding']==binding,'stale result')
    refs=m['fields'].get(name)
    require(refs and type(index)==int and 0<=index<len(refs),'wrong page')
    file,n,sha=refs[index]
    raw=clean(folder/file).read_bytes()
    require(digest(raw)==sha,'field changed')
    data=json.loads(raw)
    require(len(data)==n,'field count')
    return data
