"""Join the Abaqus Standard DAT angle table to an operator-exported ODB set.
Scope: English, single table, first-order shells, instance-qualified labels.
Missing evidence is not an empty warning set.
"""
import re
from sol101 import require


def distortion(text,receipt,objects,inp,odb):
    require(receipt.get('inp')==inp and receipt.get('odb')==odb,'warning source changed')
    sets=receipt.get('sets')
    require(isinstance(sets,dict),'missing warning sets')
    rows=sets.get('WarnElemDistorted')
    require(isinstance(rows,list) and rows,'missing ODB distortion set')
    warning=re.findall(r'(?is)\*{3}WARNING:\s*(\d+)\s+elements?\s+(?:are|is)\s+distorted\.(?:(?!\*{3}).)*?WarnElemDistorted\b',text)
    require(warning==[str(len(rows))] and rows,'missing or ambiguous distortion warning')
    table=re.split(r'(?im)^\s*Distorted isoparametric elements[ \t]*\r?$',text)
    require(len(table)==2,'missing or ambiguous angle table')
    header,rule,*data=table[1].strip().splitlines()
    require(header.split()==['Element','Min/max','angle','Adjusted','nodes'] and
            re.fullmatch('[- \t]+',rule),'unsupported angle table')
    faces={(o['name'],e):[o['labels'][i] for i in ids] for o in objects for e,_,ids in o['faces']}
    require(len(faces)==sum(len(o['faces']) for o in objects),'ambiguous mesh identity')
    angles={}
    for line in data:
        if not line.strip() or line.strip().startswith('*'):break
        m=re.fullmatch(r'\s*(\S+)\.(\d+)\s+(\d+(?:\.\d+)?)\s+(YES|NO)\s*',line)
        require(m is not None,'unsupported distortion row')
        k=m[1].upper(),int(m[2])
        require(k not in angles and 0<=float(m[3])<=180,'invalid angle')
        angles[k]=float(m[3])
    require(len(angles)==len(rows),'incomplete table')
    result=[]
    for name,e,kind,labels in rows:
        key=name.upper(),e
        require(key in angles and kind in ('S3','S4','S4R') and len(labels)==int(kind[1])
                and faces.get(key)==labels,'wrong instance, element or connectivity')
        result.append([*key,angles.pop(key)])
    return sorted(result)
