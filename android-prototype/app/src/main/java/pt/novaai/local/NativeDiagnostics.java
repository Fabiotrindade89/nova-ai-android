package pt.novaai.local;

import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Process;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/** Private bounded checkpoints and own-UID exit reasons; no credentials, chat, URIs or raw tombstones. */
public final class NativeDiagnostics {
    private static Context application;
    private static File journal;
    private static volatile boolean ready;
    private static volatile String journalError;
    private NativeDiagnostics() {}
    public static synchronized void initialize(Context context) {
        application=context.getApplicationContext();
    }
    private static synchronized void prepare() throws IOException {
        if (ready) return;
        if (application==null) throw new IOException("diagnostics_not_initialized");
        File dir=new File(application.getFilesDir(),"diagnostics");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("diagnostics_directory");
        journal=new File(dir,"native.tsv");
        NativeEngine.configureDiagnostics(journal.getAbsolutePath().getBytes(StandardCharsets.UTF_8));
        ready=true;
    }
    private static File directory() throws IOException {
        if(application==null) throw new IOException("diagnostics_not_initialized");
        File dir=new File(application.getFilesDir(),"diagnostics");
        if(!dir.isDirectory() && !dir.mkdirs()) throw new IOException("diagnostics_directory");
        return dir;
    }
    private static synchronized JSONObject javaStage(File file) throws Exception {
        JSONObject stored;
        try(InputStream in=new android.util.AtomicFile(file).openRead()) {
            stored=new JSONObject(new String(bounded(in,1024),StandardCharsets.UTF_8));
        } catch(FileNotFoundException e) {return null;}
        // Numeric allowlist even for a corrupted/stale private file.
        return new JSONObject().put("pid",stored.getLong("pid")).put("tid",stored.getLong("tid"))
            .put("wall_ms",stored.getLong("wall_ms")).put("stage",stored.getInt("stage"));
    }
    private static void atomicStage(File file,JSONObject value) throws Exception {
        android.util.AtomicFile atomic=new android.util.AtomicFile(file);FileOutputStream out=null;
        try {
            out=atomic.startWrite();out.write(value.toString().getBytes(StandardCharsets.UTF_8));
            out.getFD().sync();atomic.finishWrite(out);
        } catch(Exception e) {if(out!=null) atomic.failWrite(out);throw e;}
    }
    private static synchronized void saveJavaStage(int stage) throws Exception {
        File dir=directory(),current=new File(dir,"java-stage.json");
        JSONObject old=null;
        try {old=javaStage(current);} catch(Exception ignored) {}
        if(old!=null && old.getLong("pid")!=Process.myPid()) atomicStage(new File(dir,"java-stage.previous.json"),old);
        atomicStage(current,new JSONObject().put("pid",Process.myPid()).put("tid",Process.myTid())
            .put("wall_ms",System.currentTimeMillis()).put("stage",stage));
    }
    // Called only off the main thread. 1 boot, 2 Python ready, 9 before first native class access;
    // 10 worker, 11 GGUF hash start, 12 hash OK, 13 load, 14 loaded,
    // 15 generate, 16 generated, 17 exception, 18 persisted, 19 persistence failure, 20 released.
    public static void mark(int stage) {
        if(stage<1 || stage>32) return;
        try {saveJavaStage(stage);} catch(Exception ignored) {}
        // Boot/export must remain usable even if loading libnova_local aborts the process.
        if(stage<10) return;
        try { prepare(); NativeEngine.checkpoint(stage); }
        catch (IOException | RuntimeException | LinkageError e) {journalError=e.getClass().getSimpleName();}
    }
    private static byte[] bounded(InputStream input,int limit) throws IOException {
        ByteArrayOutputStream out=new ByteArrayOutputStream(); byte[] buffer=new byte[8192]; int n;
        while ((n=input.read(buffer))!=-1) {
            if (n>limit-out.size()) throw new IOException("diagnostics_limit");
            out.write(buffer,0,n);
        }
        return out.toByteArray();
    }
    private static JSONArray checkpoints(File path) throws Exception {
        JSONArray rows=new JSONArray();
        if (!path.isFile()) return rows;
        byte[] bytes;
        try (InputStream in=new FileInputStream(path)) { bytes=bounded(in,65536); }
        for (String line:new String(bytes,StandardCharsets.US_ASCII).split("\n")) {
            String[] v=line.split("\t");
            if (v.length!=6 || !v[4].matches("[a-z0-9_]{1,64}")) continue;
            try {
                rows.put(new JSONObject().put("wall_ms",Long.parseLong(v[0])).put("mono_ms",Long.parseLong(v[1]))
                    .put("pid",Long.parseLong(v[2])).put("tid",Long.parseLong(v[3])).put("stage",v[4]).put("stack_bytes",Long.parseLong(v[5])));
            } catch (NumberFormatException ignored) {}
        }
        return rows;
    }
    public static String snapshot() throws Exception {
        JSONObject out=new JSONObject().put("schema",1).put("scope","own_app_only_no_chat_no_keys_no_raw_trace")
            .put("captured_wall_ms",System.currentTimeMillis()).put("pid",Process.myPid()).put("uid",Process.myUid())
            .put("device_model",Build.MODEL).put("sdk",Build.VERSION.SDK_INT).put("abi",Build.SUPPORTED_ABIS[0]);
        Context context=application;
        if (context==null) throw new IOException("diagnostics_not_initialized");
        PackageInfo info=context.getPackageManager().getPackageInfo(context.getPackageName(),
            Build.VERSION.SDK_INT>=28 ? PackageManager.GET_SIGNING_CERTIFICATES : PackageManager.GET_SIGNATURES);
        out.put("package",context.getPackageName()).put("version",info.versionName)
            .put("version_code",Build.VERSION.SDK_INT>=28 ? info.getLongVersionCode() : info.versionCode);
        android.content.pm.Signature[] signatures=Build.VERSION.SDK_INT>=28
            ? (info.signingInfo==null ? null : info.signingInfo.getApkContentsSigners()) : info.signatures;
        if (signatures!=null && signatures.length>0) {
            byte[] hash=MessageDigest.getInstance("SHA-256").digest(signatures[0].toByteArray());
            StringBuilder hex=new StringBuilder(); for(byte b:hash) hex.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
            out.put("signer_sha256",hex.toString());
        }
        // Read-only export: no class initialization of NativeEngine and no JNI calls.
        File dir=directory(),path=new File(dir,"native.tsv");
        out.put("journal_ready",ready).put("journal_present",path.isFile());
        if(journalError!=null) out.put("journal_error",journalError);
        try {out.put("java_checkpoint",javaStage(new File(dir,"java-stage.json")))
            .put("previous_java_checkpoint",javaStage(new File(dir,"java-stage.previous.json")));}
        catch(Exception e) {out.put("java_checkpoint_error",e.getClass().getSimpleName());}
        if (path.isFile()) {
            try {out.put("previous_checkpoints",checkpoints(new File(path.getPath()+".1"))).put("checkpoints",checkpoints(path));}
            catch (Exception e) {out.put("journal_read_error",e.getClass().getSimpleName());}
        }
        Runtime runtime=Runtime.getRuntime();
        out.put("java_heap_max_bytes",runtime.maxMemory()).put("java_heap_used_bytes",runtime.totalMemory()-runtime.freeMemory());
        ActivityManager manager=(ActivityManager)context.getSystemService(Context.ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo memory=new ActivityManager.MemoryInfo(); manager.getMemoryInfo(memory);
        out.put("system_available_bytes",memory.availMem).put("system_low_memory",memory.lowMemory);
        JSONArray exits=new JSONArray();
        if (Build.VERSION.SDK_INT>=30) {
            try {
                for(ApplicationExitInfo exit:manager.getHistoricalProcessExitReasons(context.getPackageName(),0,8)) {
                    JSONObject row=new JSONObject().put("timestamp",exit.getTimestamp()).put("pid",exit.getPid())
                        .put("reason",exit.getReason()).put("status",exit.getStatus()).put("pss_kb",exit.getPss()).put("rss_kb",exit.getRss())
                        .put("importance",exit.getImportance());
                    // Descriptions, abort messages, registers, memory, thread names and logs are deliberately excluded.
                    if (Build.VERSION.SDK_INT>=31 && exit.getReason()==ApplicationExitInfo.REASON_CRASH_NATIVE) {
                        try(InputStream in=exit.getTraceInputStream()) {
                            row.put("native_trace_available",in!=null);
                            if(in!=null) {
                                NativeTrace trace=NativeTrace.parse(bounded(in,NativeTrace.MAX_BYTES)); JSONArray frames=new JSONArray();
                                for(NativeTrace.Frame f:trace.frames) frames.put(new JSONObject().put("library",f.library)
                                    .put("relative_pc","0x"+Long.toHexString(f.relativePc)).put("build_id",f.buildId));
                                row.put("native_pid",trace.pid).put("native_tid",trace.tid).put("signal",trace.signal)
                                    .put("signal_code",trace.signalCode).put("frames",frames);
                            }
                        } catch(Exception e) { row.put("trace_error",e.getClass().getSimpleName()); }
                    }
                    exits.put(row);
                }
                out.put("exit_info_available",true);
            } catch (RuntimeException e) {out.put("exit_info_available",false).put("exit_info_error",e.getClass().getSimpleName());}
        } else out.put("exit_info_available",false);
        return out.put("exits",exits).toString(2);
    }
}
