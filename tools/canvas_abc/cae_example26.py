"""Original plate and post. Abaqus/CAE 2022 noGUI in a NEW empty folder. No solve."""
from abaqus import *
from abaqusConstants import *
import mesh, interaction, load, step, job, assembly, part, material, section
import os

if os.path.exists('Bracket.cae'):
    raise RuntimeError('Use a new folder')
Mdb()
m = mdb.models['Model-1']
steel = m.Material(name='Steel')
steel.Elastic(table=((200000., 0.3),))
steel.Density(table=((7.8e-9,),))
m.HomogeneousShellSection(name='Skin', material='Steel', thickness=2.)
m.CircularProfile(name='Round', r=1.)
m.BeamSection(name='Rod', integration=DURING_ANALYSIS, profile='Round',
              material='Steel', poissonRatio=0.0)
sheet = m.Part(name='Sheet', dimensionality=THREE_D, type=DEFORMABLE_BODY)
s = m.ConstrainedSketch(name='Outline', sheetSize=200.)
s.rectangle(point1=(-40., -20.), point2=(40., 20.))
sheet.BaseShell(sketch=s)
sheet.SectionAssignment(region=sheet.Set(name='Panel', faces=sheet.faces[:]), sectionName='Skin')
sheet.Set(name='Root', edges=sheet.edges.findAt(((-40., 0., 0.),)))
sheet.Surface(name='Top', side1Faces=sheet.faces[:])
sheet.setElementType(regions=(sheet.faces[:],), elemTypes=(mesh.ElemType(elemCode=S4R),mesh.ElemType(elemCode=S3)))
rod = m.Part(name='Post', dimensionality=THREE_D, type=DEFORMABLE_BODY)
rod.WirePolyLine(points=(((0.,0.,0.),(0.,0.,40.)),), mergeType=IMPRINT, meshable=ON)
line = rod.Set(name='Spine', edges=rod.edges[:])
rod.SectionAssignment(region=line, sectionName='Rod')
rod.assignBeamSectionOrientation(region=line, method=N1_COSINES, n1=(1.,0.,0.))
rod.setElementType(regions=(rod.edges[:],), elemTypes=(mesh.ElemType(elemCode=B31),))
for p in (sheet, rod):
    p.seedPart(size=5., deviationFactor=0.1, minSizeFactor=0.1)
    p.generateMesh()
rod.Set(name='Foot', vertices=rod.vertices.findAt(((0.,0.,0.),)))
a = m.rootAssembly
a.DatumCsysByDefault(CARTESIAN)
plate = a.Instance(name='Base', part=sheet, dependent=ON)
post = a.Instance(name='Upright', part=rod, dependent=ON)
m.Tie(name='Join', main=plate.surfaces['Top'], secondary=post.sets['Foot'], adjust=ON)
m.EncastreBC(name='Clamp', createStepName='Initial', region=plate.sets['Root'])
m.StaticStep(name='Weight', previous='Initial')
m.Gravity(name='Down', createStepName='Weight', comp3=-9810.)
m.FrequencyStep(name='Modes', previous='Weight', numEigen=4, eigensolver=LANCZOS)
mdb.saveAs(pathName='Bracket.cae')
