"""No new solver calls. A real CCX batch is read from the specified local directory."""
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import json
import shutil
import sys
import tempfile
import threading
from uuid import uuid4

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from fem.workstation import OUT, EXAMPLES, verify, parameters, assess, plate
from fem.channel import validate, process
from fem.service import Checks


def reject(func):
    try:
        func()
    except (ValueError,FileNotFoundError,TypeError,KeyError,IndexError):
        return
    raise AssertionError('Expected rejection')


def test(library):
    p=EXAMPLES['square']
    original=verify(p,library/'square')
    assert not original['passed'] and original['checks']['ccx_finite_width'] is None
    assert not original['checks']['ccx_converged'] and not original['checks']['ccx_edge_strain']
    assert verify(EXAMPLES['reference'],library/'reference')['passed']
    reject(lambda:verify(p,library/'square',2))
    reject(lambda:parameters({**original['plate'],'path':'other'}))
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        tmp=Path(tmp)
        folder=tmp/'ccx'
        shutil.copytree(library/'square',folder)
        for name in ('48/plate.dat','24/plate.inp','6/mesh.json','48/solver.log','report.json'):
            path=folder/name
            data=path.read_bytes()
            path.unlink()
            reject(lambda:verify(p,folder))
            path.write_bytes(data[:len(data)//2])
            reject(lambda:verify(p,folder))
            path.write_bytes(data)
        path=folder/'report.json'
        path.write_text(json.dumps(dict(original,passed=True)))
        reject(lambda:verify(p,folder))
        path=folder/'48/plate.dat'
        lines=path.read_text().splitlines()
        start=next(i for i,s in enumerate(lines) if s.strip().startswith('forces'))
        target=next(i for i in range(start,len(lines)) if lines[i].split() and lines[i].split()[0].isdigit())
        row=lines[target].split()
        row[1]=str(float(row[1])+500)
        lines[target]=' '.join(row)
        path.write_text('\n'.join(lines)+'\n')
        assert not assess(p,folder)['checks']['ccx_equilibrium']
        req=dict(mode='direct',p=original['plate'],editor='a',revision=uuid4().hex,
                 id=uuid4().hex,project=uuid4().hex,version=1,summary='',text='',
                 load=dict(kind='force',value=5000,unit='N',direction='±X',edges='left/right',
                           symmetry='Ux(0,y)=Uy(x,0)=0'))
        assert validate(req)==p
        for d in [dict(refine=True),dict(refine=3),dict(refine='1'),dict(refine=-1),dict(id='..'),dict(load=dict(req['load'],value=2500)),
                  dict(mode='shell'),dict(free='ignored'),dict(p=dict(req['p'],traction=True))]:
            reject(lambda:validate({**req,**d}))
        srv=SimpleNamespace(checks=Checks(),lock=threading.Lock(),root=tmp,slot=None)
        opened=threading.Event();release=threading.Event()
        def work(values,mode):
            opened.set()
            if not release.wait(5):
                raise TimeoutError()
            return dict(report=original,source=mode,job=None)
        with patch.object(srv.checks,'compare',side_effect=work) as mock:
            assert process(srv,req,True)['status']=='unknown'
            t=threading.Thread(target=process,args=(srv,req,False))
            t.start()
            assert opened.wait(3)
            assert process(srv,req,False)['status']=='running'
            release.set();t.join(4)
            assert process(srv,req,True)['status']=='done'
            reject(lambda:process(srv,dict(req,version=2),True))
            assert mock.call_count==1
        with patch.object(srv.checks,'compare',side_effect=RuntimeError()):
            event=process(srv,dict(req,id=uuid4().hex),False)
            assert event['status']=='failed' and 'result' not in event
    print('JOB_TEST_OK: files, edits, imbalance, parameters, duplicates, stale requests, reconnect, failure')


if __name__=='__main__':
    test(Path(sys.argv[1]))
