"""Trusted fixed readout, invoked by Abaqus Python inside one job directory."""
import json
from odbAccess import openOdb

db = openOdb(path='axial.odb', readOnly=True)
try:
    step, = list(db.steps.keys())
    frame = db.steps[step].frames[-1]
    instance, = list(db.rootAssembly.instances.values())
    result = dict(step=step, time=float(frame.frameValue), version=str(db.jobData.version),
                  nodes=[[n.label]+[float(x) for x in n.coordinates] for n in instance.nodes],
                  elements=len(instance.elements))
    for key in ('U','RF'):
        result[key] = [[v.nodeLabel]+[float(x) for x in v.data] for v in frame.fieldOutputs[key].values]
    with open('odb.json','w') as f:
        json.dump(result, f, allow_nan=False)
finally:
    db.close()
