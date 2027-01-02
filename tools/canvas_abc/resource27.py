"""Read-only journal capacity. No job creation or authorization."""
import re
from sol101 import require,digest

def budget(p):
    for k in ('source','journal','mesh','input'):
        require(re.fullmatch('[a-f0-9]{64}',p[k]),'digest')
    require(p['version'] in ('Abaqus/Standard 2022','Abaqus/Scripting Interface 2022')
            and type(p['strain']) is bool,'profile')
    if 'stepNames' in p:
        require(p['stepNames']==['REVIEW1','REVIEW2'] and not p['strain'] and p['version']=='Abaqus/Standard 2022','review')
    n,m=p['nodes'],p['modes']
    require(type(n) is int and 0<n<=32768 and type(m) is int and 0<m<=20,'nodes/modes')
    pts,sizes=p['points'],p['sizes']
    require(pts.keys()==sizes.keys() and 0<len(pts)<=256,'groups')
    rows=(6+m)*n
    series=(6+m)*3
    for tag,v in pts.items():
        require(type(sizes[tag]) is int and sizes[tag]>0 and v==sorted(set(v))
                and 0<len(v)<=9 and all(type(i) is int and i>0 for i in v),'zone')
        require(tuple(v) in (((1,),(3,7,11,15)) if tag.startswith('B31@')
                             else ((1,5),tuple(range(2,27,3)))),'points')
        scalar=len(v)*2*(1+p['strain'])
        rows+=sizes[tag]*scalar
        series+=scalar
    require(sum(sizes.values())<=32768 and series<=4096 and rows==p['rows']<=1100000,'cost')
    return rows

def mesh_key(mesh):
    import json
    return digest(json.dumps(mesh,sort_keys=True,allow_nan=False,separators=(',',':')).encode())

def validate_mesh(plan,mesh,groups,nodes):
    from mixed_atlas import order
    order(mesh)
    require(len(nodes)==plan['nodes'] and mesh_key(mesh)==plan['mesh'] and
            {k:len(v) for k,v in groups.items()}==plan['sizes'],'wrong topology')
