# Abaqus/CAE 2022, geometry and input only. Caller supplies a new, isolated cwd.
from abaqus import *
from abaqusConstants import *
import json
import numpy as np


def wires(model):
    choices=[]
    for name,p in model.parts.items():
        tags=[x for x in p.elements if str(x.type)=='B31']
        if not tags:continue
        coords=np.array([[n.coordinates for n in x.getNodes()] for x in tags])
        for edge in p.edges:
            if len(edge.getVertices())!=2:continue
            a,b=[np.array(p.vertices[i].pointOn[0]) for i in edge.getVertices()]
            v=b-a
            length=edge.getSize(printResults=False)
            if length<.001 or abs(np.linalg.norm(v)-length)>.0005:continue
            t=np.dot(coords-a,v)/np.dot(v,v)
            d=np.linalg.norm(coords-a-t[:,:,None]*v,axis=2)
            hits=np.where((d.max(1)<.001)&(t.min(1)>-.00001)&(t.max(1)<1.00001))[0]
            if len(hits)<2:continue
            lines=coords[hits]
            if abs(np.linalg.norm(lines[:,0]-lines[:,1],axis=1).sum()-length)>.001:continue
            choices.append(dict(part=name,index=int(edge.index),ids=[int(tags[i].label) for i in hits],
                                ends=[list(a),list(b)],length=length,faces=len(edge.getFaces())))
    return choices


def refine():
    db=openMdb(pathName='origin.cae')
    model,=db.models.values()
    dump('before.json',[r for r,obj in fields(model)])
    pick=json.load(open('pick.json'))
    if pick not in wires(model):raise ValueError('stale edge')
    part=model.parts[str(pick['part'])]
    i=pick['index']
    part.deleteMesh()
    part.seedEdgeByNumber(edges=part.edges[i:i+1],number=len(pick['ids'])*2,constraint=FIXED)
    part.generateMesh()
    for rule in json.load(open('regions.json')):
        if rule['part']!=part.name.upper():continue
        k,=[s for s in part.sets.keys() if s.upper()==rule['group']]
        chosen=part.nodes.getByBoundingSphere(tuple(rule['center']),rule['radius'])
        if len(chosen)==0:raise ValueError('empty group')
        part.Set(name=k,nodes=chosen)
    model.rootAssembly.regenerate()
    chosen,=[w for w in wires(model) if w['part']==pick['part'] and w['ends']==pick['ends']]
    if len(chosen['ids'])!=2*len(pick['ids']):raise ValueError('seed ignored')
    dump('after.json',[r for r,obj in fields(model)])
    db.Job(name='Local',model=model.name).writeInput(consistencyChecking=ON)
    db.saveAs(pathName='Local.cae')
    json.dump(chosen,open('refined.json','w'))


if __import__('os').path.isfile('pick.json'):
    refine()
else:
    db=openMdb(pathName='origin.cae')
    m,=db.models.values()
    json.dump(wires(m),open('catalog.json','w'))
