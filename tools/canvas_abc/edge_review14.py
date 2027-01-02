"""Workstation-only operator command. Generate an INP, never run a study."""
import argparse
from pathlib import Path
if __name__=='__main__':
    import sys
    sys.path.insert(1,str(Path(__file__).resolve().parents[2]))
import shutil
import subprocess

from native_review09 import Review, read, write, key, compare, spheres
from assembly_copy import AssemblyCopy
from sol101 import digest, require


def enroll(review,exe):
    # Begin with a trusted native09 registration, not an uploaded or edited deck.
    dst=review.root/'editor'
    require(exe.is_file() and exe.name.lower()=='abq2022.bat' and dst.is_absolute()
            and str(dst).isascii(),'trusted local path required')
    dst.mkdir()
    source=review.base/'Review.cae'
    code=Path(__file__).with_name('cae_edge14.py')
    shutil.copyfile(source,dst/'origin.cae')
    shutil.copyfile(code,dst/'catalog.py')
    with (dst/'enrollment.log').open('xb') as log:
        subprocess.run([str(exe),'cae','noGUI=catalog.py'],cwd=dst,check=True,
                       stdout=log,stderr=log,timeout=400)
    review.check()
    edges=read(dst/'catalog.json')
    require(edges,'no unambiguous straight B31 edges')
    write(dst/'edges.json',edges)
    write(dst/'source.json',dict(native=review.rev,inp=digest((review.base/'Review.inp').read_bytes()),edges=key(edges)))
    t=AssemblyCopy(review)
    print(len(t.parts),'parts',len(t.instances),'instances',len(edges),'straight edges')


def validate(session):
    root=session.root
    req=read(root/'edge-request.json')
    require(type(req['edge']) is int and 0<=req['edge']<len(session.edges),'edge reference')
    pick=session.edges[req['edge']]
    require(req==dict(pin=key(session.inputs),binding=read(root/'observer.json'),edge=req['edge'],
                      count=2*len(pick['ids'])),'wrong request')
    return req,pick


def region_rules(session,radius):
    rules=session.review.index['rules']
    if radius is None:return rules
    derived=spheres(session.view,radius)
    require(derived and (not rules or rules==derived),'selection does not match enrollment')
    return derived


def path_for(root,receipt):
    """Resolve a PC-verified beam split or its subsequent shell repair. No phone path."""
    return root/('shell-repair' if receipt.get('repair') else 'edge-copy')


def beam_paths(raw,part):
    """Ordered coordinates at printed precision, section memberships and endpoint labels."""
    from assembly_inventory import blocks
    from general_survey import decode,labels
    from reference_proof import _coords
    local={}
    cells={}
    memberships={}
    scope=''
    for k,a,rows in blocks(decode(raw)[0]):
        if k=='PART':scope=a['NAME']
        if k=='END PART':scope=''
        if scope!=part:continue
        if k=='NODE':
            for n,*coords in rows:
                require(int(n) not in local,'duplicate beam node')
                local[int(n)]=_coords(coords)
        elif k=='ELEMENT' and a['TYPE']=='B31':
            for e,*nodes in rows:
                require(len(nodes)==2 and int(e) not in cells,'invalid beam')
                cells[int(e)]=tuple(map(int,nodes))
        elif k=='ELSET':
            for n in labels(a,rows):memberships.setdefault(n,set()).add(a[k])
    return {e:((local[a],local[b]),(a,b),memberships.get(e,set())) for e,(a,b) in cells.items()}


def remap_beam(prev,raw,edge):
    """A shell edit can renumber the beams. Never reuse exported element numbers blindly."""
    a,b=[beam_paths(body,edge['part'].upper()) for body in (prev,raw)]
    def inverse(table):
        rev={v[0]:e for e,v in table.items()}
        require(len(rev)==len(table),'ambiguous beam')
        return rev
    old,new=inverse(a),inverse(b)
    require(old.keys()==new.keys() and all(a[old[k]][2]==b[new[k]][2] for k in old),'beam or section drift')
    ids=edge['ids']
    require(ids and len(set(ids))==len(ids) and set(ids)<=a.keys(),'beam inventory')
    mapped=[new[a[e][0]] for e in ids]
    for table,seq in ((a,ids),(b,mapped)):
        pairs=[table[e][1] for e in seq]
        require(all(u[1]==v[0] for u,v in zip(pairs,pairs[1:])) and
                len({n for pair in pairs for n in pair})==len(seq)+1,'beam chain')
    return mapped


def repaired(session,primary,index):
    # Only operator-supplied, independently checked mesh exports of the same part.
    folder=path_for(session.root,primary)
    target=session.root/'shell-repair'
    if not target.exists() and not target.is_symlink():return primary
    require(not target.is_symlink() and target.resolve()==target and target.is_dir(),'invalid repair root')
    required={'Review.inp','before.json','after.json','regions.json','beam.json','parent.json'}
    require({f.name for f in target.iterdir()}==required and
            all(f.is_file() and f.resolve()==f and not f.is_symlink() for f in target.iterdir()),'repair files')
    prev=(folder/'Review.inp').read_bytes()
    raw=(target/'Review.inp').read_bytes()
    require(read(target/'parent.json')==dict(source=primary['proof'],input=digest(raw))
            and digest(prev)==primary['proof'] and prev!=raw,'repair version')
    edge=read(folder/'refined.json')
    current=read(target/'beam.json')
    require(read(folder/'regions.json')==read(target/'regions.json') and
            dict(current,ids=edge['ids'])==edge and len(current['ids'])==len(edge['ids'])
            and current['ids']==remap_beam(prev,raw,edge),'beam or region drift')
    rows=session.review.rows
    second=compare(folder,target,rows,{str(index):rows[index]['value']})
    require(primary['after']==second['before'] and not second['flags'],'repair screen')
    return dict(second,before=primary['before'],request=primary['request'],ids=current['ids'],
                proof=digest(raw),repair=True,intermediate=primary['proof'],edgeCounts=primary['after'])


def attach_repair(session,export,source,proof):
    """Operator pins both independently reviewed INPs. Never load a user script or job."""
    from assembly_copy import once
    require(not (session.root/'edge-result.json').exists() and export.is_dir()
            and not export.is_symlink() and export.resolve()==export,'new repair only')
    first=check(session)
    target=session.root/'shell-repair'
    require(not first.get('repair') and first['proof']==source and source!=proof and
            digest((export/'Review.inp').read_bytes())==proof,'incorrect repair digest')
    target.mkdir()
    for name in ['Review.inp','before.json','after.json','regions.json','beam.json']:
        f=export/name
        require(f.is_file() and f.resolve()==f and not f.is_symlink(),'repair source')
        with (target/name).open('xb') as out:out.write(f.read_bytes())
    edge=read(session.root/'edge-copy/refined.json')
    require(read(target/'beam.json')==edge,'expected parent edge selector')
    ids=remap_beam((session.root/'edge-copy/Review.inp').read_bytes(),(target/'Review.inp').read_bytes(),edge)
    write(target/'beam.json',dict(edge,ids=ids))
    once(target/'parent.json',dict(source=source,input=proof))
    result=check(session)
    require(result['proof']==proof and result['repair'],'repair did not verify')
    return result


def check(session):
    req,pick=validate(session)
    dst=session.root/'edge-copy'
    require(not dst.is_symlink() and dst.resolve().parent==session.root.resolve() and
            all(not p.is_symlink() and p.resolve().parent==dst.resolve() for p in dst.iterdir())
            and read(dst/'pick.json')==pick,'invalid copy')
    after=read(dst/'refined.json')
    require(dict(after,ids=pick['ids'])==pick and len(set(after['ids']))==req['count'],'edge mismatch')
    review=session.review
    radius=read(dst/'radius.json') if (dst/'radius.json').exists() else None
    require((dst/'source.cae').read_bytes()==(review.base/'Review.cae').read_bytes()
            and read(dst/'regions.json')==region_rules(session,radius),'untrusted geometry or selector')
    require((dst/'Review.inp').read_bytes()==(dst/'Local.inp').read_bytes(),'stale export')
    # Cache only the two costly remesh comparisons on byte-identical local exports.
    # Device, request, native source, files and the reviewed INP are checked on every access.
    follow=session.root/'shell-repair'
    def versions():
        if not follow.exists() and not follow.is_symlink():return None
        require(not follow.is_symlink() and follow.resolve()==follow and follow.is_dir(),'repair root')
        entries=list(follow.iterdir())
        require(len(entries)==6 and all(f.is_file() and not f.is_symlink() and f.resolve()==f for f in entries),'repair contents')
        return key([req,pick,after,review.rows,read(dst/'regions.json'),digest((review.base/'Review.inp').read_bytes()),
                    {f.name:digest(f.read_bytes()) for f in entries},
                    {k:digest((dst/k).read_bytes()) for k in ('Review.inp','before.json','after.json')}])
    stamp=versions()
    from copy import deepcopy
    cached=getattr(session,'_checked_repair',None)
    if stamp and cached and stamp==cached[0]:
        return deepcopy(cached[1])
    index,=[i for i,r in enumerate(review.rows) if r['kind']=='seed' and r['part'].upper()==pick['part'].upper()]
    # Global seed stays unchanged. Mark only the remeshed part for the region audit.
    delta=compare(review.base,dst,review.rows,{str(index):review.rows[index]['value']},
                  beam_split=(pick,after))
    first=dict(delta,request=key(req),ids=after['ids'],proof=digest((dst/'Local.inp').read_bytes()))
    out=repaired(session,first,index)
    if stamp:
        require(out.get('repair') and versions()==stamp,'changed while checking')
        session._checked_repair=(stamp,deepcopy(out))
    return out


def generate(session,exe,approval,radius=None):
    root=session.root
    req,pick=validate(session)
    draft=read(root/'latest.json')
    require(key(req)==approval and exe.is_file() and exe.name.lower()=='abq2022.bat'
            and root.is_absolute() and str(root).isascii() and not root.is_symlink()
            and draft['original'] and draft['proof']==digest(session.raw)
            and read(root/'pose.json')['proof']==draft['proof']
            and (root/(draft['proof']+'.inp')).read_bytes()==session.raw,'local approval')
    dst=root/'edge-copy'
    rules=region_rules(session,radius)
    dst.mkdir()
    if radius is not None:write(dst/'radius.json',radius)
    write(dst/'regions.json',rules)
    write(dst/'pick.json',pick)
    shutil.copyfile(session.review.base/'Review.cae',dst/'source.cae')
    shutil.copyfile(dst/'source.cae',dst/'origin.cae')
    require(digest((dst/'origin.cae').read_bytes())==session.review.index['base']['Review.cae'],'geometry mismatch')
    inspect=Path(__file__).with_name('cae_inspect09.py').read_bytes().split(b'def run():')[0]
    (dst/'edge.py').write_bytes(inspect+Path(__file__).with_name('cae_edge14.py').read_bytes())
    with (dst/'cae.log').open('xb') as log:
        subprocess.run([str(exe),'cae','noGUI=edge.py'],cwd=dst,check=True,stdout=log,stderr=log,timeout=400)
    require((dst/'refined.json').is_file(),'CAE failed')
    shutil.copyfile(dst/'Local.inp',dst/'Review.inp')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('root',type=Path)
    ap.add_argument('--cae',type=Path)
    ap.add_argument('--enroll',action='store_true')
    ap.add_argument('--approve')
    ap.add_argument('--rp-radius',type=float,help='Confirmed nodal surface selection radius in mm. Must reproduce every source set.')
    ap.add_argument('--finish',action='store_true')
    ap.add_argument('--source',type=Path,help='New enrollment only. Operator-trusted meshed CAE copy.')
    ap.add_argument('--repair',type=Path,help='Verified follow-up mesh export directory (no CAE run)')
    ap.add_argument('--parent-sha256')
    ap.add_argument('--input-sha256')
    args=ap.parse_args()
    if args.repair or args.parent_sha256 or args.input_sha256:
        require(args.repair and args.parent_sha256 and args.input_sha256 and args.finish and
                not (args.enroll or args.approve or args.source or args.cae or args.rp_radius),'repair only')
    if args.source:
        from native_review09 import begin
        require(args.enroll and not args.finish and not args.approve and args.cae and args.cae.name.lower()=='abq2022.bat' and args.cae.is_file(),'enrollment only')
        begin(args.root,args.source,args.cae.resolve(strict=True),args.rp_radius)
    if args.enroll:
        require(not args.approve and not args.finish and args.cae is not None,'enrollment only')
        enroll(Review(args.root),args.cae.resolve(strict=True))
        raise SystemExit(0)
    t=AssemblyCopy(Review(args.root))
    if args.approve:
        generate(t,args.cae.resolve(strict=True),args.approve,args.rp_radius)
    if args.finish or args.approve:
        result=attach_repair(t,args.repair,args.parent_sha256,args.input_sha256) if args.repair else check(t)
        path=t.root/'edge-result.json'
        if path.exists():require(read(path)==result,'result drift')
        else:write(path,result)
        print(result)
        if (args.root.parent/'bare18/receipt.json').is_file():
            from quality18 import screen
            from general_survey import report
            print('Independent Q4 centre-angle screen (not a solver report)',
                  screen(report((path_for(t.root,result)/'Review.inp').read_bytes())))
    else:
        req,pick=validate(t)
        print('Edge',req['edge'],'length',pick['length'],'segments',len(pick['ids']),'->',req['count'],key(req))
