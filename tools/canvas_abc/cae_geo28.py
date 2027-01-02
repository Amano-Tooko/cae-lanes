# Abaqus/CAE 2022 Python 2.7. Read a disposable part, optionally generate a mesh.
from abaqus import *
from abaqusConstants import *
import __builtin__
import assembly, part, mesh, material, section, step, interaction, load, json, traceback, math


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def distance(a, b):
    return sum([(x-y)**2 for x,y in zip(a,b)])**.5


def sample(edge, a, b):
    length=edge.getSize(printResults=False)
    require(length>1.e-5, 'short edge')
    if abs(distance(a,b)-length)<1.e-6:
        return [a,b]
    pts=[list(edge.getCurvature(parameter=i/24.)['evaluationPoint']) for i in range(25)]
    if distance(pts[0],b)<distance(pts[0],a):
        pts.reverse()
    require(distance(pts[0],a)<1.e-5 and distance(pts[-1],b)<1.e-5, 'curve orientation')
    return [a]+pts[1:-1]+[b]


def ordered(face, edges):
    ids=list(face.getEdges())
    require(ids and len(set(ids))==len(ids), 'invalid face loop')
    if len(ids)==2 and all(edges[i][0]==edges[i][1] for i in ids):
        require(edges[ids[0]][0]!=edges[ids[1]][0],'degenerate closed loops')
        return ids,[False,False]
    ring=[ids.pop(0)]
    reverse=[False]
    first,last=edges[ring[0]]
    while ids:
        choices=[i for i in ids if last in edges[i]]
        require(len(choices)==1, 'single non-branching face loop required')
        i=choices[0]
        ids.remove(i)
        ring.append(i)
        a,b=edges[i]
        reverse.append(last!=a)
        last=b if last==a else a
    require(last==first, 'open face loop')
    return ring,reverse


def inspect_geometry(m,p):
    require(not len(p.elements) and not len(p.nodes), 'existing mesh')
    require(p.space==THREE_D and p.type==DEFORMABLE_BODY, '3D deformable parts only')
    require(not len(p.sectionAssignments) and not len(p.compositeLayups)
            and not len(p.engineeringFeatures.inertias) and not len(p.materialOrientations),
            'existing properties')
    require(len(m.steps)==1 and not m.rootAssembly.instances.keys()
            and not m.materials.keys() and not m.sections.keys() and not m.loads.keys()
            and not m.constraints.keys() and not m.boundaryConditions.keys()
            and not m.interactions.keys() and not m.predefinedFields.keys()
            and not m.rootAssembly.features.keys() and not p.sets.keys()
            and not p.surfaces.keys() and not p.referencePoints.keys(), 'clean geometry required')
    require(1<=len(p.edges)<=180 and 1<=len(p.vertices)<=100 and len(p.cells)<=1, 'bounds')
    kind='solid' if len(p.cells) else 'shell' if len(p.faces) else 'wire'
    if kind=='solid':
        require(len(p.cells[0].getFaces())==len(p.faces), 'mixed regions')
    points=[list(v.pointOn[0]) for v in p.vertices]
    edges=[]
    samples=[]
    wires=[]
    for e in p.edges:
        ends=list(e.getVertices())
        require(1<=len(ends)<=2 and len(e.getFaces()) in
                dict(solid=(2,),shell=(0,1,2,3),wire=(0,))[kind], 'edge topology')
        ij=[ends[0],ends[-1]]
        edges.append(ij)
        a,b=[points[i] for i in ij]
        samples.append(sample(e,a,b))
        if kind=='shell' and not len(e.getFaces()):
            wires.append(e.index)
        require(len(e.getFaces()) or len(samples[-1])==2,'straight beams only')
    require(set(i for e in edges for i in e)==set(range(len(points))), 'loose vertices')
    faces=[]
    for f in p.faces:
        ring,reverse=ordered(f,edges)
        if len(ring)==2 and all(edges[i][0]==edges[i][1] for i in ring):
            # Only translational circular bands. Reject holes and offset/twisted loops.
            a,b=[samples[i] for i in ring]
            require(len(a)==len(b)==25,'closed edge sampling')
            if distance(a[1],b[1])>distance(a[1],b[-2]):b=list(reversed(b))
            shift=[x-y for x,y in zip(a[0],b[0])]
            require(all(distance([x-y for x,y in zip(u,v)],shift)<1.e-5 for u,v in zip(a,b)) and
                    all(abs(__builtin__.sum([(x-y)*z for x,y,z in zip(u,a[0],shift)]))<1.e-4 for u in a),
                    'unsupported double loop')
        center=f.getCentroid()[0]
        seq=p.faces[f.index:f.index+1]
        match=seq.getClosest(coordinates=(center,),searchTolerance=1.e6)
        require(0 in match and match[0][0].index==f.index,'ambiguous face center')
        center=match[0][1]
        faces.append(dict(edges=ring,reverse=reverse,center=list(center),
                          normal=list(f.getNormal(point=center)),area=f.getSize(printResults=False)))
    return dict(dict(wires=wires) if wires else {},kind=kind,points=points,edges=edges,samples=samples,faces=faces,
                counts=[len(p.nodes),len(p.elements)])


def native_mesh(p,g,s):
    k=g['kind']
    quad=s.get('quad',False)
    require(type(quad)==bool and (not quad or k=='shell'),'shell meshing mode')
    require(set(s)-set(['quad'])==set(['size','local']) and type(s['local'])==list, 'invalid seeds')
    size=float(s['size'])
    require(.001<=size<=1.e5,'global size')
    if k=='shell':
        regions=p.faces
        p.setMeshControls(regions=regions[:],elemShape=QUAD_DOMINATED if quad else TRI,technique=FREE)
        types=(mesh.ElemType(elemCode=S4R),mesh.ElemType(elemCode=S3))
    elif k=='wire':
        regions=p.edges
        types=(mesh.ElemType(elemCode=B31),)
    else:
        regions=p.cells
        p.setMeshControls(regions=regions[:],elemShape=TET,technique=FREE)
        types=(mesh.ElemType(elemCode=C3D4),)
    p.setElementType(regions=(regions[:],),elemTypes=types)
    for i in g.get('wires',[]):
        p.setElementType(regions=(p.edges[i:i+1],),elemTypes=(mesh.ElemType(elemCode=B31),))
    p.deleteSeeds(regions=p.edges[:])
    p.seedPart(size=size,deviationFactor=.1,minSizeFactor=.2)
    used=set()
    for item in s['local']:
        require(set(item)==set(['edge','size']),'seed schema')
        index=item['edge']
        h=float(item['size'])
        require(type(index)==int and 0<=index<len(p.edges) and index not in used
                and .001<=h<size,'invalid local edge')
        used.add(index)
        p.seedEdgeBySize(edges=p.edges[index:index+1],size=h,deviationFactor=.1,
                         minSizeFactor=.2,constraint=FINER)
    p.generateMesh()
    require(0<len(p.nodes)<=20000 and 0<len(p.elements)<=40000,'empty or oversized mesh')
    code=dict(shell='S3',wire='B31',solid='C3D4')[k]
    require(all(str(e.type)==code or (quad and str(e.type)=='S4R') or (g.get('wires') and str(e.type)=='B31')
                for e in p.elements),'element type')
    def nodes(obj):
        return sorted(set(n.label for n in obj.getNodes()))
    mapping=dict(point=[nodes(v) for v in p.vertices],edge=[nodes(e) for e in p.edges],
                 face=[nodes(f) for f in p.faces],body=[nodes(c) for c in p.cells])
    domain=dict(solid='body',wire='edge',shell='face')[k]
    elements=[[e.label]+[n.label for n in e.getNodes()] for e in p.elements]
    ids=[sorted([e.label for e in r.getElements()]) for r in regions]
    wire_ids=g.get('wires',[])
    for i in wire_ids:
        ids.append(sorted([e.label for e in p.edges[i].getElements() if str(e.type)=='B31']))
    require(all(ids) and sorted(i for a in ids for i in a)==sorted(e[0] for e in elements),'incomplete assignment')
    byid=dict((e[0],e[1:]) for e in elements)
    for cells,labels in zip(ids,mapping[domain]+[mapping['edge'][i] for i in wire_ids]):
        require(set(i for j in cells for i in byid[j])==set(labels),'region node mismatch')
    for (a,b),labels in zip(g['edges'],mapping['edge']):
        require(len(labels)>=2 and set(mapping['point'][a]+mapping['point'][b])<=set(labels),
                'edge node mismatch')
    return dict(dict(wires=wire_ids) if wire_ids else {},nodes=[[n.label]+list(n.coordinates) for n in p.nodes],elements=elements,
                mapping=mapping,regions=ids)


def run():
    req=json.load(open('settings.json'))
    require(req['format'] in ('cae','stp'),'format')
    if req['format']=='cae':
        db=openMdb(pathName='source.cae')
        require(len(db.models)==1, 'one model only')
        m=db.models.values()[0]
        require(len(m.parts)==1, 'one part only')
        p=m.parts.values()[0]
    else:
        Mdb()
        m=mdb.models.values()[0]
        shape=mdb.openStep(fileName='source.stp',scaleFromFile=ON)
        p=m.PartFromGeometryFile(name='Imported',geometryFile=shape,combine=False,
                                 dimensionality=THREE_D,type=DEFORMABLE_BODY)
    geometry=inspect_geometry(m,p)
    with open('geometry.json','w') as fp:
        json.dump(geometry,fp,allow_nan=False)
    if 'settings' in req:
        if 'geometry' in req:
            require(geometry==req['geometry'],'topology drift')
        orientations=req['settings'].pop('orientations',[])
        result=native_mesh(p,geometry,req['settings'])
        with open('mesh.json','w') as fp:
            json.dump(result,fp,allow_nan=False)


    if req.get('settings') and orientations:
        import job
        db=mdb
        m.Material(name='Probe').Elastic(table=((10000.,0.3),))
        m.HomogeneousShellSection(name='Measure',material='Probe',thickness=1.)
        p.SectionAssignment(region=p.Set(name='All',faces=p.faces[:]),sectionName='Measure')
        def seq(items,ix):
            s=items[ix[0]:ix[0]+1]
            for z in ix[1:]:s=s+items[z:z+1]
            return s
        for j,r in enumerate(orientations):
            ns=p.Surface(name='Normals%d'%j,side1Faces=seq(p.faces,r['faces']))
            es=p.Set(name='Axis%d'%j,edges=seq(p.edges,r['edges']))
            fs=p.Set(name='Patch%d'%j,faces=seq(p.faces,r['faces']))
            p.MaterialOrientation(region=fs,orientationType=DISCRETE,localCsys=None,additionalRotationType=ROTATION_NONE,angle=0.0,additionalRotationField='',axis=AXIS_3,stackDirection=STACK_3,normalAxisDefinition=SURFACE,normalAxisRegion=ns,normalAxisDirection=AXIS_3,flipNormalDirection=r['flip'],primaryAxisDefinition=EDGE,primaryAxisRegion=es,primaryAxisDirection=AXIS_1,flipPrimaryDirection=r['reverse'])
        m.rootAssembly.Instance(name='Test',part=p,dependent=ON)
        m.StaticStep(name='Prep',previous='Initial')
        db.Job(name='FrameProbe',model=m.name).writeInput(consistencyChecking=OFF)

try:
    run()
except:
    with open('error.txt','w') as log:
        traceback.print_exc(file=log)
    raise
