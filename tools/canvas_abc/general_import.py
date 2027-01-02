"""Closed model catalog. No executable or include supplied by the client."""
import json
import sys
import re
import tempfile
import subprocess
from pathlib import Path
import numpy as np
from assembly_inventory import blocks, labels
from assembly_mesh import transform, SIDES
from sol101 import require,digest


def read_inp(raw):
    text=raw.decode('utf-8-sig')
    records=[l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith('**')]
    require(records and records[0].startswith('*'),'expected a keyword')
    for record in records:
        if record.startswith('*'):
            keys=[v.split('=')[0].strip().upper() for v in record.split(',')[1:]]
            require(len(keys)==len(set(keys)), 'duplicate keyword option')
    rows=blocks(text)
    require(rows and not any(re.search(r',\s*,',line) for line in text.splitlines()
                             if not line.lstrip().startswith('**')),'empty input field')
    allowed={'HEADING':[], 'PREPRINT':['ECHO','MODEL','HISTORY','CONTACT'],
             'PART':['NAME'],'END PART':[],'NODE':['NSET'],'ELEMENT':['TYPE','ELSET'],
             'ELSET':['ELSET','GENERATE','INSTANCE'],'NSET':['NSET','GENERATE','INSTANCE'],
             'ASSEMBLY':['NAME'],'END ASSEMBLY':[],'INSTANCE':['NAME','PART'],'END INSTANCE':[]}
    parts={}
    instances={}
    current=assembly=opened=None
    def name(k):
        v=attr[k]
        require(re.fullmatch('[A-Z_][A-Z_0-9-]{0,62}',v),'name '+v[:50])
        return v
    def store(p,kind,key,ids):
        group=p[kind].setdefault(key,[])
        group.extend(ids)
        require(len(group)<=50000,'set size')
    for k,attr,r in rows:
        require(k in allowed and set(attr)<=set(allowed[k]),'Unsupported INP *'+k+' '+','.join(attr))
        if k in ('HEADING','PREPRINT'):
            continue
        if k in ('ELEMENT','NODE','ELSET','NSET'):
            require(r,'missing data for '+k)
        if k not in ('INSTANCE','ELEMENT','NODE','ELSET','NSET'):
            require(not r,'unexpected rows '+k)
        if k=='PART':
            require(not current,'nested part')
            current=name('NAME')
            require(not assembly and current not in parts,'duplicate part')
            parts[current]=dict(nodes={},elements={},ns={},es={},faces={})
        elif k=='END PART':
            require(current,'part')
            current=None
        elif k=='ASSEMBLY':
            require(not current and not assembly,'assembly')
            assembly=True
        elif k=='END ASSEMBLY':
            require(assembly and not opened,'assembly')
            assembly=False
        elif k=='INSTANCE':
            key=name('NAME')
            require(assembly and not opened and key not in instances and name('PART') in parts,'instance')
            opened=key
            pts=transform([[0,0,0],*np.eye(3)],r)
            instances[key]=dict(part=attr['PART'],pose=pts[0].tolist()+(pts[1:]-pts[0]).T.flatten().tolist(),ns={},es={})
        elif k=='END INSTANCE':
            require(opened,'instance')
            opened=None
        elif k in ('NSET','ELSET'):
            if current:
                require('INSTANCE' not in attr,'part set')
                p=parts[current]
            else:
                require(assembly and not opened,'assembly set')
                p=instances[name('INSTANCE')]
            store(p,'ns' if k=='NSET' else 'es',name(k),labels(attr,r))
        else:
            p=parts[current]
            key='nodes' if k=='NODE' else 'elements'
            setkey='NSET' if k=='NODE' else 'ELSET'
            for a in r:
                i=int(a[0])
                require(0<i<100000000 and i not in p[key],'duplicate or invalid label')
                if k=='NODE':
                    require(len(a)==4,'3D nodes required')
                    p[key][i]=list(map(float,a[1:]))
                else:
                    typ=attr['TYPE']
                    require(typ in SIDES and len(a)==2+max(map(max,SIDES[typ])),'unsupported '+typ)
                    p[key][i]=[typ,*map(int,a[1:])]
                if setkey in attr:
                    store(p,'ns' if k=='NODE' else 'es',name(setkey),[i])
    require(parts and not (assembly or current or opened),'incomplete input')
    require(not instances or set(parts)=={x['part'] for x in instances.values()},'uninstantiated part')
    return parts,instances


def step_job(path,size,out):
    import gmsh as g
    g.initialize([],readConfigFiles=False)
    try:
        g.option.setNumber('General.Terminal',0)
        g.option.setNumber('General.NumThreads',1)
        g.option.setString('Geometry.OCCTargetUnit','MM')
        m=g.model
        m.add('part')
        m.occ.importShapes(str(path))
        m.occ.synchronize()
        require(len(m.getEntities(3))==1,'one solid per STEP')
        boundary=m.getEntities(3)
        for dim in [2,1,0]:
            boundary=set(m.getBoundary(list(boundary),combined=False,oriented=False))
            require(boundary==set(m.getEntities(dim)),'extra geometry outside solid')
        span=max(np.array(m.getBoundingBox(-1,-1)[3:])-m.getBoundingBox(-1,-1)[:3])
        require(0<span<1e5 and span/size<=25,'seed smaller than span/25')
        g.option.setNumber('Mesh.MeshSizeMax',size)
        g.option.setNumber('Mesh.MeshSizeMin',size*.5)
        m.mesh.generate(3)
        tags,xyz,_=m.mesh.getNodes()
        require(4<=len(tags)<=6000,'STEP node limit')
        nodes={int(k):v.tolist() for k,v in zip(tags,xyz.reshape(-1,3))}
        types,ids,conn=m.mesh.getElements(3)
        require(list(types)==[4],'linear tetrahedra only')
        elements={int(i):['C3D4',*map(int,c)] for i,c in zip(ids[0],conn[0].reshape(-1,4))}
        ns={}
        faces={}
        for dim,tag in m.getEntities():
            if dim in (1,2):
                key=('EDGE' if dim==1 else 'FACE')+str(tag)
                ns[key]=sorted(map(int,m.mesh.getNodes(dim,tag,True)[0]))
                if dim==2:
                    faces[key]=m.getType(dim,tag)
        out.write_text(json.dumps(dict(nodes=nodes,elements=elements,ns=ns,es={},faces=faces)))
    finally:
        g.finalize()


def step(raw,size):
    require(not re.search(rb'(?i)(EXTERNAL_SOURCE|DOCUMENT_FILE|EXTERNALLY_DEFINED|REFERENCE\s*;)',raw),'external STEP reference')
    with tempfile.TemporaryDirectory() as td:
        src=Path(td)/'shape.step'
        src.write_bytes(raw)
        out=src.with_suffix('.json')
        try:
            r=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),str(src),str(size)],cwd=td,
                         capture_output=True,timeout=40)
        except subprocess.TimeoutExpired:
            raise ValueError('STEP meshing timed out') from None
        require(r.returncode==0,'STEP import failed: one solid; seed >= span/25; 6000 nodes max')
        p=json.loads(out.read_bytes())
    for key in ['nodes','elements']:
        p[key]={int(i):v for i,v in p[key].items()}
    return p


if __name__=='__main__':
    src=Path(sys.argv[1])
    step_job(src,float(sys.argv[2]),src.with_suffix('.json'))
