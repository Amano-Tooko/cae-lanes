"""Cross-check job-local outputs and keep mesh, step and field order inseparable."""
import json
import re
from decimal import Decimal
import numpy as np
from native_axial import clean, read
from sol101 import require, digest


def gravity_check(printed_mass,gravity,rf):
    """Keep the recorded component check and separately test the magnitude/direction reading.

    DAT provides printed digits, not a full-precision independent mass integral.
    The half-last-digit sensitivity assumes rounding to nearest. It is not a tolerance.
    """
    mass=float(printed_mass)
    g=np.asarray(gravity,dtype=float)
    force=np.asarray(rf,dtype=float)
    require(g.shape==(4,) and force.shape==(3,) and 0<mass<1.e12 and 0<g[0]<1.e6 and
            np.isfinite(force).all() and np.isfinite(g).all(),'gravity check')
    length=float(np.linalg.norm(g[1:]))
    require(abs(length-1)<2.e-5,'gravity direction')
    step=float(Decimal(1).scaleb(Decimal(printed_mass).as_tuple().exponent))
    require(0<step<=mass,'mass precision')
    net=mass*g[0]*g[1:]
    unit=mass*g[0]*(g[1:]/length)
    raw=float(np.linalg.norm(net+force))
    normalized=float(np.linalg.norm(unit+force))
    half=step*g[0]/2
    require(np.isfinite([raw,normalized,half]).all(),'balance')
    # Neither the alternate calculation nor rounding can turn a failure into a pass.
    return dict(net=net.tolist(),err=raw,balance=raw<.01 and normalized<.01,
                gravityCheck=dict(directionNorm=length,unitNet=unit.tolist(),unitErr=normalized,
                                  massText=printed_mass,roundingN=half,thresholdN=.01,
                                  disagreement=(raw<.01)!=(normalized<.01)))


def verify(folder, view, spec, job):
    data=json.loads((folder/'odb.json').read_bytes())
    dat=read(folder,'axial.dat')
    logs='\n'.join([dat,read(folder,'axial.msg'),read(folder,'axial.sta')])
    clean(logs)
    require(data['version']=='Abaqus/Standard 2022' and 'ANALYSIS COMPLETE' in dat and
            'THE ANALYSIS HAS COMPLETED SUCCESSFULLY' in logs,'truncated')
    study=spec.get('study',False)
    static=spec['steps'] if study else spec['steps'][:-1]
    names=[s['name'] for s in spec['steps']]
    if study:
        require(digest((folder/'axial.inp').read_bytes())==spec['inp']==job['proof'],'changed')
        if spec['modes']:names.append(spec['modal'])
    results=data['results']
    modes=data['modes']
    require([n.upper() for n in data['steps']]==names and len(results)==len(static) and
            len(modes)==(spec['modes'] if study else spec['steps'][-1]['modes']) and np.isfinite(modes).all(),'round')
    mass_rows=re.findall(r'TOTAL MASS OF MODEL\s+([\d.E+-]+)',dat)
    require(len(mass_rows)==1 or (study and not mass_rows and not spec['modes'] and
                               not any(s['gravity'] for s in static)),'mass')
    mass_text=mass_rows[0] if mass_rows else None
    mass=float(mass_text) if mass_text else None
    require(mass is None or 0<mass<1.e12,'mass')
    objects=[dict(name=x['name'],xyz=x['xyz'],labels=x['labels'],faces=x['faces'],bad=x['bad']) for x in view['objects']]
    ids=[(o['name'],e) for o in objects for e,_,_ in o['faces']]
    nodes=sum(len(x['xyz']) for x in objects)
    idset=set(ids)
    require(len(ids)==len(idset),'duplicate element')
    warn=data['warnSets']
    require(all(tuple(x) in idset for row in warn.values() for x in row),'warning mapping')
    distorted={tuple(x) for x in warn.get('WARNELEMDISTORTED',[])}
    angles=[]
    for owner,el,angle in re.findall(r'(?im)^\s*([a-z0-9_-]+)\.(\d+)\s+([\d.]+)\s+(?:YES|NO)\s*$',dat):
        if (owner.upper(),int(el)) in distorted:
            angles.append([owner.upper(),int(el),float(angle)])
    require({tuple(x[:2]) for x in angles}==distorted,'missing angle')
    hashes=[]
    for i in range(len(results)+len(modes)):
        buf=(folder/('u%d.bin'%i)).read_bytes()
        u=np.frombuffer(buf,'<f4').reshape(-1,3)
        require(len(u)==nodes and np.isfinite(u).all(),'shape')
        hashes.append(digest(buf))
        if i>=len(results):continue
        r,step=results[i],spec['steps'][i]
        require(r['name'].upper()==step['name'] and abs(r['time']-step['period'])<1.e-7,'round')
        external=np.asarray(step.get('net',[0.,0.,0.]))
        rf=np.asarray(r['rf'],dtype=float)
        require(rf.shape==(3,) and np.isfinite(rf).all(),'reaction')
        if step['gravity']:
            check=gravity_check(mass_text,step['gravity'],rf+external)
            check['net']=(external+check['net']).tolist()
            g=check['gravityCheck']
            g['unitNet']=(external+g['unitNet']).tolist()
        else:
            residual=float(np.linalg.norm(external+rf))
            check=dict(net=external.tolist(),err=residual,balance=residual<.01)
        r.update(peak=float(np.linalg.norm(u,axis=1).max()),**check)
    for i,r in enumerate(results):
        raw=json.loads((folder/('s%d.json'%i)).read_bytes())
        cells={(a,e):x for a,e,x in raw}
        peak=r['stress']
        require(len(cells)==len(raw) and cells.keys()<=idset and
                cells[peak['instance'],peak['element']]==peak['value']==max(cells.values()) and
                all(0<=x<1.e30 for x in cells.values()),'stress mapping')
        if study:
            require(cells.keys()==idset and int(peak['ip'])>0,'incomplete stress')
        # NaN is reserved for unreported elements. Never display them as zero.
        buf=np.asarray([cells.get(k,np.nan) for k in ids],dtype='<f4').tobytes()
        (folder/('u%d.bin'%len(hashes))).write_bytes(buf)
        hashes.append(digest(buf))
    preview=dict(registered=True,objects=objects,info={},sourceJob=job['jobId'],hashes=hashes,
                 balances=[dict(raw=r['err'],**r.get('gravityCheck',dict(thresholdN=.01))) for r in results],
                 modes=modes,staticCount=len(results),stress=[r['stress'] for r in results],
                 angles=angles,screen=sum(len(o['bad']) for o in objects),inp=job['proof'])
    summary=dict(registered=True,massTonnes=mass,warnings=logs.upper().count('***WARNING'),
                 angles=len(angles),warningCounts={k:len(v) for k,v in warn.items()},
                 modes=modes,results=results,inp=job['proof'],nodes=nodes)
    if study:
        require(all(f>0 for f in modes),'mode frequency')
        summary.update(study=True,steps=names)
        preview.update(study=True,steps=names)
    return summary,preview
