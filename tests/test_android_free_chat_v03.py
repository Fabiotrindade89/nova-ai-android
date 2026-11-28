"""No real OpenRouter calls: NOVA Android 0.3 opt-in free inference contract."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import unittest
from unittest.mock import patch
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
PY_SOURCE = ROOT/"android-prototype/app/src/main/python"
if (PY_SOURCE/"free_chat.py").is_file():
    sys.path.insert(0, str(PY_SOURCE))
    import free_chat as chat
    import native_engine as local
else:
    chat = None
    local = None


class FakeResponse:
    status = 200
    def __init__(self, answer="Resposta gerada para o teste.", model="nvidia/mock:free"):
        self.data = json.dumps({"choices":[{"message":{"role":"assistant","content":answer}}],
                                "model":model,"usage":{"total_tokens":20}}).encode("utf-8")
    def __enter__(self): return self
    def __exit__(self,*unused): return False
    def read(self, n): return self.data[:n]


class FakeOpener:
    def __init__(self, answer="Resposta gerada para o teste."):
        self.calls = []
        self.answer = answer
    def open(self, request, timeout):
        self.calls.append((request,timeout))
        return FakeResponse(self.answer)


@unittest.skipUnless(chat is not None, "Android prototype absent in Termux-only smoke fixture")
# Legacy APK fixture tests remain in the repository for regression but
# are not applicable when the single integrated NOVA runtime replaces
# the experimental Java UI and Python v0.2/v0.3 entrypoints.
@unittest.skipIf(
    (ROOT/"android-prototype/app/build.gradle").is_file() and
    any(package in (ROOT/"android-prototype/app/build.gradle").read_text(encoding="utf-8")
        for package in ("pt.novaai.oppo.integratedbeta",
                        "applicationId 'pt.novaai.oppo")),
    "Legacy native prototype superseded by integrated runtime; use test_android_integrated_v04"
)
class FreeChatContracts(unittest.TestCase):
    KEY = "sk-or-v1-SYNTHETIC-NOT-REAL-KEY"

    def test_free_only_request_no_history_or_notes_or_persisted_key(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Pergunta pública sobre astronomia")
                local.add_note(folder,"NOTA-PRIVADA-SINTETICA")
                transport = FakeOpener()
                with patch.object(chat.urllib.request,"build_opener",return_value=transport):
                    result = json.loads(chat.respond_to_latest(folder,self.KEY))
                db_state = json.loads(local.load_state(folder))
        self.assertEqual(result["status"],"answer_saved")
        self.assertEqual(result["model_requested"],"openrouter/free")
        self.assertFalse(result["cost_confirmed"])
        self.assertFalse(result["automatic_retry"])
        self.assertEqual(len(transport.calls),1)
        request, timeout=transport.calls[0]
        self.assertEqual(timeout,35)
        self.assertEqual(request.full_url,"https://openrouter.ai/api/v1/chat/completions")
        self.assertEqual(request.get_method(),"POST")
        payload=json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"],"openrouter/free")
        self.assertEqual([x["role"] for x in payload["messages"]],["system","user"])
        self.assertEqual(payload["messages"][1]["content"],"Pergunta pública sobre astronomia")
        self.assertNotIn("NOTA-PRIVADA-SINTETICA",request.data.decode("utf-8"))
        self.assertNotIn(self.KEY,json.dumps(result))
        self.assertNotIn(self.KEY,json.dumps(db_state))
        self.assertEqual(db_state["note_count"],1)
        self.assertEqual(db_state["history_count"],2)
        self.assertEqual(db_state["messages"][-1]["kind"],"resposta_ia_gratis")

    def test_does_not_send_twice_for_last_answered_question(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Pergunta sintética")
                fake = FakeOpener()
                with patch.object(chat.urllib.request,"build_opener",return_value=fake):
                    chat.respond_to_latest(folder,self.KEY)
                    with self.assertRaises(ValueError):
                        chat.respond_to_latest(folder,self.KEY)
                self.assertEqual(len(fake.calls),1)
                self.assertEqual(json.loads(local.load_state(folder))["history_count"],2)

    def test_no_message_no_remote_request(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                fake = FakeOpener()
                with patch.object(chat.urllib.request,"build_opener",return_value=fake):
                    with self.assertRaises(ValueError):
                        chat.respond_to_latest(folder,self.KEY)
                self.assertEqual(len(fake.calls),0)

    def test_429_no_reply_saved_and_no_retry(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Pergunta teste")
                error=urllib.error.HTTPError(
                    chat.OPENROUTER_URL,429,"REDACTED_TOKEN_IN_ERROR",{},None)
                fake=FakeOpener()
                with patch.object(fake,"open",side_effect=error) as opener:
                    with patch.object(chat.urllib.request,"build_opener",return_value=fake):
                        with self.assertRaises(RuntimeError) as caught:
                            chat.respond_to_latest(folder,self.KEY)
                self.assertEqual(opener.call_count,1)
                self.assertIn("HTTP 429",str(caught.exception))
                self.assertNotIn(self.KEY,str(caught.exception))
                self.assertEqual(json.loads(local.load_state(folder))["history_count"],1)

    def test_timeout_unknown_result_no_retry_or_storage(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Pergunta teste")
                fake=FakeOpener()
                with patch.object(fake,"open",side_effect=TimeoutError("synthetic secret")) as opener:
                    with patch.object(chat.urllib.request,"build_opener",return_value=fake):
                        with self.assertRaises(RuntimeError) as caught:
                            chat.respond_to_latest(folder,self.KEY)
                self.assertEqual(opener.call_count,1)
                self.assertIn("pode ter chegado",str(caught.exception))
                self.assertNotIn("synthetic secret",str(caught.exception))
                self.assertEqual(json.loads(local.load_state(folder))["history_count"],1)

    def test_invalid_credentials_and_redirect_blocked(self):
        fake=FakeOpener()
        with self.assertRaises(ValueError):
            chat._openrouter_once("Pergunta","bad",opener=fake)
        self.assertEqual(len(fake.calls),0)
        with self.assertRaises(ValueError):
            chat._NoRedirect().redirect_request(
                None,None,302,"Found",{},"https://evil.example.invalid")
        self.assertEqual(chat.FREE_MODEL_ID,"openrouter/free")

    def test_answer_length_and_malformed_provider_data_not_saved(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Pergunta teste")
                fake=FakeOpener(answer="x"*5100)
                with patch.object(chat.urllib.request,"build_opener",return_value=fake):
                    with self.assertRaises(RuntimeError):
                        chat.respond_to_latest(folder,self.KEY)
                self.assertEqual(json.loads(local.load_state(folder))["history_count"],1)

    def test_question_preview_shows_exact_scope_and_no_key(self):
        with TemporaryDirectory() as folder:
            with patch.dict(os.environ, {"HOME":folder}):
                local.save_message(folder,"Questão de teste")
                pre=json.loads(chat.latest_question_preview(folder))
        self.assertTrue(pre["transmits_only_last_message"])
        self.assertFalse(pre["transmits_memories"])
        self.assertFalse(pre["transmits_history"])
        self.assertFalse(pre["inference_cost_verified"])

    def test_android_ui_has_explicit_consent_and_nonpersistent_key(self):
        java=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        manifest=(ROOT/"android-prototype/app/src/main/AndroidManifest.xml").read_text("utf-8")
        gradle=(ROOT/"android-prototype/app/build.gradle").read_text("utf-8")
        self.assertIn("requestFreeReply()",java)
        self.assertIn("setPositiveButton(\"Autorizar envio\"",java)
        self.assertIn("apiKeyInput.setText(\"\")",java)
        self.assertIn("apiKeyInput.setSaveEnabled(false)",java)
        self.assertIn("TYPE_TEXT_VARIATION_PASSWORD",java)
        self.assertIn("respond_to_latest",java)
        self.assertIn('android.permission.INTERNET',manifest)
        self.assertIn('android:allowBackup="false"',manifest)
        self.assertNotIn('android.permission.READ_CONTACTS',manifest)
        self.assertIn("pt.novaai.oppo.freechat",gradle)
        self.assertNotIn("SharedPreferences",java)


if __name__ == "__main__":
    unittest.main()
