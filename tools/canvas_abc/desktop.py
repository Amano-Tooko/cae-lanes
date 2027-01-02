"""Explicit desktop hand-off to the Codex thread that armed a one-shot Quest wait.

Only the loopback edition has this feature. The offline HTML does not receive
network access, paths or thread credentials.
"""
import argparse
from contextlib import nullcontext
import base64
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import struct
import threading
import time
import uuid

from build import OUT, PAGE, SOURCE
from model_return import catalog, asset, MIME
from prepare_three import VENDOR, PARTS

MODULES = {'/view/'+Path(name).name:VENDOR/Path(name).name for name in PARTS}
MODULES['/view/solid.js']=SOURCE/'solid.js'

INBOX = OUT / 'inbox'
MAX = 24 * 1024 * 1024
FILES = ('draft.json', 'drawing.png', 'question.txt')


def key(s):
    if not isinstance(s, str) or not re.fullmatch('[0-9a-f]{32}', s):
        raise ValueError('Invalid ticket')
    return s


def publish(path, data):
    tmp = path.with_suffix('.' + uuid.uuid4().hex)
    with tmp.open('xb') as f:
        f.write(data)
    os.replace(tmp, path)


def packet(data):
    if not isinstance(data, dict) or set(data) != {'ticket', 'draft', 'png', 'question'}:
        raise ValueError()
    draft, question, png = data['draft'], data['question'], data['png']
    if not isinstance(question, str) or not question.strip() or len(question) > 1600 or '\x00' in question:
        raise ValueError()
    if not isinstance(draft, dict) or set(draft) != {'format', 'mode', 'time', 'data'}:
        raise ValueError()
    if draft['format'] != 'cae-lanes/canvas-1' or draft['mode'] not in ('a','b','c'):
        raise ValueError()
    if not isinstance(draft['data'], dict) or draft['data'].get('version') != 1:
        raise ValueError()
    if not isinstance(draft['time'], int) or not 0 < draft['time'] < 8640000000000000:
        raise ValueError()
    raw = json.dumps(draft, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
    if not isinstance(png, str) or not png.startswith('data:image/png;base64,') or len(raw)>12*1024*1024:
        raise ValueError()
    image = base64.b64decode(png[22:], validate=True)
    if (not image.startswith(b'\x89PNG\r\n\x1a\n\0\0\0\rIHDR') or len(image)<57 or
            not image.endswith(b'\0\0\0\0IEND\xaeB\x60\x82') or
            not all(1 <= n <= 4096 for n in struct.unpack('>II', image[16:24]))):
        raise ValueError()
    return dict(zip(FILES, (raw, image, question.encode())))


def check(folder):
    spec = json.loads((folder/'ready.json').read_bytes())
    if set(spec) != set(FILES) or not all(
            sha256((folder/name).read_bytes()).hexdigest() == spec[name] for name in FILES):
        raise ValueError('Incomplete or changed hand-off')


def state(root):
    try:
        ticket = key((root/'active').read_text('ascii'))
        folder = root/ticket
        if (folder/'read').exists():
            phase = 'read'
        elif (folder/'verified').exists():
            phase = 'verified'
        elif (folder/'ready.json').exists():
            phase = 'saved'
        elif time.time() - (folder/'waiting').stat().st_mtime < 10:
            phase = 'waiting'
        else:
            phase = 'offline'
        return dict(ticket=ticket, phase=phase)
    except (OSError, ValueError):
        return dict(ticket='', phase='offline')


def watch(root, ticket, minutes):
    # A fresh slot must be armed by its owner. Browser input never becomes a
    # path, a command, a prompt in the Quest log, or a thread identifier.
    folder = root/ticket
    folder.mkdir()
    if state(root)['phase'] in ('waiting','saved','verified'):
        raise RuntimeError('There is already a pending drawing or receiver')
    (folder/'waiting').touch()
    publish(root/'active', ticket.encode())
    end = time.monotonic()+60*minutes
    while time.monotonic() < end:
        if (folder/'ready.json').is_file():
            check(folder)
            (folder/'verified').touch()
            print('CANVAS_RECEIVED', flush=True)
            return
        (folder/'waiting').touch()
        time.sleep(1)
    print('NO_DRAWING_SUBMITTED')


def mark_read(root, ticket):
    folder = root/ticket
    if not (folder/'verified').exists():
        raise ValueError('Wait for integrity check')
    check(folder)
    (folder/'read').touch()


def page(token):
    base = PAGE.read_text('utf-8')
    app=(SOURCE/'desktop.js').read_text('utf-8')
    extra=app.replace('__SESSION__',token).replace('/* model-ui */',(SOURCE/'result.js').read_text('utf8'))
    style=(SOURCE/'result.css').read_text('utf8')
    base=base.replace('</head>', '<style>'+style+'</style></head>',1)
    base=base.replace("script-src 'unsafe-inline'", "script-src 'self' 'unsafe-inline'",1)
    return (base
            .replace("default-src 'none'; img-src", "default-src 'none'; connect-src 'self'; img-src")
            .replace('</script></body>', '\n'+extra+'\n</script></body>')).encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def response(self, status, obj=None, mime=None):
        data = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header('Content-Type', mime or ('text/html; charset=utf-8' if isinstance(obj,bytes) else 'application/json'))
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','SAMEORIGIN' if self.path=='/analysis' else 'DENY')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.end_headers()
        self.wfile.write(data)

    def valid(self):
        return self.headers.get_all('Host') == [self.server.host] and self.headers.get(
            'Sec-Fetch-Site', 'none') in ('same-origin', 'none')

    def authorized(self):
        return self.valid() and self.headers.get_all('X-Canvas-Session') == [self.server.token]

    def read_json(self, limit):
        if self.headers.get_all('Transfer-Encoding') or len(self.headers.get_all('Content-Length', [])) != 1:
            raise ValueError()
        self.connection.settimeout(8)
        size = int(self.headers['Content-Length'])
        if not 0 < size <= limit:
            raise ValueError()
        return json.loads(self.rfile.read(size).decode('utf-8'))

    def do_GET(self):
        if not self.valid() and not (self.path == '/' and self.headers.get_all('Host') == [self.server.host]
                and self.headers.get('Sec-Fetch-Mode') == 'navigate' and self.headers.get('Sec-Fetch-Dest') == 'document'):
            return self.response(403)
        if self.path == '/pair' and self.server.link:
            html=(SOURCE/'station.html').read_text('utf8').replace('__SESSION__',self.server.token)
            return self.response(200,html.encode())
        if self.path == '/':
            return self.response(200, self.server.page)
        if self.path == '/solid' and self.server.solids:
            html=OUT/'cad04'/'CAE工程台.html'
            if not html.is_file():return self.response(404)
            text=html.read_text('utf8').replace("default-src 'none';","default-src 'none'; connect-src 'self';",1)
            return self.response(200,text.replace('/*solid-host*/', "window.pocketCompact=true;window.volumeSession="+json.dumps(self.server.token)+";",1).encode())
        if self.path == '/solid-fixture':
            if not self.authorized():return self.response(403)
            if not self.server.fixture:return self.response(404)
            return self.response(200,self.server.fixture['model'])
        if self.path == '/analysis':
            html=OUT/'fem'/'开孔板求解.html'
            if not html.is_file():
                return self.response(404)
            return self.response(200,html.read_bytes().replace(
                b"default-src 'none';", b"default-src 'none'; connect-src 'self';", 1))
        if self.path == '/fem-options' and self.authorized():
            from fem.channel import armed
            opts=self.server.checks.options()
            opts['solid']=self.server.solids
            opts['coupled']=bool(self.server.fixture)
            opts['ai']=bool(self.server.slot)
            opts['quest']=opts['quest'] or bool(self.server.slot and armed(self.server.slot))
            return self.response(200,opts)
        if self.path == '/favicon.ico':
            return self.response(204,b'')
        if self.path in MODULES:
            path=MODULES[self.path]
            if path.is_file():
                mime='text/plain' if path.name=='LICENSE' else 'text/javascript; charset=utf-8'
                return self.response(200,path.read_bytes(),mime)
            return self.response(404)
        if self.path == '/state' and self.authorized():
            return self.response(200,dict(state(self.server.root),models=catalog(self.server.root)))
        match=re.fullmatch(r'/result/([abc])/(mesh|sketch|draft|step)',self.path)
        if match and self.authorized():
            mode,kind=match.groups()
            try:
                data=asset(self.server.root,mode,self.headers.get('X-Model-Revision'),kind)
            except (ValueError,KeyError,TypeError,OSError):
                return self.response(409)
            return self.response(200,data,MIME[kind])
        self.response(404)

    def do_POST(self):
        s = self.server
        if not (self.authorized() and self.headers.get_all('Origin') == ['http://'+s.host]
                and self.headers.get_all('Content-Type') == ['application/json']):
            return self.response(403)
        if self.path == '/manage' and s.link:
            try:
                data=self.read_json(80)
                if type(data) is not dict or set(data) != {'action'}:
                    raise ValueError()
                return self.response(200, s.link.control(data['action']))
            except (ValueError, OSError):
                return self.response(400)
        if self.path in ('/submit','/ccx','/check') or self.path == '/solid-job' and s.solids:
            return self.jobs(s, False)
        self.response(403)

    def jobs(self, s, phone):
        solid = self.path == '/solid-job'
        try:
            limit = 480000 if solid else 6144 if self.path!='/submit' else MAX
            if int(self.headers.get('Content-Length','0')) > limit:
                return self.response(413)
            data = self.read_json(limit)
            if solid:
                from solid.bridge import process as volume_job
                try:
                    return self.response(200,volume_job(s,data))
                except (TypeError,ValueError,KeyError,FileNotFoundError):
                    return self.response(422)
            if self.path in ('/ccx','/check'):
                from fem.channel import process,validate
                try:
                    validate(data)
                    if phone:
                        if data['revision']!=data['project'] or data['editor']!='a':
                            raise ValueError()
                    elif not json.loads(asset(s.root,data['editor'],data['revision'],'mesh')).get('plate'):
                        raise ValueError()
                    result=process(s,data,self.path=='/check')
                    if not phone:
                        asset(s.root,data['editor'],data['revision'],'mesh')
                except (TypeError,ValueError,KeyError,FileNotFoundError):
                    return self.response(422)
                return self.response(200,result)
            contents = packet(data)
            with s.lock:
                info = state(s.root)
                if info['phase']!='waiting' or info['ticket'] != data['ticket']:
                    return self.response(409)
                folder = s.root/info['ticket']
                for name, body in contents.items():
                    publish(folder/name, body)
                manifest = {name:sha256(body).hexdigest() for name,body in contents.items()}
                publish(folder/'ready.json', json.dumps(manifest).encode())
        except (ValueError, RecursionError, OverflowError):
            return self.response(400)
        except OSError:
            return self.response(500)
        self.response(201, {'ticket':info['ticket'], 'phase':'saved'})


def server(root, port=0, library=None, quest=None, slot=None, emulator=False, solids=False):
    from fem.service import Checks
    srv = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    srv.link = None
    srv.solids=solids
    srv.fixture=None
    srv.volume_lock=threading.Lock()
    srv.slot = slot
    srv.checks = Checks(library,quest)
    srv.root = root
    srv.host = ('10.0.2.2:' if emulator else '127.0.0.1:')+str(srv.server_port)
    srv.token = secrets.token_hex(24)
    srv.page = page(srv.token)
    srv.lock = threading.Lock()
    return srv


def main(argv=None):
    cli = argparse.ArgumentParser()
    cli.add_argument('action',choices=['serve','resume','watch','read'])
    cli.add_argument('session',type=key)
    cli.add_argument('ticket',nargs='?',type=key)
    cli.add_argument('--minutes',type=int,default=120)
    cli.add_argument('--port',type=int,default=0)
    cli.add_argument('--comparisons',help='Existing verified batch under build/abc/fem')
    cli.add_argument('--phone',action='store_true',help='Allow explicit app pairing for this loopback session')
    cli.add_argument('--emulator-test',action='store_true',help='Isolated AVD only, still bound to loopback')
    cli.add_argument('--solids',action='store_true',help='Enable authenticated Gmsh/CCX volume jobs and /solid')
    cli.add_argument('--fixture',type=Path,help='Explicit local registration for coupled solids, requires --solids')
    cli.add_argument('--slot',type=key)
    cli.add_argument('--pocket-quest-home', type=Path, help='Opt in to the paired Pocket v1 adapter')
    cli.add_argument('--pocket-quest-port', type=int, help='Local dedicated Quest service port')
    cli.add_argument('--quest-port',type=int)
    cli.add_argument('--quest-workspace',type=Path)
    cli.add_argument('--open',action='store_true',help='Open this local workstation in a browser')
    cli.add_argument('--no-open',action='store_true')
    cli.add_argument('--phone-port',type=int,default=0,help='Separate private tunnel port')
    args = cli.parse_args(argv)
    if not 0 <= args.phone_port <= 65535 or (args.phone_port and args.phone_port < 1024):
        cli.error('Use port 0 or a non-privileged port')
    pocket = None
    if args.pocket_quest_home is not None or args.pocket_quest_port is not None:
        if not (args.phone and args.pocket_quest_home and args.pocket_quest_home.is_dir()
                and args.pocket_quest_port and 0 < args.pocket_quest_port <= 65535
                and args.quest_port is None and not args.slot):
            cli.error('Use --phone and both --pocket-quest-* options without legacy dispatch')
        pocket = (args.pocket_quest_home.resolve(), args.pocket_quest_port)
    root = INBOX/args.session
    if not 1 <= args.minutes <= 1440:
        cli.error('Pick a duration between 1 and 1440 minutes')
    if args.action in ('serve','resume'):
        if args.action=='serve':
            root.mkdir(parents=True,exist_ok=False)
        else:
            saved=int((root/'port').read_text('ascii'))
            if not 0<saved<=65535 or args.port not in (0,saved):
                cli.error('Resume must keep the original loopback origin')
            args.port=saved
        library=quest=None
        if args.comparisons:
            if not re.fullmatch('[a-zA-Z0-9_-]+',args.comparisons):
                cli.error('Invalid comparison batch')
            library=OUT/'fem'/args.comparisons
            if not (library/'receipt.json').is_file():
                cli.error('Missing comparison receipt')
        if args.quest_port is not None or args.quest_workspace:
            if not (args.quest_port and 0<args.quest_port<65536 and args.quest_workspace and
                    args.quest_workspace.is_dir() and os.environ.get('QUEST_TOKEN')):
                cli.error('Supply port, dedicated workspace and host QUEST_TOKEN together')
            quest=(args.quest_port,args.quest_workspace.resolve())
        with server(root,args.port,library,quest,args.slot,False,args.solids) as app:
            if args.fixture:
                if not args.solids:cli.error('--fixture requires --solids')
                from solid.coupled import prepare
                app.fixture=prepare(args.fixture)
            from station import gateway
            publish(root/'port',str(app.server_port).encode())
            with gateway(app,args.emulator_test,args.phone_port,pocket=pocket) if args.phone else nullcontext():
                url = 'http://'+app.host+('/pair' if args.phone else '/solid' if args.solids else '/')
                print(url, flush=True)
                if args.phone:
                    print('Station session', args.session, 'phone port', app.link.port, flush=True)
                    if pocket:
                        print('Pocket Quest adapter:', 'loaded' if app.link.bridge else 'unavailable, direct mode only', flush=True)
                if args.open and not args.no_open:
                    import webbrowser
                    webbrowser.open(url)
                timer = threading.Timer(args.minutes*60,app.shutdown)
                timer.daemon=True
                timer.start()
                app.serve_forever()
    elif not args.ticket:
        cli.error('Supply a ticket')
    elif args.action == 'watch':
        watch(root,args.ticket,args.minutes)
    else:
        mark_read(root,args.ticket)


if __name__=='__main__':
    main()
