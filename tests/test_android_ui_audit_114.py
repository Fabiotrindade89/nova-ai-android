"""NOVA Android UI audit P0/P1 regression checks.

Checks the Android-only transformation, the native Back hook and the
side-effect-free decision not to overwrite concurrent typing.
"""
from __future__ import annotations

from pathlib import Path
import sys
import unittest


ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/"android-prototype"/"tools"
if (TOOLS/"audit_ui_114.py").is_file():
    sys.path.insert(0,str(TOOLS))
    from patch_html import adapt
else:
    adapt=None


@unittest.skipUnless(adapt is not None, "Android UI adapter not available")
class AndroidAudit114Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=(ROOT/"index.html").read_text(encoding="utf-8")
        cls.android=adapt(cls.raw)
        cls.native=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")

    def test_p0_concurrent_draft_preservation(self):
        s=self.android
        self.assertIn("const revisionAtSend=novaDraftInputRevision",s)
        self.assertIn("novaShouldRestoreAttempt(editor.value,revisionAtSend,novaDraftInputRevision)",s)
        self.assertIn("previous.value=attempt.text;previous.readOnly=true",s)
        self.assertIn("recovery.querySelector('.message-content').append(previous,dismiss)",s)
        self.assertIn("attemptedUserMessage.remove()",s)
        self.assertIn("showChatDeliveryUnknown(e);",s)
        self.assertNotIn("$('question').value=text;",s)
        self.assertNotIn("}finally{busy=false;$('send').disabled=false;$('question').focus()}",s)

    def test_p0_unknown_delivery_copy_never_claims_rejection(self):
        s=self.android
        self.assertIn("O texto de um envio anterior está disponível para copiar.",s)
        self.assertIn("Consulta o histórico antes de o repetir.",s)
        self.assertIn("A NOVA não repetirá o pedido automaticamente.",s)
        self.assertIn("Texto do envio anterior",s)
        self.assertNotIn("Este pedido não foi concluído.",s)
        self.assertNotIn("Mensagem anterior não concluída",s)
        self.assertIn("showChatDeliveryUnknown(e);",s)

    def test_p0_restore_guard_only_when_editor_unchanged(self):
        source=self.android
        self.assertIn(
            "return currentText===''&&sentRevision===currentRevision;",
            source,
        )
        self.assertIn("const revisionAtSend=novaDraftInputRevision",source)

    def test_p1_overlay_handlers_and_accessibility(self):
        s=self.android
        for name in ("fileDrawer","memoryDrawer","learningDrawer",
                     "labDrawer","usageDrawer","modelAdvisorDrawer"):
            self.assertIn("novaSetDrawerOpen('"+name+"',true",s)
            self.assertIn("novaSetDrawerOpen('"+name+"',false)",s)
            self.assertNotIn("$('"+name+"').classList.add('open')",s)
            self.assertNotIn("$('"+name+"').classList.remove('open')",s)
        self.assertIn("function novaSyncModalState()",s)
        self.assertIn("novaAppRoot.inert=active||navOpen",s)
        self.assertIn("panel.setAttribute('aria-modal',String(opened))",s)
        self.assertIn("const choices=[...modal.querySelectorAll(",s)
        self.assertIn("window.novaHandleAndroidBack=()=>novaCloseTopLayer()",s)
        self.assertNotIn("$('navBackdrop').classList.remove('open')",s)
        self.assertIn("setNavOpen(false,false)",s)

    def test_p1_android_back_and_tap_targets(self):
        java=self.native
        self.assertIn("handleNovaBack()",java)
        self.assertIn("web.evaluateJavascript(",java)
        self.assertIn("window.novaHandleAndroidBack()",java)
        self.assertIn("OnBackInvokedDispatcher.PRIORITY_DEFAULT",java)
        self.assertIn("Build.VERSION.SDK_INT >= 33",java)
        self.assertIn("getOnBackInvokedDispatcher().registerOnBackInvokedCallback",java)
        self.assertIn("min-height:48px;min-width:48px",self.android)
        self.assertIn("border-color:var(--nv-focus)!important",self.android)

    def test_no_android_changes_to_termux_source(self):
        self.assertNotIn("novaShouldRestoreAttempt",self.raw)
        self.assertNotIn("novaSetDrawerOpen",self.raw)
        self.assertNotIn("novaHandleAndroidBack",self.raw)


if __name__=="__main__":
    unittest.main()
