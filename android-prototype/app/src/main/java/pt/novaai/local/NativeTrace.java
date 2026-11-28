package pt.novaai.local;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Allowlist reader for AOSP debuggerd/proto/tombstone.proto. Never exports memory or logs. */
public final class NativeTrace {
    public static final int MAX_BYTES = 8 * 1024 * 1024;
    public static final class Frame {
        public long relativePc;
        public String library = "other", buildId = "";
    }
    public long pid, tid, signal, signalCode;
    public final List<Frame> frames = new ArrayList<>();

    public static NativeTrace parse(byte[] bytes) throws IOException {
        if (bytes.length > MAX_BYTES) throw new IOException("trace_limit");
        NativeTrace result = new NativeTrace();
        Reader r = new Reader(bytes, 0, bytes.length);
        // Find the crashing TID before traversing the unordered map of threads.
        while (r.next()) {
            if (r.field == 5) result.pid = r.number();
            else if (r.field == 6) result.tid = r.number();
            else if (r.field == 10) {
                Reader s = r.message();
                while (s.next()) {
                    if (s.field == 1) result.signal = s.number();
                    else if (s.field == 3) result.signalCode = s.number();
                }
            }
        }
        r = new Reader(bytes, 0, bytes.length);
        while (r.next()) {
            if (r.field != 16) continue;
            Reader entry = r.message(); long key = 0; Reader thread = null;
            while (entry.next()) {
                if (entry.field == 1) key = entry.number();
                else if (entry.field == 2) thread = entry.message();
            }
            if (key != result.tid || thread == null) continue;
            while (thread.next()) {
                if (thread.field != 4 || result.frames.size() >= 64) continue;
                Reader f = thread.message(); Frame frame = new Frame();
                while (f.next()) {
                    if (f.field == 1) frame.relativePc = f.number();
                    else if (f.field == 6) {
                        String path = f.string();
                        String name = path.substring(path.lastIndexOf('/') + 1);
                        if (name.matches("lib(nova_local|c\\+\\+_shared|c|m|art|python3\\.14|chaquopy_java)\\.so")) frame.library = name;
                    } else if (f.field == 8) {
                        String id = f.string();
                        if (id.matches("[a-fA-F0-9]{1,128}")) frame.buildId = id;
                    }
                }
                result.frames.add(frame);
            }
        }
        return result;
    }

    private static final class Reader {
        final byte[] bytes; final int end;
        int pos, next, field, wire, valueStart;
        Reader(byte[] bytes, int start, int end) { this.bytes=bytes; this.pos=start; this.next=start; this.end=end; }
        long varint() throws IOException {
            long value=0;
            for (int shift=0; shift<64; shift+=7) {
                if (pos>=end) throw new IOException("truncated_trace");
                int b=bytes[pos++]&255;
                if (shift==63 && (b&254)!=0) throw new IOException("invalid_varint");
                value|=(long)(b&127)<<shift;
                if ((b&128)==0) return value;
            }
            throw new IOException("invalid_varint");
        }
        boolean next() throws IOException {
            pos=next;
            if (pos==end) return false;
            long tag=varint(); wire=(int)(tag&7); field=(int)(tag>>>3);
            if (field<=0) throw new IOException("invalid_field");
            valueStart=pos;
            if (wire==0) varint();
            else if (wire==1) advance(8);
            else if (wire==2) {long length=varint(); if (length<0 || length>end-pos) throw new IOException("invalid_length"); advance((int)length);}
            else if (wire==5) advance(4);
            else throw new IOException("invalid_wire");
            next=pos; pos=valueStart; return true;
        }
        void advance(int n) throws IOException { if (n>end-pos) throw new IOException("truncated_trace"); pos+=n; }
        long number() throws IOException { if (wire!=0) throw new IOException("expected_number"); pos=valueStart; return varint(); }
        Reader message() throws IOException {
            if (wire!=2) throw new IOException("expected_message");
            pos=valueStart; int n=(int)varint(); return new Reader(bytes,pos,pos+n);
        }
        String string() throws IOException {
            Reader r=message();
            // Library/build-id fields have bounded text; all other text is skipped without decoding.
            if (r.end-r.pos>1024) return "";
            return new String(bytes,r.pos,r.end-r.pos,StandardCharsets.UTF_8);
        }
    }
}
