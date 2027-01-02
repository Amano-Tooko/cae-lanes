"""Abaqus 2022 Python. Only read a finished ODB in the new job directory."""
import json
import struct
from odbAccess import openOdb
from abaqusConstants import INTEGRATION_POINT, TIME, MODAL, MISES

order = json.load(open('order.json'))
db = openOdb('axial.odb', readOnly=True)
results, modes, warnings = [], [], {}
root = db.rootAssembly

def check(flag):
    if not flag:
        raise ValueError('incomplete or unsupported output')

def vectors(frame, index):
    field = frame.fieldOutputs['U']
    u = {}
    for block in field.bulkDataBlocks:
        if block.instance is None: continue
        for label, row in zip(block.nodeLabels, block.data):
            u[block.instance.name, int(label)] = row
    with open('u%d.bin' % index, 'wb') as out:
        for instance, labels in order:
            for label in labels:
                out.write(struct.pack('<fff', *u[str(instance), label]))

def stress(frame, index):
    # Envelope over *reported* section points, never extrapolate to a node.
    scalar = frame.fieldOutputs['S'].getSubset(position=INTEGRATION_POINT).getScalarField(invariant=MISES)
    cells = {}
    high = -1
    for b in scalar.bulkDataBlocks:
        who = b.instance.name
        pt = b.sectionPoint
        check(len(b.elementLabels)==len(b.data)==len(b.integrationPoints))
        for n, ip, value in zip(b.elementLabels,b.integrationPoints,b.data.flatten()):
            x = float(value)
            check(0 <= x < 1.e30)
            key = (who,int(n))
            if key not in cells or cells[key]<x: cells[key]=x
            if x>high:
                high=x
                peak=dict(instance=who,element=int(n),ip=int(ip),value=x,
                          section=int(pt.number) if pt else None,
                          description=str(pt.description) if pt else '')
    check(high>=0)
    with open('s%d.json'%index,'w') as out:
        json.dump([[a,b,x] for (a,b),x in sorted(cells.items())],out,allow_nan=False)
    return peak

try:
    for key, region in root.elementSets.items():
        if not key.upper().startswith('WARN'):continue
        check(len(region.instanceNames)==len(region.elements))
        warnings[key.upper()]=[[inst,int(e.label)] for inst,row in zip(region.instanceNames,region.elements) for e in row]
    for name in db.steps.keys():
        step=db.steps[name]
        if step.domain==MODAL:
            for f in step.frames:
                if f.mode<=0:continue
                check(f.mode==len(modes)+1)
                vectors(f,len(results)+len(modes))
                modes.append(float(f.frequency))
            continue
        f=step.frames[-1]
        check(step.domain==TIME and f.incrementNumber and abs(f.frameValue-step.timePeriod)<1.e-7)
        vectors(f,len(results))
        rf=[0.,0.,0.]
        for v in f.fieldOutputs['RF'].values:
            for i,x in enumerate(v.data):rf[i]+=float(x)
        results.append(dict(name=name,time=f.frameValue,frame=int(f.frameId),rf=rf,stress=stress(f,len(results))))
    with open('odb.json','w') as out:
        json.dump(dict(version=str(db.jobData.version),steps=list(db.steps.keys()),results=results,
                       modes=modes,warnSets=warnings),out,allow_nan=False)
finally:
    db.close()
