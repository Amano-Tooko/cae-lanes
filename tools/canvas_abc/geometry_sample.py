# Abaqus/CAE 2022, synthetic unmeshed inputs, no solver.
from abaqus import *
from abaqusConstants import *
import part, sketch, assembly, mesh, material, section, step, os

def sample(name, kind):
    Mdb()
    m = mdb.models.values()[0]
    p = m.Part(name=name, dimensionality=THREE_D, type=DEFORMABLE_BODY)
    s = m.ConstrainedSketch(name='Drawing', sheetSize=200.)
    if kind=='wire':
        p.WirePolyLine(points=(((0.,0.,0.),(55.,15.,0.)),), mergeType=IMPRINT, meshable=ON)
    else:
        pts = [(0.,0.),(50.,0.),(40.,28.),(0.,28.)] if kind=='shell' else [(0.,0.),(48.,0.),(24.,32.)]
        for a,b in zip(pts,pts[1:]+pts[:1]):
            s.Line(point1=a,point2=b)
        if kind=='shell':
            p.BaseShell(sketch=s)
        else:
            p.BaseSolidExtrude(sketch=s,depth=18.)
    assert len(p.nodes)==len(p.elements)==len(m.materials)==len(m.sections)==0
    if kind=='solid':
        p.writeStepFile(fileName=name+'.stp')
    else:
        mdb.saveAs(pathName=name+'.cae')
    mdb.close()

sample('Sail','shell')
sample('Keel','solid')
sample('Strut','wire')
