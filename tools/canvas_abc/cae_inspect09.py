# Abaqus/CAE 2022 noGUI, Python 2.7. Trusted local MDB copy only.
from abaqus import *
from abaqusConstants import *
import json
import traceback


def dump(name, data):
    with open(name,'w') as f:
        json.dump(data,f,sort_keys=True,allow_nan=False)


def fields(m):
    rows=[]
    def row(tag,owner,name,obj,attr,kind='factor'):
        rows.append((dict(kind=kind,tag=tag,part=owner,name=name,attr=attr,
                          value=float(getattr(obj,attr))),obj))
    for name in sorted(m.parts.keys()):
        p=m.parts[name]
        assert len(p.edges) and len(p.elements)
        seed=p.getPartSeeds(attribute=SIZE)
        if seed>0:
            rows.append((dict(kind='seed',tag='Mesh',part=name,name=name,attr='size',value=seed),p))
        for s in p.sectionAssignments:
            v=m.sections[s.sectionName]
            if hasattr(v,'profile'):
                obj=m.profiles[v.profile]
                if hasattr(obj,'r'):row('Beam',name,v.name,obj,'r')
                elif hasattr(obj,'t1') and obj.uniformThickness:row('Beam',name,v.name,obj,'t1')
            elif hasattr(v,'thickness'):
                row('Shell',name,v.name,v,'thickness')
        for k in sorted(p.compositeLayups.keys()):
            for ply in p.compositeLayups[k].plies.values():
                if not ply.suppressed:
                    row('Ply',name,k+'/'+ply.plyName,ply,'thickness')
                    if ply.orientationType==SPECIFY_ORIENT:
                        row('Angle',name,k+'/'+ply.plyName,ply,'orientationValue','angle')
        for k in sorted(p.engineeringFeatures.inertias.keys()):
            obj=p.engineeringFeatures.inertias[k]
            if hasattr(obj,'magnitude') and obj.units==TOTAL_MASS:
                row('NSM',name,k,obj,'magnitude')
    for k in sorted(m.materials.keys()):
        e=m.materials[k].elastic
        if len(e.table)==1 and e.type in (ISOTROPIC,LAMINA,ENGINEERING_CONSTANTS):
            rows.append((dict(tag='Material',part='',name=k,attr='E1',kind='factor',value=e.table[0][0]),e))
    return rows


def run():
    db=openMdb(pathName='origin.cae')
    assert len(db.models)==1
    m=db.models.values()[0]
    rows=fields(m)
    dump('before.json',[r for r,obj in rows])
    edits=json.load(open('request.json'))
    changed={}
    for i,v in sorted(edits.items()):
        r,obj=rows[int(i)]
        if r['tag']=='Material':
            obj.setValues(table=((v,)+tuple(obj.table[0][1:]),))
        elif r['tag'] in ('Angle','Ply'):
            title,key=r['name'].split('/')
            changed.setdefault((r['part'],title),{}).setdefault(key,{})[str(r['attr'])]=v
        elif r['kind']!='seed':
            obj.setValues(**{str(r['attr']):v})
    for (part,title),delta in changed.items():
        p=m.parts[part]
        lay=p.compositeLayups[title]
        data=[]
        for ply in lay.plies.values():
            assert not ply.suppressed and ply.orientation is None
            kw=dict((str(k),getattr(ply,k)) for k in ('plyName','material','numIntPoints','orientationType','orientationValue','thicknessType','thickness','axis','angle','additionalRotationType','additionalRotationField','suppressed'))
            kw['region']=p.sets[ply.region[0]]
            kw.update(delta.get(ply.plyName,{}))
            data.append(kw)
        lay.deletePlies()
        for kw in data:lay.CompositePly(**kw)
    for i,v in edits.items():
        r,p=rows[int(i)]
        if r['kind']=='seed':
            p.deleteMesh()
            p.seedPart(size=v,deviationFactor=0.1,minSizeFactor=0.1)
            p.generateMesh()
            assert len(p.elements)>0
            for rule in json.load(open('regions.json')):
                if rule['part']!=p.name.upper():continue
                k,=[s for s in p.sets.keys() if s.upper()==rule['group']]
                chosen=p.nodes.getByBoundingSphere(tuple(rule['center']),rule['radius'])
                assert len(chosen)>0
                p.Set(name=k,nodes=chosen)
    m.rootAssembly.regenerate()
    dump('after.json',[r for r,obj in fields(m)])
    db.Job(name='Review',model=m.name).writeInput(consistencyChecking=ON)
    db.saveAs(pathName='Review.cae')
    dump('complete.json',True)


try:run()
except:
    with open('failure.txt','w') as f:traceback.print_exc(file=f)
    raise
