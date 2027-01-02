"""Opt-in adapter for desktop.py. One bounded worker, versioned requests and idempotent polling."""
import base64
import gzip
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

from fem.channel import key,put,get
from .volume import validate, mesh_study

WORKER=Path(__file__).with_name('volume.py')


def run(server,root):
    coupled=(root/'registered.json').is_file()
    worker=WORKER.with_name('coupled.py') if coupled else WORKER
    try:
        with (root/'worker.log').open('wb') as stream:
            p=subprocess.run([sys.executable,'-B',str(worker)],cwd=root,timeout=780 if coupled else 180,
                             env=os.environ.copy(),stdout=stream,stderr=subprocess.STDOUT,check=False)
        state=get(root/'finished.json')
        if p.returncode or not state['ok']:
            raise ValueError(state.get('reason','求解进程异常。'))
        files=[root/str(i)/'field.json' for i in range(1 if coupled else 3)]
        hashes=[sha256(path.read_bytes()).hexdigest() for path in files]
        put(root/'receipt.json',dict(ok=True,hashes=hashes))
    except Exception as e:
        message=str(e) if isinstance(e,ValueError) else '工作站异常或超时，请核对本机日志。'
        put(root/'receipt.json',dict(ok=False,reason=message))
    finally:
        server.volume_lock.release()


def process(server,body):
    """Keep v1 intact. For v2 hash exact UTF-8 JSON, never re-serialize JS numbers."""
    if type(body)!=dict:
        raise ValueError()
    compact='digest' in body
    start=body.get('action')=='start'
    fields={'id','project','action','index'}
    fields.update({'revision','digest'} if compact else {'params'})
    if compact and start:
        fields.add('source')
    if set(body)!=fields:
        raise ValueError()
    uid=key(body['id'])
    project=key(body['project'])
    root=server.root/'solid'/uid
    meta=dict(id=uid,project=project)
    act=body['action'];i=body['index']
    if act not in ('start','poll','field') or type(i)!=int or i not in range(3):
        raise ValueError()
    if compact:
        revision,digest=body['revision'],body['digest']
        if type(revision)!=int or not 1<=revision<=2**53-1 or not re.fullmatch('[0-9a-f]{64}',digest):
            raise ValueError()
        meta.update(revision=revision,digest=digest)
        head=server.root/'solid'/('project-'+project+'.json')
        def unpack(source):
            if type(source)!=str or len(source)>479000 or sha256(source.encode()).hexdigest()!=digest:
                raise ValueError()
            return json.loads(source)
        if start:
            params=unpack(body['source'])
        else:
            with server.lock:
                if not root.is_dir():
                    return dict(**meta,status='missing')
                ref=get(root/'ref.json')
                if get(head)!=meta or ref['key']!=meta:
                    raise ValueError()
                params=unpack(ref['source'])
    else:
        params=body['params']
    req=dict(id=uid,project=project,params=params)
    coupled=isinstance(params,dict) and params.get('type')=='coupled-v1'
    if coupled:
        from .coupled import check
        if not server.fixture or body['index']!=0:
            raise ValueError()
        check(params,server.fixture['model'])
    elif isinstance(params,dict) and params.get('type')=='mesh-study-1':
        mesh_study(params)
    else:
        validate(req['params'])
    with server.lock:
        if compact and head.exists():
            active=get(head)
            if active!=meta and (not start or revision<=active['revision']):
                raise ValueError('Stale or conflicting revision')
            if active==meta and not root.exists():
                return dict(**meta,status='missing')
        if not root.exists():
            if act!='start':
                return dict(**meta,status='missing')
            if not server.volume_lock.acquire(False):
                return dict(**meta,status='busy')
            try:
                root.mkdir(parents=True)
                if compact:
                    put(root/'ref.json',dict(key=meta,source=body['source']))
                    put(head,meta)
                put(root/'request.json',req)
                if coupled:put(root/'registered.json',server.fixture)
                (root/'instance').write_text(server.checks.work.name,'ascii')
                threading.Thread(target=run,args=(server,root),daemon=True).start()
            except Exception:
                server.volume_lock.release()
                raise
        if compact!=(root/'ref.json').is_file() or compact and (
                get(root/'ref.json')['key']!=meta or get(head)!=meta):
            raise ValueError('Wrong binding')
        if get(root/'request.json')!=req:
            raise ValueError('Changed input')
    if (root/'receipt.json').is_file():
        r=get(root/'receipt.json')
        if r['ok'] is not True:
            return dict(**meta,status='failed',reason=r['reason'])
        if act!='field':
            return dict(**meta,status='done')
        data=(root/str(i)/'field.json').read_bytes()
        if sha256(data).hexdigest()!=r['hashes'][i]:
            return dict(**meta,status='failed',reason='复核后的场数据已改变。')
        return dict(**meta,status='field',index=i,
                    data=base64.b64encode(gzip.compress(data,compresslevel=2)).decode('ascii'))
    if (root/'instance').read_text('ascii')!=server.checks.work.name:
        return dict(**meta,status='failed',reason='工作站重启，未收到原任务结果。')
    progress=root/'progress.json'
    info=get(progress) if progress.is_file() else dict(stage='启动工作站',level=1)
    return dict(**meta,status='running',**info)
