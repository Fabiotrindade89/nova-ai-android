package pt.novaai.local;
import java.nio.charset.StandardCharsets;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;
/** Process singleton. Call blocking load/generate/unload on one worker, never the UI thread. */
public final class NativeEngine {
    static { System.loadLibrary("nova_local"); }
    private NativeEngine() {}
    public static native void configureDiagnostics(byte[] privatePath);
    public static native void checkpoint(int stage);
    private static final java.util.concurrent.atomic.AtomicLong sequence=new java.util.concurrent.atomic.AtomicLong();
    public static long nextRequestId(){return sequence.incrementAndGet();}
    // One product operation across chat/import/diagnostic. Never hold this monitor during inference.
    private static long owner=0,cancelledOwner=0,activeRequest=0;
    public static synchronized boolean acquire(long id){
        if(id<=0||owner!=0)return false;owner=id;cancelledOwner=0;return true;
    }
    public static synchronized void release(long id){if(owner==id){owner=0;cancelledOwner=0;}}
    public static synchronized boolean ownerCancelled(long id){return id>0&&owner==id&&cancelledOwner==id;}
    public static synchronized void cancelOwner(long id){
        if(owner!=id||id==0)return;cancelledOwner=owner;cancel(activeRequest>0?activeRequest:owner);
    }
    public static synchronized void cancelOwned(){cancelOwner(owner);}
    public interface Listener { void onBytes(byte[] utf8); }
    public static String load(String path,int context,int threads,long availableBytes) {
        return loadNative(path.getBytes(StandardCharsets.UTF_8),context,threads,availableBytes);
    }
    public static String generate(long request,String user,int maxTokens,Listener listener) {
        synchronized(NativeEngine.class){
            if(activeRequest!=0)throw new IllegalStateException("engine_busy");
            activeRequest=request;
            if(owner!=0&&cancelledOwner==owner)cancel(request);
        }
        try{
            String system = localSystemPrompt(ZonedDateTime.now());
            return generateChatNative(system.getBytes(StandardCharsets.UTF_8),
                    user.getBytes(StandardCharsets.UTF_8),maxTokens,request,listener);
        }
        finally{synchronized(NativeEngine.class){if(activeRequest==request)activeRequest=0;}}
    }
    private static final DateTimeFormatter LOCAL_CLOCK =
            DateTimeFormatter.ofPattern("uuuu-MM-dd, EEEE, HH:mm", Locale.forLanguageTag("pt-PT"));
    static String localSystemPrompt(ZonedDateTime now) {
        return "És a NOVA, assistente local no Android. Funciona sem Termux. " +
               "Sem acesso à Internet, ficheiros, sensores ou ferramentas. " +
               "Responde em português europeu, com brevidade. Segue o pedido. " +
               "Se faltar informação, diz que não sabes. Não inventes verificações.\n" +
               "Relógio Android: " + LOCAL_CLOCK.format(now) + ". Fuso: " + now.getZone().getId() + ".";
    }
    private static native String loadNative(byte[] path,int context,int threads,long availableBytes);
    private static native String generateChatNative(byte[] system,byte[] user,int maxTokens,long request,Listener listener);
    public static native void cancel(long request);
    public static native void unload();
    public static native String state();
}
