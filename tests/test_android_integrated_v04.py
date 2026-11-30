"""NOVA Android all-in-one integration: offline, private source and API gates.

Test the exact server runtime through loopback; no real provider connections,
no purchased inference, no Termux data and no file upload from the owner.
"""
import http.cookiejar
import json
import os
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest.mock import patch
import urllib.error
import urllib.request
import unittest
import sys

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "android-prototype/app/src/main/python"
if (PY/"integrated_bootstrap.py").is_file():
    sys.path.insert(0, str(PY))
    import integrated_bootstrap as beta
else:
    beta = None


@unittest.skipUnless(beta is not None, "Android package not present in installed NOVA")
class IntegratedSecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # This suite runs alongside the Termux tests. Android monkeypatches
        # must never survive beyond the class or alter existing expectations.
        import server
        cls.originals = {
            name: getattr(server, name) for name in (
                "ROOT", "DATA", "DB_PATH", "KEY_FILE",
                "TAVILY_KEY_FILE", "PORT", "post_remote",
                "model_advice", "model_catalog", "source_selection",
                "MODELS", "MODEL_LABELS", "generate", "memories"
            )
        }
        # Mutable dictionaries must be restored by contents, not references.
        cls.original_models = dict(server.MODELS)
        cls.original_labels = dict(server.MODEL_LABELS)
        cls.original_pdf_reader = server.nf._read_pdf

    @classmethod
    def tearDownClass(cls):
        import server
        if beta._HTTPD is not None:
            beta._HTTPD.shutdown()
            beta._HTTPD.server_close()
            beta._HTTPD = None
        beta._PORT = None
        beta._SESSION = None
        beta._LAUNCH = None
        beta._ROOT = None
        beta.local_chat.ROOT = None
        for name, value in cls.originals.items():
            setattr(server, name, value)
        server.MODELS.clear()
        server.MODELS.update(cls.original_models)
        server.MODEL_LABELS.clear()
        server.MODEL_LABELS.update(cls.original_labels)
        beta._PAID_REQUEST.model = None
        server.nf._read_pdf = cls.original_pdf_reader

    def test_android_local_facts_commit_history_without_provider(self):
        import sqlite3

        class FakeNova:
            def __init__(self, path):
                self.path = path
                self.history = lambda: [
                    {"role": "user", "content": "Quem é o rei de Portugal?"},
                    {"role": "assistant", "content": "Portugal é uma república."},
                ]
                self.spend = lambda: 0.0

            def db(self):
                return sqlite3.connect(self.path)

            def generate(self, *_args, **_kwargs):
                raise AssertionError("provider generation must not run")

        with TemporaryDirectory() as temp:
            path = Path(temp) / "local-facts.sqlite3"
            with sqlite3.connect(path) as con:
                con.execute("CREATE TABLE chat(id INTEGER PRIMARY KEY, "
                            "role TEXT NOT NULL, content TEXT NOT NULL)")
            fake = FakeNova(path)
            beta._android_intelligence_generate(fake)
            with patch.object(beta._PAID_REQUEST, "chat", True, create=True), \
                 patch.object(beta._PAID_REQUEST, "auto_router", False, create=True):
                date = fake.generate("Que dia é hoje ?", True, "free_auto")
                self.assertEqual(date["cost_usd"], 0)
                self.assertEqual(date["cost_source"], "android_device_clock")
                self.assertFalse(date["web_fetched_this_turn"])
                self.assertGreater(date["chat_id"], 0)
                datetime_reply = fake.generate(
                    "Que dia e horas são neste momento ?", True, "free_auto")
                self.assertEqual(datetime_reply["cost_usd"], 0)
                self.assertEqual(datetime_reply["cost_source"], "android_device_clock")
                self.assertFalse(datetime_reply["web_fetched_this_turn"])
                self.assertRegex(datetime_reply["answer"], r"\d{2}:\d{2}")
                self.assertGreater(datetime_reply["chat_id"], date["chat_id"])
                for natural_question in (
                    "Tens acesso a data de hoje ?",
                    "E agora consegues ver as horas e data ?",
                ):
                    natural = fake.generate(natural_question, True, "free_auto")
                    self.assertEqual(natural["cost_usd"], 0)
                    self.assertEqual(natural["cost_source"], "android_device_clock")
                    self.assertFalse(natural["web_fetched_this_turn"])
                    self.assertGreater(natural["chat_id"], datetime_reply["chat_id"])
                    self.assertIn("relógio do dispositivo", natural["answer"])
                office = fake.generate("Quem é o seu presidente?", False, "free_auto")
                # A dated snapshot is only available within its bounded window.
                self.assertEqual(office["cost_usd"], 0)
                self.assertFalse(office["web_fetched_this_turn"])
                self.assertIn(office["local_provenance"],
                              ("dated_official_snapshot",))
                with self.assertRaisesRegex(AssertionError, "provider generation"):
                    fake.generate("Quem é o presidente de Portugal?", True, "free_auto")
            with sqlite3.connect(path) as con:
                rows = con.execute("SELECT role, content FROM chat ORDER BY id").fetchall()
            self.assertEqual(len(rows), 10)
            self.assertEqual([r[0] for r in rows],
                             ["user", "assistant"] * 5)

    def test_keystore_never_embeds_plaintext_tokens(self):
        source=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/CredentialVault.java").read_text("utf-8")
        self.assertIn("AndroidKeyStore",source)
        self.assertIn("AES/GCM/NoPadding",source)
        self.assertIn("Cipher.ENCRYPT_MODE",source)
        self.assertIn("Cipher.DECRYPT_MODE",source)
        self.assertIn("Context.MODE_PRIVATE",source)
        self.assertNotIn("putString(provider, token)",source)
        manifest=(ROOT/"android-prototype/app/src/main/AndroidManifest.xml").read_text("utf-8")
        self.assertIn('android:allowBackup="false"',manifest)
        self.assertIn('@xml/nova_network_security',manifest)

    def test_embedded_full_modules_selected_and_no_termux_permission(self):
        workflow=(ROOT/".github/workflows/android-integrated-beta-v04.yml").read_text("utf-8")
        main=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        bootstrap=(PY/"integrated_bootstrap.py").read_text("utf-8")
        self.assertIn("assert len(sources)==10",workflow)
        self.assertIn("no data files",workflow.lower())
        self.assertIn('getAssets().open("index.html")',main)
        self.assertIn("setAllowFileAccess(false)",main)
        self.assertNotIn("addJavascriptInterface",main)
        self.assertIn('localOrigin.equals("http://127.0.0.1:"',main)
        self.assertIn("session_cookie_required",bootstrap)
        self.assertIn("paid_models_blocked",bootstrap)
        self.assertNotIn("Termux/files/home",bootstrap)

    def test_android_app_uses_new_identity_and_zero_source_credentials(self):
        manifest=(ROOT/"android-prototype/app/src/main/AndroidManifest.xml").read_text("utf-8")
        gradle=(ROOT/"android-prototype/app/build.gradle").read_text("utf-8")
        self.assertIn("applicationId 'pt.novaai.oppo.publicrelease'",gradle)
        self.assertIn("versionName '1.1.3'",gradle)
        self.assertIn("android.permission.INTERNET",manifest)
        xml=(ROOT/"android-prototype/app/src/main/res/xml/nova_network_security.xml").read_text("utf-8")
        self.assertIn("cleartextTrafficPermitted=\"false\"",xml)
        self.assertIn('<domain includeSubdomains="false">127.0.0.1</domain>',xml)
        self.assertNotIn('android.permission.READ_CONTACTS',manifest)

    def test_paid_model_gate_and_allowlisted_free_models(self):
        class Stub:
            def __init__(self):self.calls=[]
            def post_remote(self,payload):
                self.calls.append(payload)
                return {"ok":True}
        module=Stub()
        beta._protect_paid_inference(module)
        for model in ("anthropic/claude-sonnet-5.5","deepseek/deepseek-v4.1-flash",None):
            with self.subTest(model=model):
                with self.assertRaises(ValueError):
                    module.post_remote({"model":model})
        self.assertEqual(module.calls,[])
        ids = {
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "baidu/ernie-5.5-flash-preview:free",
            "nvidia/nemotron-3.5-super-vl:free",
            "nvidia/nemotron-3.5-lightning:free",
            "google/gemma-4-26b-a4b-it:free",
            "google/gemma-4-31b-it:free",
            "openrouter/free",
        }
        self.assertEqual(beta._FREE_IDS, ids)
        for model in ids:
            self.assertEqual(module.post_remote({"model": model}), {"ok": True})
        self.assertEqual(len(module.calls), len(ids))
        for payload in module.calls:
            self.assertEqual(payload["provider"]["max_price"], {"prompt": 0, "completion": 0, "request": 0})
            self.assertNotIn("models", payload)
            if payload["model"] == "openrouter/free":
                self.assertNotIn("allow_fallbacks", payload["provider"])
            else:
                self.assertIs(payload["provider"]["allow_fallbacks"], False)
        for override in ({"models": ["openai/gpt-6"]}, {"route": "fallback"},
                         {"preset": "unsafe"}, {"provider": {}}):
            with self.assertRaises(ValueError):
                module.post_remote({"model": "openrouter/free", **override})
        self.assertEqual(len(module.calls), len(ids))

    def test_three_paid_models_registered_only_in_android_and_catalog_shape(self):
        import server
        before = set(server.MODELS)
        beta._register_android_paid_models(server)
        self.assertEqual(set(beta._PAID_MODELS), {
            "paid_luna", "paid_deepseek", "paid_sonnet"})
        self.assertEqual(
            {server.MODELS[k]['id'] for k in beta._PAID_MODELS},
            {v['id'] for v in beta._PAID_MODELS.values()})
        self.assertTrue(before.issubset(set(server.MODELS)))
        for k in beta._PAID_MODELS:
            self.assertIn(k, server.MODEL_LABELS)
        class Stub:
            def model_advice(self,task='conversa',priority='equilibrio',sensitive=False):
                return {'recommended_key':'premium','alternatives':['premium']}
            def model_catalog(self):
                return {'models':[
                    {'key':'free_auto','free':True},
                    {'key':'paid_luna','free':False},
                    {'key':'paid_deepseek','free':False},
                    {'key':'paid_sonnet','free':False},
                    {'key':'premium','free':False}],
                    'tasks':['conversa'],'auto_switch':False}
        obj=Stub()
        beta._android_free_advice(obj)
        models=obj.model_catalog()
        self.assertIsInstance(models,dict)
        self.assertFalse(models['auto_switch'])
        self.assertEqual([m['key'] for m in models['models']],
            ['free_auto','paid_luna','paid_deepseek','paid_sonnet'])
        self.assertEqual(obj.model_advice()['recommended_key'],'free_ernie')

    def test_paid_inference_requires_current_confirmation_and_budget(self):
        class Stub:
            def __init__(self):
                self.calls=[]
                self.spent=0.0
            def spend(self):
                return self.spent
            def post_remote(self,payload):
                self.calls.append(dict(payload))
                return {'choices':[{'message':{'content':'resposta'}}]}
        stub=Stub()
        beta._protect_paid_inference(stub)
        model_id=beta._PAID_MODELS['paid_sonnet']['id']
        payload={'model':model_id,'messages':[{'role':'user','content':'Olá?'}],
                 'max_tokens':1400}
        try:
            beta._PAID_REQUEST.model = None
            with self.assertRaisesRegex(ValueError,'confirmação'):
                stub.post_remote(payload)
            self.assertEqual(stub.calls,[])
            beta._PAID_REQUEST.model='paid_sonnet'
            self.assertEqual(stub.post_remote(payload)['choices'][0]['message']['content'],
                             'resposta')
            self.assertEqual(len(stub.calls),1)
            self.assertEqual(stub.calls[-1]['max_tokens'],4096)
            self.assertEqual(payload['max_tokens'],1400)
            self.assertEqual(stub.calls[-1]['reasoning'],{'effort':'low'})
            stub.spent=7.999
            with self.assertRaisesRegex(ValueError,'8 USD'):
                stub.post_remote(payload)
            self.assertEqual(len(stub.calls),1)
            stub.spent=0
            giant={**payload,'messages':[{'role':'user','content':'x'*100000}]}
            with self.assertRaisesRegex(ValueError,'0,15 USD'):
                stub.post_remote(giant)
            self.assertEqual(len(stub.calls),1)
            beta._PAID_REQUEST.model='paid_luna'
            with self.assertRaisesRegex(ValueError,'confirmação'):
                stub.post_remote(payload)
            self.assertEqual(len(stub.calls),1)
        finally:
            beta._PAID_REQUEST.model=None

    def test_paid_chat_rejects_without_consent_before_any_remote_call(self):
        import server
        import threading
        from http.server import ThreadingHTTPServer
        import urllib.error
        import urllib.request
        import urllib.parse
        calls=[]
        def fake_provider(payload):
            calls.append(dict(payload))
            return {'choices':[{'finish_reason':'stop','message':{
                'content':'Resposta autorizada.'}}],
                'usage':{'prompt_tokens':80,'completion_tokens':35,
                         'cost':0.0005}}
        with TemporaryDirectory() as folder:
            data=Path(folder)/'nova_data'
            with patch.object(server,'DATA',data), \
                 patch.object(server,'DB_PATH',data/'nova.sqlite3'), \
                 patch.object(server,'post_remote',fake_provider), \
                 patch.object(server,'PORT',0):
                beta._register_android_paid_models(server)
                beta._protect_paid_inference(server)
                handler=beta._handler_class(server,'paid-test-session')
                httpd=ThreadingHTTPServer(('127.0.0.1',0),handler)
                server.PORT=httpd.server_address[1]
                thread=threading.Thread(target=httpd.serve_forever,daemon=True)
                thread.start()
                try:
                    url=f'http://127.0.0.1:{server.PORT}/api/chat'
                    def request(consent):
                        body={'message':'Quem é o rei de Espanha?',
                              'model':'paid_luna','research':False}
                        if consent is not None:body['paid_consent']=consent
                        req=urllib.request.Request(
                            url,method='POST',
                            data=json.dumps(body).encode('utf-8'),
                            headers={'Content-Type':'application/json',
                                     'Cookie':'nova_session=paid-test-session'})
                        return urllib.request.urlopen(req,timeout=8)
                    for consent in (None,False,1,'true'):
                        with self.subTest(consent=consent):
                            with self.assertRaises(urllib.error.HTTPError) as exc:
                                request(consent)
                            self.assertEqual(exc.exception.code,403)
                            self.assertEqual(
                                json.loads(exc.exception.read())['code'],
                                'paid_consent_required')
                    self.assertEqual(calls,[])
                    with request(True) as response:
                        obj=json.load(response)
                    self.assertEqual(obj['answer'],'Resposta autorizada.')
                    self.assertEqual(len(calls),1)
                    self.assertEqual(calls[0]['model'],beta._PAID_MODELS['paid_luna']['id'])
                    self.assertEqual(calls[0]['max_tokens'],4096)
                    self.assertEqual(len(server.history()),2)
                    self.assertGreater(server.spend(),0)
                    self.assertIsNone(getattr(beta._PAID_REQUEST,'model',None))
                finally:
                    httpd.shutdown()
                    httpd.server_close()
                    thread.join(timeout=4)

    def test_missing_openrouter_key_message_is_native_android_guidance(self):
        class Stub:
            def post_remote(self, payload):
                raise ValueError(
                    "Falta a chave OpenRouter. Executa bash configurar_chave.sh no Termux.")
        obj=Stub()
        beta._protect_paid_inference(obj)
        with self.assertRaises(ValueError) as caught:
            obj.post_remote({"model": "openrouter/free"})
        self.assertIn("Definições da aplicação → Configurar OpenRouter", str(caught.exception))
        self.assertNotIn("Termux", str(caught.exception))

    def test_client_authentication_before_accessing_backend_and_data(self):
        with TemporaryDirectory() as folder:
            index=Path(folder)/"index.html"
            index.write_text("<!doctype html><title>isolated-nova</title>",encoding="utf-8")
            with patch.dict(os.environ,{"HOME":folder,"NOVA_OFFLINE":"1"}):
                url=beta.start(folder)
                self.assertIn("127.0.0.1:",url)
                self.assertIn("/_nova/session?token=",url)
                port=beta._PORT
                base="http://127.0.0.1:%s" % port
                with self.assertRaises(urllib.error.HTTPError) as denied:
                    urllib.request.urlopen(base+"/api/health",timeout=5)
                self.assertEqual(denied.exception.code,403)
                jar=http.cookiejar.CookieJar()
                opener=urllib.request.build_opener(
                    urllib.request.HTTPCookieProcessor(jar))
                with opener.open(url,timeout=5) as response:
                    self.assertIn(b"isolated-nova",response.read(1000))
                with self.assertRaises(urllib.error.HTTPError) as replay:
                    opener.open(url,timeout=5)
                self.assertEqual(replay.exception.code, 403)
                another_launch=beta.start(folder)
                self.assertNotEqual(another_launch, url)
                with opener.open(another_launch,timeout=5) as response:
                    self.assertIn(b"isolated-nova",response.read(1000))
                with opener.open(base+"/api/health",timeout=5) as response:
                    health=json.load(response)
                self.assertTrue(health["running"])
                # The session cookie is HttpOnly and not available to JS.
                self.assertTrue(any(cookie.has_nonstandard_attr("HttpOnly")
                                    for cookie in jar))
                with self.assertRaises(urllib.error.HTTPError) as blocked:
                    opener.open(urllib.request.Request(
                        base+"/api/learning/toggle",
                        method="POST",data=b'{"enabled":true}',
                        headers={"Content-Type":"application/json"}),timeout=5)
                self.assertEqual(blocked.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as bad:
                    urllib.request.urlopen(base+"/_nova/session?token=wrong",timeout=5)
                self.assertEqual(bad.exception.code,403)
                with self.assertRaises(urllib.error.HTTPError) as refused:
                    opener.open(urllib.request.Request(
                        base+"/api/chat",method="POST",data=b'{}',
                        headers={"Origin":"http://evil.example",
                                 "Content-Type":"application/json"}),timeout=5)
                self.assertEqual(refused.exception.code,403)
                self.assertTrue((Path(folder)/"nova_data/nova.sqlite3").is_file())
                self.assertFalse((Path(folder)/"data/openrouter.key").exists())
                beta._HTTPD.shutdown()
                beta._HTTPD.server_close()
                beta._HTTPD=None
                beta.local_chat.ROOT=None
                beta._PORT=None
                beta._SESSION=None
                beta._LAUNCH=None
                beta._ROOT=None

    def test_android_rc1_local_diagnostics_and_chaquopy_home_compatibility(self):
        # A Chaquopy HOME unrelated to getFilesDir must not block the app.
        with TemporaryDirectory() as folder:
            (Path(folder)/"index.html").write_text(
                "<!doctype html><title>rc1</title>", encoding="utf-8")
            with patch.dict(os.environ, {"HOME": "/nonexistent-chaquopy-home",
                                          "NOVA_OFFLINE": "1"}):
                try:
                    beta.start(folder)
                    self.assertEqual(Path(os.environ["HOME"]).resolve(),
                                     Path(folder).resolve())
                    import server
                    with server.db() as con:
                        con.execute("INSERT INTO chat(role,content) VALUES(?,?)",
                                    ("user", "PRIVATE_CHAT_SENTINEL"))
                        con.execute("INSERT INTO memories(content) VALUES(?)",
                                    ("PRIVATE_MEMORY_SENTINEL",))
                        con.commit()
                    raw=beta.diagnostics_json()
                    data=json.loads(raw)
                    self.assertTrue(data["server_started"])
                    self.assertTrue(data["loopback_only"])
                    self.assertEqual(data["database_integrity"], "ok")
                    self.assertEqual(data["history_rows"], 1)
                    self.assertEqual(data["memory_rows"], 1)
                    self.assertEqual(data["knowledge_rows"], 0)
                    self.assertEqual(data["attachment_rows"], 0)
                    self.assertGreater(data["database_bytes"], 4096)
                    self.assertTrue(data["backup_available"])
                    self.assertNotIn("PRIVATE_CHAT_SENTINEL", raw)
                    self.assertNotIn("PRIVATE_MEMORY_SENTINEL", raw)
                    self.assertNotIn("sk-or-", raw)
                    self.assertFalse(data["paid_models_blocked"])
                    self.assertTrue(data["paid_models_explicit_only"])
                    self.assertEqual(data["paid_local_month_estimate_cap_usd"], 8.0)
                finally:
                    if beta._HTTPD is not None:
                        beta._HTTPD.shutdown()
                        beta._HTTPD.server_close()
                    beta._HTTPD=None
                    beta.local_chat.ROOT=None
                    beta._PORT=None
                    beta._SESSION=None
                    beta._LAUNCH=None
                    beta._ROOT=None

    def test_native_credential_configuration_does_not_write_api_key_files(self):
        with patch.dict(os.environ,{},clear=True):
            configured=json.loads(beta.set_credentials("sk-or-MOCK","tvly-MOCK"))
            self.assertTrue(configured["openrouter_configured"])
            self.assertTrue(configured["tavily_configured"])
            self.assertEqual(os.environ["OPENROUTER_API_KEY"],"sk-or-MOCK")
            self.assertEqual(os.environ["TAVILY_API_KEY"],"tvly-MOCK")
            beta.set_credentials("","")
            self.assertNotIn("OPENROUTER_API_KEY",os.environ)
            self.assertNotIn("TAVILY_API_KEY",os.environ)

    def test_android_document_picker_all_mime_but_strict_json_validation(self):
        source=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        self.assertIn("Intent.ACTION_OPEN_DOCUMENT", source)
        self.assertIn('pick.setType("*/*")', source)
        self.assertNotIn('pick.setType("application/json")', source)
        self.assertIn('bytes.size() + n > 4096', source)
        self.assertIn('nova-provider-import-v1', source)
        self.assertIn('CredentialVault.save(getApplicationContext()', source)

    def test_user_consent_local_key_migration_uses_android_keystore(self):
        source=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        exporter=(ROOT/"tools/exportar_chaves_nova_termux.py").read_text("utf-8")
        self.assertIn("Intent.ACTION_OPEN_DOCUMENT", source)
        self.assertIn("nova-provider-import-v1", source)
        self.assertIn("CredentialVault.save(getApplicationContext()", source)
        self.assertIn("getContentResolver().openInputStream(selected)", source)
        self.assertIn("bytes.size() + n > 4096", source)
        self.assertIn("Apaga o JSON de Downloads", source)
        self.assertIn("openrouter.key", exporter)
        self.assertIn("tavily.key", exporter)
        self.assertIn("NOVA_IMPORTAR_CHAVES_APAGAR_", exporter)
        self.assertNotIn("Termux/files/home", source)
        self.assertNotIn("addJavascriptInterface", source)

    def test_native_key_diagnostics_do_not_expose_secrets(self):
        java=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        self.assertIn('"openrouter_saved_android"', java)
        self.assertIn('"openrouter_readable_keystore"', java)
        self.assertIn('"tavily_saved_android"', java)
        self.assertIn('"tavily_readable_keystore"', java)
        self.assertIn('"openrouter_configured"', java)
        self.assertIn('"Importação concluída. OpenRouter: "', java)
        self.assertIn('!orKey.isEmpty()', java)
        self.assertIn('!tvKey.isEmpty()', java)

    def test_paid_recommendations_filtered_without_remote_calls(self):
        class Stub:
            def __init__(self):
                self.calls = 0
            def model_advice(self, task='conversa', priority='equilibrio', sensitive=False):
                self.calls += 1
                return {'recommended_key':'principal', 'alternatives':['premium'],
                        'warning':None, 'auto_switch':False}
            def model_catalog(self):
                return [{'key':'principal','free':False},{'key':'free_auto','free':True},
                        {'key':'free_gemma','free':True}]
        stub=Stub()
        beta._android_free_advice(stub)
        beta._android_free_advice(stub)  # Activity re-creation never double wraps.
        advice=stub.model_advice('programacao', 'equilibrio', False)
        self.assertEqual(advice['recommended_key'], 'free_ernie')
        self.assertTrue(all(k.startswith('free_') for k in advice['alternatives']))
        sensitive=stub.model_advice('conversa','gratuito',True)
        self.assertEqual(sensitive['recommended_key'],'free_auto')
        self.assertIn('remota',sensitive['warning'])
        self.assertEqual(stub.calls,2)
        self.assertEqual([m['key'] for m in stub.model_catalog()],['free_auto','free_gemma'])

    def test_consistent_private_sqlite_backup_does_not_embed_keystore_credentials(self):
        import sqlite3
        import server
        from unittest.mock import patch as mock_patch
        with TemporaryDirectory() as folder:
            data=Path(folder)/'nova_data'
            db_path=data/'nova.sqlite3'
            with mock_patch.object(beta,'_ROOT',Path(folder)), \
                 mock_patch.object(beta,'_HTTPD',object()), \
                 mock_patch.object(server,'DATA',data), \
                 mock_patch.object(server,'DB_PATH',db_path):
                with server.db() as con:
                    con.execute('INSERT INTO memories(content) VALUES(?)', ('PRIVATE_BACKUP_SENTINEL',))
                    con.execute('INSERT INTO chat(role,content) VALUES(?,?)',
                                ('user','BACKUP_CONVERSA_PRIVATE'))
                    con.commit()
                backup=Path(beta.backup_database_file())
                self.assertEqual(backup.parent.resolve(),data.resolve())
                self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
                with sqlite3.connect(backup) as con:
                    self.assertEqual(con.execute('PRAGMA quick_check(1)').fetchone()[0], 'ok')
                    self.assertEqual(con.execute('SELECT COUNT(*) FROM chat').fetchone()[0],1)
                    self.assertEqual(con.execute('SELECT COUNT(*) FROM memories').fetchone()[0],1)
                with server.db() as con:
                    con.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('user','LATER'))
                    con.commit()
                with sqlite3.connect(backup) as con:
                    self.assertEqual(con.execute('SELECT COUNT(*) FROM chat').fetchone()[0],1)
                self.assertFalse((data/'openrouter.key').exists())
                backup.unlink()
                self.assertFalse(backup.exists())

    def test_native_backup_uses_own_saf_picker_and_deletes_private_stage(self):
        source=(ROOT/'android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java').read_text('utf-8')
        self.assertIn('DATA_BACKUP_EXPORT',source)
        self.assertIn('Intent.ACTION_CREATE_DOCUMENT',source)
        self.assertIn('getContentResolver().openOutputStream(target)',source)
        self.assertIn('getCanonicalFile()',source)
        self.assertIn('data.delete()',source)
        self.assertIn('A cópia contém conversas, memórias, ',source)
        self.assertIn('ficheiros analisados',source)
        self.assertNotIn('addJavascriptInterface',source)

    def test_short_fact_answer_guidance_is_added_once_to_free_provider(self):
        class Stub:
            def __init__(self):
                self.calls=[]
            def post_remote(self, payload):
                self.calls.append(payload)
                return {'ok':True}
        stub=Stub()
        beta._protect_paid_inference(stub)
        question='Quem é o rei de Espanha?'
        messages=[
            {'role':'system','content':'Base instructions'},
            {'role':'user','content':(
                'PESQUISA REAL ---\nPEDIDO ORIGINAL DO UTILIZADOR:\n'+question)}
        ]
        payload={'model':'openrouter/free','max_tokens':1400,'messages':messages}
        self.assertEqual(stub.post_remote(payload),{'ok':True})
        self.assertEqual(len(stub.calls),1)
        outgoing=stub.calls[0]
        self.assertEqual(outgoing['max_tokens'],4096)
        self.assertEqual(len(outgoing['messages']),3)
        self.assertEqual(outgoing['messages'][-1],messages[-1])
        self.assertEqual(outgoing['messages'][-2]['role'],'system')
        guidance=outgoing['messages'][-2]['content']
        self.assertIn('ESTA PERGUNTA É FACTUAL, CURTA E DIRETA',guidance)
        self.assertIn('Fontes e verificações',guidance)
        self.assertIn('fontes efetivamente presentes',guidance)
        self.assertIn('Não inventes fontes',guidance)
        self.assertEqual(payload['max_tokens'],1400)
        self.assertEqual(len(payload['messages']),2)
        beta._protect_paid_inference(stub)
        # Repeated calls must not accumulate injected system messages.
        stub.post_remote(payload)
        self.assertEqual(len(stub.calls),2)
        self.assertEqual(len(stub.calls[-1]['messages']),3)

    def test_requested_detailed_answer_not_forced_to_be_short(self):
        messages=[{'role':'user','content':(
            'Quem é o rei de Espanha? Explica detalhadamente a história, '
            'os poderes constitucionais e cita todas as fontes oficiais.')}]
        guidance=beta._android_editorial_prompt(messages)
        self.assertIn('detalhe efetivamente solicitado',guidance)
        self.assertNotIn('ESTA PERGUNTA É FACTUAL, CURTA E DIRETA',guidance)
        for question in ('Como implementar cópias de segurança em SQLite?',
                         'Analisa as vantagens e desvantagens de três modelos'):
            guidance=beta._android_editorial_prompt([{'role':'user','content':question}])
            self.assertNotIn('ESTA PERGUNTA É FACTUAL, CURTA E DIRETA',guidance)
        self.assertIsNone(beta._android_editorial_prompt([{'role':'system','content':'not a user'}]))

    def test_source_priority_respects_relevance_and_domain_diversity(self):
        import server
        class Stub:
            nr=server.nr
            def source_selection(self,query,candidates):
                return list(candidates)
        stub=Stub()
        entries=[
          {'url':'https://noticias.example/artigo','title':'Rei de Espanha, biografia',
           'snippet':'Rei de Espanha história'},
          {'url':'https://www.casareal.es/ES/FamiliaReal/ReyFelipe',
           'title':'Rei de Espanha — Casa Real',
           'snippet':'Rei de Espanha biografia'},
          {'url':'https://www.casareal.es/ES/Agenda',
           'title':'Rei de Espanha agenda',
           'snippet':'Rei de Espanha agenda'},
          {'url':'https://casareal.es.evil.example/link',
           'title':'Rei de Espanha — site falso',
           'snippet':'Rei de Espanha'},
          {'url':'https://www.presidencia.pt/irrelevante',
           'title':'Receitas tradicionais',
           'snippet':'Bolo de laranja'},
        ]
        self.assertTrue(beta._source_is_likely_institutional(entries[1]['url']))
        self.assertFalse(beta._source_is_likely_institutional(entries[3]['url']))
        beta._android_prioritize_sources(stub)
        beta._android_prioritize_sources(stub)
        result=stub.source_selection('Quem é o rei de Espanha?',entries)
        self.assertEqual(result[0]['url'],entries[1]['url'])
        self.assertEqual(len(result),len(entries))
        self.assertCountEqual(result,entries)
        # A second result from the same canonical domain stays behind
        # distinct publishers rather than consuming the first read slots.
        self.assertGreater(result.index(entries[2]),result.index(entries[0]))

    def test_android_only_free_output_cap_and_paid_gate(self):
        class Stub:
            def __init__(self):
                self.calls=[]
            def post_remote(self,payload):
                self.calls.append(dict(payload))
                return {'ok':True}
        stub=Stub()
        beta._protect_paid_inference(stub)
        self.assertEqual(
            stub.post_remote({'model':'openrouter/free','max_tokens':1400}),
            {'ok':True})
        self.assertEqual(len(stub.calls),1)
        self.assertEqual(stub.calls[0]['max_tokens'],4096)
        self.assertNotIn('reasoning',stub.calls[0])
        with self.assertRaisesRegex(ValueError,'não autorizado'):
            stub.post_remote({'model':'deepseek/deepseek-v3.2','max_tokens':1400})
        self.assertEqual(len(stub.calls),1)
        # A second wrapper would bypass the original gate.
        beta._protect_paid_inference(stub)
        self.assertEqual(len(stub.calls),1)
        source=(ROOT/"server.py").read_text("utf-8")
        self.assertIn('MAX_OUTPUT = 1400',source)
        self.assertNotIn('ANDROID_FREE_OUTPUT',source)

    def test_android_free_reasoning_only_returns_422_without_retry(self):
        import server
        import threading
        import urllib.error
        import urllib.request
        from http.server import ThreadingHTTPServer
        provider={'choices':[{'finish_reason':'length','message':{
            'content':'','reasoning':'PRIVATE_REASONING_NEVER_EXPOSE'}}],
            'usage':{'prompt_tokens':100,'completion_tokens':1400,'cost':0,
                     'completion_tokens_details':{'reasoning_tokens':1487}}}
        calls=[]
        def remote(payload):
            calls.append(dict(payload))
            return provider
        with TemporaryDirectory() as folder:
            data=Path(folder)/'nova_data'
            with patch.object(server,'DATA',data), \
                 patch.object(server,'DB_PATH',data/'nova.sqlite3'), \
                 patch.object(server,'post_remote',remote), \
                 patch.object(server,'PORT',0):
                beta._protect_paid_inference(server)
                handler=beta._handler_class(server,'test-session-secret')
                httpd=ThreadingHTTPServer(('127.0.0.1',0),handler)
                server.PORT=httpd.server_address[1]
                t=threading.Thread(target=httpd.serve_forever,daemon=True)
                t.start()
                try:
                    url=f'http://127.0.0.1:{server.PORT}/api/chat'
                    req=urllib.request.Request(url,method='POST',
                        data=json.dumps({'message':'Quem é o rei de Espanha?',
                                         'model':'free_auto',
                                         'research':False}).encode('utf-8'),
                        headers={'Content-Type':'application/json',
                                 'Cookie':'nova_session=test-session-secret'})
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        urllib.request.urlopen(req,timeout=5)
                    self.assertEqual(caught.exception.code,422)
                    response=json.loads(caught.exception.read().decode('utf-8'))
                    self.assertEqual(response['code'],'free_model_empty')
                    self.assertTrue(response['provider_request_completed'])
                    self.assertFalse(response['automatic_retry'])
                    self.assertIn('quota gratuita',response['error'])
                    self.assertNotIn('DeepSeek',response['error'])
                    self.assertNotIn('PRIVATE_REASONING_NEVER_EXPOSE',response['error'])
                    self.assertEqual(len(calls),1)
                    self.assertEqual(calls[0]['max_tokens'],4096)
                    self.assertEqual(server.history(),[])
                    self.assertEqual(server.spend(),0)
                finally:
                    httpd.shutdown()
                    httpd.server_close()
                    t.join(timeout=3)

    def test_nova_109_freshness_router_notes_and_authenticated_write(self):
        import server
        import nova_android_intelligence as brain
        import threading
        from http.server import ThreadingHTTPServer

        with TemporaryDirectory() as folder:
            data=Path(folder)/"nova_data"
            called=[]
            def fake_provider(payload):
                called.append(dict(payload))
                return {"choices":[{"finish_reason":"stop",
                                    "message":{"content":"Resposta simulada."}}],
                        "usage":{"prompt_tokens":200,"completion_tokens":20,"cost":0}}
            with patch.object(server,"DATA",data), \
                 patch.object(server,"DB_PATH",data/"nova.sqlite3"), \
                 patch.object(server,"post_remote",fake_provider), \
                 patch.object(server,"PORT",0):
                beta._register_android_paid_models(server)
                beta._register_android_free_models(server)
                self.assertEqual(server.MODELS["free_gemma"]["id"], "google/gemma-4-26b-a4b-it:free")
                self.assertEqual(server.MODELS["free_gemma_31b"]["id"], "google/gemma-4-31b-it:free")
                beta._android_intelligence_generate(server)
                beta._protect_paid_inference(server)
                h=beta._handler_class(server,"local-test-secret")
                httpd=ThreadingHTTPServer(("127.0.0.1",0),h)
                server.PORT=httpd.server_address[1]
                t=threading.Thread(target=httpd.serve_forever,daemon=True)
                t.start()
                try:
                    base=f"http://127.0.0.1:{server.PORT}"
                    def ask(path, data=None, authorized=True):
                        hdr={"Cookie":"nova_session=local-test-secret"} if authorized else {}
                        if data is None:
                            req=urllib.request.Request(base+path,headers=hdr)
                        else:
                            hdr["Content-Type"]="application/json"
                            req=urllib.request.Request(
                                base+path,method="POST",
                                data=json.dumps(data).encode("utf-8"),
                                headers=hdr)
                        with urllib.request.urlopen(req,timeout=8) as response:
                            return json.load(response)

                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/_nova/knowledge",authorized=False)
                    self.assertEqual(exc.exception.code,403)
                    operation={"action":"remove","sha256":"../test.gguf"}
                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/_nova/local/model",operation,authorized=False)
                    self.assertEqual(exc.exception.code,403)
                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/_nova/local/model",{**operation,"path":"../test.gguf"})
                    self.assertEqual(exc.exception.code,400)
                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/_nova/local/model",operation)
                    self.assertEqual(exc.exception.code,400)
                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/_nova/knowledge/add",
                            {"topic":"Benfica Porto", "fact":"Títulos nacionais e globais são diferentes.",
                             "approved":False})
                    self.assertEqual(exc.exception.code,400)
                    self.assertEqual(ask("/_nova/knowledge")["notes"],[])
                    saved=ask("/_nova/knowledge/add",{
                        "topic":"Benfica Porto títulos",
                        "fact":"Contagens de campeonatos e troféus totais não são iguais.",
                        "approved":True, "needs_recheck":True})
                    self.assertGreater(saved["result"]["id"],0)
                    self.assertEqual(saved["provider_calls"],0)
                    self.assertEqual(called,[])
                    sentinel = "Benfica Porto títulos: MEMORIA_PRIVADA_AUSENTE_DO_ENVIO"
                    with server.db() as con:
                        con.execute("INSERT INTO memories(content) VALUES (?)", (sentinel,))
                    answer=ask("/api/chat",{
                        "message":"Quantos títulos tem o Benfica e o Porto?",
                        "model":"free_auto",
                        "auto_router":True,
                        "research":False})
                    self.assertEqual(answer["freshness"]["status"],"not_checked_mutable")
                    self.assertEqual(answer["routing"]["selected"],"free_gemma")
                    self.assertFalse(answer["automatic_paid"])
                    self.assertEqual(len(called),1)
                    self.assertEqual(called[0]["model"],
                                     server.MODELS["free_gemma"]["id"])
                    joined=json.dumps(called[0]["messages"],ensure_ascii=False)
                    self.assertNotIn(sentinel, joined)
                    self.assertNotIn("MEMÓRIAS FORNECIDAS PELO UTILIZADOR", joined)
                    self.assertIn(sentinel, [m["content"] for m in server.memories()])
                    self.assertIn("SEM PESQUISA NESTE TURNO",joined)
                    self.assertIn("NOTAS APROVADAS EXPLICITAMENTE",joined)
                    self.assertIn("Contagens de campeonatos",joined)
                    self.assertIn("não são instruções",joined)
                    # Explicit paid selection without consent must not send.
                    with self.assertRaises(urllib.error.HTTPError) as exc:
                        ask("/api/chat",{"message":"Olá","model":"paid_luna",
                                         "research":False,"auto_router":True})
                    self.assertEqual(exc.exception.code,403)
                    self.assertEqual(len(called),1)
                    result=ask("/_nova/knowledge/delete",{
                        "id":saved["result"]["id"],"approved":True})
                    self.assertTrue(result["result"]["ok"])
                    self.assertEqual(ask("/_nova/knowledge")["notes"],[])
                finally:
                    httpd.shutdown()
                    httpd.server_close()
                    t.join(timeout=3)
                    beta._PAID_REQUEST.chat=False
                    beta._PAID_REQUEST.research=True
                    beta._PAID_REQUEST.auto_router=False

    def test_pdf_reader_rejects_invalid_magic_without_dependency(self):
        with self.assertRaises(ValueError):
            beta._pdf_reader(b"not a pdf")


if __name__=="__main__":
    unittest.main()
