"""Opt-in, authenticated WebRTC data path. One ICE association per Pocket RPC."""
import asyncio
import ipaddress
import json
import socket
import threading

from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription
from remote_wire import MAX_CALL


def clean_offer(raw):
    # Never instruct the PC to contact an endpoint claimed by the phone. The phone
    # sends the first check. ICE learns a peer-reflexive address from that check.
    if not isinstance(raw,str) or len(raw)>12000:
        raise ValueError()
    msg=json.loads(raw)
    if not isinstance(msg,dict) or set(msg)!={'offer'}:
        raise ValueError()
    if not isinstance(msg['offer'],str) or not msg['offer'].startswith('v=0\r\n'):
        raise ValueError()
    lines=msg['offer'].splitlines()
    if len(lines)>70 or not all(l.isascii() and len(l)<650 for l in lines):
        raise ValueError()
    media=[l for l in lines if l.startswith('m=')]
    if len(media)!=1:
        raise ValueError()
    parts=media[0].split()
    if len(parts)!=4 or parts[0]!='m=application' or parts[2:]!=['UDP/DTLS/SCTP','webrtc-datachannel']:
        raise ValueError()
    if not any(l.startswith('a=fingerprint:sha-256 ') for l in lines):
        raise ValueError()
    return '\r\n'.join(l for l in lines if not l.startswith(
        ('a=candidate:', 'a=end-of-candidates','a=remote-candidates:', 'a=ice-lite'))) + '\r\n'


def mapped_answer(sdp,lab):
    # No host fallback here. A successful P2P exchange must traverse the mapping.
    keep=[]
    candidates=[]
    for line in sdp.splitlines():
        if line.startswith('a=candidate:'):
            v=line.split()
            if v[2].lower()!='udp' or v[6:8]!=['typ','srflx']:
                continue
            addr=ipaddress.IPv4Address(v[4])
            if not 1024<=int(v[5])<=65535 or addr.is_multicast:
                continue
            if (lab and str(addr) not in ('127.0.0.1','10.0.2.2')) or (not lab and not addr.is_global):
                continue
            candidates.append(str(addr))
            line=' '.join(v[:8])+' raddr 0.0.0.0 rport 0'
        elif line.startswith('c='):
            line='c=IN IP4 0.0.0.0'
        keep.append(line)
    if len(candidates)!=1:
        raise ValueError('No mapped address')
    return '\r\n'.join(keep)+'\r\n'


def bind_interface(pc, address, stun=None):
    # aiortc has no public per-interface option. Scope the adapter to this
    # connection only, never patch global discovery or start a default STUN client.
    conn=pc.sctp.transport.transport.iceGatherer._connection
    gather=conn.get_component_candidates
    if conn.stun_server is not None or conn.turn_server is not None:
        raise ValueError()
    conn.stun_server=stun

    async def selected(component,addresses):
        return await gather(component,[address],timeout=1.2)
    conn.get_component_candidates=selected


class Peers:
    def __init__(self, station, address, stun):
        self.station=station
        self.address=address
        self.lab=ipaddress.ip_address(address).is_loopback
        if self.lab and stun[0]!='127.0.0.1':
            raise ValueError('Lab must stay on loopback')
        self.stun=stun
        self.tasks=set()
        self.loop=asyncio.new_event_loop()
        self.thread=threading.Thread(target=self.loop.run_forever,daemon=True)
        self.thread.start()

    def answer(self,route,raw):
        if self.station.stop.is_set() or not self.station.allowed(route):
            raise ValueError()
        try:
            offer=clean_offer(raw)
        except (ValueError,RecursionError):
            return 400,''
        fut=asyncio.run_coroutine_threadsafe(self._start(route,offer),self.loop)
        try:
            answer=fut.result(2.5)
            return 200,json.dumps(dict(answer=answer))
        except Exception:
            fut.cancel()
            return 503,''

    async def _start(self,route,offer):
        if len(self.tasks)>=4 or self.station.stop.is_set():
            raise ValueError()
        ready=self.loop.create_future()
        task=self.loop.create_task(self._serve(route,offer,ready))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        try:
            return await ready
        except asyncio.CancelledError:
            task.cancel()
            raise

    async def _serve(self,route,offer,ready):
        pc=RTCPeerConnection(RTCConfiguration(iceServers=[]))
        dc=pc.createDataChannel('cae-rpc',negotiated=True,id=0,ordered=True)
        opened=asyncio.Event()
        ended=asyncio.Event()
        packets=asyncio.Queue(128)
        counters=[0,0]
        dc.on('open',opened.set)
        dc.on('close',ended.set)

        @dc.on('message')
        def receive(data):
            if not isinstance(data,bytes) or not 0<len(data)<=32768 or packets.full():
                ended.set()
                return
            counters[0]+=len(data)
            if counters[0]>MAX_CALL:
                ended.set()
                return
            packets.put_nowait(data)

        async def incoming(s):
            while True:
                await self.loop.sock_sendall(s,await packets.get())

        async def outgoing(s):
            while data:=await self.loop.sock_recv(s,12288):
                counters[1]+=len(data)
                if counters[1]>MAX_CALL:
                    return
                while dc.bufferedAmount>128*1024:
                    await asyncio.sleep(.01)
                dc.send(data)
            # Keep SCTP up until the phone has read the complete TLS response.
            while dc.bufferedAmount:
                await asyncio.sleep(.02)
            await asyncio.wait_for(ended.wait(),4)

        flows=[]
        try:
            bind_interface(pc,self.address,self.stun)
            await pc.setRemoteDescription(RTCSessionDescription(sdp=offer,type='offer'))
            await pc.setLocalDescription(await pc.createAnswer())
            ready.set_result(mapped_answer(pc.localDescription.sdp,self.lab))
            await asyncio.wait_for(opened.wait(),5)
            if not self.station.allowed(route) or self.station.stop.is_set():
                return
            a,b=socket.socketpair()
            with b:
                b.setblocking(False)
                threading.Thread(target=self.station.handle,args=(a,'p2p',route),daemon=True).start()
                flows=[self.loop.create_task(coro) for coro in (incoming(b),outgoing(b),ended.wait())]
                await asyncio.wait(flows,timeout=82,return_when=asyncio.FIRST_COMPLETED)
        except Exception:
            if not ready.done():
                ready.set_exception(ValueError('ICE unavailable'))
        finally:
            for t in flows:
                t.cancel()
            await asyncio.gather(*flows,return_exceptions=True)
            if opened.is_set():
                self.station.ice_bytes.append(tuple(counters))
                del self.station.ice_bytes[:-400]
            await pc.close()

    async def _stop(self):
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks,return_exceptions=True)
        await asyncio.sleep(.05)

    def close(self):
        try:
            asyncio.run_coroutine_threadsafe(self._stop(),self.loop).result(4)
        finally:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(2)
            if not self.thread.is_alive():
                self.loop.close()
