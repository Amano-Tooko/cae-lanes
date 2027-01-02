import argparse
import json
import logging
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from general_survey import report,decode
from assembly_inventory import blocks,labels
from sol101 import digest,require

SCRIPT=Path(__file__).with_name('cae_inspect09.py')


def key(x):
    return digest(json.dumps(x,sort_keys=True,allow_nan=False).encode())


def read(p):
    return json.loads(p.read_bytes())


_log = logging.getLogger(__name__)
_BACKOFF = (.01, .02, .04, .08, .16, .32)


def _publish(staged, dest, create):
    if not create:
        staged.replace(dest)
    elif os.name == 'nt':
        # Windows rename refuses an existing destination. POSIX rename overwrites it.
        staged.rename(dest)
    else:
        dest.hardlink_to(staged)


def write(p, x, *, create=False):
    """Publish a complete JSON record. Retry only the final Windows filesystem call."""
    data = json.dumps(x, allow_nan=False).encode('utf8')
    fd, name = tempfile.mkstemp(dir=p.parent, prefix='.' + p.name + '.', suffix='.tmp')
    staged = Path(name)
    try:
        with os.fdopen(fd, 'wb') as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        for attempt in range(len(_BACKOFF) + 1):
            try:
                _publish(staged, p, create)
            except OSError as exc:
                code = getattr(exc, 'winerror', None)
                if os.name != 'nt' or code not in (5, 32, 33):
                    raise
                if attempt == len(_BACKOFF):
                    _log.warning('Native draft save failed after %d attempts (WinError %d)',
                                 attempt + 1, code)
                    raise
                time.sleep(_BACKOFF[attempt])
            else:
                if attempt:
                    _log.info('Native draft save recovered after %d retries', attempt)
                return
    finally:
        # Never remove a target to work around a sharing violation. Only this
        # writer owns the temporary name. A cleanup failure is not a second save.
        try:
            staged.unlink(missing_ok=True)
        except OSError as exc:
            _log.warning('Native staging cleanup failed (errno %s)', exc.errno)


def validate(rows,change):
    require(type(change)==dict and 0<len(change)<=32,'edit count')
    for k,v in change.items():
        require(k in {str(i) for i in range(len(rows))} and type(v) in (float,int) and math.isfinite(v),'invalid change')
        r=rows[int(k)]
        require(r.get('tag')!='NSM','nonstructural mass locked')
        a=r['value']
        require(v!=a and (-180<=v<=180 if r['kind']=='angle' else
                          a>0 and .85*a<=v<=1.15*a),'edit range')


def spheres(view,radius):
    import numpy as np
    from assembly_mesh import transform
    require(0<radius<1e6,'radius')
    a=view['info']
    rules={}
    for c in a['couplings']:
        point,=a['referencePoints'][c['rp']]
        pos=point['assemblyPosition']
        if point['instance']:
            body,=[x for x in view['objects'] if x['name']==point['instance']]
            pos=body['xyz'][body['labels'].index(point['node'])]
        p=np.array(pos,float)
        f,=[y for y in a['surfaces'] if y['name']==c['surface'] and not y['scope']]
        require(f['type']=='NODE' and len(f['members'])==1,'expected named node surface')
        i,_,g=f['members'][0][0].partition('.')
        o,=[x for x in view['objects'] if x['name']==i]
        d=np.linalg.norm(np.array(o['xyz'])-p,axis=1)
        ids={n for k,n in enumerate(o['labels']) if d[k]<=radius}
        require(ids and ids==set(o['sets'][g]),'RP sphere does not reproduce set')
        basis=transform(np.vstack((np.zeros(3),np.eye(3))),a['instances'][i]['transform'])
        center=np.linalg.solve((basis[1:]-basis[0]).T,p-basis[0])
        tag=o['part'],g
        if tag in rules:
            require(np.linalg.norm(center-rules[tag]['center'])<.01,'ambiguous shared region')
        else:rules[tag]=dict(part=o['part'],group=g,center=center.tolist(),radius=radius)
    return list(rules.values())


def run(root,dst,exe,change):
    require(exe.is_file() and exe.name.lower()=='abq2022.bat' and dst.is_absolute() and str(dst).isascii(),'launcher')
    dst.mkdir()
    raw=(root/'trusted.cae').read_bytes()
    code=SCRIPT.read_bytes()
    if change:
        index=read(root/'index.json')
        require(digest(raw)==index['source'] and digest(code)==index['script'],'input changed before launch')
    (dst/'origin.cae').write_bytes(raw)
    (dst/SCRIPT.name).write_bytes(code)
    write(dst/'request.json',change)
    write(dst/'regions.json',read(root/'index.json')['rules'] if change else [])
    with (dst/'cae.log').open('wb') as log:
        subprocess.run([str(exe),'cae','noGUI='+SCRIPT.name],cwd=dst,stdout=log,stderr=subprocess.STDOUT,
                       timeout=360,check=True)
    require(read(dst/'complete.json') is True and not (dst/'failure.txt').exists(),'native export failed')


def snapshot(p):
    return {f:digest((p/f).read_bytes()) for f in ('before.json','after.json','Review.inp','Review.cae','origin.cae')}


def begin(root,src,exe,radius):
    require(src.suffix.lower()=='.cae' and 0<src.stat().st_size<=80000000,'trusted local MDB required')
    require(not src.is_symlink() and root.is_absolute() and str(root).isascii(),'local trusted source and ASCII destination required')
    root.mkdir()
    (root/'trusted.cae').write_bytes(src.read_bytes())
    base=root/'base'
    run(root,base,exe,{})
    require(read(base/'before.json')==read(base/'after.json'),'unstable export')
    view=report((base/'Review.inp').read_bytes())
    write(root/'index.json',dict(source=digest((root/'trusted.cae').read_bytes()),base=snapshot(base),script=digest(SCRIPT.read_bytes()),rules=spheres(view,radius) if radius else []))


def mapping(raw):
    chunks=blocks(decode(raw)[0])
    signatures=[]
    scope=''
    groups={}
    partmesh={}
    types={}
    for k,a,r in chunks:
        if k=='PART':scope=a['NAME']
        if k=='END PART':scope=''
        if k in ('NSET','ELSET'):
            tag=(scope,k,a[k],a.get('INSTANCE',''))
            g=groups.setdefault(tag,set())
            g.update(labels(a,r))
            require(g,'empty region')
            continue
        if k in ('ELEMENT','NODE','DISTRIBUTION') and scope:
            partmesh.setdefault(scope,[]).append((k,a,r))
            if k=='ELEMENT':types.setdefault(scope,set()).add(a['TYPE'])
            continue
        if k=='HEADING':continue
        signatures.append((scope,k,a,r if k not in ('ELASTIC','BEAM SECTION','SHELL SECTION','NONSTRUCTURAL MASS') else len(r)))
    return signatures,groups,{p:key(v) for p,v in partmesh.items()},types


def compare(base,dst,rows,edits,*,regenerated=False,beam_split=None):
    expected=[dict(r,value=edits.get(str(i),r['value'])) for i,r in enumerate(rows)]
    require(read(dst/'before.json')==rows and read(dst/'after.json')==expected,'unexpected property drift or shared profile')
    a,b=[(p/'Review.inp').read_bytes() for p in (base,dst)]
    old,new=report(a),report(b)
    x,y=old['info'],new['info']
    for k in ('instances','ties','couplings','surfaces','issues'):
        require(x[k]==y[k],k+' mapping changed')
    require(not y['issues'],'unresolved references')
    s,g,h,t=mapping(a)
    u,j,l,w=mapping(b)
    require(s==u and g.keys()==j.keys() and h.keys()==l.keys() and t==w,'step, assignment or set inventory drift')
    changed={rows[int(i)]['part'].upper() for i in edits if rows[int(i)]['kind']=='seed'}
    if regenerated:
        require(not edits and read(dst/'generated.json') and
                read(dst/'inventory.json')['counts']==[[0,0]]*len(h),'expected empty parts')
        changed={p for p in h if h[p]!=l[p]}
    else:
        require({p for p in h if h[p]!=l[p]}==changed,'unexpected mesh change or no effective remesh')
    def affected(scope,typ,name,inst):
        return scope in changed or x['instances'].get(inst,{}).get('part') in changed
    for k,v in g.items():
        if not affected(*k):require(j[k]==v,'untouched set changed')
    rules=read(dst/'regions.json')
    from reference_proof import prove
    moves=prove(a,b,old,new,g,j,changed,beam_split)
    if rules:
        radius=rules[0]['radius']
        require(spheres(old,radius)==rules==spheres(new,radius),'RP sphere changed')
    from region_audit09 import properties,audit
    ea,va=properties(a,rows)
    eb,vb=properties(b,expected)
    require(ea==eb,'ply stack, beam direction or elastic constant drift')
    targeted={(r['tag'],r['part'].upper(),r['name'].upper(),r['attr']) for i,r in enumerate(rows)
              if str(i) in edits and r['tag']!='Mesh'}
    require({k for k in va if va[k]!=vb[k]}==targeted,'printed difference mismatch')
    checks=audit(b,new,j)
    baseline=audit(a,old,g)
    require(len(checks)==len(baseline) and all(not z['outside'] and not r['outside'] and
            abs(z['maxGap']-r['maxGap'])<=1e-6 for z,r in zip(checks,baseline)),'projection requires review')
    delta=dict(before=x['counts'],after=y['counts'],unchangedParts=len(h)-len(changed),
                regions=len(j),changedSets=sum(g[k]!=j[k] for k in j),flags=sum(len(o['bad']) for o in new['objects']),
                overlap=len(y['overlap']),eligible=False)
    # Preserve the existing receipt format when no reference label moved.
    if moves:delta['referenceRemap']=moves
    return delta


def annotated(folder,rows,edits=None):
    from region_audit09 import properties
    raw=(folder/'Review.inp').read_bytes()
    view=report(raw)
    from assembly_inventory import inspect
    core='\n'.join(l for l in decode(raw)[0].splitlines() if not l.strip().startswith('**'))
    support={}
    inspect(core.encode('ascii'),support=support)
    view['support']=support
    saved=read(folder/'after.json')
    _,printed=properties(raw,saved)
    groups=mapping(raw)[1]
    ids={}
    picks=[set() for _ in rows]
    titles=iter(re.findall(r'(?im)^\*\* Section: (.+?)\s*$',decode(raw)[0]))
    part=''
    mass=[]
    for k,a,data in blocks(decode(raw)[0]):
        if k=='PART':part=a['NAME']
        if k=='END PART':part=''
        if k not in ('SHELL SECTION','BEAM SECTION','NONSTRUCTURAL MASS'):continue
        group=part,'ELSET',a['ELSET'],''
        ids.setdefault(group,len(ids))
        if k=='NONSTRUCTURAL MASS':
            require(a['UNITS']=='TOTAL MASS','mass units')
            mass.append(dict(region=a['ELSET'],distribution=a['DISTRIBUTION'],value=float(data[0][0]),
                             instances=sum(o['part']==part for o in view['objects'])))
            tags={'NSM'}
            title=''
        else:
            title=next(titles).split('  Profile:')[0].strip().upper()
            tags={'Beam','Shell','Mesh','Angle','Ply','Material'}
        for i,x in enumerate(rows):
            if x['tag'] not in tags:continue
            name=x['name'].upper()
            if x['tag']=='Material':
                if name!=a.get('MATERIAL') and not ('COMPOSITE' in a and any(p[2]==name for p in data)):continue
            elif x['part'].upper()!=part:continue
            elif x['tag'] in ('Angle','Ply'):
                if a.get('LAYUP')!=name.split('/')[0]:continue
            elif x['tag'] in ('Beam','Shell') and name!=title:continue
            picks[i].add(ids[group])
    view['massRows']=mass
    view['areas']=[[g[0],sorted(groups[g])] for g in ids]
    view['picks']=[sorted(s) for s in picks]
    view['readback']={}
    for k in edits or {}:
        row=saved[int(k)]
        view['readback'][k]=row['value'] if row['tag']=='Mesh' else printed[
            row['tag'],row['part'].upper(),row['name'].upper(),row['attr']]
    return view


class Review:
    def __init__(self,root):
        self.root=root
        self.base=root/'base'
        self.index=read(root/'index.json')
        self.rev=key(self.index)
        self.check()
        self.rows=read(self.base/'before.json')
    def check(self):
        require(read(self.root/'index.json')==self.index and not self.root.is_symlink() and self.index==dict(source=self.index['source'],base=snapshot(self.base),script=digest(SCRIPT.read_bytes()),rules=self.index['rules'])
                and digest((self.root/'trusted.cae').read_bytes())==self.index['source'],'stale CAE source')
