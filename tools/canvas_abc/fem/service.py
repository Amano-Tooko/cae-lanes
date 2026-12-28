"""Desktop-only bridge. No command, path, server, job or credential comes from the browser."""
from dataclasses import asdict
import json
from pathlib import Path
import re
import sys
import threading
import time
import uuid

from .workstation import EXAMPLES, OUT, parameters, solve, verify, refinement


def dispatch(p, root, port, workspace, refine=0):
    refinement(refine)
    # Explicit opt-in only. The token belongs to the host, never the iframe.
    from cae_lanes.viewer.quest_http import request
    caps = request(port, 'ping')['capabilities']
    if not all(caps.get(k) for k in ('nodeWait','requestId')):
        raise RuntimeError('Quest API version')
    if not re.fullmatch(r'[A-Za-z]:[\w.\\-]+',sys.executable):
        raise ValueError('This Windows bridge needs a simple local interpreter path')
    root.mkdir(parents=True)
    folder = workspace / ('plate-'+uuid.uuid4().hex)
    folder.mkdir()
    (folder/'params.json').write_text(json.dumps(asdict(p)), encoding='ascii')
    (folder/'run.py').write_text(
        f'from pathlib import Path\nimport runpy,sys\nsys.argv=["workstation.py","out","--input","params.json","--refine","{refine}"]\n'
        + 'runpy.run_path('+repr(str(Path(__file__).with_name('workstation.py').resolve()))+',run_name="__main__")\n',
        encoding='utf8')
    ws = workspace.as_posix()
    body = dict(command=sys.executable+' -B run.py', cwd=folder.as_posix(), title='cae-lanes plate CCX',
                expectMinutes=2, requestId=str(uuid.uuid4()), autoFix=False,
                success='"CCX_RECHECKED"', by='cae-lanes:viewer')
    (root/'request.json').write_text(json.dumps(body),encoding='ascii')
    ack = request(port, 'run', dict(ws=ws), body)
    (root/'ack.json').write_text(json.dumps(ack),encoding='ascii')
    if ack.get('gate') == 'pending-confirm' or not ack.get('jobId'):
        raise RuntimeError('Quest approval required or rejected')
    target = dict(jobId=ack['jobId'], node=ack['nodeId'])
    deadline = time.monotonic()+360
    while time.monotonic() < deadline:
        event = request(port, 'node', dict(ws=ws, wait=2, **target))
        if event.get('jobId') != target['jobId']:
            raise RuntimeError('Quest job changed')
        if event.get('waitExpired') or event.get('status') in ('running','queued','pending','dispatched'):
            time.sleep(.15)
            continue
        (root/'receipt.json').write_text(json.dumps(event),encoding='ascii')
        if (event.get('status'),event.get('verdict'),event.get('exitCode')) != ('completed','ok',0):
            raise RuntimeError('Quest job failed')
        return folder/'out/custom', target['jobId']
    raise TimeoutError('Check Quest before resubmitting')


class Checks:
    def __init__(self, library=None, quest=None):
        self.lock = threading.Lock()
        self.library = library
        self.quest = quest
        self.work = OUT/'local'/uuid.uuid4().hex
        self.cache = {}

    def options(self):
        return dict(quest=bool(self.quest), library=bool(self.library))

    def compare(self, values, mode, refine=0):
        refinement(refine)
        p = parameters(values)
        if mode == 'saved' and self.library:
            if refine:
                raise LookupError('No archived custom refinement')
            name = next((k for k,v in EXAMPLES.items() if p == v),None)
            if not name:
                raise LookupError('No matching receipt')
            r = json.loads((self.library/'receipt.json').read_bytes())
            if (r['status'],r['verdict'],r['exitCode']) != ('completed','ok',0) or not r['jobId']:
                raise ValueError('Quest result is not complete')
            folder, job = self.library/name, r['jobId']
        elif mode == 'direct' or (mode == 'quest' and self.quest):
            key = (p,mode,refine)
            if key not in self.cache:
                self.cache[key] = None  # never repeat an uncertain submission
                root = self.work/uuid.uuid4().hex
                if mode == 'direct':
                    try:
                        solve(p,root,refine)
                    except Exception:
                        del self.cache[key]
                        raise
                    self.cache[key] = (root,None)
                else:
                    self.cache[key] = dispatch(p,root,*self.quest,refine=refine)
            if not self.cache[key]:
                raise RuntimeError('Inspect the previous run')
            folder,job = self.cache[key]
        else:
            raise ValueError('Unsupported mode')
        report = verify(p,folder,refine)
        return dict(report=report, job=job, source=mode)
