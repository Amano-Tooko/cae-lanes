"""Bind a local STEP reply to one verified, read canvas submission. No network CAD imports."""
import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import uuid


LIMIT = 32*1024*1024
MIME = {'mesh':'application/json', 'step':'application/octet-stream',
        'sketch':'image/png', 'draft':'application/json'}
NAMES = {'mesh':'model.json','step':'part.step','sketch':'drawing.png','draft':'draft.json'}


def encode(obj):
    return json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()


def tessellate(shape, mid=None):
    # Face-local vertices preserve sharp edges. Highlight only planar faces created
    # at the cut. OCCT computes the section and caps before tessellation.
    pts, groups = [], [[], []]
    for face in shape.faces():
        box = face.bounding_box()
        cap = mid is not None and max(abs(box.min.Y-mid),abs(box.max.Y-mid)) < 1e-6
        verts, triangles = face.tessellate(.025,.13)
        offset=len(pts)//3
        if offset+len(verts)>360000:
            raise ValueError('Preview exceeds the local vertex budget')
        pts.extend(round(x,7) for point in verts for x in point)
        groups[int(cap)].extend(offset+j for tri in triangles for j in tri)
    if not pts or not groups[0]:
        raise ValueError('Empty triangulation')
    return dict(vertices=pts,surface=groups[0],cut=groups[1])


def centered_plate(shape):
    """Recognize only one axis-aligned rectangular solid with a centred Z through bore."""
    from build123d import GeomType
    faces = list(shape.faces())
    if len(shape.solids()) != 1 or len(faces) != 7:
        return None
    planes = [f for f in faces if f.geom_type == GeomType.PLANE]
    cylinders = [f for f in faces if f.geom_type == GeomType.CYLINDER]
    if len(planes) != 6 or len(cylinders) != 1:
        return None
    sides = {tuple(round(v, 7) for v in f.normal_at()) for f in planes}
    if sides != {(s if k == 0 else 0,s if k == 1 else 0,s if k == 2 else 0)
                 for s in (-1,1) for k in range(3)}:
        return None
    outer, hole = shape.bounding_box(), cylinders[0].bounding_box()
    length, width, thickness = outer.size
    d = cylinders[0].radius * 2
    if (math.dist(outer.center(), hole.center()) > 1e-6 or
            math.dist(hole.size, [d,d,thickness]) > 1e-6 or
            not 0 < d < min(length, width) or
            not math.isclose(shape.volume, (length*width-math.pi*d*d/4)*thickness, rel_tol=1e-8)):
        return None
    return dict(length=length, width=width, thickness=thickness, diameter=d)


def geometry(path):
    from build123d import import_step, Align, Pos, Box
    shape=import_step(str(path))
    solids=shape.solids()
    if not solids or not shape.is_valid or shape.volume<=0:
        raise ValueError('STEP must contain a valid solid')
    bbox=shape.bounding_box()
    w,d,h=bbox.size
    x,y,z=bbox.center()
    if not all(0<n<1e6 and math.isfinite(n) for n in (w,d,h)):
        raise ValueError('Invalid STEP extents')
    plate=centered_plate(shape)
    body=tessellate(shape)
    half=None
    try:
        clip=Pos(x,y,z)*Box(w+2,d+2,h+2,align=(Align.CENTER,Align.MIN,Align.CENTER))
        common=shape & clip
        if common and common.is_valid and common.volume>0:
            candidate=tessellate(common,y)
            if candidate['cut']:
                half=candidate
    except (ValueError,RuntimeError,TypeError):
        # Never substitute an uncapped preview when a section cannot be made.
        pass
    return dict(mm=[w,d,h],center=[x,y,z],solids=len(solids),volume=shape.volume,
                whole=body,half=half,plate=plate)


def deliver(root,ticket,step,title,note):
    from desktop import check, key, publish
    folder=root/key(ticket)
    if not (folder/'read').is_file() or (root/'active').read_text('ascii')!=ticket:
        raise ValueError('Expected the active submission after Codex read it')
    if not title.strip() or len(title)>52 or len(note)>220:
        raise ValueError('Check display title or note length')
    check(folder)
    mode=json.loads((folder/'draft.json').read_bytes())['mode']
    if mode not in ('a','b','c') or step.suffix.lower() not in ('.step','.stp') or not 0<step.stat().st_size<=LIMIT:
        raise ValueError('Invalid editor or STEP')
    payload=step.read_bytes()
    if not payload.startswith(b'ISO-10303-21;') or not payload.rstrip().endswith(b'END-ISO-10303-21;'):
        raise ValueError('Incomplete STEP exchange file')
    with TemporaryDirectory(dir=folder) as temp:
        path=Path(temp)/'part.step'
        path.write_bytes(payload)
        mesh=geometry(path)
    mesh.update(title=title,note=note)
    raw=encode(mesh)
    if len(raw)>LIMIT:
        raise ValueError('Mesh too large')
    revision=uuid.uuid4().hex
    dest=folder/revision
    dest.mkdir()
    publish(dest/'part.step',payload)
    publish(dest/'model.json',raw)
    check(folder)
    hashes=json.loads((folder/'ready.json').read_bytes())
    hashes.update({'part.step':sha256(payload).hexdigest(),'model.json':sha256(raw).hexdigest()})
    record=dict(ticket=ticket,revision=revision,title=title,hashes=hashes,plate=bool(mesh['plate']))
    if (root/'active').read_text('ascii')!=ticket:
        raise ValueError('The active submission changed while preparing the reply')
    publish(root/('result-'+mode+'.json'),encode(record))
    return dict(mode=mode,ticket=ticket,revision=revision,mm=mesh['mm'],
                triangles=len(mesh['whole']['surface'])//3,section=bool(mesh['half']))


def record(root,mode):
    if mode not in ('a','b','c'):
        raise ValueError('Unknown editor')
    data=json.loads((root/('result-'+mode+'.json')).read_bytes())
    for k in ('ticket','revision'):
        if not re.fullmatch('[0-9a-f]{32}',data[k]):
            raise ValueError('Invalid identifier')
    return data


def catalog(root):
    entries={}
    for mode in 'abc':
        try:
            entry=record(root,mode)
            entries[mode]={k:entry[k] for k in ('ticket','revision','title')}
            if entry.get('plate'):
                entries[mode]['plate']=True
        except (KeyError,ValueError,OSError,TypeError):
            continue
    return entries


def asset(root,mode,revision,kind):
    data=record(root,mode)
    if data['revision']!=revision:
        raise ValueError('Stale model')
    folder=root/data['ticket']
    if kind in ('step','mesh'):
        folder=folder/data['revision']
    name=NAMES[kind]
    path=folder/name
    if path.resolve()!=path.absolute() or path.stat().st_size>LIMIT:
        raise ValueError('Invalid asset')
    buf=path.read_bytes()
    if sha256(buf).hexdigest()!=data['hashes'][name]:
        raise ValueError('Damaged model')
    return buf


if __name__=='__main__':
    from desktop import INBOX,key
    cli=argparse.ArgumentParser()
    cli.add_argument('session',type=key)
    cli.add_argument('ticket',type=key)
    cli.add_argument('step',type=Path)
    cli.add_argument('--title',default='返回模型')
    cli.add_argument('--note',default='')
    args=cli.parse_args()
    print(deliver(INBOX/args.session,args.ticket,args.step,args.title,args.note))
