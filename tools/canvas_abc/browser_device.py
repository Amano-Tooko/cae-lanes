"""Browser unit tests only. No Android transport."""
import desktop

SHIM = """
let file='',domain=''
window.Device={readBook:()=>file,checkpoint:data=>{file=data;return true},
  readDomain:()=>domain,storeDomain:data=>{domain=data;return true},
  forget:()=>{},emulator:()=>true,language:()=>{},save:(_,data)=>window.saved=JSON.parse(data),
  pair:id=>setTimeout(()=>receiveNative(id,200,'{}'),10),
  request:async(id,url,data)=>{
    const [status,body]=await phone(url,data)
    receiveNative(id,status,JSON.stringify(body))
  }}
"""
