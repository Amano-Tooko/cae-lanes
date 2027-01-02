"""Read-only verifier. Call with an extracted geometry library, never starts CAE."""
from pathlib import Path
import json
import sys
from copy import deepcopy
from pure_geo import Library, read, key, verify_mesh, fingerprint, geometry


def audit(lib):
    catalog=Library(lib)
    proofs=[]
    for rev,(folder,m) in catalog.items.items():
        g=geometry(m['geo'])
        assert g==read(folder/'geometry.json') and g['counts']==[0,0]
        assert fingerprint(folder/'worker.py')==m['worker']
        # CAE modifies scratch MDB metadata on open. original.cae stays immutable.
        assert fingerprint(folder/('original.'+m['format']))==m['source']
        if m['format']=='stp':
            assert fingerprint(folder/'source.stp')==m['source']
        for receipt in sorted(folder.glob('*/*/done.json')):
            run=receipt.parent
            state,_,_=catalog.state(rev,run.parent.name)
            req=read(run/'request.json')
            out=read(receipt)
            assert key(req)==out['request']==(run/'started').read_text('ascii')
            assert fingerprint(run/'worker.py')==m['worker']
            if m['format']=='stp':
                assert fingerprint(run/'source.stp')==m['source']
            args=read(run/'settings.json')
            assert args['geometry']==g and args['settings']==req['settings']
            assert g==read(run/'geometry.json')
            for f in ('Mesh.inp','mesh.json','Mesh.cae'):
                assert fingerprint(run/f)==out[f]
            mesh=read(run/'mesh.json')
            assert [len(mesh[x]) for x in ('nodes','elements')]==out['counts']
            assert verify_mesh(g,req['settings'],mesh,(run/'Mesh.inp').read_bytes())==out['minimum']
            # Mutations only in memory: reject same-size wrong selections and changed exports.
            raw=(run/'Mesh.inp').read_bytes()
            bad=deepcopy(mesh)
            points=bad['mapping']['point']
            points[0],points[-1]=points[-1],points[0]
            for model,deck in [(bad,raw),(mesh,raw.replace(b'*Elastic',b'*Missing'))]:
                try:
                    verify_mesh(g,req['settings'],model,deck)
                except ValueError:
                    pass
                else:
                    raise AssertionError('incorrect mapping or export accepted')
            if int(run.name)==state['run']:
                assert state['proof']==out['Mesh.inp']
            proofs.append(dict(source=m['label'],round=req['run'],element=req['settings']['element'],
                               size=req['settings']['size'],zero=g['counts'],counts=out['counts'],
                               minMeasure=out['minimum'],inp=out['Mesh.inp']))
    assert proofs and not list(catalog.pending())
    print(json.dumps(proofs,ensure_ascii=False,indent=2))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('Requires assertions')
    for library in sys.argv[1:]:
        audit(Path(library).resolve(strict=True))
