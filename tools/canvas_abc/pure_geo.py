"""Trusted single-domain native geometry. Only the PC operator may start CAE."""
import json
from pathlib import Path
import re
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
if __name__ == '__main__':
    sys.path.insert(1, str(HERE.parents[1]))

from mesh_start import local, confirm
from native_review09 import key, read, write
from sol101 import require, digest
from general_geometry import number

WORKER = HERE/'cae_geometry27.py'
TYPES = {'solid':['C3D4'], 'shell':['S3','S4R'], 'wire':['B31']}
DOMAIN = {'solid':'body','shell':'face','wire':'edge'}


def clean(path):
    require(not path.is_symlink() and path.resolve()==path.absolute(), 'linked path')
    return path


def fingerprint(path):
    return digest(clean(path).read_bytes())


def check_step(data):
    text = re.sub(rb'/\*.*?\*/', b'', data.upper(), flags=re.S)
    text = re.sub(rb"\s+", b'', re.sub(rb"'(?:[^']|'')*'", b"''", text))
    require(text.startswith(b'ISO-10303-21;') and text.endswith(b'END-ISO-10303-21;')
            and text.count(b'=MANIFOLD_SOLID_BREP(')==1
            and text.count(b'=CLOSED_SHELL(')==1 and text.count(b'=PRODUCT(')==1
            and text.count(b'=SHAPE_DEFINITION_REPRESENTATION(')==1
            and b'SI_UNIT(.MILLI.,.METRE.)' in text
            and not re.search(rb'OPEN_SHELL|ASSEMBLY_USAGE|EXTERNAL|MAPPED_ITEM|BREP_WITH_VOIDS|'
                              rb'GEOMETRIC_CURVE_SET|SHELL_BASED|FACETED_BREP|SURFACE_MODEL|'
                              rb'CYLINDRICAL_SURFACE|B_SPLINE_SURFACE',text),
            'require one planar millimetre STEP solid')


def geometry(g):
    pts=np.array(g['points'],dtype=float)
    kind=g['kind']
    require(g['counts']==[0,0] and kind in TYPES and 2<=len(pts)<=100
            and pts.shape==(len(pts),3) and np.max(np.abs(pts))<1e5,'invalid geometry')
    require(set(sum(g['edges'],[]))==set(range(len(pts))), 'isolated vertex')
    for face in g['faces']:
        r=pts[face['loop']]
        n=np.array(face['normal'])
        u=np.roll(r,-1,axis=0)-r
        signs=np.cross(u,np.roll(u,-1,axis=0))@n
        area=abs(np.sum(np.cross(r-r[0],u)@n))/2
        require((np.all(signs>1e-7) or np.all(signs< -1e-7))
                and max(abs((r-r[0])@n))<1e-6 and np.isclose(area,face['area'],rtol=1e-6),
                'convex planar faces only')
        if kind=='solid':
            d=(pts-r[0])@n
            require(max(d)<1e-6 or min(d)>-1e-6,'convex cell only')
    return g


def settings(g,s):
    k=g['kind']
    extra={'shell':{'thickness'},'solid':set(),'wire':{'radius','axis'}}[k]
    require(type(s)==dict and set(s)=={'region','E','nu','density','material','element','size'}|extra,
            'settings schema')
    require(s['region']==[DOMAIN[k],0] and type(s['region'][1]) is int, 'wrong domain')
    require(type(s['material']) is str and re.fullmatch('[A-Za-z][A-Za-z0-9_]{0,23}',s['material']),
            'material name')
    number(s['E'],.001,1e7)
    number(s['nu'],-.95,.499)
    number(s['density'],.001,1e5)
    size=number(s['size'],.001,1e5)
    pts=np.asarray(g['points'])
    longest=np.linalg.norm(np.ptp(pts,axis=0))
    require(longest/size <= {'solid':15,'shell':75,'wire':500}[k] and size<=longest,
            'seed outside limits')
    require(s['element'] in TYPES[k], 'unsupported element')
    if k=='shell':
        number(s['thickness'],.001,1e4)
        require(s['element']=='S3' or len(pts)==4,'quad requires four sides')
    if k=='wire':
        number(s['radius'],.001,1e4)
        require(type(s['axis']) is list and len(s['axis'])==3,'beam axis')
        direction=np.array([number(v,-1,1) for v in s['axis']])
        require(abs(np.linalg.norm(direction)-1)<1e-6 and
                np.linalg.norm(np.cross(direction,pts[1]-pts[0]))>longest*1e-4,'beam direction')
    return s


def verify_mesh(g,s,m,raw):
    """Compare native node/element labels and coordinates against the written deck."""
    nodes=m['nodes']
    elems=m['elements']
    require(1<len(nodes)<=20000 and 0<len(elems)<=40000, 'mesh size')
    xyz={a[0]:a[1:] for a in nodes}
    typ=s['element']
    require(len(xyz)==len(nodes) and len({e[0] for e in elems})==len(elems)
            and {i for row in elems for i in row[1:]}==set(xyz),'mesh labels')
    coords=np.array([[xyz[i] for i in e[1:]] for e in elems])
    dim={'B31':2,'S3':3,'S4R':4,'C3D4':4}[typ]
    require(coords.shape==(len(elems),dim,3) and np.isfinite(coords).all(),'connectivity')
    delta=coords[:,1:]-coords[:,0:1]
    if typ=='C3D4':
        q=np.linalg.det(delta)/6
    elif typ=='B31':
        q=np.linalg.norm(delta[:,0],axis=1)
    else:
        a=np.cross(delta[:,0],delta[:,1])
        if typ=='S4R':
            b=np.cross(delta[:,1],delta[:,2])
            require(np.all((a*b).sum(axis=1)>0),'folded quad')
            a+=b
        q=np.linalg.norm(a,axis=1)/2
    require(q.min()>1e-12,'degenerate mesh')
    maps=m['mapping']
    for label,n in [('point',len(g['points'])),('edge',len(g['edges'])),('face',len(g['faces'])),
                    ('body',int(g['kind']=='solid'))]:
        require(len(maps[label])==n and all(a and len(a)==len(set(a)) and set(a)<=xyz.keys()
                for a in maps[label]), 'region coverage')
    require(set(maps[DOMAIN[g['kind']]][0])==set(xyz),'incomplete domain')
    for p,a in zip(g['points'],maps['point']):
        require(len(a)==1 and np.allclose(xyz[a[0]],p,atol=1e-5),'vertex drift')
    for (i,j),ids in zip(g['edges'],maps['edge']):
        p=np.array(g['points'][i])
        d=np.array(g['points'][j])-p
        points=np.array([xyz[u] for u in ids])-p
        t=points@d/(d@d)
        require({maps['point'][i][0],maps['point'][j][0]}<=set(ids) and
                min(t)>=-1e-5 and max(t)<=1.00001 and
                np.abs(points-t[:,None]*d).max()<1e-4,'edge drift')
    for f,ids in zip(g['faces'],maps['face']):
        anchor=g['points'][f['loop'][0]]
        onplane={i for i,v in xyz.items() if abs(np.dot(np.subtract(v,anchor),f['normal']))<1e-5}
        require(onplane==set(ids),'face drift')
    def block(pattern):
        rows=re.findall(rb'(?im)^\*'+pattern+rb'[ \t]*\r?\n([^*]+)',raw)
        require(len(rows)==1,'missing deck section')
        return [line.split(b',') for line in rows[0].strip().splitlines()]
    deck={int(r[0]):list(map(float,r[1:])) for r in block(b'Node')}
    require(deck.keys()==xyz.keys() and np.allclose(list(deck.values()),[xyz[i] for i in deck],
            rtol=6e-6,atol=1e-6),'exported coordinates')
    require([list(map(int,r)) for r in block(b'Element, type='+typ.encode())]==elems,
            'exported connectivity')
    require(b'*Step' not in raw and b'*Material, name='+s['material'].encode() in raw
            and np.allclose(list(map(float,block(b'Elastic')[0][:2])),[s['E'],s['nu']],rtol=6e-6)
            and np.isclose(float(block(b'Density')[0][0]),s['density']*1e-12,rtol=6e-6,atol=0),
            'exported properties')
    section=block({'solid':b'Solid','shell':b'Shell','wire':b'Beam'}[g['kind']]+b' Section,[^\r\n]*')
    if typ!='C3D4':
        require(np.isclose(float(section[0][0]),s['radius' if typ=='B31' else 'thickness'],rtol=6e-6),
                'exported section')
    if typ=='B31':
        require(np.allclose(list(map(float,section[1][:3])),s['axis'],rtol=6e-6,atol=1e-8),
                'beam orientation')
    return float(q.min())


def launch(exe, folder, script):
    require(exe.name.lower()=='abq2022.bat' and local(str(exe))==exe, 'trusted CAE 2022 required')
    clean(folder)
    worker=folder/'worker.py'
    with worker.open('xb') as f:
        f.write(script.read_bytes())
    with (folder/'cae.log').open('xb') as output:
        subprocess.run([str(exe),'cae','noGUI=worker.py'],cwd=folder,
                       stdout=output,stderr=output,timeout=360,check=True)
    require(not (folder/'error.txt').exists(), 'CAE worker stopped')


def process(dest,exe,src,fmt,identity,**kw):
    raw=clean(src).read_bytes()
    require(digest(raw)==identity, 'changed input')
    if fmt=='stp':
        check_step(raw)
    with (dest/('source.'+fmt)).open('xb') as f:
        f.write(raw)
    write(dest/'settings.json',dict(format=fmt,**kw),create=True)
    launch(exe,dest,WORKER)
    return geometry(read(dest/'geometry.json'))


def register(lib,exe,source,expected):
    require(source.suffix.lower() in ('.cae','.stp','.step') and 0<source.stat().st_size<=32000000,
            'expected CAE or STEP up to 32 MB')
    root=lib/'geometry27'
    root.mkdir(exist_ok=True)
    clean(root)
    require(len(list(root.iterdir()))<16, 'library limit')
    fmt='cae' if source.suffix.lower()=='.cae' else 'stp'
    require(fingerprint(source)==expected,'source digest')
    folder=root/expected
    folder.mkdir()
    with (folder/('original.'+fmt)).open('xb') as f:
        f.write(clean(source).read_bytes())
    g=process(folder,exe,source,fmt,expected)
    require(fingerprint(source)==expected==fingerprint(folder/('original.'+fmt)),'source changed')
    record=dict(source=expected,format=fmt,label=source.name,worker=fingerprint(WORKER),geo=g)
    write(folder/'registered.json',record,create=True)
    return record


class Library:
    def __init__(self,lib):
        self.items={}
        self.entries=[]
        for folder in sorted(clean(lib/'geometry27').iterdir()):
            require(folder.is_dir() and re.fullmatch('[a-f0-9]{64}',folder.name),'unexpected folder')
            file=clean(folder)/'registered.json'
            if not file.exists():
                continue
            m=read(clean(file))
            rev=key(m)
            self.items[rev]=(folder,m)
            self.validate(rev)
            self.entries.append(dict(id=rev,name=m['label'],kind=m['geo']['kind']))
        require(0<len(self.items)<=16,'register pure geometry first')

    def validate(self,rev):
        folder,m=self.items[rev]
        require(read(clean(folder/'registered.json'))==m and fingerprint(WORKER)==m['worker']
                and m['format'] in ('cae','stp') and m['source']==folder.name
                and fingerprint(folder/('original.'+m['format']))==folder.name,'changed geometry')
        return folder,m

    def state(self,rev,owner):
        folder,m=self.validate(rev)
        state=dict(geo=m['geo'],id=rev,version=rev,run=0)
        device=clean(folder/owner)
        previous=None
        for i in range(1,22):
            path=clean(device/str(i))
            if not path.exists():
                break
            req=read(clean(path/'request.json'))
            require(req==dict(owner=owner,id=rev,run=i,base=state['version'],
                              settings=settings(m['geo'],req['settings'])),'reference drift')
            token=key(req)
            state=dict(id=rev,geo=m['geo'],version=token,run=i,settings=req['settings'])
            if not (path/'done.json').exists():
                state.update(failed=(path/'failed').exists())
                state.update(pending=not state['failed'])
                if state['pending']:
                    return state,path,req
            else:
                previous=path
        if previous and previous==device/str(state['run']):
            receipt=read(clean(previous/'done.json'))
            require(receipt['request']==state['version'] and
                    all(receipt[n]==fingerprint(previous/n) for n in ('mesh.json','Mesh.inp','Mesh.cae')),
                    'stale mesh')
            mesh=read(previous/'mesh.json')
            minimum=verify_mesh(m['geo'],state['settings'],mesh,(previous/'Mesh.inp').read_bytes())
            require(minimum==receipt['minimum'],'quality drift')
            state.update(mesh=mesh,proof=receipt['Mesh.inp'],minimum=minimum,
                         before=receipt['before'])
        return state,None,None

    def page(self,device,q):
        try:
            require(type(q)==dict and type(q.get('id')) is str and q['id'] in self.items,'unknown model')
            rev=q['id']
            folder,m=self.validate(rev)
            owner=key(device)
            state,path,request=self.state(rev,owner)
            if set(q)=={'id'}:
                return state
            require(set(q)=={'id','base','settings'},'schema')
            if path:
                require(q['base']==request['base'] and q['settings']==request['settings'],'pending')
                return state
            require(q['base']==state['version'] and state['run']<20,'stale reference or limit')
            s=settings(m['geo'],q['settings'])
            require(s!=state.get('settings') or state.get('failed'),'no changes')
            # A new request has no active old mesh, even if its processing fails.
            root=clean(folder/owner)
            root.mkdir(exist_ok=True)
            path=root/str(state['run']+1)
            path.mkdir()
            write(path/'request.json',dict(owner=owner,id=rev,run=state['run']+1,
                                           base=q['base'],settings=s),create=True)
            return self.state(rev,owner)[0]
        except (ValueError,TypeError,KeyError,OSError,OverflowError,IndexError):
            return dict(error='invalid or stale geometry request')

    def pending(self):
        for rev,(folder,m) in self.items.items():
            for device in sorted(folder.iterdir()):
                if device.is_dir() and re.fullmatch('[0-9a-f]{64}',device.name):
                    _,path,req=self.state(rev,device.name)
                    if path:
                        yield path,req

    def execute(self,exe,req,approval):
        rev=req['id']
        folder,m=self.validate(rev)
        state,path,actual=self.state(rev,req['owner'])
        require(path and req==actual and key(actual)==approval, 'request changed')
        with (path/'started').open('x') as f:
            f.write(approval)
        try:
            src=folder/('original.'+m['format'])
            g=process(path,exe,src,m['format'],m['source'],geometry=m['geo'],settings=req['settings'])
            require(g==m['geo'] and self.state(rev,req['owner'])[2]==actual,'topology drift')
            mesh=read(path/'mesh.json')
            minimum=verify_mesh(g,req['settings'],mesh,(path/'Mesh.inp').read_bytes())
            old=path.parent/str(state['run']-1)
            before=None
            if (old/'done.json').exists():
                prev=read(old/'done.json')
                require(prev['request']==req['base'] and prev['mesh.json']==fingerprint(old/'mesh.json'),'stale previous')
                before=prev['counts']
            result={n:fingerprint(path/n) for n in ('mesh.json','Mesh.inp','Mesh.cae')}
            result.update(request=approval,minimum=minimum,before=before,
                          counts=[len(mesh['nodes']),len(mesh['elements'])])
            write(path/'done.json',result,create=True)
            return result
        except Exception:
            (path/'failed').touch(exist_ok=False)
            raise


def main():
    print('纯几何 / Pure geometry · mm · Abaqus/CAE 2022 · 不求解 / No solve')
    choice=input('1 创建公开样例 / Samples   2 登记 / Import   3 核对划分 / Mesh review: ')
    require(choice in ('1','2','3'),'cancelled')
    exe=local(input('可信启动器 / Trusted abq2022.bat: '))
    lib=local(input('独立英文目录 / Dedicated ASCII library: '),True)
    require(str(lib).isascii() and not lib.is_relative_to(HERE.parents[1]) and
            lib not in (lib.parent,Path.home()),'dedicated folder')
    if choice=='3':
        catalog=Library(lib)
        for path,req in catalog.pending():
            print(catalog.items[req['id']][1]['label'],path,req)
            token=key(req)
            confirm(token)
            print(catalog.execute(exe,req,token))
            print('完成，手机点取回 / Load on phone')
        return
    if choice=='1':
        require(not any(lib.iterdir()),'empty directory required')
        example=HERE/'geometry_sample.py'
        print('创建梯形板、三棱柱、直杆 / Sail, Keel, Strut')
        confirm(fingerprint(example))
        dest=lib/'examples'
        dest.mkdir()
        launch(exe,dest,example)
        sources=[dest/n for n in ('Sail.cae','Keel.stp','Strut.cae')]
    else:
        sources=[local(input('纯几何文件 / Trusted CAE, STEP, STP: '))]
    for source in sources:
        print(source,'mm')
        expected=fingerprint(source)
        confirm(expected)
        meta=register(lib,exe,source,expected)
        print(meta['label'],meta['geo']['kind'],meta['geo']['counts'])
    print('请重启 abaqus.cmd 并选此目录 / Restart station with',lib)


if __name__=='__main__':
    try:
        main()
    except Exception as exc:
        print('停止 / Stopped',type(exc).__name__,str(exc))
        sys.exit(1)

