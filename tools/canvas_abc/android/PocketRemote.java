package org.caelanes.pocket.beta;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;
import com.neovisionaries.ws.client.*;
import java.io.*;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.security.spec.ECGenParameterSpec;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.*;
import org.json.*;

/** A fresh pinned TLS exchange per operation, over private TCP, a mapped data channel or WSS. */
final class PocketRemote {
    private final SharedPreferences saved;
    private static final String ALIAS="CAE-Pocket-v2";
    private volatile JSONObject scanned, active;
    private volatile boolean relayOnly;
    private volatile String via="";
    private final boolean test;
    private final Studio ui;

    PocketRemote(Studio ui, boolean test){
        this.ui=ui;this.test=test;
        saved=ui.getSharedPreferences("pocket-remote-v2",Context.MODE_PRIVATE);
    }

    static String hex(byte[] bytes){
        StringBuilder result=new StringBuilder();
        for(byte b:bytes)result.append(String.format(Locale.ROOT,"%02x",b&255));
        return result.toString();
    }
    static String digest(byte[] raw) throws Exception {
        return hex(MessageDigest.getInstance("SHA-256").digest(raw));
    }

    private static synchronized KeyPair identity() throws Exception {
        KeyStore store=KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if(!store.containsAlias(ALIAS)){
            KeyPairGenerator gen=KeyPairGenerator.getInstance(KeyProperties.KEY_ALGORITHM_EC,"AndroidKeyStore");
            gen.initialize(new KeyGenParameterSpec.Builder(ALIAS,KeyProperties.PURPOSE_SIGN)
                .setAlgorithmParameterSpec(new ECGenParameterSpec("secp256r1"))
                .setDigests(KeyProperties.DIGEST_SHA256).build());
            return gen.generateKeyPair();
        }
        return new KeyPair(store.getCertificate(ALIAS).getPublicKey(),(PrivateKey)store.getKey(ALIAS,null));
    }
    private static SSLContext pinned(String pin) throws Exception {
        X509TrustManager check=new X509TrustManager(){
            public X509Certificate[] getAcceptedIssuers(){return new X509Certificate[0];}
            public void checkClientTrusted(X509Certificate[] x,String a)throws CertificateException{throw new CertificateException();}
            public void checkServerTrusted(X509Certificate[] x,String a)throws CertificateException{
                try{
                    x[0].checkValidity();
                    if(!digest(x[0].getEncoded()).equals(pin))throw new CertificateException();
                }catch(Exception ex){throw new CertificateException(ex);}
            }
        };
        SSLContext ssl=SSLContext.getInstance("TLS");
        ssl.init(null,new TrustManager[]{check},null);
        return ssl;
    }
    private static void require(boolean ok)throws IOException{if(!ok)throw new IOException();}
    private void validate(JSONObject p)throws Exception{
        String host=p.getString("host");
        require(host.matches("[0-9]{1,3}(\\.[0-9]{1,3}){3}"));
        InetAddress ip=InetAddress.getByName(host);
        require(ip.getHostAddress().equals(host)&&ip.isSiteLocalAddress());
        require(!test||host.equals("10.0.2.2"));
        require(p.getInt("port")>=1024&&p.getInt("port")<=65535);
        require(p.getString("pin").matches("[a-f0-9]{64}"));
        require(p.getString("pc").matches("[\\p{L}\\p{N}_. -]{1,26}"));
        if(p.has("relay")){
            URI uri=new URI(p.getString("relay"));
            require("wss".equals(uri.getScheme())&&uri.getHost()!=null&&uri.getUserInfo()==null&&
                    uri.getQuery()==null&&uri.getFragment()==null&&"/pocket/v2".equals(uri.getRawPath())&&
                    (uri.getPort()==443||uri.getPort()>=1024&&uri.getPort()<=65535));
            require(!test||uri.getHost().equals("10.0.2.2"));
            require(p.getString("outer").matches("[a-f0-9]{64}"));
        }
    }
    String scan(String code){
        scanned=null;
        try{
            JSONObject p=new JSONObject(new String(Base64.decode(code.substring(5),Base64.URL_SAFE|Base64.NO_WRAP),StandardCharsets.UTF_8));
            validate(p);
            require(p.getString("join").matches("[0-9a-f]{32}")&&!p.has("grant"));
            scanned=p;
            return "CAE2:"+label(p);
        }catch(Exception e){return "";}
    }
    static String label(JSONObject p){return p.optString("pc")+" · "+p.optString("pin").substring(0,8);}
    void clearScan(){scanned=null;}
    void reset(){active=null;via="";}
    JSONObject current(){return active;}
    void activate(JSONObject p, boolean force){active=p;relayOnly=force;retryIceAt=0;}
    String list(){
        try{
            JSONArray rows=new JSONArray();
            for(String id:saved.getAll().keySet()){
                JSONObject p=new JSONObject(saved.getString(id,""));
                rows.put(new JSONObject().put("name",label(p)).put("id",id));
            }
            JSONObject current=active;
            return new JSONObject().put("items",rows).put("active",current==null?"":label(current))
                    .put("via",via).toString();
        }catch(Exception e){return "{\"items\":[]}";}
    }
    void remove(String pin){saved.edit().remove(pin).commit();}
    JSONObject select(String id,boolean force)throws Exception{
        boolean pairing=id.equals("new");
        JSONObject p=pairing?scanned:new JSONObject(saved.getString(id,""));
        require(p!=null);
        validate(p);
        if(pairing){
            scanned=null;
            String check=digest(identity().getPublic().getEncoded()).substring(0,10).toUpperCase(Locale.ROOT);
            ui.deviceCode(check);
            JSONObject reply=exchange(p,force,null,null);
            require(reply.getInt("status")==200&&reply.getString("grant").matches("[a-f0-9]{32}"));
            p.remove("join");
            p.put("grant",reply.getString("grant"));
            require(saved.edit().putString(p.getString("pin"),p.toString()).commit());
        }
        return p;
    }

    JSONObject request(JSONObject p,String op,String data)throws Exception{
        JSONObject reply;
        try{
            reply=exchange(p,relayOnly,op,data);
        }finally{
            if(op.equals("/unpair"))remove(p.optString("pin"));
        }
        return reply;
    }

    // The WebView has no access to the private key or grant. Each RPC has
    // independent queues and a fresh inner TLS session on the selected route.
    private final ConcurrentMap<String,Peer> peers=new ConcurrentHashMap<>();
    private volatile long retryIceAt;
    void closePeers(){for(Peer peer:peers.values())peer.close();}
    void iceEvent(String id,String kind,String value){
        if(id==null||kind==null||value==null)return;
        Peer peer=peers.get(id);
        if(peer!=null)peer.event(kind,value);
    }
    final class Peer implements AutoCloseable{
        final String id=UUID.randomUUID().toString();
        final BlockingQueue<String> signals=new ArrayBlockingQueue<>(3);
        final BlockingQueue<byte[]> packets=new ArrayBlockingQueue<>(96);
        volatile boolean closed;

        void event(String kind,String value){
            try{
                if(closed)return;
                if(kind.equals("offer")&&value.length()<=10000)signals.add(value);
                else if(kind.equals("open"))signals.add("open");
                else if(kind.equals("packet")&&value.length()<=24000){
                    byte[] data=Base64.decode(value,Base64.NO_WRAP);
                    require(data.length>0&&data.length<=16384&&packets.offer(data,500,TimeUnit.MILLISECONDS));
                }else close();
            }catch(Exception e){close();}
        }
        void negotiate(Pipe signaling)throws Exception{
            peers.put(id,this);
            signaling.until=System.nanoTime()+TimeUnit.MILLISECONDS.toNanos(4200);
            ui.iceCommand(id,"offer","");
            String offer=signals.poll(1200,TimeUnit.MILLISECONDS);
            require(offer!=null&&offer.startsWith("v=0"));
            signaling.write(new JSONObject().put("op","/ice")
                .put("data",new JSONObject().put("offer",offer).toString()));
            JSONObject response=signaling.read(16000);
            require(response.getInt("status")==200);
            String answer=new JSONObject(response.getString("data")).getString("answer");
            if(test){
                int mapped=0;
                for(String line:answer.split("\\r?\\n")){
                    if(!line.startsWith("a=candidate:"))continue;
                    String[] parts=line.split(" ");
                    require(parts.length>=8&&parts[4].equals("10.0.2.2"));
                    mapped++;
                }
                require(mapped==1);
            }
            ui.iceCommand(id,"answer",answer);
            require("open".equals(signals.poll(3200,TimeUnit.MILLISECONDS)));
        }
        void write(byte[] data,int n)throws Exception{
            require(!closed);
            ui.iceCommand(id,"packet",Base64.encodeToString(data,0,n,Base64.NO_WRAP));
        }
        public void close(){
            if(peers.remove(id,this)){
                closed=true;
                signals.offer("");
                packets.offer(new byte[0]);
                ui.iceCommand(id,"close","");
            }
        }
    }

    private JSONObject exchange(JSONObject pc,boolean force,String op,String data)throws Exception{
        boolean pair=op==null;
        String pin=pc.getString("pin"),route=pc.getString(pair?"join":"grant");
        Peer next=null;
        // 0 private TCP, 1 authenticated WSS discovery, 2 ICE, 3 relay only.
        for(int mode=force?3:0;mode<=3;mode++){
            if(mode==2&&next==null)continue;
            boolean sent=false, upgrading=false;
            try(Pipe pipe=new Pipe()){
                if(mode==0)pipe.direct(pc);
                else if(mode==2){
                    pipe.peer=next;
                    pipe.until=System.nanoTime()+TimeUnit.SECONDS.toNanos(4);
                }else pipe.relay(pc,route);
                pipe.open(pin);
                String nonce=pipe.read(1024).getString("nonce");
                require(nonce.matches("[a-f0-9]{64}"));
                KeyPair key=identity();
                Signature sig=Signature.getInstance("SHA256withECDSA");
                sig.initSign(key.getPrivate());
                sig.update((ALIAS+"\n"+nonce+"\n"+pin+"\n"+route).getBytes(StandardCharsets.US_ASCII));
                JSONObject auth=new JSONObject().put("type",pair?"pair":"call").put("route",route)
                    .put("pub",Base64.encodeToString(key.getPublic().getEncoded(),Base64.NO_WRAP))
                    .put("sig",Base64.encodeToString(sig.sign(),Base64.NO_WRAP));
                if(pair)sent=true;
                pipe.write(auth);
                JSONObject reply=pipe.read(1024);
                if(!pair&&reply.getInt("status")==200){
                    if(mode==1&&reply.optBoolean("ice")&&System.nanoTime()>=retryIceAt){
                        upgrading=true;
                        next=new Peer();
                        next.negotiate(pipe);
                        continue;
                    }
                    if(mode==2)pipe.until=System.nanoTime()+TimeUnit.SECONDS.toNanos(65);
                    sent=true;
                    pipe.write(new JSONObject().put("op",op).put("data",data));
                    reply=pipe.read(op.equals("/solid-job")?8500000:210000);
                }
                via=mode==0?"direct":mode==2?"p2p":"relay";
                return reply;
            }catch(Exception e){
                // Never repeat a submit if the PC might have seen it.
                if(next!=null){
                    next.close();
                    next=null;
                    if(!sent)retryIceAt=System.nanoTime()+TimeUnit.SECONDS.toNanos(20);
                }
                if(mode==3||!pc.has("relay")||mode==1&&!upgrading||sent&&!readOnly(op,data))throw e;
            }
        }
        throw new IOException();
    }
    static boolean readOnly(String op,String data)throws Exception{
        if("/fem-options".equals(op))return true;
        if("/sol101".equals(op))return new JSONObject(data).getString("op").matches("list|get|field");
        if("/solid-job".equals(op))return new JSONObject(data).getString("action").matches("poll|field");
        return "/quest".equals(op)&&new JSONObject(data).getString("op").matches("list|get|result|capabilities");
    }

    /** JSSE handles every TLS record and authentication. WebSocket boundaries are arbitrary. */
    static final class Pipe implements AutoCloseable{
        private Socket tcp;
        private WebSocket ws;
        private SSLEngine tls;
        private final BlockingQueue<byte[]> in=new ArrayBlockingQueue<>(10);
        private final ByteBuffer net=ByteBuffer.allocate(65536),out=ByteBuffer.allocate(65536);
        private final ByteBuffer plain=ByteBuffer.allocate(65536);
        private Peer peer;
        private long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(78);
        void direct(JSONObject pc)throws Exception{
            tcp=new Socket();
            tcp.connect(new InetSocketAddress(pc.getString("host"),pc.getInt("port")),1700);
            tcp.setTcpNoDelay(true);tcp.setSoTimeout(3200);
        }
        void relay(JSONObject pc,String route)throws Exception{
            // Trust only the exact relay leaf certificate carried by the workstation QR.
            ws=new WebSocketFactory().setSSLContext(pinned(pc.getString("outer")))
              .setConnectionTimeout(5500).setSocketTimeout(70000)
              .createSocket(pc.getString("relay")).addListener(new WebSocketAdapter(){
                public void onTextMessage(WebSocket s,String data)throws Exception{
                    if("ready".equals(data))in.put(new byte[]{1});else s.disconnect();
                }
                public void onBinaryMessage(WebSocket s,byte[] data)throws Exception{
                    if(data.length>32768||!in.offer(data,8,TimeUnit.SECONDS))s.disconnect();
                }
                public void onDisconnected(WebSocket s,WebSocketFrame a,WebSocketFrame b,boolean remote){in.offer(new byte[0]);}
              });
            ws.connect();
            ws.sendText(new JSONObject().put("role","phone").put("room",pc.getString("pin").substring(0,32))
                    .put("route",digest(("CAE-slot-v2:"+route).getBytes(StandardCharsets.US_ASCII)).substring(0,32)).toString());
            require(Arrays.equals(in.poll(7,TimeUnit.SECONDS),new byte[]{1}));
        }
        private void feed()throws Exception{
            if(ws!=null||peer!=null){
                byte[] data=(peer==null?in:peer.packets).poll(Math.max(1,until-System.nanoTime()),TimeUnit.NANOSECONDS);
                require(data!=null&&data.length>0);
                net.put(data);
            }else{
                int n=tcp.getInputStream().read(net.array(),net.position(),net.remaining());
                require(n>0);
                net.position(net.position()+n);
            }
        }
        void wrap(ByteBuffer input)throws Exception{
            out.clear();
            SSLEngineResult r=tls.wrap(input,out);
            require(r.getStatus()==SSLEngineResult.Status.OK);
            if(out.position()!=0){
                if(peer!=null)peer.write(out.array(),out.position());
                else if(ws!=null)ws.sendBinary(Arrays.copyOf(out.array(),out.position()));
                else tcp.getOutputStream().write(out.array(),0,out.position());
            }
            require(out.position()>0||r.bytesConsumed()>0||r.getHandshakeStatus()!=SSLEngineResult.HandshakeStatus.NEED_WRAP);
        }
        void unwrap()throws Exception{
            if(net.position()==0)feed();
            net.flip();
            SSLEngineResult r=tls.unwrap(net,plain);
            net.compact();
            if(r.getStatus()==SSLEngineResult.Status.BUFFER_UNDERFLOW)feed();
            else require(r.getStatus()==SSLEngineResult.Status.OK);
        }
        void open(String pin)throws Exception{
            tls=pinned(pin).createSSLEngine();
            tls.setUseClientMode(true);
            tls.setEnabledProtocols(new String[]{"TLSv1.2"});
            tls.setEnabledCipherSuites(new String[]{"TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256"});
            tls.beginHandshake();
            for(int n=0;n<128;n++){
                switch(tls.getHandshakeStatus()){
                    case NEED_TASK: tls.getDelegatedTask().run();break;
                    case NEED_WRAP: wrap(ByteBuffer.allocate(0));break;
                    case NEED_UNWRAP: unwrap();break;
                    case FINISHED: case NOT_HANDSHAKING:
                        if(tcp!=null)tcp.setSoTimeout(65000);
                        return;
                    default: throw new IOException();
                }
            }
            throw new IOException();
        }
        byte[] take(int n)throws Exception{
            byte[] bytes=new byte[n];
            int i=0;
            while(i<n){
                require(System.nanoTime()<until);
                if(plain.position()==0){unwrap();continue;}
                plain.flip();
                int len=Math.min(n-i,plain.remaining());
                plain.get(bytes,i,len);i+=len;
                plain.compact();
            }
            return bytes;
        }
        JSONObject read(int max)throws Exception{
            int n=ByteBuffer.wrap(take(4)).getInt();
            require(n>0&&n<=max);
            return new JSONObject(new String(take(n),StandardCharsets.UTF_8));
        }
        void write(JSONObject msg)throws Exception{
            byte[] bytes=msg.toString().getBytes(StandardCharsets.UTF_8);
            ByteBuffer src=ByteBuffer.allocate(bytes.length+4);
            src.putInt(bytes.length);src.put(bytes);src.flip();
            while(src.hasRemaining()){require(System.nanoTime()<until);wrap(src);}
        }
        public void close(){
            if(peer!=null)peer.close();
            if(ws!=null)ws.disconnect();
            if(tcp!=null)try{tcp.close();}catch(IOException ignored){}
        }
    }
}
