"""Bounded INP copy and a separate, fail-closed Standard static execution gate."""
from pathlib import Path
import json
import re
from general_survey import decode,report,KNOWN
from assembly_inventory import blocks
from general_geometry import number
from sol101 import require,digest

# These headers can be preserved, not necessarily executed. No file-bearing options.
OPTIONS={
    'ASSEMBLY':'NAME','BEAM SECTION':'ELSET MATERIAL SECTION TEMPERATURE','DENSITY':'',
    'COUPLING':'CONSTRAINT_NAME REF_NODE SURFACE','DISTRIBUTION':'LOCATION NAME TABLE',
    'DISTRIBUTION TABLE':'NAME','DLOAD':'OP','ELASTIC':'TYPE','ELEMENT':'TYPE ELSET',
    'ELEMENT OUTPUT':'DIRECTIONS ELSET','ELSET':'ELSET GENERATE INSTANCE INTERNAL',
    'FREQUENCY':'ACOUSTIC_COUPLING EIGENSOLVER NORMALIZATION SIM','INSTANCE':'NAME PART',
    'MATERIAL':'NAME','NODE':'NSET','NONSTRUCTURAL MASS':'DISTRIBUTION ELSET UNITS',
    'NSET':'GENERATE INSTANCE INTERNAL NSET','ORIENTATION':'NAME SYSTEM',
    'OUTPUT':'FIELD HISTORY VARIABLE FREQUENCY','PART':'NAME','PREPRINT':'CONTACT ECHO HISTORY MODEL',
    'RESTART':'FREQUENCY WRITE','SHELL SECTION':'COMPOSITE ELSET LAYUP MATERIAL ORIENTATION OFFSET',
    'STEP':'NAME NLGEOM PERTURBATION','SURFACE':'INTERNAL NAME TYPE','TIE':'ADJUST NAME TYPE',
}


def safe_headers(text):
    for line in text.splitlines():
        s=line.strip()
        if not s or s.startswith('**'):continue
        require(s.isascii() and not re.search(r'[\x00-\x08\x0b-\x1f<>\\/:;&|$]',s),'external reference or unsafe token')
        if not s.startswith('*'):continue
        k,*options=s[1:].upper().split(',')
        k=k.strip()
        require(k in KNOWN,'unsupported keyword '+k[:36])
        used=set()
        for opt in options:
            name=opt.partition('=')[0].strip()
            require(name and name not in used and name.replace(' ','_') in OPTIONS.get(k,'').split(),
                    'unsupported option '+name[:36])
            used.add(name)


def patch(raw,edits):
    text,codec=decode(raw)
    safe_headers(text)
    require(type(edits)==dict and len(edits)<=128,'edit limit')
    permitted={str(x['line']):x for x in report(raw)['info']['sectionsPreview']}
    lines=raw.splitlines(keepends=True)
    require(len(lines)==len(text.splitlines()),'line count')
    changes=[]
    for key,value in edits.items():
        require(key in permitted,'not a thickness row')
        number(value,.000001,10000)
        if value==permitted[key]['thickness']:continue
        i=int(key)-1
        m=re.match(rb'([ \t]*)([+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:[Ee][+-]?[0-9]+)?)(?=[ \t]*(?:,|\r?$))',lines[i])
        require(m and float(m[2])==permitted[key]['thickness'],'ambiguous field')
        token=repr(float(value)).encode()
        lines[i]=lines[i][:m.start(2)]+token+lines[i][m.end(2):]
        changes.append(dict(line=i+1,old=m[2].decode(),new=token.decode()))
    out=b''.join(lines)
    after=report(out)
    info=after['info']
    require(info['encoding']==codec and all(edits.get(str(x['line']),x['thickness'])==x['thickness']
            for x in info['sectionsPreview']),'reread')
    receipt=dict(original=digest(raw),copy=digest(out),codec=codec,edits=changes,overlap=len(info['overlap']),
                 quality=sum(len(o['bad']) for o in after['objects']),keywords=info['keywords'])
    return out,after,receipt


def execution(raw,view):
    """No comments/directives passed through unchecked. One static step, linear isotropic mesh only."""
    from general_static import validate
    info=view['info']
    require(not info['overlap'] and not info['issues'],'constraint conflict / unresolved references')
    require(not any(o['bad'] for o in view['objects']),'quality gate')
    if info['keywords'].get('FREQUENCY'):
        if info['keywords'].get('DLOAD'):
            from space_graph import validate_space
            return validate_space(raw,view)
        from general_series import validate_series
        return validate_series(raw,view)
    return validate(raw,view)


def assess(raw,edits):
    out,view,r=patch(raw,edits)
    try:
        order,net,step=execution(out,view)
        r.update(eligible=True,step=step,net=net)
    except (ValueError,KeyError,IndexError,TypeError,ArithmeticError) as e:
        r.update(eligible=False,reason=str(e)[:120] if isinstance(e,ValueError) else 'unsupported layout')
    return out,view,r


def write_copy(src,dest,edits):
    raw=src.read_bytes()
    out,_,r=assess(raw,edits)
    dest.mkdir(exist_ok=False)
    target=dest/'candidate.inp'
    with target.open('xb') as stream:stream.write(out)
    require(target.read_bytes()==out and src.read_bytes()==raw,'changed')
    (dest/'receipt.json').write_text(json.dumps(r,indent=2))
    return r


if __name__=='__main__':
    import sys
    src,dest=map(Path,sys.argv[1:3])
    print(json.dumps(write_copy(src,dest,json.loads(sys.argv[3]) if len(sys.argv)>3 else {})))
