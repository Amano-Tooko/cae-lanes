# Abaqus/CAE 2022, Python 2.7. Fixed local files in an exclusive workspace.
from abaqus import *
from abaqusConstants import *
import assembly, part, mesh, material, section, step, interaction, load, json, traceback, math


def expect(ok, text):
    if not ok:
        raise ValueError(text)


def shape(p):
    expect(p.space==THREE_D and p.type==DEFORMABLE_BODY and
           not len(p.nodes) and not len(p.elements) and not len(p.cells),
           'unmeshed shell or wire part required')
    expect(0<len(p.vertices)<=100 and 0<len(p.edges)<=180, 'part size')
    return dict(points=[list(v.pointOn[0]) for v in p.vertices],
                edges=[(sorted(e.getVertices()),e.getSize(printResults=False),
                        list(e.pointOn[0])) for e in p.edges],
                faces=[(sorted(f.getEdges()),f.getSize(printResults=False),
                        list(f.getCentroid()[0])) for f in p.faces])


def match(a,b):
    def close(x,y):
        return all(abs(u-v)<1.e-5 for u,v in zip(x,y))
    def one(f,values):
        indices=[i for i,x in enumerate(values) if f(x)]
        expect(len(indices)==1,'missing or ambiguous feature')
        return indices[0]
    points=[one(lambda q:close(p,q),b['points']) for p in a['points']]
    def regions(key,mapping):
        result=[]
        for ids,size,pt in a[key]:
            mapped=sorted(mapping[i] for i in ids)
            result.append(one(lambda row:row[0]==mapped and
                abs(row[1]-size)<1.e-7*max(1.,size) and close(row[2],pt),b[key]))
        return result
    edges=regions('edges',points)
    faces=regions('faces',edges)
    mappings=dict(points=points,edges=edges,faces=faces)
    for k,v in mappings.items():
        expect(sorted(v)==list(range(len(b[k]))),'topology changed')
    return mappings


def run():
    db=openMdb(pathName='input.cae')
    expect(len(db.models)==1,'one model required')
    model=db.models.values()[0]
    expect(1<=len(model.parts)<=16,'part count')
    a=model.rootAssembly
    suppressed=[k for k in a.instances.keys() if a.features[k].isSuppressed()]
    if suppressed:
        a.resumeFeatures(featureNames=tuple(suppressed))
    model.rootAssembly.regenerate()
    poses=[]
    for instance in model.rootAssembly.instances.values():
        part=model.parts[instance.partName]
        try:
            center,axis,angle=instance.getRotation()
        except Exception:
            # Identity is only accepted after independent position checks.
            axis,angle=(0,0,1),0
        def landmarks(obj):
            return ([list(v.pointOn[0]) for v in obj.vertices]+
                    [list(e.pointOn[0]) for e in obj.edges]+
                    [list(f.getCentroid()[0]) for f in obj.faces])
        poses.append(dict(suppressed=instance.name in suppressed,part=model.parts.keys().index(instance.partName),
                          axis=list(axis),angle=angle,local=landmarks(part),
                          world=landmarks(instance)))
    originals=[]
    for i,p in enumerate(model.parts.values()):
        originals.append(shape(p))
        p.writeAcisFile(fileName='part%d.sat'%i)
    db.close()
    proof=[]
    for i,original in enumerate(originals):
        Mdb()
        a=mdb.openAcis('part%d.sat'%i,scaleFromFile=OFF)
        m=mdb.models.values()[0]
        p=m.PartFromGeometryFile(name='Geometry',geometryFile=a,combine=True,
                                 dimensionality=THREE_D,type=DEFORMABLE_BODY)
        proof.append(match(original,shape(p)))
        mdb.saveAs(pathName='Part%d.cae'%(i+1))
        mdb.close()
    with open('positions.json','w') as f:
        json.dump(poses,f,allow_nan=False)
    with open('mapping.json','w') as f:
        json.dump(proof,f,allow_nan=False)


try:
    run()
except:
    with open('error.txt','w') as f:
        traceback.print_exc(file=f)
    raise
