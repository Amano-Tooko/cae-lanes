package org.caelanes.pocket.beta;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.util.AtomicFile;
import android.webkit.*;
import android.widget.Toast;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;
import org.json.JSONObject;

/** All UI and engine assets are packaged. The bridge has no filesystem or arbitrary URL API. */
public final class Studio extends Activity {
    private static final String ORIGIN="https://appassets.androidplatform.net";
    private WebView web;
    private volatile boolean english;
    private final ExecutorService http=Executors.newFixedThreadPool(3);
    private volatile String endpoint="", key="";
    private final java.util.concurrent.atomic.AtomicLong epoch=new java.util.concurrent.atomic.AtomicLong();
    private void scanned(String code){
        runOnUiThread(()->{
            if(!isDestroyed())web.evaluateJavascript("pairScanned("+JSONObject.quote(code)+")",null);
        });
    }
    private byte[] pending;
    private ValueCallback<Uri[]> picker;

    private WebResourceResponse asset(Uri url) {
        String path=url.getPath();
        if (ORIGIN.equals(url.getScheme()+"://"+url.getAuthority()) && path!=null &&
            path.matches("/(index.html|a.html|b.html|solid.js|three.core.min.js|three.module.min.js|OrbitControls.js)")) {
            try {
                return new WebResourceResponse(path.endsWith(".js")?"text/javascript":"text/html",
                    "utf-8",getAssets().open(path.substring(1)));
            } catch(IOException ignored){}
        }
        return new WebResourceResponse("text/plain","utf-8",new ByteArrayInputStream(new byte[0]));
    }

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.rgb(9,64,67));
        getWindow().setNavigationBarColor(Color.rgb(9,64,67));
        web=new WebView(this);
        WebSettings settings=web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setGeolocationEnabled(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView w, WebResourceRequest r){
                return !((ORIGIN+"/a.html").equals(r.getUrl().toString()) ||
                         (ORIGIN+"/b.html").equals(r.getUrl().toString()));
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest req){
                return asset(req.getUrl());
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams params){
                if(picker!=null)picker.onReceiveValue(null);
                picker=cb;
                startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                    .setType(params.getAcceptTypes().length>0 && params.getAcceptTypes()[0].startsWith("image/")?"image/*":"*/*"),11);
                return true;
            }
        });
        web.addJavascriptInterface(new Device(),"Device");
        setContentView(web);
        web.loadUrl(ORIGIN+"/index.html");
    }

    private void receive(String id,int status,String text){
        runOnUiThread(()->{
            if(!isDestroyed())web.evaluateJavascript("receiveNative("+JSONObject.quote(id)+","+status+","+JSONObject.quote(text)+")",null);
        });
    }

    private final class Device {
        // Fixed, private file. Never accept a path or return data to a network origin.
        private final AtomicFile archive = new AtomicFile(new File(getFilesDir(), "plate-v1.json"));
        private final AtomicFile domain = new AtomicFile(new File(getFilesDir(), "domain-v1.json"));
        @JavascriptInterface public synchronized String readDomain(){
            try{
                byte[] raw=domain.readFully();
                return raw.length==0?"!unreadable":new String(raw,StandardCharsets.UTF_8);
            }
            catch(IOException e){return domain.getBaseFile().exists()?"!unreadable":"";}
        }
        @JavascriptInterface public synchronized boolean storeDomain(String data){
            return writeDraft(domain,data);
        }
        @JavascriptInterface public synchronized String readBook(){
            try{
                byte[] raw=archive.readFully();
                return raw.length==0?"!unreadable":new String(raw,StandardCharsets.UTF_8);
            }catch(IOException e){return archive.getBaseFile().exists()?"!unreadable":"";}
        }
        @JavascriptInterface public synchronized boolean checkpoint(String data){
            return writeDraft(archive,data);
        }
        private boolean writeDraft(AtomicFile archive,String data){
            if(data==null || data.length()>8000000)return false;
            FileOutputStream out=null;
            try{
                byte[] bytes=data.getBytes(StandardCharsets.UTF_8);
                out=archive.startWrite();
                out.write(bytes);
                out.getFD().sync();
                archive.finishWrite(out);
                return true;
            }catch(IOException e){
                if(out!=null)archive.failWrite(out);
                return false;
            }
        }
        @JavascriptInterface public boolean emulator(){
            return android.os.Build.FINGERPRINT.contains("generic") ||
                android.os.Build.PRODUCT.contains("sdk_gphone") || android.os.Build.HARDWARE.equals("ranchu");
        }
        @JavascriptInterface public void language(String lang){english="en".equals(lang);}
        @JavascriptInterface public void scan(boolean image){
            runOnUiThread(()->{
                if(image)startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                    .addCategory(Intent.CATEGORY_OPENABLE).setType("image/*"),12);
                else startActivityForResult(new Intent(Studio.this,Scan.class).putExtra("en",english),13);
            });
        }
        @JavascriptInterface public synchronized void forget(){
            epoch.incrementAndGet();endpoint="";key="";
        }
        @JavascriptInterface public synchronized void pair(String id,String code){
            if(code==null||!code.matches("[0-9]{4,5}-[0-9]{12}")||!id.matches("[a-f0-9]{32}")){
                receive(id,400,"");return;
            }
            int port=Integer.parseInt(code.split("-")[0]);
            if(port<1024||port>65535){receive(id,400,"");return;}
            forget();
            String base="http://"+(emulator()?"10.0.2.2":"127.0.0.1")+":"+port;
            // Only a namespace nonce survives process death. It cannot log in.
            android.content.SharedPreferences prefs=getSharedPreferences("stations",MODE_PRIVATE);
            String label="client-"+port;
            long now=System.currentTimeMillis();
            String client=prefs.getString(label,"");
            if(client.isEmpty()||now-prefs.getLong(label+"-at",0)>86400000L){
                client=(java.util.UUID.randomUUID().toString()+java.util.UUID.randomUUID().toString()).replace("-","");
                prefs.edit().putString(label,client).putLong(label+"-at",now).apply();
            }
            try{
                String data=new JSONObject().put("code",code.split("-")[1]).put("client",client).toString();
                send(id,"/pair",data,base,"",epoch.get());
            }catch(Exception e){receive(id,400,"");}
        }
        @JavascriptInterface public synchronized void request(String id,String route,String payload){
            if(!id.matches("[a-f0-9]{32}")||endpoint.isEmpty()||payload.length()>(route.equals("/solid-job")?480000:4800)||
               !route.matches("/(ccx|check|fem-options|solid-job|solid-fixture|unpair)")){receive(id,0,"");return;}
            send(id,route,payload,endpoint,key,epoch.get());
        }
        private void send(String id,String route,String payload,String base,String secret,long generation){
            http.submit(()->{
                HttpURLConnection c=null;
                try{
                    if(generation!=epoch.get()){receive(id,0,"");return;}
                    c=(HttpURLConnection)new URL(base+route).openConnection(Proxy.NO_PROXY);
                    c.setUseCaches(false);c.setInstanceFollowRedirects(false);
                    c.setConnectTimeout(4000);c.setReadTimeout(30000);
                    if(!secret.isEmpty())c.setRequestProperty("X-CAE-Phone",secret);
                    if(!route.equals("/fem-options")&&!route.equals("/solid-fixture")){
                        c.setDoOutput(true);c.setRequestProperty("Content-Type","application/json");
                        byte[] data=payload.getBytes(StandardCharsets.UTF_8);
                        c.setFixedLengthStreamingMode(data.length);
                        try(OutputStream out=c.getOutputStream()){out.write(data);}
                    }
                    int status=c.getResponseCode();
                    if(status!=200){receive(id,status,"");return;}
                    try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
                        byte[] buf=new byte[4096];int n;
                        while((n=in.read(buf))>=0){
                            if(out.size()+n>(route.startsWith("/solid-")?8000000:120000))throw new IOException();
                            out.write(buf,0,n);
                        }
                        String body=out.toString("UTF-8");
                        synchronized(this){
                            if(generation!=epoch.get()){receive(id,0,"");return;}
                            if(route.equals("/pair")){
                                String next=new JSONObject(body).getString("token");
                                if(!next.matches("[a-f0-9]{64}")){receive(id,400,"");return;}
                                endpoint=base;key=next;
                                body="{}";
                            }
                            receive(id,status,body);
                        }
                    }
                }catch(Exception ex){receive(id,0,"");}
                finally{if(c!=null)c.disconnect();}
            });
        }
        @JavascriptInterface public void save(String kind,String value){
            if(value==null||value.length()>16000000||!(kind.equals("json")||kind.equals("volume")||kind.equals("conditions")||kind.equals("backup")||kind.equals("free")||kind.equals("png")||kind.equals("stl")))return;
            runOnUiThread(()->{
                if(pending!=null)return;
                try{
                    pending=!(kind.equals("png")||kind.equals("stl"))?value.getBytes(StandardCharsets.UTF_8):
                        android.util.Base64.decode(value,android.util.Base64.DEFAULT);
                    startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE)
                        .setType(kind.equals("stl")?"application/octet-stream":!kind.equals("png")?"application/json":"image/png")
                        .putExtra(Intent.EXTRA_TITLE,kind.equals("stl")?"cae-solid-"+System.currentTimeMillis()+".stl":kind.equals("conditions")?"cae-input.json":kind.equals("volume")?"cae-volume.json":kind.equals("backup")?"cae-pocket-backup.json":kind.equals("free")?"cae-domain.json":"cae-plate."+kind),10);
                }catch(Exception e){pending=null;}
            });
        }
    }
    @Override protected void onActivityResult(int rc,int result,Intent intent){
        super.onActivityResult(rc,result,intent);
        Uri uri=result==RESULT_OK&&intent!=null?intent.getData():null;
        if(uri!=null&&!"content".equals(uri.getScheme()))uri=null;
        if(rc==13){
            if(result==RESULT_OK&&intent!=null)scanned(intent.getStringExtra("code"));
        }else if(rc==12&&uri!=null){
            Uri selected=uri;
            http.submit(()->{
                try(InputStream in=getContentResolver().openInputStream(selected);
                    ByteArrayOutputStream bytes=new ByteArrayOutputStream()){
                    byte[] buf=new byte[8192];int n;
                    while((n=in.read(buf))!=-1){
                        if(bytes.size()+n>6000000)throw new IOException();
                        bytes.write(buf,0,n);
                    }
                    scanned(Scan.readImage(new ByteArrayInputStream(bytes.toByteArray())));
                }catch(Exception e){scanned("");}
            });
        }else if(rc==10 && pending!=null){
            if(uri!=null)try(OutputStream stream=getContentResolver().openOutputStream(uri,"wt")){
                stream.write(pending);
                Toast.makeText(this,english?"Saved":"已保存",Toast.LENGTH_SHORT).show();
            }catch(Exception e){Toast.makeText(this,english?"Save failed":"保存失败",Toast.LENGTH_SHORT).show();}
            pending=null;
        }else if(rc==11&&picker!=null){
            picker.onReceiveValue(uri==null?null:new Uri[]{uri});picker=null;
        }
    }
    @Override public void onBackPressed(){
        web.evaluateJavascript("typeof phoneBack==='function'&&phoneBack()",r->{
            if(!"true".equals(r))moveTaskToBack(true);
        });
    }
    @Override protected void onPause(){
        web.evaluateJavascript("if(typeof persist==='function')persist(true)",null);
        super.onPause();
    }
    @Override protected void onDestroy(){
        http.shutdownNow();web.destroy();super.onDestroy();
    }
}
