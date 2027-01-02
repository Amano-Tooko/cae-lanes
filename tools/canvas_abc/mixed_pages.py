"""Bounded, on-demand scalar views over attested mixed ODB data."""
import json
import math
import re

from sol101 import digest, require

PAGE=256
MAX_ROWS=32768
MAX_SOURCE=96*90000  # Legacy attested result envelope, not a solver limit.


def encode(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=True,allow_nan=False)


def field_rows(data,summary,selector):
    rib='laminate23' in summary
    if rib and type(selector) is str and re.fullmatch(r'[01]/[SE]/(?:S3|S4R|B31)/[0-9]{1,2}',selector):
        from laminate23 import POINTS
        kind,sp=selector.split('/')[2:]
        require(sp in map(str,POINTS[kind]),'section')
    else:
        require(type(selector) is str and re.fullmatch(
        (r'(?:[01]/(?:U|RF|RM)/[012]|M/(?:[1-9]|1[0-9]|20)/[012])' if rib else r'(?:[01]/(?:U|RF|RM)/[012]|M/(?:[1-9]|1[0-9]|20)/[012]|[01]/[SE]/(?:S3/(?:1|3|4|6)|B31/(?:3|7|11|15)))'),selector),'field')
    a,b,*rest=selector.split('/')
    nodal=len(rest)==1
    index=int(rest[-1])
    desc=''
    if a=='M':
        require(len(data['modes'])==len(summary['freq'])>=int(b),'mode')
        no,hz,source=data['modes'][int(b)-1]
        require(no==int(b) and hz==summary['freq'][no-1] and hz>0,'mode')
    else:
        step=data['steps'][int(a)]
        require(step['step']==summary['steps'][int(a)]['name'] and step['time']==1,'step')
        source=step['fields'][b] if nodal else step[b]
    expected=set()
    allowed=set()
    for name,m in data['mesh'].items():
        require(re.fullmatch(r'I[1-9][0-9]*',name),'instance')
        for row in m['nodes' if nodal else 'cells']:
            if not nodal and len(row)!={'S3':4,'B31':3,'S4R':5}[rest[0]]:
                continue
            label=row[0]
            require(type(label) is int and 0<label<10**9 and (name,label) not in expected
                    and len(expected)<MAX_ROWS,'scope')
            expected.add((name,label))
    allowed=expected.copy()
    require(expected and len(source)<=MAX_ROWS*(1 if nodal else 9 if rib else 4),'field size')
    for row in source:
        if nodal:
            name,label,x=row
            require(len(x)==3,'vector')
            value=x[index]
        else:
            name,label,ip,sp,description,x=row
            if sp!=index or (name,label) not in allowed:
                continue
            require(ip==1 and len(description)<=96 and (not desc or description==desc),'section')
            if rib:
                require(rest[0]=='B31' or re.search(r'Layer\s*=\s*%d$'%((sp+1)//3),description),'layer')
            else:require(('Layer = '+('1' if sp<4 else '2') in description) if rest[0]=='S3'
                    else description.startswith('Rel. radius'),'section')
            desc=description
            value=x[0]
        require(type(label) is int and (name,label) in expected and type(value) in (int,float)
                and math.isfinite(value),'coverage')
        expected.remove((name,label))
        yield [name,label,value],desc
    require(not expected,'incomplete')


def page(data,job,selector,index,previous):
    require(type(index) is int and 0<=index<MAX_ROWS//PAGE and type(previous) is str
            and (previous=='' if index==0 else re.fullmatch('[0-9a-f]{64}',previous)),'page')
    require(data['sourceJob']==job['jobId'] and data['inp']==job['proof']==job['summary']['inp'],'result')
    hashes=[]
    rows=[]
    total=0
    payload=None
    def flush():
        nonlocal payload
        text=encode(rows)
        if len(hashes)==index:
            payload=text
        hashes.append(digest(text.encode()))
        rows.clear()
    for row,desc in field_rows(data,job['summary'],selector):
        total+=1
        rows.append(row)
        if len(rows)==PAGE:
            flush()
    if rows:
        flush()
    require(payload is not None,'page')
    identity=[job[k] for k in ('jobId','requestId','digest','proof','fieldHash')]
    manifest=encode([*identity,selector,total,desc,hashes])
    stamp=digest(manifest.encode())
    require(not previous or stamp==previous,'changed manifest')
    return dict(manifest=manifest,manifestHash=stamp,pageIndex=index,rows=payload)


def read_page(folder,job,query):
    require(set(query)=={'jobId','proof','mixedHash','selector','pageIndex','previous'}
            and query['jobId']==job['jobId'] and query['proof']==job['proof']
            and query['mixedHash']==job['fieldHash']==job['hashes']['preview.json'],'changed')
    with (folder/'preview.json').open('rb') as f:
        raw=f.read(MAX_SOURCE+1)
    require(0<len(raw)<=MAX_SOURCE and digest(raw)==job['fieldHash'],'source')
    return page(json.loads(raw),job,query['selector'],query['pageIndex'],query['previous'])
