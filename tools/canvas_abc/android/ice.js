// WebView supplies ICE / DTLS / SCTP only. No media, tracking or default STUN/TURN.
// The only channel payload is the native pinned-TLS byte stream.
;(()=>{
  const peers=new Map()
  const event=(id,kind,data='')=>Device.iceEvent(id,kind,data)
  function close(id){
    const pc=peers.get(id)
    if(!pc)return
    peers.delete(id)
    pc.close()
    event(id,'close')
  }
  window.pocketIce=async(id,op,value)=>{
    try{
      if(op==='close')return close(id)
      if(op==='offer'){
        if(peers.size>=3||peers.has(id))throw Error()
        const pc=new RTCPeerConnection({iceServers:[],iceCandidatePoolSize:0})
        peers.set(id,pc)
        const channel=pc.createDataChannel('cae-rpc',{negotiated:true,id:0,ordered:true})
        pc.cae=channel
        channel.binaryType='arraybuffer'
        channel.onopen=()=>event(id,'open')
        channel.onclose=channel.onerror=()=>close(id)
        channel.onmessage=e=>{
          if(!(e.data instanceof ArrayBuffer)||!e.data.byteLength||e.data.byteLength>16384)return close(id)
          event(id,'packet',btoa(String.fromCharCode(...new Uint8Array(e.data))))
        }
        pc.onconnectionstatechange=()=>{
          if(['failed','closed'].includes(pc.connectionState))close(id)
        }
        const offer=await pc.createOffer()
        await pc.setLocalDescription(offer)
        // Only signal the initial SDP. The phone sends the first ICE checks.
        if(peers.has(id))event(id,'offer',offer.sdp)
      }else{
        const pc=peers.get(id)
        if(!pc)return
        if(op==='answer'){
          const candidates=value.split(/\r?\n/).filter(l=>l.startsWith('a=candidate:'))
          if(candidates.length!==1||!/^a=candidate:\S+ 1 udp \d+ [0-9.]+ \d+ typ srflx raddr 0\.0\.0\.0 rport 0$/i.test(candidates[0]))throw Error()
          await pc.setRemoteDescription({type:'answer',sdp:value})
        }else if(op==='packet'){
          if(pc.cae.bufferedAmount>1024*1024)throw Error()
          pc.cae.send(Uint8Array.from(atob(value),x=>x.charCodeAt(0)))
        }
      }
    }catch{
      if(peers.has(id))close(id)
      else event(id,'close')
    }
  }
  addEventListener('pagehide',()=>{for(const key of peers.keys())close(key)})
})()
