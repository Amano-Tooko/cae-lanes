"""Trusted local Abaqus 2022 reader. Never submit an analysis here."""
import json
from odbAccess import openOdb
db=openOdb('axial.odb',readOnly=True)
try:
    assert len(db.steps)==1 and len(db.rootAssembly.instances)==1
    instance=db.rootAssembly.instances.values()[0]
    step=db.steps.values()[0]
    frame=step.frames[-1]
    def field(k):
        out=[]
        for v in frame.fieldOutputs[k].values:
            assert v.instance.name==instance.name
            data=[float(x) for x in v.data]
            if k in ('S','E'):
                p=v.sectionPoint
                out.append([v.elementLabel,v.integrationPoint,p.number,str(p.description),data])
            else:
                out.append([v.nodeLabel,data])
        return out
    result=dict(version=str(db.jobData.version),step=str(step.name),time=float(frame.frameValue),
                instance=str(instance.name),increment=frame.incrementNumber,
                coords=[[v.label]+list(map(float,v.coordinates)) for v in instance.nodes],
                cells=[[e.label]+list(map(int,e.connectivity)) for e in instance.elements],
                fields={k:field(k) for k in ('U','RF','RM','S','E')},
                components={k:list(frame.fieldOutputs[k].componentLabels) for k in ('S','E')})
    payload=json.dumps(result,allow_nan=False)
    with open('odb.json','w') as dest:
        dest.write(payload)
finally:
    db.close()
