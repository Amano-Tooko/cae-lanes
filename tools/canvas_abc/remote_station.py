"""Opt-in CAE Pocket station. No remote management or caller-selected destinations."""
import base64
from contextlib import contextmanager
from hashlib import sha256
import http.client
import ipaddress
import json
from pathlib import Path
import re
import secrets
import socket
import threading
import time

from remote_wire import dial, encode, identity, tunnel, valid_name
from fem.channel import get, put
from station import gateway, desktop

ROUTES = {'/sol101','/fem-options','/quest','/solid-job','/ccx','/check','/unpair'}
VERSION = 'CAE-Pocket-v2'
TTL = 120


def read(s, n):
    out=bytearray()
    while len(out)<n:
        buf=s.recv(n-len(out))
        if not buf:
            raise EOFError()
        out.extend(buf)
    return bytes(out)


def receive(s, limit):
    n=int.from_bytes(read(s,4),'big')
    if not 0<n<=limit:
        raise ValueError()
    return json.loads(read(s,n))


def send(s, obj):
    raw=encode(obj)
    s.sendall(len(raw).to_bytes(4,'big')+raw)


def slot_name(route):
    # A matching hint is not the QR ticket or the private device binding.
    return sha256(('CAE-slot-v2:'+route).encode('ascii')).hexdigest()[:32]


def proof(nonce,pin,channel):
    return '\n'.join((VERSION,nonce,pin,channel)).encode('ascii')


def check_signature(message, challenge):
    from cryptography.hazmat.primitives import hashes,serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    raw=base64.b64decode(message['pub'],validate=True)
    key=serialization.load_der_public_key(raw)
    if not isinstance(key,ec.EllipticCurvePublicKey) or not isinstance(key.curve,ec.SECP256R1):
        raise ValueError()
    canonical=key.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    if canonical!=raw:
        raise ValueError()
    key.verify(base64.b64decode(message['sig'],validate=True),challenge,ec.ECDSA(hashes.SHA256()))
    return sha256(raw).hexdigest()


def lan(ip):
    addr=ipaddress.IPv4Address(ip)
    return addr.is_loopback or any(addr in ipaddress.ip_network(s) for s in
                                   ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))


class Station:
    def __init__(self,link,relay=None,name='CAE PC',clock=time.monotonic,*,ice_stun=None):
        self.solver=None
        self.ice_stun=ice_stun
        self.peers=None
        self.ice_bytes=[]
        self.link,self.relay,self.clock=link,relay,clock
        if not re.fullmatch(r'[\w .-]{1,26}',name):
            raise ValueError('Invalid display name')
        self.name=name
        self.root=link.host.root/'identity-v2'
        self.ctx,self.pin=identity(self.root,'localhost')
        self.room=self.pin[:32]
        self.database=self.root/'trust.json'
        self.devices=get(self.database) if self.database.exists() else {}
        self.lock=threading.RLock()
        self.stop=threading.Event()
        self.ready=threading.Event()
        self.slots=threading.BoundedSemaphore(8)
        self.ticket=self.pending=None
        self.deadline=0
        self.metrics=[]
        self.address=None
        self.relay_only=False
        self.listener=None
        self.workers=[]

    def issue(self):
        with self.lock:
            if self.pending:
                self.pending['event'].set()
                self.pending=None
            self.ticket=secrets.token_hex(16)
            self.deadline=self.clock()+TTL
            obj=dict(pin=self.pin,pc=self.name,join=self.ticket)
            if self.address:
                obj.update(host=self.address[0],port=self.address[1])
            if self.relay:
                obj.update(relay=self.relay['url'],outer=self.relay['pin'])
            return 'CAE2:'+base64.urlsafe_b64encode(encode(obj)).decode().rstrip('=')

    def decide(self, fingerprint, approve):
        with self.lock:
            pending=self.pending
            if not pending or pending['device']!=fingerprint:
                return False
            self.pending=None
            if approve and self.clock()<self.deadline and (len(self.devices)<16 or any(
                    row['device']==fingerprint for row in self.devices.values())):
                for key,row in list(self.devices.items()):
                    if row['device']==fingerprint:
                        self.revoke(key)
                grant=secrets.token_hex(16)
                self.devices[grant]=dict(device=fingerprint,revision={},created=int(time.time()))
                put(self.database,self.devices)
                pending['grant']=grant
            pending['event'].set()
            return 'grant' in pending

    def revoke(self,grant):
        with self.lock:
            if self.devices.pop(grant,None):
                put(self.database,self.devices)
            with self.link.lock:
                for token,entry in list(self.link.sessions.items()):
                    if entry[2]==grant:
                        self.link.sessions.pop(token,None)

    def enroll(self,route,fingerprint):
        with self.lock:
            if route!=self.ticket or self.clock()>=self.deadline:
                return {}
            self.ticket=None
            pending=self.pending=dict(device=fingerprint,event=threading.Event())
        pending['event'].wait(55)
        with self.lock:
            if self.pending is pending:
                self.pending=None
            if pending.get('grant') in self.devices:
                return dict(grant=pending['grant'])
        return {}

    def allowed(self,route):
        with self.lock:
            return valid_name(route) and (route in self.devices or
                     (route==self.ticket and self.clock()<self.deadline))

    def resolve(self,slot):
        with self.lock:
            candidates=list(self.devices)
            if self.ticket and self.clock()<self.deadline:
                candidates.append(self.ticket)
            return next((route for route in candidates if slot_name(route)==slot),None)

    def forward(self,grant,fingerprint,route,body):
        if route not in ROUTES or type(body)!=str or len(body.encode())>(480000 if route in ('/solid-job','/sol101') else 6144):
            return 403,''
        if route=='/solid-job':
            try:
                task=json.loads(body)
                if type(task)!=dict or 'digest' not in task:
                    return 422,''
            except (ValueError, RecursionError):
                return 422,''
        if route=='/fem-options' and body:
            return 400,''
        with self.lock:
            row=self.devices.get(grant)
            if self.stop.is_set() or not row or row['device']!=fingerprint:
                return 403,''
            if route=='/sol101':
                if not self.solver:
                    return 403,''
                try:
                    return 200,encode(self.solver.handle(grant,json.loads(body))).decode()
                except (TypeError,ValueError,KeyError,RecursionError):
                    return 422,''
                except Exception:
                    return 503,''
            if route=='/unpair':
                self.revoke(grant)
                return 200,'{}'
            token=secrets.token_hex(32)
            link=self.link
            with link.lock:
                # Separate namespaces from legacy v1 nonces. Grant never comes from a project.
                link.sessions[token]=('remote-'+grant,link.clock()+45,grant,row['revision'])
        conn=http.client.HTTPConnection('127.0.0.1',link.port,timeout=32)
        try:
            headers={'X-CAE-Phone':token,'Host':self.local_host,'Content-Type':'application/json'}
            conn.request('GET' if route=='/fem-options' else 'POST',route,body.encode(),headers)
            r=conn.getresponse()
            data=r.read(8000001)
            if len(data)>8000000:
                return 413,''
            with self.lock:
                if self.stop.is_set() or grant not in self.devices:
                    return 403,''
            if route=='/fem-options' and self.solver and r.status==200:
                return 200,encode(dict(json.loads(data),sol101=self.solver.mode)).decode()
            return r.status,data.decode()
        finally:
            conn.close()
            with self.lock,link.lock:
                link.sessions.pop(token,None)
                if route=='/quest':
                    put(self.database,self.devices)

    def handle(self,raw,via,expected=None):
        with raw:
            if not self.slots.acquire(False):
                return
            try:
                raw.settimeout(10)
                with self.ctx.wrap_socket(raw,server_side=True) as channel:
                    nonce=secrets.token_hex(32)
                    deadline=self.clock()+30
                    send(channel,dict(nonce=nonce))
                    auth=receive(channel,1600)
                    route=auth['route']
                    if (expected and route!=expected) or not self.allowed(route):
                        send(channel,dict(status=403))
                        return
                    fingerprint=check_signature(auth,proof(nonce,self.pin,route))
                    if self.clock()>=deadline:
                        return
                    if auth['type']=='pair':
                        result=self.enroll(route,fingerprint)
                        send(channel,dict(status=200 if result else 403,**result))
                        return
                    with self.lock:
                        if auth['type']!='call' or self.devices.get(route,{}).get('device')!=fingerprint:
                            send(channel,dict(status=403))
                            return
                    send(channel,dict(status=200,ice=bool(self.peers and via=='relay')))
                    start=self.clock()
                    msg=receive(channel,600000)
                    if self.clock()>=deadline or set(msg)!={'op','data'}:
                        return
                    if msg['op']=='/ice' and via=='relay' and self.peers:
                        status,data=self.peers.answer(route,msg['data'])
                    else:
                        status,data=self.forward(route,fingerprint,msg['op'],msg['data'])
                    resp=dict(status=status,data=data)
                    self.metrics.append((via,msg['op'] if msg['op'] in ROUTES or msg['op']=='/ice' else 'denied',
                                         len(encode(msg)),len(encode(resp)),round((self.clock()-start)*1000)))
                    del self.metrics[:-400]
                    send(channel,resp)
            except Exception:
                # Never serialize an exception, a path, a nonce or a model into a transport log.
                pass
            finally:
                self.slots.release()

    def accept(self):
        while not self.stop.is_set():
            try:
                raw, peer=self.listener.accept()
            except OSError:
                continue
            if lan(peer[0]) and not self.relay_only:
                threading.Thread(target=self.handle,args=(raw,'direct'),daemon=True).start()
            else:
                raw.close()

    def outbound(self):
        while not self.stop.is_set():
            try:
                hello=dict(role='station',room=self.room,token=self.relay['token'])
                with dial(self.relay,hello) as ws:
                    self.ready.set()
                    while not self.stop.is_set():
                        try:
                            route=self.resolve(ws.recv(timeout=.5))
                        except TimeoutError:
                            continue
                        if not self.allowed(route):
                            break
                        ws.send('accept')
                        with tunnel(ws) as raw:
                            self.handle(raw,'relay',route)
                        break
            except Exception:
                self.stop.wait(.35)

    @contextmanager
    def serve(self,address='127.0.0.1',port=0,*,emulator=False):
        if not lan(address) or emulator and address!='127.0.0.1':
            raise ValueError('Select a specific private IPv4 address')
        self.local_host=('10.0.2.2:' if emulator else '127.0.0.1:')+str(self.link.port)
        if self.ice_stun:
            if not self.relay:
                raise ValueError('Authenticated rendezvous required')
            from remote_ice import Peers
        self.listener=socket.create_server((address,port))
        if self.ice_stun:
            try:
                self.peers=Peers(self,address,self.ice_stun)
            except Exception:
                self.listener.close()
                raise
        self.listener.settimeout(.35)
        self.address=('10.0.2.2' if emulator else address,self.listener.getsockname()[1])
        for target in [self.accept]+([self.outbound]*3 if self.relay else []):
            t=threading.Thread(target=target,daemon=True)
            t.start()
            self.workers.append(t)
        try:
            yield self
        finally:
            self.stop.set()
            self.listener.close()
            if self.peers:
                self.peers.close()
            with self.lock:
                if self.pending:
                    self.pending['event'].set()
                self.pending=self.ticket=None
            for thread in self.workers:
                thread.join(1)


def window(station):
    """All management is local to the operator's desktop, not on the transport."""
    import tkinter as tk
    from tkinter import ttk, messagebox
    import qrcode
    from io import BytesIO
    app=tk.Tk()
    app.title('CAE Pocket · '+station.name)
    pane=ttk.Frame(app,padding=18)
    pane.pack(fill='both')
    ttk.Label(pane,text='工作站配对   /   Pair your phone',font=('TkDefaultFont',15)).pack()
    ttk.Label(pane,text=station.name+' · '+station.pin[:8]).pack()
    qr=ttk.Label(pane)
    qr.pack()
    def issue():
        code=qrcode.QRCode(box_size=4,border=4)
        code.add_data(station.issue())
        buf=BytesIO()
        code.make_image().save(buf,format='PNG')
        qr.image=tk.PhotoImage(data=base64.b64encode(buf.getvalue()))
        qr.configure(image=qr.image)
    ttk.Button(pane,text='生成 2 分钟配对码 / New QR',command=issue).pack(fill='x')
    status=ttk.Label(pane)
    status.pack()
    button=ttk.Frame(pane)
    button.pack()
    def action(approve):
        station.decide(status.device,approve)
        refresh()
    ttk.Button(button,text='设备码一致，允许 / Approve',command=lambda:action(True)).pack(side='left')
    ttk.Button(button,text='拒绝 / Reject',command=lambda:action(False)).pack(side='left')
    devices=ttk.Frame(pane)
    devices.pack(fill='x')
    shown=[]
    queue=ttk.Frame(pane)
    queue.pack(fill='x')
    pending_ids=[]
    def sol101_controls():
        with station.lock:
            jobs=list(station.solver.pending())
            ids=[j['jobId'] for j in jobs]
            if ids==pending_ids:
                return
            pending_ids[:]=ids
            for w in queue.winfo_children():
                w.destroy()
            for j in jobs:
                if j['owner'] not in station.devices:
                    station.solver.approve(j['jobId'],False)
                    continue
                device=station.devices[j['owner']]['device'][:10].upper()
                change=(f"LOW.HIGH + UP.LOW / {j['joint']} / Uz {j['um']} um"
                        if j['projectId']=='guided-blocks' else
                        ('Mixed · '+str(j['review']['settings'])+' · '+j['proof'][:12]) if j['caseId']=='mixed' else
                        ('Shell · '+str(j['review']['settings'])+' · '+j['proof'][:12]) if j['caseId']=='shell' else
                        ('New study · diagnostic · '+j['proof'][:16]) if j['caseId']=='study' else
                        ('Native · diagnostic only · '+j['proof'][:16]) if j['caseId']=='registered' else
                        ('INP copy · '+j['proof'][:12]+' · '+str(j['settings']['edits'])) if j['caseId']=='copy' and j['projectId']=='rib-panel' else
                        ('Assembly '+str(len(j['settings']['items']))+' parts · '+j['proof'][:12]) if j['projectId']=='rib-panel' and j['revision']==5 else
                        f"{j['faces']} → {j['joint']} / {j['um']} um" if j['projectId']=='four-blocks' else f"{j['force']} N")
                ttk.Label(queue,text=f"{j.get('engine','MSC SOL 101')} · {device} · {j['projectId']} v{j['revision']} · {change}"
                          f"\n{j['jobId'][:10]} · SHA256 {j['digest'][:12]} · 120 s").pack()
                if j['caseId']=='study':
                    def details(row=j):
                        panel=tk.Toplevel(queue)
                        panel.title('核对待审输入 / Check locked input')
                        txt=tk.Text(panel,width=82,height=28,wrap='char')
                        txt.pack(fill='both',expand=True)
                        txt.insert('end','SHA256 '+row['proof']+'\ncondition-copies/'+row['reviewFile']+'\n'+
                                   json.dumps(row['settings'],indent=2))
                        txt.configure(state='disabled')
                    ttk.Button(queue,text='核查锁定输入 / Check locked INP',command=details).pack()
                elif j['projectId']=='rib-panel':
                    ttk.Button(queue,text='核查整套设置 / Review settings',
                               command=lambda row=j:messagebox.showinfo(
                                   row['caseId'],json.dumps(row.get('review',row['settings']))+'\n'+row.get('parent',row.get('proof','')))).pack()
                authorize={'rib-panel':'批准求解 / Solve once'}
                for yes,label in [(True,authorize.get(j['projectId'],'确认授权并运行一次 / Licensed run once')),(False,'拒绝本次计算 / Reject job')]:
                    ttk.Button(queue,text=label,command=lambda k=j['jobId'],v=yes:station.solver.approve(k,v)).pack()

    def refresh():
        with station.lock:
            pending=station.pending
            rows=list(station.devices.items())
            live=station.ticket and station.clock()<station.deadline
        if station.solver:
            sol101_controls()
        if not live:
            qr.configure(image='')
        if pending:
            status.device=pending['device']
            status.config(text='核对手机设备码 / Verify   '+status.device[:10].upper())
            button.pack()
        else:
            button.pack_forget()
            status.config(text='等待手机 / Waiting' if live else '请生成新码 / New QR to pair')
        if shown!=rows:
            for widget in devices.winfo_children():
                widget.destroy()
            shown[:]=rows
            for k,row in rows:
                ttk.Button(devices,text=row['device'][:10].upper()+'    解除信任 / Revoke',
                           command=lambda key=k:station.revoke(key)).pack(fill='x')
    def tick():
        refresh()
        app.after(400,tick)
    tick()
    app.mainloop()


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument('--axial-root',type=Path,help='Dedicated local scratch directory for licensed axial studies')
    cli.add_argument('--abaqus-bat',type=Path,help='Opt in with an absolute path to the trusted Abaqus batch launcher')
    cli.add_argument('--comsol-solid',action='store_true',help='Opt in to the configured COMSOL Solid Mechanics batch installation')
    cli.add_argument('--sol101-exe',type=Path,help='Explicitly enable the axial study. Absolute local nastran.exe only')
    cli.add_argument('--lan',required=True,help='Private IPv4 interface, or explicitly select auto')
    cli.add_argument('--port',type=int,default=19444)
    cli.add_argument('--relay',type=Path)
    cli.add_argument('--ice-stun',help='Opt in with an operator-controlled STUN IPv4:port')
    cli.add_argument('--name',default='CAE PC')
    cli.add_argument('--quest-home',type=Path)
    cli.add_argument('--quest-port',type=int)
    cli.add_argument('--parts',type=Path,help='Explicitly share a trusted folder of STEP / mesh INP with paired clients')
    cli.add_argument('--study-sha256', help='Allow one reviewed native input digest, still requires PC approval')
    cli.add_argument('--review-studies',action='store_true',help='Allow per-job requests for checked local beam/shell studies')
    cli.add_argument('--native-copy',action='store_true',help='Enable enrollment for editing and optionally pin a reviewed input in --parts')
    args=cli.parse_args()
    if args.review_studies and (not args.parts or args.study_sha256):cli.error('New studies require --parts without --study-sha256')
    if args.study_sha256 and not args.native_copy:cli.error('--study-sha256 requires --native-copy')
    if args.parts and not args.abaqus_bat or args.native_copy and not args.parts:
        cli.error('--native-copy requires --parts; --parts requires --abaqus-bat and --axial-root')
    if bool(args.axial_root)!=bool(args.abaqus_bat or args.comsol_solid) or args.axial_root and args.sol101_exe:
        cli.error('Use a dedicated --axial-root and an explicit engine, separately from --sol101-exe')
    if bool(args.quest_home)!=bool(args.quest_port):
        cli.error('Supply both Quest arguments')
    if args.lan=='auto':
        candidates=sorted({a[4][0] for a in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET)
                           if lan(a[4][0]) and not ipaddress.ip_address(a[4][0]).is_loopback})
        if len(candidates)!=1:
            cli.error('Select one private IPv4 with --lan: '+', '.join(candidates))
        args.lan=candidates[0]
    if not lan(args.lan) or ipaddress.ip_address(args.lan).is_loopback or not 1024<=args.port<=65535:
        cli.error('Select a private IPv4 interface and a port in 1024..65535')
    stun=None
    if args.ice_stun:
        ip,_,port=args.ice_stun.partition(':')
        if not args.relay or not port.isdigit() or not 1024<=int(port)<=65535:
            cli.error('Use --relay and your own STUN address with port 1024..65535')
        try:
            target=ipaddress.IPv4Address(ip)
        except ValueError:
            cli.error('Expected a numeric STUN IPv4 address')
        if target.is_unspecified or target.is_multicast or target.is_reserved or target.is_loopback:
            cli.error('Expected a unicast operator STUN address')
        stun=(str(target),int(port))
    pocket=(args.quest_home,args.quest_port) if args.quest_home else None
    home=desktop.OUT/'remote-station'
    home.mkdir(mode=0o700,parents=True,exist_ok=True)
    with desktop.server(home,solids=True) as app,gateway(app,pocket=pocket) as link:
        with Station(link,get(args.relay) if args.relay else None,args.name,ice_stun=stun).serve(args.lan,args.port) as st:
            if args.sol101_exe:
                from sol101 import Desk
                st.solver=Desk(st,args.sol101_exe)
            if args.axial_root:
                from native_axial import NativeDesk
                comsol=None
                if args.comsol_solid:
                    from cae_lanes.comsol import COMSOL_BATCH,COMSOL_JAVAC,PLUGINS
                    comsol=(COMSOL_BATCH,COMSOL_JAVAC,PLUGINS)
                st.solver=NativeDesk(st,args.axial_root,args.abaqus_bat,comsol)
                if args.parts:
                    from general import Project
                    Project(st.solver,args.parts,native_copy=args.native_copy,study_pin=args.study_sha256,studies=args.review_studies)
            window(st)
