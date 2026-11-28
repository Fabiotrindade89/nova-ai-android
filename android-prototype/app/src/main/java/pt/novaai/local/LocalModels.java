package pt.novaai.local;
import android.app.ActivityManager;
import android.content.Context;
import android.net.Uri;
import com.chaquo.python.Python;
import java.io.*;
import java.security.MessageDigest;
/** SAF copy to this package's private model directory. Never uses a Termux pathname. */
public final class LocalModels {
 private static Context application;
 private static boolean hostActive;
 private static long chatLease;
 public static synchronized void setHostActive(boolean active){hostActive=active;if(!active&&chatLease>0)NativeEngine.cancelOwner(chatLease);}
 public static synchronized void cancelChat(){if(chatLease>0)NativeEngine.cancelOwner(chatLease);}
 public static synchronized boolean acquireForChat(long id){
  if(!hostActive||!NativeEngine.acquire(id))return false;chatLease=id;return true;
 }
 public static synchronized void releaseChat(long id){NativeEngine.release(id);if(chatLease==id)chatLease=0;}
 private LocalModels(){}
 public static void initialize(Context context){application=context.getApplicationContext();NativeDiagnostics.initialize(context);}
 public static long memoryBudget(){
  if(application==null)throw new IllegalStateException("android_context_required");
  ActivityManager.MemoryInfo info=new ActivityManager.MemoryInfo();
  ((ActivityManager)application.getSystemService(Context.ACTIVITY_SERVICE)).getMemoryInfo(info);
  if(info.lowMemory||info.availMem<512L*1024*1024)throw new IllegalStateException("insufficient_memory");
  return info.availMem-512L*1024*1024;
 }
 public static void importFrom(Context context,Uri uri)throws Exception{
  NativeDiagnostics.mark(9);
  long lease=NativeEngine.nextRequestId();
  if(!acquireForChat(lease))throw new IllegalStateException("engine_busy");
  File partial=null;
  try{
   File dir=new File(context.getFilesDir(),"models");
   if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("model_directory");
   long max=Python.getInstance().getModule("local_chat").callAttr("max_model_bytes").toLong();
   partial=File.createTempFile("gguf-import-",".part",dir);
   long total=0;MessageDigest sha=MessageDigest.getInstance("SHA-256");byte[] buffer=new byte[65536];
   try(InputStream input=context.getContentResolver().openInputStream(uri);FileOutputStream output=new FileOutputStream(partial)){
    if(input==null)throw new IOException("model_unavailable");int count;
    while((count=input.read(buffer))!=-1){
     if(NativeEngine.ownerCancelled(lease))throw new IOException("cancelled");
     total+=count;if(total>max||dir.getUsableSpace()<count+64L*1024*1024)throw new IOException("model_size_or_storage");
     sha.update(buffer,0,count);output.write(buffer,0,count);
    }
    output.getFD().sync();
   }
   if(NativeEngine.ownerCancelled(lease))throw new IOException("cancelled");
   StringBuilder hex=new StringBuilder();for(byte b:sha.digest())hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
   Python.getInstance().getModule("local_chat").callAttr("import_model",partial.getAbsolutePath(),total,hex.toString());
  }finally{if(partial!=null&&partial.exists())partial.delete();releaseChat(lease);}
 }
}
