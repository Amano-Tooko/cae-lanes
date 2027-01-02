package org.caelanes.pocket.beta;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.hardware.Camera;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import com.google.zxing.*;
import com.google.zxing.qrcode.QRCodeReader;
import com.google.zxing.common.HybridBinarizer;
import java.io.InputStream;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Local QR reader. Never navigate to decoded text and never store or send images. */
@SuppressWarnings("deprecation")
public final class Scan extends Activity implements SurfaceHolder.Callback {
    private Camera camera;
    private SurfaceView preview;
    private TextView info;
    private final ExecutorService decoder=Executors.newSingleThreadExecutor();
    private boolean visible;

    static String decode(LuminanceSource src) {
        try {
            BinaryBitmap image=new BinaryBitmap(new HybridBinarizer(src));
            String raw=new QRCodeReader().decode(image,Collections.singletonMap(DecodeHintType.TRY_HARDER,true)).getText();
            if(raw.matches("CAE2:[A-Za-z0-9_-]{100,1400}"))return raw;
            if(raw.matches("CAE1:[0-9]{4,5}-[0-9]{12}"))return raw.substring(5);
        } catch(ReaderException | RuntimeException ignored){}
        return "";
    }

    static String readImage(InputStream input){
        try{
            BitmapFactory.Options o=new BitmapFactory.Options();
            o.inJustDecodeBounds=true;
            input.mark(6000001);
            BitmapFactory.decodeStream(input,null,o);
            if(o.outWidth<24||o.outHeight<24||(long)o.outWidth*o.outHeight>16000000)return "";
            o.inJustDecodeBounds=false;o.inSampleSize=1;
            while(Math.max(o.outWidth,o.outHeight)/o.inSampleSize>1600)o.inSampleSize*=2;
            input.reset();
            Bitmap image=BitmapFactory.decodeStream(input,null,o);
            if(image==null)return "";
            int w=image.getWidth(),h=image.getHeight();
            int[] pixels=new int[w*h];
            image.getPixels(pixels,0,w,0,0,w,h);
            image.recycle();
            return decode(new RGBLuminanceSource(w,h,pixels));
        }catch(Exception ignored){return "";}
    }

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        info=new TextView(this);info.setTextSize(18);info.setPadding(34,38,34,38);
        info.setText(getIntent().getBooleanExtra("en",false)?"Scan the CAE Pocket code on your PC. Verify the pairing details.":"对准电脑上的 CAE Pocket 配对码。仅在手机识别，返回后请核对配对信息。");
        box.addView(info);
        preview=new SurfaceView(this);
        box.addView(preview,new LinearLayout.LayoutParams(-1,0,1));
        preview.getHolder().addCallback(this);
        Button back=new Button(this);back.setText(getIntent().getBooleanExtra("en",false)?"Enter code manually":"返回手动配对");
        back.setOnClickListener(v->finish());
        box.addView(back);setContentView(box);
        if(checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)
            requestPermissions(new String[]{Manifest.permission.CAMERA},1);
    }

    @Override public void onRequestPermissionsResult(int id,String[] perms,int[] result){
        if(result.length>0 && result[0]==PackageManager.PERMISSION_GRANTED)start();
        else info.setText(getIntent().getBooleanExtra("en",false)?"No camera permission. Use an image or enter the code.":"未授权相机。可返回输入配对码或从图片识别。");
    }

    private void start(){
        if(!visible||camera!=null||!preview.getHolder().getSurface().isValid()
            ||checkSelfPermission(Manifest.permission.CAMERA)!=PackageManager.PERMISSION_GRANTED)return;
        try{
            camera=Camera.open();
            Camera.Parameters params=camera.getParameters();
            if(params.getSupportedFocusModes().contains(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE))
                params.setFocusMode(Camera.Parameters.FOCUS_MODE_CONTINUOUS_PICTURE);
            params.setPreviewFormat(ImageFormat.NV21);
            camera.setParameters(params);
            Camera.CameraInfo lens=new Camera.CameraInfo();
            Camera.getCameraInfo(0,lens);
            camera.setDisplayOrientation((lens.orientation+360-90*getWindowManager().getDefaultDisplay().getRotation())%360);
            camera.setPreviewDisplay(preview.getHolder());
            camera.startPreview();
            readFrame(camera);
        }catch(Exception e){stop();info.setText(getIntent().getBooleanExtra("en",false)?"Camera unavailable. Enter the code or use an image.":"相机不可用，可手动输入或从图片识别。");}
    }
    private void readFrame(Camera c){
        if(c!=camera||!visible)return;
        try{
            Camera.Size s=c.getParameters().getPreviewSize();
            c.setOneShotPreviewCallback((data,src)->{
                if(camera!=src||!visible)return;
                decoder.execute(()->{
                    String value=data==null?"":decode(new PlanarYUVLuminanceSource(data,s.width,s.height,0,0,s.width,s.height,false));
                    runOnUiThread(()->{
                        if(!visible||src!=camera)return;
                        if(value.isEmpty())preview.postDelayed(()->readFrame(src),160);
                        else {setResult(RESULT_OK,new Intent().putExtra("code",value));finish();}
                    });
                });
            });
        }catch(RuntimeException e){stop();info.setText(getIntent().getBooleanExtra("en",false)?"Capture interrupted. Enter the code or use an image.":"取景中断，请改用图片或手动配对。");}
    }
    private void stop(){
        Camera c=camera;camera=null;
        if(c!=null){try{c.stopPreview();}catch(RuntimeException ignored){}c.release();}
    }
    @Override protected void onResume(){super.onResume();visible=true;start();}
    @Override protected void onPause(){visible=false;stop();super.onPause();}
    @Override protected void onDestroy(){decoder.shutdownNow();super.onDestroy();}
    public void surfaceCreated(SurfaceHolder h){start();}
    public void surfaceChanged(SurfaceHolder h,int fmt,int w,int height){}
    public void surfaceDestroyed(SurfaceHolder h){stop();}
}
