# Abaqus Python 2.7, read only
import json
from odbAccess import openOdb
db=openOdb('axial.odb',readOnly=True)
try:
    step,=db.steps.keys()
    frame=db.steps[step].frames[-1]
    data=dict(version=str(db.jobData.version),step=step,time=frame.frameValue)
    for key in ('U','RF'):
        data[key]=[[v.instance.name,v.nodeLabel]+list(map(float,v.data)) for v in frame.fieldOutputs[key].values]
    with open('odb.json','w') as out:
        json.dump(data,out,allow_nan=False)
finally:
    db.close()
