"""Offline, read-only evidence review for an extracted station and native INP reimports."""
from pathlib import Path
import sys
import numpy as np


def verify(root):
    from assembly28 import Workspace, read, fingerprint, key, validate
    from deck28 import _world
    ws=Workspace(root/'R/demo')
    assert not list(ws.pending())
    for folder,m in ws.files.values():
        assert (root/'R/demo/samples'/m['label']).read_bytes()==(folder/('original.'+m['format'])).read_bytes()
    for f in sorted(ws.root.glob('*/*/done.json')):
        path=f.parent
        req=read(path/'request.json')
        receipt=read(f)
        assert key(req)==receipt['request']
        ws.current(req['owner'])
        validate(ws.parts,req['draft'],req['action'])
        view=ws.readback(path,req,receipt)
        print(path.parent.name[:8],path.name,req['action'],[(i,len(m['nodes']),len(m['elements'])) for i,m in view['meshes'].items()])
        if 'proof' not in view:
            continue
        print(view['audit'])
        p=root/'imports'/path.parent.name[:8]/path.name
        assert fingerprint(p/'Assembly.inp')==view['proof']
        meta=read(p/'round.json')
        assert set(meta['instances'])==set(view['meshes'])
        assert len(meta['constraints'])==view['audit']['ties']+view['audit']['couplings']
        assert len(meta['sections'])==view['audit']['regions']
        assert len(meta['materials'])==view['audit']['materials']
        for item in req['draft']['items']:
            ident=item['id']
            ref=_world(item,view['meshes'][ident])
            actual={n:xyz for n,*xyz in meta['positions'][ident]}
            assert actual.keys()==ref.keys()
            assert all(np.allclose(actual[n],ref[n],rtol=1e-6,atol=1e-5) for n in ref)
    # Cross-check the two independent edits and labels on their own new meshes.
    from copy import deepcopy
    from assembly28 import check_mesh
    for device in ws.root.iterdir():
        if not (device/'1/request.json').exists():
            continue
        last,_=ws.current(device.name)
        if device.name==key('PC-alternate'):
            a,b=[read(device/str(j)/'request.json')['draft'] for j in [1,2]]
            assert a['items'][0]['attrs'][2]['thickness']==1.1
            a['items'][0]['attrs'][2]['thickness']=1.5
            a['items'][0]['local']=[dict(edge=8,size=3)]
            assert a==b and fingerprint(device/'1/I12/mesh.json')==fingerprint(device/'2/I12/mesh.json')
        elif device.name==key('PC-vessel'):
            assert last['meshes']['I18']['kind']==last['meshes']['I19']['kind']=='shell'
            assert last['draft']['items'][0]['source']==last['draft']['items'][1]['source']
            assert 'proof' not in last
        else:
            a,b,c,d=[read(device/str(j)/'request.json')['draft'] for j in [1,2,3,4]]
            assert a==b and c==d
            for item in b['items']:
                assert item['local']==[]
                item['local']=[dict(edge=0,size=3.5)]
            # The fifth request was deliberately disconnected. No deck may be produced.
            assert last['run']==5 and 'proof' not in last
            entries=last['draft']['items']
            assert entries[:2]==d['items'] and len(entries)==5
            assert entries[2]['source']==entries[3]['source'] and entries[3]['hidden']
            assert entries[3]['angle']==45 and entries[3]['t']==[90,50,0]
            assert last['meshes']['I5']['kind']=='solid'
            assert len(last['meshes']['I3']['elements'])>len(last['meshes']['I4']['elements'])
            for n in ('I1','I2'):
                assert fingerprint(device/'4'/n/'mesh.json')==fingerprint(device/'5'/n/'mesh.json')
            try:
                validate(ws.parts,last['draft'],'mesh')
            except ValueError as exc:
                assert 'missing ties' in str(exc)
            else:
                raise AssertionError('disconnected export')
            assert b==d and d['items'][1]['t']==[0,15,0]
            assert [x['angle'] for x in d['items'][0]['attrs'][1]['plies']]==[0,45]
            for j in (2,4):
                mesh=read(device/str(j)/'I1/mesh.json')
                edge=mesh['mapping']['edge']
                assert len(edge[0])==len(edge[2])
                edge[0],edge[2]=edge[2],edge[0]
                try:
                    check_mesh(ws.parts[d['items'][0]['source']],mesh)
                except ValueError:
                    pass
                else:
                    raise AssertionError('wrong edge accepted')
    print('Verified original hashes, native mappings, decks and reimported node positions')


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('requires enabled assertions')
    root=Path(sys.argv[1]).resolve()
    station=root/'R/CAE-Pocket'
    sys.path[:0]=[str(station/'tools/canvas_abc'),str(station)]
    verify(root)
