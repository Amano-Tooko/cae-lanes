"""Optional real Pocket v1 test. Uses only Quest's disposable sandbox, no installed profile."""
from contextlib import contextmanager
from copy import deepcopy
import argparse
import json
import os
from pathlib import Path
from unittest.mock import patch
import secrets
import sqlite3
import subprocess
import sys
import time

import desktop
from station import gateway
from test_station import call

OUT = desktop.OUT.parent/'quest-qa'
SAMPLE = dict(projectId='a'*32, revision=1, requestId='b'*32, caseId='plate-hole',
              params=dict(p=dict(length=300,width=100,diameter=20,thickness=1,
                                 young=210000,poisson=.3,traction=10),
                          refine=0,load=dict(kind='traction',value=10)))


@contextmanager
def sandbox(tree):
    tree = tree.resolve()
    script = tree/'examples/pocket-quest/sandbox.mjs'
    assert script.is_file() and (tree/'lib/pocket_quest.py').is_file()
    sys.path.insert(0, str(tree/'lib'))
    # Its own SIGINT handler stops its own child. stdin closes even on a test failure.
    launcher = """import {pathToFileURL} from 'node:url';
    process.stdin.once('end',()=>process.emit('SIGINT')).resume()
    await import(pathToFileURL(process.argv[1]))"""
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith(('QUEST_', 'DSH_'))}
    with subprocess.Popen(['node','--input-type=module','-e',launcher,str(script)],
                          stdin=subprocess.PIPE,stdout=subprocess.PIPE,env=env) as proc:
        try:
            cfg = json.loads(proc.stdout.readline())
            yield Path(cfg['quest_home']), cfg['port']
        finally:
            proc.stdin.close()
            assert proc.wait(timeout=20)==0


@contextmanager
def lab(tree, *, emulator=False):
    OUT.mkdir(parents=True,exist_ok=True)
    root = OUT/secrets.token_hex(6)
    root.mkdir()
    print('LAB', root.name, flush=True)
    with sandbox(tree) as config, desktop.server(root) as pc, gateway(pc,emulator,pocket=config) as link:
        assert link.bridge, link.engines.get('CalculiX')
        yield link, root/'quest-v1'


def pair(link, client):
    code = link.control('issue')['pair'].split('-')[1]
    return call(link.port,'/pair',dict(code=code,client=client))['token']


def exercise(tree, fixture=None):
    if fixture:
        assert json.loads(fixture.read_text(encoding='utf-8-sig'))==SAMPLE
        print('CONTRACT_OK submit.json')
    # An absent Python module must not disable ordinary pairing or enable /quest.
    OUT.mkdir(parents=True,exist_ok=True)
    with patch.dict(sys.modules,{'pocket_quest':None}), desktop.server(OUT) as host, \
            gateway(host,engines={'CalculiX':'ready'},pocket=(OUT,1)) as direct:
        assert not direct.bridge
        user=pair(direct,secrets.token_hex(32))
        options=call(direct.port,'/fem-options',token=user)
        assert options['ccx'] and 'pocketQuest' not in options and not options['quest']
        call(direct.port,'/quest',{},user,403)
        print('OPTIONAL_OK missing module, direct available')
    with lab(tree) as (link,root):
        owner = secrets.token_hex(32)
        token, other = pair(link,owner), pair(link,secrets.token_hex(32))
        def op(name,payload,who=token):
            result=call(link.port,'/quest',dict(op=name,payload=payload),who)
            assert not any(x in json.dumps(result) for x in ['.token','runner.py','\\\\','/home/','"raw"',owner,token])
            return result
        assert op('capabilities',{})['available']
        assert call(link.port,'/fem-options',token=token)['pocketQuest']['cases']==['plate-hole']
        call(link.port,'/quest',{},expected=403)
        assert call(link.port,'/quest',dict(op='list',payload={},binding_id='attack'),token)['error']=='invalid-request'
        for bad in (dict(command='test'), dict(caseId='solid'),dict(revision=True),
                    dict(params=dict(SAMPLE['params'],path='file')),dict(params=dict(SAMPLE['params'],load=dict(kind='force',value=10)))):
            assert op('submit',dict(SAMPLE,**bad))['error']=='invalid-request'
        for index in (1,2):
            data=deepcopy(SAMPLE)
            data.update(requestId=secrets.token_hex(16),revision=index)
            if index==2:
                data['params']['p'].update(length=100,thickness=5,diameter=10)
            row=op('submit',data)
            print('SUBMIT',row,flush=True)
            assert row['ok']
            job=row['jobId']
            key=dict(projectId=data['projectId'],revision=index)
            query=dict(key,jobId=job)
            assert op('submit',data)['jobId']==job
            assert op('submit',dict(data,params=dict(data['params'],refine=1)))['error']=='request-conflict'
            assert op('list',key)['jobs'][0]['jobId']==job
            assert op('get',query,other)['error']=='forbidden'
            if index==2:
                assert op('result',previous)['error']=='forbidden'
            for _ in range(100):
                row=op('get',query)
                assert row['ok'],row
                if row['state'] in ('failed','completed'):
                    break
                time.sleep(1)
            print('FINAL',row,flush=True)
            assert row['state']=='completed' and row['verdict']==('passed' if index==1 else 'failed')
            if index==2:
                assert row['reason']=='not-converged'
            previous=dict(query,resultRef=row['resultRef'])
            assert op('result',dict(previous,resultRef='c'*32))['ok'] is False
            answer=op('result',previous)
            assert answer['ok'],answer
            report=answer['report']
            assert report['passed']==(index==1)
            from fem.workstation import parameters, verify
            raw=verify(parameters(data['params']['p']),root/job/'out')
            assert all(raw[k]==v for k,v in report.items())
            print('RAW_OK',job,report['levels'][-1]['ccx']['crown_s11_MPa'],report['checks'],flush=True)
        # A malicious or inconsistent upstream reply is never forwarded as a pass.
        with patch.object(link.bridge.adapter,'handle',return_value=dict(answer,verdict='passed',reason=None)):
            assert op('result',previous)['error']=='integrity-error'
        with patch.object(link.bridge.adapter,'handle',return_value=dict(answer,jobId='f'*32)):
            assert op('result',previous)['error']=='integrity-error'
        with patch.object(link.bridge.adapter,'handle',side_effect=RuntimeError('internal-path')):
            assert op('result',previous)==dict(v=1,ok=False,error='unavailable')
        with sqlite3.connect(root/'pocket.sqlite') as db:
            ids=db.execute('SELECT id,node,execution FROM jobs').fetchall()
            assert len(ids)==2
            print('JOB_IDS',ids)
        assert op('result',previous,other)['error']=='forbidden'
        call(link.port,'/unpair',{},token)
        call(link.port,'/quest',dict(op='list',payload=key),token,403)
        assert op('result',previous,pair(link,owner))['error']=='forbidden'
        def revoke_mid_request(*_):
            link.control('revoke')
            return dict(v=1,ok=True,available=True,cases=['plate-hole'])
        with patch.object(link.bridge.adapter,'handle',side_effect=revoke_mid_request):
            assert op('capabilities',{},other)['error']=='forbidden'
        call(link.port,'/quest',dict(op='list',payload=key),other,403)
        print('QUEST_OK duplicate conflict, invalid model, wrong device, previous revision, revoke, re-pair')


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('sandbox_tree',type=Path)
    cli.add_argument('--fixture',type=Path)
    args=cli.parse_args()
    exercise(args.sandbox_tree,args.fixture)
