"""Small, closed study profile for operator-enrolled beam/shell assemblies."""
import re
import math
from assembly_inventory import blocks
from general_copy import safe_headers
from general_survey import decode, report
from sol101 import require, digest


def describe(raw, info):
    text = decode(raw)[0]
    safe_headers(text)
    steps, ties, links, fixed = [], [], [], []
    step = None
    for k,a,rows in blocks(text):
        require(k not in ('EQUATION','CLOAD'),'unsupported equation or load')
        if k=='STEP':
            require(not step and a.get('NLGEOM','NO')=='NO' and a.get('NAME'),'step')
            step=dict(name=a['NAME'],kind=None,gravity=None)
        if k in ('STATIC','FREQUENCY'):
            require(step and not step['kind'],'procedure')
            step['kind']=k
            if k=='FREQUENCY':
                require(len(rows)==1 and len(rows[0])==1 and 1<=int(rows[0][0])<=20,'eigen request')
                step['modes']=int(rows[0][0])
            else:
                require(len(rows)==1 and len(rows[0])>=2 and float(rows[0][1])>0,'step time')
                step['period']=float(rows[0][1])
        if k=='DLOAD':
            require(step and step['kind']=='STATIC' and (not steps or a.get('OP')=='NEW'),'load history')
            if rows:
                require(len(rows)==1 and rows[0][0]=='GRAV' and len(rows[0])==5 and not step['gravity'],'uniform gravity only')
                v=list(map(float,rows[0][1:]))
                require(0<v[0]<1e6 and abs(math.hypot(*v[1:])-1)<2e-5,'gravity')
                step['gravity']=v
        if k=='END STEP':
            require(step and (step.get('modes') or step.get('gravity')),'incomplete step')
            steps.append(step)
            step=None
        if k=='BOUNDARY':
            require(not steps and not step and len(rows)==1 and rows[0][1:] in (['ENCASTRE'],['1','3','0.']),'single restraint')
            fixed.append(rows[0][0])
        if k=='TIE':
            require(len(rows)==1 and a.get('ADJUST') in ('YES','NO'),'tie options')
            ties.append(a['ADJUST']=='YES')
        if k=='KINEMATIC':
            require(rows in ([],[['1','3']]),'kinematic components')
            links.append(not rows)
    require(len(fixed)==1 and not step and 2<=len(steps)<=9 and steps[-1]['kind']=='FREQUENCY'
            and all(s['kind']=='STATIC' for s in steps[:-1])
            and len({s['name'] for s in steps})==len(steps),'static steps then frequency required')
    require(len(re.findall(rb'(?im)^[ \t]*,[ \t]*GRAV,',raw))==len(steps)-1,'global gravity only')
    require(not info['issues'] and len(ties)==len(info['ties']) and len(links)==len(info['couplings']),'invalid references')
    for c in info['couplings']:
        rp=info['referencePoints'].get(c['rp'],[])
        require(c['kind']=='KINEMATIC' and len(rp)==1 and (rp[0]['assemblyPosition'] is not None or rp[0]['instance'] in info['instances']),'unresolved RP')
    return dict(steps=steps,support=fixed[0],adjust=ties,kinematic=links)


def edit_links(raw, settings):
    # Pairs remain bound to their original surfaces. Patch each record separately.
    for pattern, flags, coupling in (
        (rb'(?im)^\*TIE,[^\r\n]*?\badjust=(YES|NO)(?=[,\s]|$)',settings['adjust'],False),
        (rb'(?im)^\*KINEMATIC[ \t]*(\r?\n(?:[ \t]*1,[ \t]*3[ \t]*\r?\n)?)(?=\*)',settings['kinematic'],True)):
        matches=list(re.finditer(pattern,raw))
        require(type(flags) is list and len(flags)==len(matches) and all(type(v) is bool for v in flags),'link mapping')
        for m,flag in reversed(list(zip(matches,flags))):
            if coupling:
                nl=b'\r\n' if m[1].startswith(b'\r') else b'\n'
                if (m[1]==nl)==flag:continue
                value=nl if flag else nl+b'1, 3'+nl
            else:
                value=b'YES' if flag else b'NO'
                if m[1].upper()==value:continue
            raw=raw[:m.start(1)]+value+raw[m.end(1):]
    return raw


def candidate(session, owner, settings, pin):
    from assembly_copy import read
    session.review.check()
    require(pin and settings.get('native')==session.rev and set(settings)=={'native','proof'},'registration')
    session.link(owner)
    record=read(session.root/'latest.json')
    require(record['proof']==settings['proof']==pin and
            read(session.root/'pose.json')['proof']==digest(session.raw),'version')
    require(read(session.root/'source.json')==session.inputs and read(session.root/'edges.json')==session.edges,'registration drift')
    active=session.on_mesh(record.get('mesh'))
    raw=active.restored(record)
    require(digest(raw)==pin and raw==(session.root/(pin+'.inp')).read_bytes(),'changed')
    view=report(raw)
    info=view['info']
    spec=describe(raw,info)
    require(not info['overlap'] and info['encastreNodes']>0 and record['settings']['clamp'],'support conflict')
    require(all(spec['adjust']) and all(spec['kinematic']),'modified connection requires engineering review')
    require(not any(o['bad'] for o in view['objects']),'mesh screening')
    spec["mesh"]=digest(active.raw)
    return raw,view,spec
