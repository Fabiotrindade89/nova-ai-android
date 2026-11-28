"""Offline tests for NOVA Android v0.2 native chat (no Termux, APIs, or models)."""
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

ROOT=Path(__file__).resolve().parents[1]
PYC=ROOT/"android-prototype/app/src/main/python"
if (PYC / "native_engine.py").is_file():
    sys.path.insert(0, str(PYC))
    import native_engine as native
else:
    # Synthetic installed-NOVA fixtures intentionally contain only the
    # Termux runtime and tests, never the Android prototype sources.
    native = None


@unittest.skipUnless(native is not None, "Android prototype absent from code-only installation")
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
class AndroidLocalCoreTests(unittest.TestCase):
    def test_copied_intelligence_module_identical_to_current_nova(self):
        a=(ROOT/"nova_intelligence.py").read_bytes()
        b=(PYC/"nova_intelligence.py").read_bytes()
        self.assertEqual(hashlib.sha256(a).hexdigest(),
                         hashlib.sha256(b).hexdigest())

    def test_message_saved_and_classified_without_generated_response(self):
        with TemporaryDirectory() as root:
            with patch.dict(os.environ, {"HOME":root}):
                state=json.loads(native.save_message(root,"Corrige este código Python"))
                self.assertEqual(state["history_count"],1)
                self.assertEqual(state["messages"][0]["kind"],"programacao")
                self.assertEqual(state["messages"][0]["text"],"Corrige este código Python")
                self.assertFalse(state["model_inference_enabled"])
                self.assertTrue(state["model_inference_available"])
                self.assertTrue(state["user_approval_required"])
                self.assertEqual(state["paid_calls"],0)
                self.assertFalse(state["has_termux_access"])
                self.assertEqual(json.loads(native.load_state(root))["history_count"],1)

    def test_notes_survive_reopen_and_deletion_is_explicit(self):
        with TemporaryDirectory() as root:
            with patch.dict(os.environ, {"HOME":root}):
                first=json.loads(native.add_note(root,"Nota de exemplo offline"))
                self.assertEqual(first["note_count"],1)
                self.assertEqual(first["notes"][0]["text"],"Nota de exemplo offline")
                later=json.loads(native.load_state(root))
                self.assertEqual(later["notes"][0]["id"],first["notes"][0]["id"])
                deleted=json.loads(native.delete_note(root,first["notes"][0]["id"]))
                self.assertEqual(deleted["note_count"],0)
                self.assertEqual(json.loads(native.load_state(root))["note_count"],0)

    def test_deduplicate_notes_and_limit_is_strict(self):
        with TemporaryDirectory() as root:
            with patch.dict(os.environ, {"HOME":root}):
                native.add_note(root,"nota original")
                native.add_note(root,"nota original")
                self.assertEqual(json.loads(native.load_state(root))["note_count"],1)
                for i in range(39):
                    native.add_note(root, "nota de teste "+str(i))
                self.assertEqual(json.loads(native.load_state(root))["note_count"],40)
                with self.assertRaises(ValueError):
                    native.add_note(root,"nota extra")

    def test_messages_limited_for_android_screen_but_db_preserved(self):
        with TemporaryDirectory() as root:
            with patch.dict(os.environ, {"HOME":root}):
                for i in range(82):
                    native.save_message(root, "Mensagem local "+str(i))
                state=json.loads(native.load_state(root))
        self.assertEqual(state["history_count"],82)
        self.assertEqual(len(state["messages"]),80)
        self.assertTrue(state["history_has_older"])
        self.assertEqual(state["messages"][0]["text"],"Mensagem local 2")
        self.assertEqual(state["messages"][-1]["text"],"Mensagem local 81")

    def test_invalid_input_and_path_refused_before_sqlite_write(self):
        with TemporaryDirectory() as root, TemporaryDirectory() as other:
            with patch.dict(os.environ, {"HOME":root}):
                for text in ("","   ","A"*2001):
                    with self.subTest(text=text[:15]):
                        with self.assertRaises(ValueError):
                            native.save_message(root,text)
                for text in ("","x","Y"*401):
                    with self.assertRaises(ValueError):
                        native.add_note(root,text)
                for value in (True,None,-1,0,"1"):
                    with self.assertRaises(ValueError):
                        native.delete_note(root,value)
                with self.assertRaises(ValueError):
                    native.load_state(other)
                self.assertFalse((Path(other)/native.DB_FILE).exists())

    def test_no_sql_injection_or_external_network(self):
        payload="'); DROP TABLE local_messages; --"
        with TemporaryDirectory() as root:
            with patch.dict(os.environ, {"HOME":root}):
                native.save_message(root,payload)
                native.save_message(root,"Outra mensagem")
                state=json.loads(native.load_state(root))
                self.assertEqual(state["history_count"],2)
                self.assertEqual(state["messages"][0]["text"],payload)
                diag=json.loads(native.diagnostic(root))
                self.assertEqual(diag["result"],"PASS")
                self.assertTrue(diag["internet_permission"])
                self.assertFalse(diag["real_nova_data_loaded"])
        source=(PYC/"native_engine.py").read_text("utf-8")
        self.assertNotIn("urllib.request",source)
        self.assertNotIn("requests.",source)
        self.assertNotIn("openrouter",source.lower())
        self.assertNotIn("tavily",source.lower())

    def test_manifest_no_internet_no_backup_and_distinct_package(self):
        manifest=(ROOT/"android-prototype/app/src/main/AndroidManifest.xml").read_text("utf-8")
        gradle=(ROOT/"android-prototype/app/build.gradle").read_text("utf-8")
        self.assertIn('android.permission.INTERNET',manifest)
        self.assertIn('android:allowBackup="false"',manifest)
        self.assertIn("pt.novaai.oppo.freechat",gradle)
        self.assertNotIn("pt.novaai.oppo.freechat", (ROOT/"server.py").read_text("utf-8"))
        self.assertIn("versionName '0.3.0-opt-in-free-chat'",gradle)

    def test_android_java_no_network_and_deletion_requires_dialog(self):
        java=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        self.assertIn("new AlertDialog.Builder(this)",java)
        self.assertIn("invoke(\"delete_note\", null, noteId)",java)
        self.assertIn('callAttr(action, files, text)',java)
        self.assertNotIn("WebView",java.split("public final class MainActivity",1)[1])
        self.assertNotIn("http://",java)


if __name__=="__main__":
    unittest.main()
