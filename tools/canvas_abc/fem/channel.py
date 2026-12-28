"""Local, version-bound receipts. The client supplies only typed data, never commands."""
from pathlib import Path
import json
import math
import re
import time
import uuid

from .workstation import OUT, solve, verify, parameters, refinement


def put(path, data):
    temp = path.with_suffix('.'+uuid.uuid4().hex)
    temp.write_text(json.dumps(data,allow_nan=False),encoding='ascii')
    temp.replace(path)


def get(path):
    return json.loads(path.read_bytes())


def key(v):
    if not isinstance(v, str) or not re.fullmatch('[0-9a-f]{32}',v):
        raise ValueError('Invalid id')
    return v


def mailbox(slot):
    return OUT/'channel'/key(slot)


def validate(d):
    if type(d) is not dict or set(d)-{'refine'}!={'mode','p','editor','revision','id','project','version','load','text','summary'}:
        raise ValueError()
    for k in ('project','revision','id'):
        key(d[k])
    if type(d['version']) is not int or d['version']<1 or d['editor'] not in ('a','b','c'):
        raise ValueError()
    if not isinstance(d['mode'],str) or d['mode'] not in ('saved','direct','quest','codex'):
        raise ValueError()
    if not isinstance(d['text'],str) or len(d['text'])>500 or not isinstance(d['summary'],str) or len(d['summary'])>350:
        raise ValueError()
    if d['mode']!='codex' and (d['text'] or d['summary']):
        raise ValueError()
    refinement(d.get('refine',0))
    p=parameters(d['p'])
    a=d['load']
    if type(a) is not dict or a.get('kind') not in ('traction','force'):
        raise ValueError()
    force=a['kind']=='force'
    expected={'kind':a['kind'],'unit':'N' if force else 'MPa','direction':'±X',
              'edges':'left/right','symmetry':'Ux(0,y)=Uy(x,0)=0'}
    if (type(a.get('value')) not in (int,float) or a!={**expected,'value':a['value']} or
        not math.isclose(a['value'],p.force*2 if force else p.traction,rel_tol=1e-10)):
        raise ValueError('Load mismatch')
    return p


def record(req, status, **kw):
    return dict(id=req['id'],project=req['project'],version=req['version'],load=req['load'],
                revision=req['revision'],refine=req.get('refine',0),status=status,**kw)


def process(server, req, poll):
    p=validate(req)
    checks=server.checks
    mode=req['mode']
    folder=server.root/'study'/req['id']
    slot=server.slot
    with server.lock:
        if folder.exists():
            if get(folder/'request.json')!=req:
                raise ValueError('Changed request')
            if (folder/'response.json').is_file():
                return get(folder/'response.json')
            if (folder/'external').exists():
                dest=mailbox((folder/'external').read_text('ascii'))
                if mode=='codex':
                    answer=dest/'codex'/req['id']/'reply.json'
                    if answer.exists():
                        a=get(answer)
                        if a['id']!=req['id'] or not isinstance(a['text'],str) or len(a['text'])>1000:
                            raise ValueError()
                        return record(req,'done',answer=a)
                elif (dest/'final.json').exists():
                    j=get(dest/'job.json')
                    if get(dest/'request.json')!=req or not get(dest/'final.json')['ok']:
                        return record(req,'failed',reason='Quest 任务未产出有效数据')
                    result=dict(job=j['jobId'],source=mode,report=verify(p,dest/'ccx',req.get('refine',0)))
                    response=record(req,'done',result=result)
                    put(folder/'response.json',response)
                    return response
                elif time.time()-(dest/'request.json').stat().st_mtime>720:
                    return record(req,'failed',reason='未收到任务回执，请查看 Quest')
            elif (folder/'instance').read_text('ascii')!=checks.work.name:
                return record(req,'failed',reason='工作站曾关闭，请核对原任务')
            return record(req,'running')
        if poll:
            return record(req,'unknown')
        if mode=='codex' and not slot:
            raise ValueError()
        folder.mkdir(parents=True)
        put(folder/'request.json',req)
        (folder/'instance').write_text(checks.work.name,encoding='ascii')
        if mode=='codex' or (mode=='quest' and not checks.quest and slot):
            dest=mailbox(slot)
            if mode=='codex':
                box=dest/'codex'/key(req['id'])
                box.mkdir(parents=True)
                put(box/'request.json',req)
            else:
                if not armed(slot):
                    response=record(req,'failed',reason='Quest 接收位未开启或已使用。可切换工作站复算。')
                    put(folder/'response.json',response)
                    return response
                (dest/'claimed').touch(exist_ok=False)
                put(dest/'request.json',req)
            (folder/'external').write_text(slot,encoding='ascii')
            return record(req,'running')
    try:
        with checks.lock:
            result=checks.compare(req['p'],mode,req['refine']) if req.get('refine') else checks.compare(req['p'],mode)
        response=record(req,'done',result=result)
    except LookupError:
        response=record(req,'failed',reason='没有同参数的历史记录，请点击工作站复算。')
    except Exception:
        response=record(req,'failed',reason='未取得有效复核，检查求解器、原始文件或 Quest 审批。')
    put(folder/'response.json',response)
    return response


def armed(slot):
    folder=mailbox(slot)
    return ((folder/'job.json').is_file() and not (folder/'claimed').exists()
            and (folder/'waiting').exists() and time.time()-(folder/'waiting').stat().st_mtime<10)


def receive(slot, seconds):
    folder=mailbox(slot)
    folder.mkdir(exist_ok=True,parents=True)
    (folder/'started').touch(exist_ok=False)
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        if (folder/'request.json').exists():
            try:
                req=get(folder/'request.json')
                p=validate(req)
                if req['mode']!='quest':
                    raise ValueError()
                result=solve(p,folder/'ccx',req.get('refine',0))
                print('CCX_RECHECKED',result['checks'],flush=True)
                put(folder/'final.json',{'ok':True})
            except Exception:
                put(folder/'final.json',{'ok':False})
                raise
            return
        (folder/'waiting').touch()
        time.sleep(.5)
    raise TimeoutError('No submission')
