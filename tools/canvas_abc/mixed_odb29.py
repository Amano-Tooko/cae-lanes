"""Abaqus Python 2.7: bounded read-only mixed-study extraction."""
from odbAccess import openOdb
import json
db=openOdb('axial.odb',readOnly=True)
try:
    root=db.rootAssembly
    names=list(db.steps.keys())
    assert names in (['GRAV1','GRAV2','MODES'],['STATIC1','STATIC2','MODES'])
    mesh={}
    for inst in root.instances.values():
        if len(inst.elements):
            mesh[str(inst.name)]=dict(nodes=[[n.label]+list(map(float,n.coordinates)) for n in inst.nodes],
                cells=[[e.label]+list(map(int,e.connectivity)) for e in inst.elements])
    def nodal(frame,k):
        return [[str(v.instance.name),v.nodeLabel,list(map(float,v.data))]
                for v in frame.fieldOutputs[k].values if v.instance and v.instance.name in mesh]
    rows=[]
    for name in names[:2]:
        f=db.steps[name].frames[-1]
        rec=dict(step=str(name),time=float(f.frameValue),increment=f.incrementNumber,
                 fields={k:nodal(f,k) for k in ('U','RF','RM')})
        for k in ('S','E'):
            rec[k]=[]
            for v in f.fieldOutputs[k].values:
                p=v.sectionPoint
                rec[k].append([str(v.instance.name),v.elementLabel,v.integrationPoint,
                              p.number if p else 0,str(p.description) if p else '',list(map(float,v.data))])
        rows.append(rec)
    modes=[[f.mode,float(f.frequency),nodal(f,'U')] for f in db.steps['MODES'].frames if f.mode>0]
    payload=json.dumps(dict(version=str(db.jobData.version),mesh=mesh,steps=rows,modes=modes),allow_nan=False)
    with open('odb.json','w') as dest:
        dest.write(payload)
finally:
    db.close()
