# Abaqus/CAE 2022, Python 2.7. Local workstation geometry copy. Never submit.
# This script runs after the trusted dump() and fields() definitions.
import os
from __builtin__ import sum, min, all, abs
import traceback


def require_state(ok, what):
    if not ok:
        raise ValueError(what)


def outline(instance):
    curves = []
    for e in instance.edges:
        verts = e.getVertices()
        a = instance.vertices[verts[0]].pointOn[0]
        b = instance.vertices[verts[-1]].pointOn[0]
        span = sum((x-y)**2 for x, y in zip(a, b))**0.5
        if abs(e.getSize(printResults=False)-span) < 0.00001:
            curve = [a, b]
        else:
            curve = [a]+[e.getCurvature(parameter=i/32.)['evaluationPoint']
                         for i in range(1, 32)]+[b]
            if len(verts) == 2 and sum((v-w)**2 for v,w in zip(a,curve[1])) > sum((v-w)**2 for v,w in zip(b,curve[1])):
                curve[0],curve[-1]=b,a
        curves.append([list(point) for point in curve])
    return curves


def counts(p):
    return [len(p.nodes),len(p.elements)]


def verify_empty(m, desc):
    for i,r in enumerate(desc['parts']):
        p=m.parts[str(r['name'])]
        require_state(counts(p)==[0,0] and len(p.edges)==r['edges'] and len(p.faces)==r['faces'], 'not unmeshed')
        require_state(all(x.suppressed for x in p.sectionAssignments), 'active section')
        require_state(all(x.suppressed for x in p.compositeLayups.values()), 'active layup')
    a=m.rootAssembly
    require_state(all(counts(i)==[0,0] for i in a.instances.values()) and all(a.features[str(r['name'])].isSuppressed() for r in desc['instances']), 'active instance')


def prepare(db,m):
    a=m.rootAssembly
    keys=sorted(m.parts.keys())
    require_state(1<len(keys)<=64 and 0<len(a.instances)<=256,'size')
    desc=dict(parts=[],instances=[])
    for name,ins in a.instances.items():
        require_state(ins.dependent and ins.partName in keys,'dependent native instances required')
        desc['instances'].append(dict(name=name,part=keys.index(ins.partName),curves=outline(ins)))
    for name in keys:
        p=m.parts[name]
        require_state(0<len(p.edges)<=5000 and len(p.elements)>0 and not len(p.cells),'native beams and shells required')
        require_state(all(not s.suppressed for s in p.sectionAssignments) and
                      all(not v.suppressed for v in p.compositeLayups.values()),'pre-suppressed properties')
        desc['parts'].append(dict(name=name,edges=len(p.edges),faces=len(p.faces),
             sections=[s.sectionName for s in p.sectionAssignments],
             layups=sorted(p.compositeLayups.keys()),seed=p.getPartSeeds(attribute=SIZE)))
    dump('before.json',[r for r,obj in fields(m)])
    for p in m.parts.values():
        p.deleteMesh()
    a.regenerate()
    require_state(all(counts(ins)==[0,0] for ins in a.instances.values()), 'residual instance mesh')
    for p in m.parts.values():
        for s in p.sectionAssignments:s.suppress()
        for v in p.compositeLayups.values():v.suppress()
    a.suppressFeatures(featureNames=tuple(a.instances.keys()))
    a.regenerate()
    db.saveAs(pathName='Bare.cae')
    db.close()
    check=openMdb(pathName='Bare.cae')
    saved,=check.models.values()
    verify_empty(saved,desc)
    desc['counts']=[counts(saved.parts[k]) for k in keys]
    dump('inventory.json',desc)


def build(db,m):
    desc=json.load(open('inventory.json'))
    pick=json.load(open('selection.json'))
    verify_empty(m,desc)
    a=m.rootAssembly
    for i in pick['instances']:
        row=desc['instances'][i]
        a.resumeFeatures(featureNames=(str(row['name']),))
    a.regenerate()
    for r in desc['instances']:
        ins=a.instances[str(r['name'])]
        require_state(ins.partName==desc['parts'][r['part']]['name'] and counts(ins)==[0,0] and
                      outline(ins)==r['curves'],'instance drift')
    for i in pick['assign']:
        r=desc['parts'][i]
        p=m.parts[str(r['name'])]
        for k,s in enumerate(p.sectionAssignments):
            require_state(s.sectionName==r['sections'][k],'section drift')
            s.resume()
        for k in r['layups']:p.compositeLayups[str(k)].resume()
    for i in pick['parts']:
        part=desc['parts'][i]
        p=m.parts[str(part['name'])]
        require_state(counts(p)==[0,0] and p.getPartSeeds(attribute=SIZE)==part['seed'], 'unexpected seeds')
        require_state(all(not s.suppressed for s in p.sectionAssignments) and
                      all(not s.suppressed for s in p.compositeLayups.values()),'missing property')
        p.generateMesh()
        require_state(min(counts(p))>0,'empty part')
        for rule in json.load(open('regions.json')):
            if rule['part']!=p.name.upper():continue
            k,=[s for s in p.sets.keys() if s.upper()==rule['group']]
            chosen=p.nodes.getByBoundingSphere(tuple(rule['center']),rule['radius'])
            require_state(len(chosen)>0,'empty node group')
            p.Set(name=k,nodes=chosen)
    a.regenerate()
    dump('after.json',[r for r,obj in fields(m)])
    db.Job(name='Review',model=m.name).writeInput(consistencyChecking=ON)
    db.saveAs(pathName='Review.cae')
    dump('generated.json',[counts(m.parts[str(r['name'])]) for r in desc['parts']])


try:
    db=openMdb(pathName='origin.cae')
    model,=db.models.values()
    if os.path.isfile('selection.json'):build(db,model)
    else:prepare(db,model)
except:
    with open('failure.txt','w') as f:traceback.print_exc(file=f)
    raise
