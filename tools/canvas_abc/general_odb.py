from odbAccess import openOdb
import json
import struct
import os
series=json.load(open('series.json')) if os.path.isfile('series.json') else None
db=openOdb('axial.odb',readOnly=True)
order=json.load(open('order.json'))
results=[]
modes=[]
for k,name in enumerate(db.steps.keys()):
    if series:
        assert name.upper()==series['steps'][k] and len(db.steps)==3
    if series and k==2:
        for f in db.steps[name].frames:
            if f.mode<=0:continue
            modes.append([f.mode,float(f.frequency)])
            u=dict(((v.instance.name,v.nodeLabel),v.data) for v in f.fieldOutputs['U'].values if v.instance is not None)
            with open('u%d.bin'%(1+f.mode),'wb') as w:
                for instance,labels in order:
                    for n in labels:w.write(struct.pack('<fff',*u[str(instance),n]))
        continue
    f=db.steps[name].frames[-1]
    u=dict(((v.instance.name,v.nodeLabel),v.data) for v in f.fieldOutputs['U'].values if v.instance is not None)
    r=[sum(float(v.data[i]) for v in f.fieldOutputs['RF'].values) for i in range(3)]
    with open('u%d.bin'%k,'wb') as w:
        for instance,labels in order:
            for n in labels:
                w.write(struct.pack('<fff',*u[str(instance),n]))
    result=dict(name=name,time=f.frameValue,rf=r)
    if series:
        result['tip']=list(map(float,f.fieldOutputs['U'].getSubset(region=db.rootAssembly.nodeSets[str(series['rp'])]).values[0].data))
    if 'UR' in f.fieldOutputs.keys():
        result['rotationMax']=[max([abs(float(v.data[i])) for v in f.fieldOutputs['UR'].values]+[0.]) for i in range(3)]
        result['reactionMoment']=[sum(float(v.data[i]) for v in f.fieldOutputs['RM'].values) for i in range(3)]
        from collections import defaultdict
        nodal=defaultdict(lambda:[0.,0.,0.])
        for v in f.fieldOutputs['RF'].values:
            xyz=(v.instance.getNodeFromLabel(v.nodeLabel) if v.instance is not None else next(x for x in db.rootAssembly.nodes if x.label==v.nodeLabel)).coordinates
            for i in range(3):
                j,l=(i+1)%3,(i+2)%3
                nodal[v.instance.name if v.instance is not None else 'ASSEMBLY'][i]+=float(xyz[j])*v.data[l]-float(xyz[l])*v.data[j]
        result['momentsByInstance']={}
        for v in f.fieldOutputs['RM'].values:
            sums=result['momentsByInstance'].setdefault(v.instance.name if v.instance is not None else 'ASSEMBLY',[0.,0.,0.])
            for i in range(3):sums[i]+=float(v.data[i])
        result['originMoment']=[result['reactionMoment'][i]+sum(x[i] for x in nodal.values()) for i in range(3)]
    results.append(result)
json.dump(dict(version=str(db.jobData.version),results=results,modal=modes),open('odb.json','w'))
db.close()
