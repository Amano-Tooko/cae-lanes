"""Loopback-only Pocket gateway. Separate control and tunnel ports, per-device jobs."""
from contextlib import contextmanager
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import math
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

import desktop


def probe():
    from cae_lanes import config
    state = {}
    # Check the runtime in a disposable interpreter, never run a commercial tool.
    gmsh_test = """import gmsh
gmsh.initialize([],readConfigFiles=False)
gmsh.option.setNumber('General.Terminal',0)
gmsh.model.occ.addBox(0,0,0,1,1,1)
gmsh.model.occ.synchronize()
gmsh.model.mesh.generate(3)
assert len(gmsh.model.mesh.getElements(3)[0])
gmsh.finalize()"""
    def executable(name):
        return bool(name and (Path(name).is_file() or shutil.which(str(name))))

    try:
        import importlib.util
        state['Gmsh'] = 'detected' if importlib.util.find_spec('gmsh') else 'missing'
        if state['Gmsh'] == 'detected':
            proc = subprocess.run([sys.executable, '-B', '-c', gmsh_test],
                                  timeout=15, capture_output=True)
            if not proc.returncode:
                state['Gmsh'] = 'ready'
    except (ImportError, OSError, subprocess.TimeoutExpired):
        state['Gmsh'] = 'unverified'
    try:
        cmd = config.ccx_command(strict=True)
        state['CalculiX'] = 'detected' if cmd else 'missing'
        if cmd:
            proc = subprocess.run([*cmd, '-v'], timeout=12, capture_output=True)
            if proc.returncode in (0, 201) and re.search(rb'Version\s+\d+\.\d+', proc.stdout + proc.stderr, re.I):
                state['CalculiX'] = 'ready'
    except (OSError, RuntimeError, subprocess.TimeoutExpired):
        state['CalculiX'] = 'unverified'
    for name, path in [('Abaqus', 'abaqus'), ('MSC Nastran', config.NASTRAN_EXE),
                       ('COMSOL', config.COMSOL_BATCH)]:
        state[name] = 'detected' if executable(path) else 'missing'
    return state


class Link:
    def __init__(self, host, engines, clock=time.monotonic):
        self.host = host
        self.engines = engines
        self.clock = clock
        self.lock = threading.Lock()
        self.code = None
        self.attempts = 0
        self.sessions = {}
        self.bridge = None
        self.scopes = {}
        self.port = 0
        self.deadline = 0
        self.generation = 0

    def scope(self, owner):
        from fem.service import Checks
        if owner not in self.scopes:
            h = self.host
            ready = self.engines['CalculiX'] == 'ready'
            solid = ready and h.solids and self.engines['Gmsh'] == 'ready'
            self.scopes[owner] = SimpleNamespace(
                root=h.root/'phones'/owner, lock=h.lock, volume_lock=h.volume_lock,
                checks=Checks(h.checks.library, h.checks.quest), slot=h.slot, solids=solid,
                fixture=h.fixture if solid else None, ccx=ready)
        return self.scopes[owner]

    def cleanup(self):
        now = self.clock()
        if now >= self.deadline:
            self.code = None
        self.sessions = {k:v for k,v in self.sessions.items() if v[1] > now}

    def control(self, action):
        with self.lock:
            self.cleanup()
            if action == 'issue':
                self.code = f'{secrets.randbelow(10**12):012d}'
                self.generation += 1
                self.attempts = 6
                self.deadline = self.clock() + 120
            elif action == 'revoke':
                self.code = None
                self.sessions.clear()
            elif action != 'status':
                raise ValueError()
            result = dict(generation=self.generation, engines=self.engines, port=self.port, devices=len(self.sessions),
                          ttl=max(0, math.ceil(self.deadline-self.clock())) if self.code else 0)
            if self.code and action == 'issue':
                result['pair'] = f'{self.port}-{self.code}'
                try:
                    import qrcode
                    qr = qrcode.QRCode(border=4)
                    qr.add_data('CAE1:' + result['pair'])
                    qr.make()
                    result['pixels'] = qr.get_matrix()
                except ImportError:
                    result['pixels'] = []
            return result

    def exchange(self, data):
        if (type(data) is not dict or set(data) != {'code', 'client'}
                or not isinstance(data['code'], str) or not re.fullmatch('[0-9]{12}', data['code'])
                or not isinstance(data['client'], str) or not re.fullmatch('[a-f0-9]{64}', data['client'])):
            raise ValueError()
        with self.lock:
            self.cleanup()
            if not self.code:
                return 410, {}
            if not secrets.compare_digest(self.code, data['code']):
                self.attempts -= 1
                if self.attempts <= 0:
                    self.code = None
                return 403, {}
            self.code = None
            # A client nonce can only recover its namespace after fresh consent.
            # A nonce alone never grants access. No credential is written on the PC.
            owner = sha256(data['client'].encode('ascii')).hexdigest()
            self.sessions = {k:v for k,v in self.sessions.items() if v[0] != owner}
            secret = secrets.token_hex(32)
            self.sessions[secret] = (owner, self.clock()+3600, secrets.token_hex(16), {})
            return 200, dict(token=secret, seconds=3600)

    def permission(self, binding, project, revision):
        with self.lock:
            self.cleanup()
            for _, _, key, revisions in self.sessions.values():
                if key == binding:
                    return (project is None and revision is None or
                            project in revisions and revisions[project] == revision)
            return False

    def context(self, headers, project=None, revision=None, advance=False):
        # The device nonce scopes legacy jobs. Quest scope is unique to this live pairing.
        with self.lock:
            self.cleanup()
            entry = self.sessions.get(headers.get('X-CAE-Phone'))
            if not entry:
                return None
            _, _, key, revisions = entry
            if project is not None:
                if advance and revision > revisions.get(project, 0):
                    revisions[project] = revision
                if revisions.get(project) != revision:
                    return None
            return key

    def authorize(self, headers, revoke=False):
        keys = headers.get_all('X-CAE-Phone', [])
        if len(keys) != 1 or not re.fullmatch('[0-9a-f]{64}', keys[0]):
            return None
        with self.lock:
            self.cleanup()
            entry = self.sessions.get(keys[0])
            if not entry:
                return None
            if revoke:
                del self.sessions[keys[0]]
            return self.scope(entry[0])


class Gateway(desktop.Handler):
    """This listener never serves HTML, cookies or desktop session tokens."""
    def gate(self):
        return self.valid() and not self.headers.get_all('Origin') and not self.headers.get_all('Cookie')

    def do_GET(self):
        if not self.gate():
            return self.response(403)
        target = self.server.link.authorize(self.headers)
        if not target:
            return self.response(403)
        if self.path == '/fem-options':
            from fem.channel import armed
            opts = target.checks.options()
            link = self.server.link
            if link.bridge:
                cap = link.bridge.call(self.headers, {'op':'capabilities','payload':{}})
                if cap.get('available'):
                    opts['pocketQuest'] = cap
            return self.response(200, dict(opts, solid=target.solids, solidRef=1, ccx=target.ccx,
                engines=self.server.link.engines, coupled=bool(target.fixture), ai=bool(target.slot),
                quest=opts['quest'] or bool(target.slot and armed(target.slot))))
        if self.path == '/solid-fixture' and target.fixture:
            return self.response(200, target.fixture['model'])
        self.response(404)

    def do_POST(self):
        if not self.gate() or self.headers.get_all('Content-Type') != ['application/json']:
            return self.response(403)
        if self.path == '/pair':
            if self.headers.get_all('X-CAE-Phone'):
                return self.response(403)
            try:
                return self.response(*self.server.link.exchange(self.read_json(180)))
            except (ValueError, RecursionError, OSError):
                return self.response(400)
        target = self.server.link.authorize(self.headers, self.path == '/unpair')
        if not target:
            return self.response(403)
        if self.path == '/unpair':
            return self.response(200, {'removed': True})
        if self.path == '/quest' and self.server.link.bridge:
            try:
                body = self.read_json(4096)
            except (ValueError, RecursionError, OSError):
                return self.response(400)
            return self.response(200, self.server.link.bridge.call(self.headers, body))
        if ((self.path == '/solid-job' and target.solids)
                or (self.path in ('/ccx', '/check') and target.ccx)):
            return self.jobs(target, True)
        self.response(403)


@contextmanager
def gateway(host, emulator=False, port=0, engines=None, *, pocket=None):
    link = Link(host, engines or probe())
    if pocket and link.engines['CalculiX'] == 'ready':
        from fem.quest_gateway import Bridge
        try:
            link.bridge = Bridge(link, *pocket)
        except (ImportError, OSError, ValueError, RuntimeError):
            # No dependency or retry on the normal offline and direct paths.
            link.bridge = None
    with ThreadingHTTPServer(('127.0.0.1', port), Gateway) as mobile:
        link.port = mobile.server_port
        mobile.host = ('10.0.2.2:' if emulator else '127.0.0.1:') + str(link.port)
        mobile.link = host.link = link
        thread = threading.Thread(target=mobile.serve_forever, daemon=True)
        thread.start()
        try:
            yield link
        finally:
            mobile.shutdown()
            thread.join()
            link.control('revoke')
            host.link = None


if __name__ == '__main__':
    import uuid
    import argparse
    cli = argparse.ArgumentParser(add_help=False)
    cli.add_argument('--resume', type=desktop.key, help='Reuse the previous session and phone port')
    args, flags = cli.parse_known_args()
    if '--help' not in flags and '-h' not in flags:
        if not desktop.PAGE.is_file() or not (desktop.OUT/'cad04'/'CAE工程台.html').is_file():
            raise SystemExit('Prepare Pocket assets first. See docs/pocket/BUILD.md (Web and shared assets).')
    desktop.main(['resume' if args.resume else 'serve', args.resume or uuid.uuid4().hex,
                  '--phone', '--solids', '--open', *flags])
