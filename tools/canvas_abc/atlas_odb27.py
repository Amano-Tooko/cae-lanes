"""Abaqus 2022 native journal. Read only, bounded blocks, no concatenated JSON object."""
from odbAccess import openOdb
import os
import json
import re

# Separate read-only export, never selected by the existing solver launcher.
with open("request27.json","rb") as src:
    cfg=json.loads(src.read(4096))
review=cfg.get('review') is True
steps=['REVIEW1','REVIEW2'] if review else ['GRAV1','GRAV2']
if review and (cfg['synthetic'] or cfg['strain'] or not 0<cfg['controls']<=128):raise ValueError('profile')
vertex=cfg.pop('vertex',False)
if set(cfg)!=(set(["strain","rows","synthetic","review","controls"]) if review else set(["strain","rows","synthetic"])) or type(cfg["strain"])!=bool or type(cfg["synthetic"])!=bool or not 0<cfg["rows"]<=1100000:
    raise ValueError("read budget")
if os.path.exists('odb.json') or os.path.exists('atlas.partial'):
    raise ValueError('fresh extraction directory required')
db=openOdb('axial.odb',readOnly=True)
try:
    if list(db.steps.keys())!=steps+['MODES']:
        raise ValueError('steps')
    mesh={}
    lookup={}
    for inst in db.rootAssembly.instances.values():
        if not len(inst.elements):continue
        name=str(inst.name)
        zones={}
        for k in inst.elementSets.keys():
            if not re.match(r'^R[0-9]+$',k):continue
            ids=[]
            for e in inst.elementSets[k].elements:
                if (name,e.label) in lookup:raise ValueError('overlap')
                lookup[name,e.label]=str(k)
                ids.append(e.label)
            zones[str(k)]=ids
        if set(e.label for e in inst.elements)!=set(i for n,i in lookup if n==name):
            raise ValueError('missing region')
        mesh[name]=dict(nodes=[[n.label]+list(map(float,n.coordinates)) for n in inst.nodes],
                        cells=[[e.label]+list(map(int,e.connectivity)) for e in inst.elements],zones=zones)
    count=[0]
    with open('atlas.partial','wb') as dest:
        def emit(row):
            dest.write(json.dumps(row,allow_nan=False,separators=(',',':'))+'\n')
            if dest.tell()>192000000:raise ValueError('field size')
        expected="Abaqus/Scripting Interface 2022" if cfg["synthetic"] else "Abaqus/Standard 2022"
        if str(db.jobData.version)!=expected:raise ValueError("version")
        emit(['A27' ,str(db.jobData.version),mesh])
        def field(frame,step,k):
            buckets={}
            for v in frame.fieldOutputs[k].values:
                name=str(v.instance.name) if v.instance else ''
                if k in ('S','E'):
                    p=v.sectionPoint
                    key=(step,k,name,lookup[name,v.elementLabel],p.number)
                    row=[name,v.elementLabel,v.integrationPoint,p.number,str(p.description),list(map(float,v.data))]
                else:
                    if name not in mesh:continue
                    key=(step,k,name,'',0)
                    row=[name,v.nodeLabel,list(map(float,v.data))]
                count[0]+=1
                if count[0]>cfg['rows']:raise ValueError('field limit')
                if key not in buckets and len(buckets)>=1024:raise ValueError('groups')
                buf=buckets.setdefault(key,[])
                buf.append(row)
                if len(buf)==64:
                    emit([key,buf])
                    del buf[:]
            for key,buf in buckets.items():
                if buf:emit([key,buf])
        controls=[]
        for i,name in enumerate(steps):
            f=db.steps[name].frames[-1]
            if review:
                refs={}
                for k in ('U','UR'):
                    refs[k]=[[v.nodeLabel,list(map(float,v.data))] for v in f.fieldOutputs[k].values if not v.instance or v.instance.name not in mesh]
                    if len(refs[k])!=cfg['controls']:raise ValueError('control count')
                if vertex:
                    refs['rotation']=[[str(v.instance.name),v.nodeLabel,list(map(float,v.data))] for v in f.fieldOutputs['UR'].values if v.instance and v.instance.name in mesh]
                controls.append(refs)
            emit(['static',name,float(f.frameValue),f.incrementNumber])
            for k in (('U','RF','RM','S','E') if cfg['strain'] else ('U','RF','RM','S')):field(f,i,k)
        for f in db.steps['MODES'].frames:
            if f.mode<=0:continue
            emit(['mode',f.mode,float(f.frequency)])
            field(f,'M'+str(f.mode),'U')
        if count[0]!=cfg["rows"]:raise ValueError("incomplete")
        emit(['end' ,count[0]])
    if review:
        with open('controls.json','wb') as dst:json.dump(controls,dst,allow_nan=False)
    os.rename('atlas.partial','odb.json')
finally:
    db.close()
