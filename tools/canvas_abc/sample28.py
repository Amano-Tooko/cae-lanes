# Abaqus/CAE 2022 Python 2.7. Run inside a NEW empty folder only.
from abaqus import *
from abaqusConstants import *
import part, sketch, assembly, mesh, material, section, step, os


def fresh(name):
    Mdb()
    model = mdb.models.values()[0]
    obj = model.Part(name=name, dimensionality=THREE_D, type=DEFORMABLE_BODY)
    return model, obj


def finish(m, p, name, exchange=False):
    assert not (len(p.nodes) or len(p.elements) or len(m.materials) or len(m.sections))
    assert len(m.steps) == 1 and not len(m.rootAssembly.instances)
    f = name + ('.stp' if exchange else '.cae')
    assert not os.path.exists(f)
    if exchange:
        p.writeStepFile(fileName=f)
    else:
        mdb.saveAs(pathName=f)
    mdb.close()


def panel(name, corners, divide_y):
    m,p=fresh(name)
    s=m.ConstrainedSketch(name='Sheet',sheetSize=200.)
    for a,b in zip(corners,corners[1:]+corners[:1]):
        s.Line(point1=a,point2=b)
    p.BaseShell(sketch=s)
    for y in divide_y:
        plane=p.DatumPlaneByPrincipalPlane(principalPlane=XZPLANE,offset=y)
        p.PartitionFaceByDatumPlane(datumPlane=p.datums[plane.id],faces=p.faces[:])
    finish(m,p,name)


def wire(name, points):
    m,p=fresh(name)
    p.WirePolyLine(points=tuple(zip(points,points[1:])),mergeType=IMPRINT,meshable=ON)
    finish(m,p,name)


def cylinder(name):
    m,p=fresh(name)
    s=m.ConstrainedSketch(name='Wall',sheetSize=200.)
    s.CircleByCenterPerimeter(center=(0.,0.),point1=(18.,0.))
    p.BaseShellExtrude(sketch=s,depth=40.)
    plane=p.DatumPlaneByPrincipalPlane(principalPlane=XZPLANE,offset=0.)
    p.PartitionFaceByDatumPlane(datumPlane=p.datums[plane.id],faces=p.faces[:])
    finish(m,p,name)


def prism(name):
    m,p=fresh(name)
    s=m.ConstrainedSketch(name='Solid',sheetSize=200.)
    q=[(0.,0.),(30.,0.),(10.,20.)]
    for a,b in zip(q,q[1:]+q[:1]):
        s.Line(point1=a,point2=b)
    p.BaseSolidExtrude(sketch=s,depth=12.)
    finish(m,p,name,True)


panel('Panel',[(0.,0.),(60.,0.),(60.,30.),(0.,30.)],[15.])
wire('Rail',[(0.,0.,0.),(60.,0.,0.)])
cylinder('Tank')
prism('Kite')
panel('Vane',[(0.,0.),(44.,0.),(34.,25.),(0.,25.)],[7.,16.])
wire('Dogleg',[(0.,0.,0.),(16.,0.,0.),(19.,13.,0.),(38.,13.,0.)])

wire('Post',[(0.,0.,0.),(0.,0.,40.)])

# One shared vertex between a wire and shell. Preprocessing fixture only.
m,p=fresh('Fin')
s=m.ConstrainedSketch(name='Face',sheetSize=120.)
s.rectangle(point1=(0.,0.),point2=(20.,10.))
p.BaseShell(sketch=s)
p.WirePolyLine(points=(((0.,0.,0.),(0.,0.,17.)),),mergeType=IMPRINT,meshable=ON)
finish(m,p,'Fin')

m,p=fresh('Band')
s=m.ConstrainedSketch(name='Band',sheetSize=120.)
s.CircleByCenterPerimeter(center=(0.,0.),point1=(10.,0.))
p.BaseShellExtrude(sketch=s,depth=30.)
finish(m,p,'Band')
