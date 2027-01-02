"""Run against the extracted kit in a clean interpreter. Never starts a commercial product."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import secrets
import sys
from unittest.mock import patch


def smoke(kit):
    tools=kit/'tools/canvas_abc'
    sys.path[:]=[str(kit),str(tools)]+[p for p in sys.path if 'canvas_abc' not in p]
    from remote_station import Station,desktop,gateway
    from general import Project
    from native_axial import NativeDesk
    from assembly_copy import AssemblyCopy
    import tkinter
    with TemporaryDirectory() as tmp:
        base=Path(tmp).resolve()
        exe=base/'abq2022.bat'
        exe.write_text('@exit /b 99\n')
        lib=base/'parts'
        lib.mkdir()
        f=lib/'Orbit.orbit'
        f.write_bytes((kit/'examples/pocket-workstation/Orbit.orbit').read_bytes())
        with desktop.server(base,solids=True) as app,gateway(app) as link,Station(link).serve() as st:
            assert Path(desktop.__file__).resolve().parent==tools
            assert st.issue().startswith('CAE2:')
            # Simulate the already-authorized transport here. Android tests exercise QR separately.
            user,phone=(secrets.token_hex(16) for _ in range(2))
            st.devices[user]={'device':phone,'revision':1}
            desk=st.solver=NativeDesk(st,base,exe)
            project=Project(desk,lib)
            assert not hasattr(project,'review')
            assert len(project.catalog.orbits)==1
            source=next(iter(project.catalog.orbits))
            edits=dict(skin=1.1,brace=1.65,root='support',seed=2)
            settings=dict(source=source,edits=edits)
            doc,m,r=project.candidate(settings)
            assert r['eligible'] and list(m['info']['counts'][:2])==[96,80]
            print('CHECKED',r['copy'],len(doc),'bytes')
            def send(q,status=200,device=phone):
                actual,data=st.forward(user,device,'/sol101',json.dumps(q))
                assert actual==status,(actual,status)
                if data:return json.loads(data)
            q=dict(op='prepare',geometry=project.geometry,settings=settings,parent=r['copy'],
                   requestId=secrets.token_hex(16))
            with patch.object(desk,'run',side_effect=AssertionError('execution forbidden')) as deny:
                send(q,403,device='wrong')
                send(dict(q,geometry='old'),422)
                send(dict(q,parent='old'),422)
                send(dict(q,settings=dict(settings,edits=dict(edits,root='joint'))),422)
                send(dict(q,command='forbidden'),422)
                send(dict(q,settings=dict(settings,edits=dict(edits,path='forbidden'))),422)
                send(q)
                send(q)
                job,=desk.jobs.values()
                assert job['state']=='approval'
                assert not desk.approve(job['jobId'],False)
                assert job['state']=='failed' and job['reason']=='denied'
                assert send(dict(op='list'))['jobs'][0]['reason']=='denied'
                f.write_bytes(f.read_bytes()+b' ')
                send(dict(q,requestId=secrets.token_hex(16)),422)
                assert len(desk.jobs)==1
                deny.assert_not_called()
                print('KIT_OK catalog, assembly, mesh, conflict, stale, device, duplicate, PC rejection, no solve')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('kit',type=Path)
    smoke(parser.parse_args().kit.resolve(strict=True))
