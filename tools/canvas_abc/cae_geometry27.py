# Fixed Abaqus/CAE 2022 Python 2.7 worker. Never executes submitted code or a job.
from abaqus import *
from abaqusConstants import *
import mesh, material, section, part, assembly, step, interaction, load, job, json, traceback


def ensure(ok, reason):
    if not ok:
        raise ValueError(reason)


def inspect_part(m, p):
    ensure(not len(p.elements) and not len(p.nodes), 'existing mesh')
    ensure(not len(p.sectionAssignments) and not len(p.compositeLayups)
           and not len(p.engineeringFeatures.inertias) and not len(p.materialOrientations),
           'existing properties')
    ensure(len(m.parts)==1 and len(m.steps)==1 and not m.rootAssembly.instances.keys()
           and not m.materials.keys() and not m.sections.keys() and not m.loads.keys()
           and not m.constraints.keys() and not m.boundaryConditions.keys()
           and not m.interactions.keys() and not m.predefinedFields.keys()
           and not m.rootAssembly.features.keys() and not p.sets.keys() and not p.surfaces.keys(), 'expected a single clean part')
    ensure(1<=len(p.edges)<=180 and len(p.vertices)<=100 and len(p.cells)<=1, 'geometry bounds')
    kind='solid' if len(p.cells) else 'shell' if len(p.faces) else 'wire'
    if kind=='solid':
        ensure(len(p.cells[0].getFaces())==len(p.faces), 'mixed regions')
    else:
        ensure(len(p.faces)==1 if kind=='shell' else len(p.edges)==1, 'single region required')
    points=[list(v.pointOn[0]) for v in p.vertices]
    edges=[]
    for e in p.edges:
        ends=list(e.getVertices())
        ensure(len(ends)==2 and len(e.getFaces())==dict(solid=2,shell=1,wire=0)[kind], 'edge topology')
        a,b=[points[i] for i in ends]
        span=sum([(x-y)**2 for x,y in zip(a,b)])**.5
        ensure(span>1.e-5 and abs(span-e.getSize(printResults=False))<1.e-6, 'straight edges only')
        edges.append(ends)
    faces=[]
    for f in p.faces:
        ensure(len(f.getVertices())>=3 and len(f.getEdges())==len(f.getVertices()),'invalid loop')
        ring=[]
        ids=list(f.getEdges())
        ring.extend(edges[ids.pop(0)])
        while ids:
            choices=[i for i in ids if ring[-1] in edges[i]]
            ensure(len(choices)==1,'one closed loop required')
            i=choices[0]
            ids.remove(i)
            ring.append(int(edges[i][0]+edges[i][1]-ring[-1]))
        ensure(ring.pop()==ring[0] and len(set(ring))==len(ring),'open loop')
        faces.append(dict(loop=ring,normal=list(f.getNormal()),area=f.getSize(printResults=False)))
    return dict(kind=kind,points=points,edges=edges,faces=faces,counts=[len(p.nodes),len(p.elements)])


def run():
    req=json.load(open('settings.json'))
    if req['format']=='cae':
        db=openMdb(pathName='source.cae')
        ensure(len(db.models)==1,'one model only')
        m=db.models.values()[0]
        ensure(len(m.parts)==1,'one part only')
        p=m.parts.values()[0]
    else:
        Mdb()
        db=mdb
        m=db.models.values()[0]
        g=db.openStep(fileName='source.stp',scaleFromFile=ON)
        p=m.PartFromGeometryFile(name='Imported',geometryFile=g,combine=False,
                                 dimensionality=THREE_D,type=DEFORMABLE_BODY)
    geom=inspect_part(m,p)
    json.dump(geom,open('geometry.json','w'),allow_nan=False)
    if 'settings' not in req:
        return
    ensure(geom==req['geometry'],'source topology changed')
    s=req['settings']
    kind=geom['kind']
    code=str(s['element'])
    mat=m.Material(name=str(s['material']))
    mat.Elastic(table=((float(s['E']),float(s['nu'])),))
    mat.Density(table=((float(s['density'])*1.e-12,),))
    if kind=='wire':
        m.CircularProfile(name='Profile',r=float(s['radius']))
        m.BeamSection(name='Section',integration=DURING_ANALYSIS,profile='Profile',
                      material=mat.name,poissonRatio=0.)
        cells=p.edges[:]
        reg=p.Set(name='Domain',edges=cells)
        p.assignBeamSectionOrientation(region=reg,method=N1_COSINES,n1=tuple(s['axis']))
        types=(mesh.ElemType(elemCode=B31),)
    elif kind=='shell':
        m.HomogeneousShellSection(name='Section',material=mat.name,thickness=float(s['thickness']))
        cells=p.faces[:]
        reg=p.Set(name='Domain',faces=cells)
        p.setMeshControls(regions=cells,elemShape=TRI if code=='S3' else QUAD,
                          technique=FREE if code=='S3' else STRUCTURED)
        types=(mesh.ElemType(elemCode=S4R),mesh.ElemType(elemCode=S3))
    else:
        m.HomogeneousSolidSection(name='Section',material=mat.name)
        cells=p.cells[:]
        reg=p.Set(name='Domain',cells=cells)
        p.setMeshControls(regions=cells,elemShape=TET,technique=FREE)
        types=(mesh.ElemType(elemCode=C3D4),)
    p.SectionAssignment(region=reg,sectionName='Section')
    p.setElementType(regions=(cells,),elemTypes=types)
    p.deleteSeeds(regions=p.edges[:])
    p.seedPart(size=float(s['size']),deviationFactor=.1,minSizeFactor=.2)
    p.generateMesh()
    ensure(0<len(p.nodes)<=20000 and 0<len(p.elements)<=40000,'empty or oversized mesh')
    ensure(all(str(e.type)==code for e in p.elements),'unexpected element type')
    def members(item):
        return sorted(set(n.label for n in item.getNodes()))
    mapping=dict(point=[members(v) for v in p.vertices],edge=[members(e) for e in p.edges],
                 face=[members(f) for f in p.faces],body=[members(c) for c in p.cells])
    nodes=[[n.label]+list(n.coordinates) for n in p.nodes]
    elems=[[e.label]+[n.label for n in e.getNodes()] for e in p.elements]
    a=m.rootAssembly
    a.Instance(name='Instance1',part=p,dependent=ON)
    a.regenerate()
    db.Job(name='Mesh',model=m.name).writeInput(consistencyChecking=ON)
    db.saveAs(pathName='Mesh.cae')
    json.dump(dict(nodes=nodes,elements=elems,mapping=mapping),open('mesh.json','w'),allow_nan=False)


try:
    run()
except:
    with open('error.txt','w') as log:
        traceback.print_exc(file=log)
    raise

