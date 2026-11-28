"""One explicit local chat worker. No remote provider, web search, retries or queue."""
import hashlib,json,os,re,threading,time
from pathlib import Path
import local_history as history
import local_provider

MODELS={
 '74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db':{'filename':'qwen2.5-0.5b-instruct-q4_k_m.gguf','size':491400032,'label':'Qwen2.5 0.5B Instruct Q4_K_M'},
 '6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e':{'filename':'qwen2.5-1.5b-instruct-q4_k_m.gguf','size':1117320736,'label':'Qwen2.5 1.5B Instruct Q4_K_M'},
 'b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897':{'filename':'qwen3-1.7b-q4_k_m.gguf','size':1107409472,'label':'Qwen3 1.7B Q4_K_M (Unsloth)'},

}
ROOT=None
_lock=threading.RLock();_busy=False;_current=None;_pending_cancel=None;_verified=None
ERRORS={'no_model':'Seleciona primeiro um GGUF compatível em Selecionar GGUF.',
 'engine_busy':'Há uma operação local ativa. Para e aguarda a libertação do modelo.',
 'invalid_request':'Pedido local inválido ou demasiado grande.',
 'model_integrity':'O GGUF guardado não passou a verificação. Seleciona novamente o original.',
 'unsupported_model':'GGUF não reconhecido. Escolhe um ficheiro do catálogo autorizado no Gestor de modelos.',
 'model_storage':'Não foi possível atualizar os modelos guardados.',
 'native_failure':'A inferência local falhou. Confirma o modelo e a memória disponível. Nenhuma chamada Cloud foi feita.'}
class LocalError(ValueError):
 def __init__(self,code):self.code=code;super().__init__(ERRORS.get(code,ERRORS['native_failure']))
def _engine():return local_provider._engine()
def _checkpoint(stage):
 try:
  from java import jclass
  jclass('pt.novaai.local.NativeDiagnostics').mark(stage)
 except Exception:pass  # Diagnostics never replace inference or prevent cleanup.
def _acquire(request):
 from java import jclass
 return bool(jclass('pt.novaai.local.LocalModels').acquireForChat(request))
def _release(request):
 from java import jclass
 jclass('pt.novaai.local.LocalModels').releaseChat(request)
def _memory_budget():
 from java import jclass
 return int(jclass('pt.novaai.local.LocalModels').memoryBudget())
def configure(files_dir):
 global ROOT
 root=Path(files_dir).resolve(strict=True)
 with _lock:
  if ROOT is not None:
   if root!=ROOT:raise ValueError('local_root_changed')
   return
  history.recover_chat(str(root))
  con=history._db(str(root))
  try:
   with con:con.execute('CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT NOT NULL)')
  finally:con.close()
  ROOT=root
def _setting(name,default=None):
 if ROOT is None:return default
 con=history._db(str(ROOT))
 try:
  row=con.execute('SELECT v FROM settings WHERE k=?',(name,)).fetchone();return json.loads(row[0]) if row else default
 finally:con.close()
def _save(name,value):
 con=history._db(str(ROOT))
 try:
  with con:con.execute('INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)',(name,json.dumps(value)))
 finally:con.close()
def offline_selected():return ROOT is not None and _setting('local_chat_mode','cloud')=='local_gguf'
def set_mode(value):
 if value not in ('local_gguf','cloud'):raise LocalError('invalid_request')
 with _lock:
  if _busy:raise LocalError('engine_busy')
  _save('local_chat_mode',value)
 return {'mode':value}
def max_model_bytes():return max(m['size'] for m in MODELS.values())
def import_model(partial_path,size,digest):
 global _verified
 p=Path(partial_path);parent=ROOT/'models'
 if p.parent.resolve()!=parent or p.is_symlink() or not re.fullmatch(r'gguf-import-[a-zA-Z0-9._-]+\.part',p.name):raise LocalError('model_integrity')
 p=parent/p.name
 model=MODELS.get(digest)
 if not model or model['size']!=int(size) or p.stat().st_size!=int(size):raise LocalError('unsupported_model')
 with p.open('rb') as f:
  if f.read(8)!=b'GGUF\x03\x00\x00\x00':raise LocalError('model_integrity')
 with _lock:
  if _busy:raise LocalError('engine_busy')
  target=parent/model['filename'];os.replace(p,target)
  _save('local_chat_model',digest);_verified=None
 return json.dumps(status(),ensure_ascii=False)
def _installed(digest):
 if not isinstance(digest,str):raise LocalError('invalid_request')
 model=MODELS.get(digest)
 if not model or ROOT is None:raise LocalError('no_model')
 path=ROOT/'models'/model['filename']
 if path.is_symlink() or not path.is_file() or path.stat().st_size!=model['size']:
  raise LocalError('model_integrity')
 return digest,model,path
def _selected():
 return _installed(_setting('local_chat_model','') or '')
def _summary(digest,model):
 return {'sha256':digest,'label':model['label'],'size':model['size']}
def manage_model(action,digest):
 global _verified
 if action not in ('select','remove'):raise LocalError('invalid_request')
 with _lock:
  if _busy:raise LocalError('engine_busy')
  _,_,path=_installed(digest)
  if action=='select':
   _save('local_chat_model',digest)
  else:
   active=_setting('local_chat_model')==digest
   if active:_save('local_chat_model',None)
   try:
    path.unlink()
   except OSError:
    if active:_save('local_chat_model',digest)
    raise LocalError('model_storage') from None
   _verified=None
  return status()
def status():
 with _lock:
  installed=[]
  for digest,row in MODELS.items():
   try:_installed(digest)
   except (LocalError,OSError):continue
   installed.append(_summary(digest,row))
  active=_setting('local_chat_model')
  model=next((row for row in installed if row['sha256']==active),None)
  return {'mode':'local_gguf' if offline_selected() else 'cloud','model':model,'busy':_busy,'state':_current['state'] if _current else 'idle','turn':_current['turn'] if _current else None,'provider_calls':0,'runtime':'embedded_python_jni','installed_models':installed,'accepted_models':[m['label'] for m in MODELS.values()]}
def busy():
 with _lock:return _busy
def _key(value):
 if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,120}',value):raise LocalError('invalid_request')
 return value
def result(key):
 key=_key(key)
 with _lock:
  if _current and _current['turn']==key:return dict(_current)
 saved=json.loads(history.read_turn(str(ROOT),key))
 if not saved or saved['provider'] not in ('local_gguf','local_exact'):raise LocalError('invalid_request')
 answer=saved['answer']
 if saved['provider']=='local_exact':answer=answer.removeprefix(history.EXACT_ANSWER_LABEL)
 return {'turn':key,'state':saved['status'],'text':answer,'chat_id':saved['chat_id'],'provider_calls':0,'error':None,'persisted':saved['status'] not in ('loading','generating'),'source':saved['provider']}
def cancel(key):
 global _pending_cancel
 key=_key(key)
 with _lock:
  if _current and _current['turn']==key:
   if _busy:_current['_cancel'].set();_engine().cancelOwner(_current['_request'])
  elif not _busy:_pending_cancel=key
 return {'requested':True,'provider_calls':0}
def public_result(key):return {k:v for k,v in result(key).items() if not k.startswith('_')}
def start(body):
 global _busy,_current,_pending_cancel
 key=_key(body.get('turn'));prompt=body.get('message')
 if body.get('model')!='local_gguf' or not isinstance(prompt,str) or not prompt.strip() or len(prompt.encode())>32768:raise LocalError('invalid_request')
 # Never silently enable tools, external research, attachment uploads or cloud fallback.
 if any(body.get(k) for k in ('research','deep','structured','attachment_ids')):raise LocalError('invalid_request')
 with _lock:
  if _busy:raise LocalError('engine_busy')
  digest,model,path=_selected();history.recover_chat(str(ROOT));_checkpoint(9);engine=_engine();request=int(engine.nextRequestId())
  if not _acquire(request):raise LocalError('engine_busy')
  try:
   _save('local_chat_mode','local_gguf')
   receipt=history.begin_chat(str(ROOT),key,prompt,digest)
   if not receipt['inserted']:_release(request);return public_result(key)
   event=threading.Event()
   if _pending_cancel==key:event.set();_pending_cancel=None;engine.cancelOwner(request)
   _current={'turn':key,'state':'loading','text':'','chat_id':receipt['chat_id'],'error':None,'provider_calls':0,'persisted':False,'model':model['label'],'source':'local_gguf','_cancel':event,'_request':request}
   _busy=True
   threading.Thread(target=_run,args=(key,prompt,digest,model,path,request),daemon=True,name='nova-gguf-chat').start()
   return public_result(key)
  except Exception:
   _busy=False;_release(request)
   if _current and _current['turn']==key:_current.update(state='error',error=ERRORS['native_failure'])
   try:
    history.update_chat(str(ROOT),key,'','error')
    if _current and _current['turn']==key:_current['persisted']=True
   except Exception:pass
   raise
def _run(key,prompt,digest,model,path,request):
 global _busy,_verified
 engine=None;loaded=False;text='';state='error';metrics=None;error=None;persisted=False;source='local_gguf';last_save=0;event=_current['_cancel']
 def cancelled():return event.is_set() or (engine is not None and bool(engine.ownerCancelled(request)))
 def delta(_id,fragment):
  nonlocal text,last_save
  text+=fragment
  if len(text.encode())>131072:raise LocalError('invalid_request')
  with _lock:_current['text']=text
  if time.monotonic()-last_save>=.25:
   history.update_chat(str(ROOT),key,text,'generating');last_save=time.monotonic()
  if cancelled():engine.cancelOwner(request)
 try:
  _checkpoint(10);engine=_engine()
  if cancelled():state='cancelled';return
  stamp=(digest,path.stat().st_ino,path.stat().st_size,path.stat().st_mtime_ns)
  if stamp!=_verified:
   _checkpoint(11)
   with path.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=digest:raise LocalError('model_integrity')
   _verified=stamp
  _checkpoint(12)
  if cancelled():state='cancelled';return
  from java import jclass
  exact=jclass('pt.novaai.local.LocalExactAnswers').answer(prompt)
  if exact is not None:
   if cancelled():state='cancelled';return
   text=str(exact);state='finished';source='local_exact'
   return
  _checkpoint(13)
  engine.load(str(path),1024,2,_memory_budget());loaded=True
  _checkpoint(14)
  if cancelled():state='cancelled';return
  with _lock:_current['state']='generating'
  _checkpoint(15)
  metrics=local_provider.generate(prompt,delta,max_tokens=256,request_id=request)
  _checkpoint(16)
  state='cancelled' if metrics.get('cancelled') or cancelled() else 'finished'
  if state=='finished' and not text.strip():state='error';error='O modelo terminou sem texto. Não foi feita outra chamada.'
 except Exception as failure:
  _checkpoint(17)
  state='cancelled' if cancelled() else 'error'
  if state=='error':
   error=ERRORS.get(getattr(failure,'code','native_failure'),ERRORS['native_failure'])
   detail=str(failure)
   if 'context_budget_exceeded' in detail:error='Mensagem demasiado longa para o contexto local. Encurta a mensagem; não houve envio Cloud.'
   elif 'insufficient_memory' in detail:error='Memória disponível insuficiente. Tenta o modelo 0.5B ou volta mais tarde; não houve envio Cloud.'
 finally:
  try:
   if engine is not None and (loaded or str(engine.state())=='ERROR'):engine.unload()
  except Exception:state='error';error=ERRORS['native_failure']
  try:history.update_chat(str(ROOT),key,text,state,source=source);persisted=True;_checkpoint(18)
  except Exception:state='error';error='Não foi possível confirmar a gravação local. Consulta o histórico antes de reenviar.';_checkpoint(19)
  _release(request)
  _checkpoint(20)
  with _lock:
   _current.update(state=state,text=text,error=error,metrics=metrics,persisted=persisted,source=source);_busy=False
