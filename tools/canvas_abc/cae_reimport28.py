from abaqus import *
from abaqusConstants import *
import part, assembly, mesh, interaction, material, section, json
m=mdb.ModelFromInputFile(name='Reopen',inputFileName='Assembly.inp')
a=m.rootAssembly
inv=dict(parts=m.parts.keys(),instances=a.instances.keys(),sections=m.sections.keys(),
         constraints=m.constraints.keys(),materials=m.materials.keys(),
         positions={i.name:[[v.label]+list(v.coordinates) for v in i.nodes] for i in a.instances.values()})
inv['props']={n:[str(x.elastic.type),x.elastic.table,x.density.table] for n,x in m.materials.items()}
def profile_data(profile):
    if hasattr(profile,'r'):return profile.r
    return [getattr(profile,n) for n in ('a','b','t1','t2','t3','t4')]
inv['assign']={}
for part in m.parts.values():
    info=dict(orientations=[],beams=[],regions=[])
    info['masses']=[dict(tonnes=mass.magnitude,distribution=str(mass.distribution),
        units=str(mass.units),suppressed=bool(mass.suppressed),
        elements=[e.label for e in part.sets[mass.region[0]].elements])
        for mass in part.engineeringFeatures.inertias.values()]
    inv['assign'][part.name]=info
    for ori in part.materialOrientations:
        cs=part.datums[ori.localCsys]
        info['orientations'].append(dict(axis=str(ori.axis),angle=ori.angle,first=cs.axis1.direction,
              second=cs.axis2.direction,labels=[v.label for v in (part.allInternalSets if ori.region[0].startswith(chr(95)) else part.sets)[ori.region[0]].elements]))
    for ori in part.beamSectionOrientations:
        info['beams'].append(dict(axis=ori.n1,labels=[v.label for v in (part.allInternalSets if ori.region[0].startswith(chr(95)) else part.sets)[ori.region[0]].elements]))
    for s in part.sectionAssignments:
        sect=m.sections[s.sectionName]
        info['regions'].append(dict(name=s.sectionName,elements=[e.label for e in part.sets[s.region[0]].elements],section=([[l.material,l.thickness,l.orientAngle] for l in sect.layup] if hasattr(sect,'layup') else [sect.material,sect.thickness if hasattr(sect,'thickness') else profile_data(m.profiles[sect.profile])])))
inv['sets']={n:[[node.instanceName,node.label] for node in ns.nodes] for n,ns in a.sets.items()}
inv['constraintsInfo']={k:str(v) for k,v in m.constraints.items()}
inv['surfaces']={k:[[x.instanceName,x.label] for x in v.elements] for k,v in a.surfaces.items()}
inv['rp']={n:[list(node.coordinates) for node in ns.nodes] for n,ns in a.sets.items() if n.startswith('RP')}
json.dump(inv,open('round.json','w'))
