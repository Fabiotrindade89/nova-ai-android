import importlib,json,sqlite3,sys,tempfile,threading,time,types,unittest,hashlib
from pathlib import Path
SOURCE = Path(__file__).resolve().parents[1] / "android-prototype/app/src/main/python"
if (SOURCE / "local_chat.py").is_file():
    sys.path.insert(0, str(SOURCE))
    import local_chat as lc
else:
    lc = None
class ClosingConnection(sqlite3.Connection):
 def __exit__(self,*args):
  try:return super().__exit__(*args)
  finally:self.close()
class Engine:
 Listener=object
 def __init__(self):self.seq=0;self.owner=0;self.stop=False;self.loaded=False;self.loads=0;self.generations=0;self.load_gate=None;self.entered=threading.Event();self.long=False
 def nextRequestId(self):self.seq+=1;return self.seq
 def acquire(self,i):
  if self.owner:return False
  self.owner=i;self.stop=False;return True
 def release(self,i):
  if self.owner==i:self.owner=0
 def cancelOwner(self,request):
  if request==self.owner:self.stop=True
 def ownerCancelled(self,i):return self.owner==i and self.stop
 def load(self,*args):
  self.loads+=1;self.entered.set()
  if self.load_gate:self.load_gate.wait(3)
  self.loaded=True;return '{}'
 def state(self):return 'READY' if self.loaded else 'EMPTY'
 def unload(self):self.loaded=False
 def generate(self,i,prompt,limit,callback):
  self.generations+=1
  chunks=([b'token ']*100 if self.long else [b'Ol',b'\xc3',b'\xa1 ',b'\xf0\x9f',b'\x8c\x8a'])
  for b in chunks:
   if self.stop:break
   callback.onBytes([n if n<128 else n-256 for n in b]);time.sleep(.01)
  return json.dumps({'cancelled':self.stop,'output_tokens':len(chunks)})
@unittest.skipUnless(lc is not None, "Android runtime absent in Termux smoke")
class LocalChat(unittest.TestCase):
 def setUp(self):
  importlib.reload(lc);self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.engine=Engine();self.active=True;self.exact=lambda _:None
  test=self
  class Android:
   @staticmethod
   def acquireForChat(i):return test.active and test.engine.acquire(i)
   @staticmethod
   def releaseChat(i):test.engine.release(i)
   @staticmethod
   def memoryBudget():return 2<<30
  class Exact:
   @staticmethod
   def answer(prompt):return test.exact(prompt)
  def resolve(name):
   if name.endswith('LocalModels'):return Android
   if name.endswith('LocalExactAnswers'):return Exact
   return test.engine
  self.old_java=sys.modules.get('java');sys.modules['java']=types.SimpleNamespace(jclass=resolve,dynamic_proxy=lambda _:object)
  lc.configure(self.root);self.model=b'GGUF\x03\x00\x00\x00'+b'synthetic-fixture'*20;self.sha=hashlib.sha256(self.model).hexdigest();lc.MODELS={self.sha:{'filename':'test.gguf','size':len(self.model),'label':'Synthetic test fixture (no real inference)'}}
  (self.root/'models').mkdir();self.import_model()
 def tearDown(self):
  if lc.busy():lc.cancel(lc.status()['turn']);self.finish()
  if self.old_java is None:sys.modules.pop('java',None)
  else:sys.modules['java']=self.old_java
  self.tmp.cleanup();importlib.reload(lc)
 def import_model(self):
  p=self.root/'models/gguf-import-fixture.part';p.write_bytes(self.model);lc.import_model(str(p),len(self.model),self.sha)
 def payload(self,key='one'):return {'turn':key,'message':'synthetic prompt','model':'local_gguf','research':False}
 def finish(self,key='one'):
  until=time.monotonic()+4
  while lc.busy() and time.monotonic()<until:time.sleep(.002)
  self.assertFalse(lc.busy());return lc.public_result(key)
 def wait_text(self):
  until=time.monotonic()+2
  while not lc.public_result('one')['text'] and time.monotonic()<until:time.sleep(.002)
  self.assertTrue(lc.public_result('one')['text'])
 def test_incremental_utf8_receipt_reopen_and_release(self):
  accepted=lc.start(self.payload());self.assertGreater(accepted['chat_id'],0);self.wait_text();self.assertTrue(lc.busy())
  end=self.finish();self.assertEqual(end['text'],'Olá 🌊');self.assertEqual(end['state'],'finished');self.assertTrue(end['persisted']);self.assertFalse(self.engine.loaded);self.assertEqual(self.engine.owner,0)
  with sqlite3.connect(self.root/'nova_data/nova.sqlite3',factory=ClosingConnection) as con:
   self.assertEqual(con.execute("SELECT content FROM chat WHERE role='user'").fetchone()[0],'synthetic prompt')
   self.assertIn('Olá 🌊',con.execute('SELECT content FROM chat WHERE id=?',(end['chat_id'],)).fetchone()[0])
  replay=lc.start(self.payload());self.assertEqual(replay['chat_id'],end['chat_id']);self.assertEqual(self.engine.generations,1)
 def test_exact_response_cached_and_persisted_without_model_load(self):
  self.exact=lambda prompt:'quinta-feira, 19 de novembro de 2026.' if prompt=='Que dia é hoje?' else None
  body=self.payload();body['message']='Que dia é hoje?'
  lc.start(body);end=self.finish()
  self.assertEqual((end['source'],end['state'],end['provider_calls']),('local_exact','finished',0))
  self.assertTrue(end['persisted']);self.assertIsNone(end['metrics']);self.assertEqual(self.engine.owner,0)
  self.assertEqual((self.engine.loads,self.engine.generations),(0,0))
  importlib.reload(lc);lc.configure(self.root);lc.MODELS={self.sha:{'filename':'test.gguf','size':len(self.model),'label':'fixture'}}
  reopened=lc.start(body)
  self.assertEqual(reopened['chat_id'],end['chat_id']);self.assertEqual(reopened['source'],'local_exact')
  self.assertEqual(reopened['text'],end['text'])
  self.assertIn('serviço exato',json.loads(lc.history.read_turn(self.root,'one'))['answer'])
  self.assertEqual(self.engine.loads,0)
 def test_cancel_during_exact_service_discards_answer(self):
  entered=threading.Event();release=threading.Event()
  def answer(_):
   entered.set();release.wait(2);return '42'
  self.exact=answer
  lc.start(self.payload());self.assertTrue(entered.wait(2));lc.cancel('one');release.set()
  end=self.finish()
  self.assertEqual((end['state'],end['text']),('cancelled',''))
  self.assertEqual((self.engine.loads,self.engine.generations),(0,0))
 def test_late_cancel_does_not_cancel_a_new_owner_after_worker_release(self):
  from unittest.mock import patch
  released=threading.Event();resume=threading.Event()
  def mark(stage):
   if stage==20:released.set();resume.wait(2)
  self.exact=lambda _:'42'
  with patch.object(lc,'_checkpoint',side_effect=mark):
   lc.start(self.payload())
   try:
    self.assertTrue(released.wait(2));self.assertTrue(self.engine.acquire(999))
    lc.cancel('one');self.assertFalse(self.engine.ownerCancelled(999))
   finally:
    resume.set();self.finish();self.engine.release(999)
 def test_concurrent_rejected_and_next_request_recovers(self):
  self.engine.long=True;lc.start(self.payload());self.wait_text()
  with self.assertRaises(lc.LocalError):lc.start(self.payload('two'))
  with self.assertRaises(lc.LocalError):lc.set_mode('cloud')
  lc.cancel('one');self.assertEqual(self.finish()['state'],'cancelled');self.engine.long=False
  lc.start(self.payload('two'));self.assertEqual(self.finish('two')['state'],'finished')
 def test_cancel_before_start_emits_nothing_and_does_not_load(self):
  lc.cancel('one');lc.start(self.payload());end=self.finish();self.assertEqual(end['state'],'cancelled');self.assertEqual(end['text'],'');self.assertEqual(self.engine.loads,0);self.assertEqual(self.engine.generations,0)
 def test_cancel_during_load_prevents_generate(self):
  self.engine.load_gate=threading.Event();lc.start(self.payload());self.assertTrue(self.engine.entered.wait(2));lc.cancel('one');self.engine.load_gate.set()
  self.assertEqual(self.finish()['state'],'cancelled');self.assertEqual(self.engine.generations,0);self.assertFalse(self.engine.loaded)
 def test_generation_cancel_has_no_residual_and_partial_persisted(self):
  self.engine.long=True;lc.start(self.payload());self.wait_text();lc.cancel('one');end=self.finish();text=end['text'];time.sleep(.05)
  self.assertEqual(lc.public_result('one')['text'],text);self.assertTrue(text);self.assertEqual(end['state'],'cancelled')
  self.assertIn(text,json.loads(lc.history.read_turn(self.root,'one'))['answer'])
 def test_tampered_model_rejected_before_native_load(self):
  p=self.root/'models/test.gguf';p.write_bytes(self.model[:-1]+b'X');lc.start(self.payload());end=self.finish();self.assertEqual(end['state'],'error');self.assertEqual(self.engine.loads,0)
 def test_bad_import_preserves_current_model(self):
  p=self.root/'models/gguf-import-wrong.part';p.write_bytes(b'bad')
  with self.assertRaises(lc.LocalError):lc.import_model(str(p),3,'b'*64)
  self.assertEqual((self.root/'models/test.gguf').read_bytes(),self.model)
 def test_manage_models_preserves_other_files_and_selection(self):
  second=b'GGUF\x03\x00\x00\x00'+b'second model'
  digest=hashlib.sha256(second).hexdigest()
  lc.MODELS[digest]={'filename':'second.gguf','size':len(second),'label':'Second fixture'}
  p=self.root/'models/gguf-import-second.part';p.write_bytes(second)
  lc.import_model(str(p),len(second),digest)
  self.assertEqual({m['sha256'] for m in lc.status()['installed_models']},{self.sha,digest})
  self.assertEqual(lc.status()['model']['sha256'],digest)
  self.assertEqual(lc.manage_model('select',self.sha)['model']['sha256'],self.sha)
  self.assertEqual(lc.manage_model('remove',digest)['model']['sha256'],self.sha)
  self.assertFalse((self.root/'models/second.gguf').exists())
  self.assertEqual((self.root/'models/test.gguf').read_bytes(),self.model)
  self.assertIsNone(lc.manage_model('remove',self.sha)['model'])
  self.assertEqual(lc.status()['installed_models'],[])

 def test_manage_models_rejects_unknown_files_and_busy_removal(self):
  for digest in (None,[], '../test.gguf','0'*64):
   with self.assertRaises(lc.LocalError):lc.manage_model('remove',digest)
  orphan=self.root/'models/unregistered.gguf';orphan.write_bytes(self.model)
  self.engine.load_gate=threading.Event()
  lc.start(self.payload())
  try:
   self.assertTrue(self.engine.entered.wait(2))
   for action in ('remove','select'):
    with self.assertRaisesRegex(lc.LocalError,'operação local ativa'):
     lc.manage_model(action,self.sha)
   self.assertTrue((self.root/'models/test.gguf').exists())
   self.assertTrue(orphan.exists())
  finally:
   lc.cancel('one');self.engine.load_gate.set();self.finish()
  self.assertEqual([m['sha256'] for m in lc.status()['installed_models']],[self.sha])

 def test_restart_recovers_partial_without_resend(self):
  lc.history.begin_chat(self.root,'lost','synthetic',self.sha);lc.history.update_chat(self.root,'lost','saved partial','generating')
  importlib.reload(lc);lc.configure(self.root);row=json.loads(lc.history.read_turn(self.root,'lost'));self.assertEqual(row['status'],'interrupted');self.assertIn('saved partial',row['answer']);self.assertEqual(self.engine.generations,0)
 def test_host_closed_and_external_owner_block_requests(self):
  self.active=False
  with self.assertRaises(lc.LocalError):lc.start(self.payload())
  self.active=True;self.assertTrue(self.engine.acquire(999))
  with self.assertRaises(lc.LocalError):lc.start(self.payload())
  self.assertEqual(self.engine.owner,999);self.assertEqual(self.engine.loads,0);self.engine.release(999)
 def test_clear_chat_removes_local_metadata(self):
  lc.start(self.payload());self.finish()
  with sqlite3.connect(self.root/'nova_data/nova.sqlite3',factory=ClosingConnection) as con:
   con.execute('DELETE FROM chat');self.assertEqual(con.execute('SELECT COUNT(*) FROM local_turns_v1').fetchone()[0],0)
 def test_tools_and_unknown_local_models_rejected(self):
  for change in ({'research':True},{'model':'local_unimplemented'},{'message':''},{'turn':'../bad'}):
   body=self.payload();body.update(change)
   with self.assertRaises(lc.LocalError):lc.start(body)
  self.assertEqual(self.engine.generations,0)
 def test_worker_start_failure_has_terminal_receipt(self):
  from unittest.mock import patch
  with patch('threading.Thread.start',side_effect=RuntimeError('synthetic worker failure')):
   with self.assertRaises(RuntimeError):lc.start(self.payload())
  self.assertFalse(lc.busy());self.assertEqual(lc.public_result('one')['state'],'error');self.assertTrue(lc.public_result('one')['persisted']);self.assertEqual(self.engine.owner,0)
 def test_worker_bridge_failure_releases_owner_and_persists_error(self):
  from unittest.mock import patch
  # The first lookup accepts the request; the second runs inside the Python worker.
  with patch.object(lc,'_engine',side_effect=[self.engine,RuntimeError('synthetic bridge failure')]):
   lc.start(self.payload());end=self.finish()
  self.assertEqual(end['state'],'error');self.assertTrue(end['persisted']);self.assertEqual(self.engine.owner,0)
  self.assertEqual(self.engine.loads,0);self.assertEqual(self.engine.generations,0)
  lc.start(self.payload('two'));self.assertEqual(self.finish('two')['state'],'finished')
 def test_cancel_and_release_bounded_when_sqlite_locked(self):
  self.engine.long=True;lc.start(self.payload());self.wait_text()
  con=sqlite3.connect(self.root/'nova_data/nova.sqlite3');con.execute('BEGIN IMMEDIATE')
  try:
   lc.cancel('one');time.sleep(2.3);released=not lc.busy() and not self.engine.loaded and self.engine.owner==0
  finally:con.rollback();con.close();self.finish()
  self.assertTrue(released,'SQLite lock delayed terminal cleanup beyond 2.3s');self.assertFalse(lc.public_result('one')['persisted'])
