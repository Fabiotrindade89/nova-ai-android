"""Optional Chaquopy adapter. Explicit invocation only; no current NOVA provider changes."""
import codecs,json

def _engine():
    from java import jclass
    return jclass("pt.novaai.local.NativeEngine")
def load(path,available_bytes,context=2048,threads=2):
    return json.loads(str(_engine().load(str(path),context,threads,available_bytes)))
def generate(user,on_text,max_tokens=128,request_id=None):
    from java import dynamic_proxy
    engine=_engine()
    request_id=engine.nextRequestId() if request_id is None else request_id
    decoder=codecs.getincrementaldecoder("utf-8")("strict")
    class Listener(dynamic_proxy(engine.Listener)):
        def onBytes(self,data):
            text=decoder.decode(bytes(int(v)&255 for v in data),final=False)
            if text:on_text(request_id,text)
    metrics=json.loads(str(engine.generate(request_id,user,max_tokens,Listener())))
    # Cancellation OR a token limit may end inside a Unicode character.
    # Preserve the valid prefix and report the discarded incomplete tail.
    partial_tail=bool(decoder.getstate()[0])
    if partial_tail:decoder.reset()
    else:
        tail=decoder.decode(b"",final=True)
        if tail:on_text(request_id,tail)
    metrics["utf8_tail_discarded"]=partial_tail
    return {"request_id":request_id,**metrics}
def next_request_id():return int(_engine().nextRequestId())
def cancel(request_id):_engine().cancel(request_id)
def unload():_engine().unload()
def state():return str(_engine().state())

def smoke_probe(request_id=None):
    output=[]
    metrics=generate("Responde em português: o que é a água?",lambda request,text:output.append(text),max_tokens=24,request_id=request_id)
    return json.dumps({"nonempty":bool("".join(output).strip()),"metrics":metrics,"python":"embedded","output_text":"".join(output)})
