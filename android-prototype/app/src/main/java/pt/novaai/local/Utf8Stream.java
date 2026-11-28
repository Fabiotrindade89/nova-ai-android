package pt.novaai.local;
import java.nio.*;
import java.nio.charset.*;
import java.util.Arrays;
/** A token may end in the middle of a UTF-8 code point. */
public final class Utf8Stream {
 private final CharsetDecoder decoder=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT);
 private byte[] tail=new byte[0];
 public boolean hasIncompleteTail(){return tail.length!=0;}
 public String finish() throws CharacterCodingException {
  if(hasIncompleteTail()){tail=new byte[0];decoder.reset();return "";}
  return append(new byte[0],true);
 }
 public String append(byte[] piece,boolean end) throws CharacterCodingException {
  byte[] bytes=Arrays.copyOf(tail,tail.length+piece.length);System.arraycopy(piece,0,bytes,tail.length,piece.length);
  ByteBuffer in=ByteBuffer.wrap(bytes);CharBuffer out=CharBuffer.allocate(bytes.length+2);
  CoderResult result=decoder.decode(in,out,end);if(result.isError())result.throwException();
  tail=new byte[in.remaining()];in.get(tail);out.flip();return out.toString();
 }
}
