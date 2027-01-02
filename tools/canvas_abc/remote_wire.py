"""Private, bounded rendezvous for one Pocket station. No HTTP proxy or solver here."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import ipaddress
import json
import logging
import os
from pathlib import Path
import queue
import re
import secrets
import socket
import ssl
import threading
import time

MAX_PACKET = 32768
MAX_CALL = 12 * 1024 * 1024
MAX_SECONDS = 90
PATH = '/pocket/v2'
LOG = logging.Logger('silent', level=logging.CRITICAL + 1)
LOG.addHandler(logging.NullHandler())


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()


def private(path, data):
    path = Path(path)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
        f.write(data)


def identity(root, hostname):
    """Generate an independent local certificate, never a public CA."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as ser
    from cryptography.hazmat.primitives.asymmetric import ec
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    key, cert = root/'key.pem', root/'cert.pem'
    if not cert.exists() and not key.exists():
        secret = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, 'Pocket')])
        now = datetime.now(timezone.utc)
        try:
            san = x509.IPAddress(ipaddress.ip_address(hostname))
        except ValueError:
            san = x509.DNSName(hostname)
        c = (x509.CertificateBuilder().issuer_name(name).subject_name(name)
             .public_key(secret.public_key()).serial_number(x509.random_serial_number())
             .not_valid_before(now - timedelta(minutes=2)).not_valid_after(now + timedelta(days=365))
             .add_extension(x509.SubjectAlternativeName([san]), False)
             .sign(secret, hashes.SHA256()))
        private(key, secret.private_bytes(ser.Encoding.PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
        private(cert, c.public_bytes(ser.Encoding.PEM))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    # Each call is independently authenticated. No session tickets on these short streams.
    ctx.num_tickets = 0
    ctx.load_cert_chain(cert, key)
    pem = cert.read_text('ascii')
    return ctx, sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()


def client_tls(pem):
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cadata=pem)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def valid_name(s):
    return isinstance(s, str) and re.fullmatch('[0-9a-f]{32}', s)


class Relay:
    """One matching pool per deployment. Only an authenticated PC can reserve a slot."""
    def __init__(self, token, *, limit=128*1024*1024):
        self.token = token
        self.limit = limit
        self.lock = threading.Lock()
        self.waiting = {}
        self.available = threading.Condition(self.lock)
        self.active = threading.BoundedSemaphore(16)
        self.totals = [0, 0]
        self.windows = {}

    def account(self, label, size):
        with self.lock:
            now = int(time.monotonic()//60)
            if self.windows.get('minute') != now:
                self.windows = {'minute':now}
            row = self.windows.setdefault(label, [0, 0])
            row[0] += int(size==0)
            row[1] += size
            return row[0] <= 120 and row[1] <= self.limit

    def pump(self, src, dst, lease, side):
        used = 0
        label, deadline = lease
        try:
            for _ in range(4096):
                frame = src.recv(timeout=max(.01, deadline-time.monotonic()))
                if not isinstance(frame, bytes) or not 0 < len(frame) <= MAX_PACKET:
                    break
                used += len(frame)
                if used>MAX_CALL or time.monotonic()>deadline or not self.account(label,len(frame)):
                    break
                with self.lock:
                    self.totals[side] += len(frame)
                dst.send(frame)
        except Exception:
            pass
        finally:
            dst.close()

    def live_slots(self,room):
        # Called under self.lock. A workstation may restart while the relay is
        # still waiting on its old ICE signaling sockets (45 s lease).
        from websockets.protocol import State
        slots=self.waiting.get(room)
        if slots:
            for old,slot in list(slots):
                if old.state!=State.OPEN:
                    slots.remove((old,slot))
                    slot.put_nowait(None)
        return slots

    def handle(self, ws):
        if ws.request.path != PATH or not self.active.acquire(False):
            return
        try:
            first = ws.recv(timeout=5)
            if not isinstance(first,str) or len(first)>350:
                return
            hello = json.loads(first)
            room = hello['room']
            if not valid_name(room):
                return
            if hello.get('role')=='station':
                if not secrets.compare_digest(hello['token'], self.token):
                    return
                slot = queue.Queue(1)
                with self.lock:
                    slots = self.waiting.setdefault(room, [])
                    self.live_slots(room)
                    if len(slots)>=4:
                        return
                    ws.send('ready')
                    slots.append((ws,slot))
                    self.available.notify_all()
                try:
                    pair = slot.get(timeout=45)
                    if pair:
                        self.pump(ws,*pair,1)
                finally:
                    with self.lock:
                        if (ws,slot) in slots:
                            slots.remove((ws,slot))
                        if not slots and self.waiting.get(room) is slots:
                            self.waiting.pop(room,None)
            elif hello.get('role')=='phone':
                label = hello['route']
                if not valid_name(label) or not self.account('all',0):
                    return
                with self.available:
                    # Allow the PC a bounded interval to replace a just-consumed channel.
                    if not self.available.wait_for(lambda: self.live_slots(room), timeout=1.5):
                        return
                    pc,slot = self.waiting[room].pop()
                paired = False
                try:
                    pc.send(label)
                    if pc.recv(timeout=4)!='accept' or not self.account(label,0):
                        return
                    lease = (label,time.monotonic()+MAX_SECONDS)
                    ws.send('ready')
                    paired = True
                finally:
                    if not paired:
                        slot.put(None)
                        pc.close()
                slot.put((ws,lease))
                self.pump(ws, pc, lease, 0)
        except Exception:
            pass
        finally:
            self.active.release()


@contextmanager
def serve_relay(root, address='127.0.0.1', port=0, advertise=None, **kwargs):
    from websockets.sync.server import serve
    advertised = advertise or address
    ctx,pin = identity(root, advertised)
    key = root/'station.secret'
    if not key.exists():
        private(key,secrets.token_hex(32).encode())
    router=Relay(key.read_text('ascii'), **kwargs)
    with serve(router.handle, address, port, ssl=ctx, compression=None, origins=[None],
               max_size=MAX_PACKET, max_queue=4, open_timeout=5, close_timeout=1,
               server_header=None, logger=LOG) as service:
        t=threading.Thread(target=service.serve_forever,daemon=True)
        t.start()
        try:
            yield router, dict(url='wss://%s:%d%s'%(advertised,service.socket.getsockname()[1],PATH),
                               pin=pin,token=router.token,pem=(root/'cert.pem').read_text('ascii'))
        finally:
            service.shutdown()
            t.join(3)


@contextmanager
def tunnel(ws):
    """Local socket pair adapts the WSS binary stream to the platform TLS stack."""
    a,b=socket.socketpair()
    def incoming():
        try:
            for msg in ws:
                if not isinstance(msg,bytes) or not 0<len(msg)<=MAX_PACKET:
                    break
                b.sendall(msg)
        except Exception:
            pass
        finally:
            try:
                b.shutdown(socket.SHUT_WR)
            except OSError:
                pass
    def outgoing():
        try:
            while data:=b.recv(MAX_PACKET):
                ws.send(data)
        except Exception:
            pass
    threads=[threading.Thread(target=fn,daemon=True) for fn in (incoming,outgoing)]
    with a,b:
        for t in threads:
            t.start()
        try:
            yield a
        finally:
            a.close()
            threads[1].join(2)
            ws.close()


def dial(config, hello):
    from websockets.sync.client import connect
    if not config['url'].startswith('wss://'):
        raise ValueError('WSS required')
    kwargs={}
    if config.get('loopback'):
        kwargs['sock']=socket.create_connection(('127.0.0.1',config['loopback']),timeout=5)
    ws=connect(config['url'],ssl=client_tls(config['pem']),proxy=None, compression=None,**kwargs,
               max_size=MAX_PACKET,max_queue=4,close_timeout=1,open_timeout=6,logger=LOG)
    try:
        ws.send(encode(hello).decode())
        if ws.recv(timeout=6)!='ready':
            raise ValueError()
        return ws
    except Exception:
        ws.close()
        raise


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('directory',type=Path)
    cli.add_argument('--port',type=int,default=19443)
    cli.add_argument('--bind',default='127.0.0.1')
    cli.add_argument('--advertise')
    args=cli.parse_args()
    with serve_relay(args.directory,args.bind,args.port,args.advertise) as (_,config):
        # Only the workstation gets this file. The relay never receives the station private key.
        dest=args.directory/'station.json'
        if not dest.exists():
            private(dest,encode(config))
        if json.loads(dest.read_bytes())!=config:
            raise SystemExit('Configuration changed. Provision a fresh relay directory.')
        print('WSS ready. Transfer station.json to your own workstation securely.',flush=True)
        threading.Event().wait()
