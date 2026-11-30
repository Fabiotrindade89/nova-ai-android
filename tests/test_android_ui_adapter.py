"""NOVA integrated Android UI adaptation: no false export or scheduled learning claims."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
PATCH = ROOT/"android-prototype/tools/patch_html.py"
if PATCH.is_file():
    sys.path.insert(0, str(PATCH.parent))
    from patch_html import adapt
else:
    adapt = None


@unittest.skipUnless(adapt is not None, "Android-only resources absent from Termux smoke fixture")
class AndroidAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = (ROOT/"index.html").read_text(encoding="utf-8")

    def test_only_android_copy_disables_misleading_controls(self):
        adapted = adapt(self.original)
        self.assertIn('id="autoLearn" type="checkbox" disabled', adapted)
        self.assertIn('id="exportChatBtn" class="nav-action" type="button" disabled', adapted)
        self.assertIn('href="/_nova/android/settings"', adapted)
        self.assertIn('id="androidSettingsBtn"', adapted)
        self.assertNotIn('botão no topo', adapted)
        self.assertIn('Investigação periódica indisponível nesta APK', adapted)
        self.assertNotIn('quando o Termux está ativo.', adapted)
        self.assertIn('id="toolsToggle"', adapted)
        self.assertIn('id="send"', adapted)
        # Original HTML already contains ::before masked vector icons.
        # Do not render a second SVG inside either icon-only button.
        self.assertIn('#toolsToggle::before', self.original)
        self.assertIn('#send::before', self.original)
        self.assertIn('font-size:0!important', adapted)
        self.assertIn('#toolsToggle[aria-expanded=true]{transform:none!important}', adapted)
        self.assertIn('<button id="toolsToggle" type="button" aria-label="Mostrar ferramentas" '
                      'aria-controls="toolsPanel" aria-expanded="false">+</button>', adapted)
        self.assertIn('<button id="send" type="button" class="primary" '
                      'aria-label="Enviar mensagem" title="Enviar">↑</button>', adapted)
        self.assertNotIn('M12 5v14M5 12h14', adapted)
        self.assertNotIn('M12 20V4M5 11l7-7 7 7', adapted)
        self.assertIn('display:flex!important;align-items:center!important;', adapted)
        for key in ('economico','rapido','principal','avancado','premium'):
            self.assertNotIn('value="' + key + '"', adapted)
        for key in ('free_auto','free_nemotron','free_gemma',
                    'paid_luna','paid_deepseek','paid_sonnet'):
            self.assertIn('value="' + key + '"', adapted)
        self.assertIn('const paidOptions={', adapted)
        self.assertIn("paid_luna:'GPT-6 Luna'", adapted)
        self.assertIn("paid_deepseek:'DeepSeek V4.1 Flash'", adapted)
        self.assertIn("paid_sonnet:'Claude Sonnet 5.5'", adapted)
        self.assertIn('window.confirm(', adapted)
        self.assertIn('Autorizar ESTA chamada paga?', adapted)
        self.assertIn('paid_consent:paying', adapted)
        self.assertIn("PAGO · confirmar envio", adapted)
        # Vercel-inspired tokens, two local monochrome themes, and 44px taps.
        self.assertIn("NOVA VERCEL UI 1.0.8", adapted)
        self.assertIn('id="novaFreeRouter"', adapted)
        self.assertIn("auto_router:$('novaFreeRouter').checked", adapted)
        self.assertIn('id="novaKnowledgeBtn"', adapted)
        self.assertIn('id="novaKnowledgeDialog"', adapted)
        self.assertIn("get('/_nova/knowledge')", adapted)
        self.assertIn("api('/_nova/knowledge/add'", adapted)
        self.assertIn("api('/_nova/knowledge/delete'", adapted)
        self.assertIn("Pesquisa online desligada", adapted)
        self.assertIn("router gratuito", adapted.lower())
        self.assertIn("nova-android-research-consent-v1", adapted)
        self.assertIn("r.checked=localStorage.getItem(key)==='on'", adapted)
        self.assertNotIn('<input type="checkbox" id="research" checked>', adapted)
        self.assertIn('<input type="checkbox" id="research" checked>', self.original)

        self.assertIn('data-nova-theme="paper"', adapted)
        self.assertIn("localStorage.setItem(storageKey,next)", adapted)
        self.assertIn("id=\"novaThemeToggle\"", adapted)
        self.assertIn("--nv-bg:#fafafa", adapted)
        self.assertIn("--nv-bg:#0a0a0a", adapted)
        self.assertIn("html[data-nova-theme] #toolsToggle", adapted)
        self.assertIn("html[data-nova-theme] #send", adapted)
        self.assertIn("min-height:44px", adapted)
        self.assertIn('font-size:16px', adapted)
        self.assertNotIn("Vercel ▲", adapted)
        self.assertNotIn("https://vercel.com", adapted)

        self.assertIn("error?.code==='paid_model_empty'", adapted)
        self.assertIn("error?.code==='paid_budget_blocked'", adapted)
        self.assertIn("error?.code==='search_no_relevant_sources'", adapted)
        self.assertIn("'paid_consent_required','search_no_relevant_sources'", adapted)
        self.assertIn("source:'local_relevance_filter'", adapted)
        self.assertIn("error?.code==='paid_consent_required'", adapted)
        self.assertNotIn('Menor custo pago configurado', adapted)
        self.assertNotIn('custo superior', adapted)
        # A pre-inference failure must not display a bogus provider charge.
        self.assertIn("if(error?.code==='free_model_empty')", adapted)
        self.assertIn("provider_completed_empty", adapted)
        self.assertIn("'free_model_empty','paid_model_empty','paid_budget_blocked'", adapted)
        self.assertIn("err.code=typeof j.code==='string'?j.code:''", adapted)
        self.assertIn("attemptedUserMessage.remove()", adapted)
        self.assertIn("Pedido bloqueado antes de contactar a OpenRouter", adapted)
        self.assertIn("node.dataset.reasonCode='missing_openrouter_key'", adapted)
        self.assertIn("attemptedUserMessage.remove()", adapted)
        self.assertIn("editor.value=rawText", adapted)
        self.assertIn("previous.value=attempt.text;previous.readOnly=true", adapted)
        self.assertNotIn("$('question').value=text", adapted)
        self.assertIn('<option value="free_ernie" selected>', adapted)
        self.assertIn("if(index) p.append(document.createElement('br'));", adapted)
        self.assertIn("p.append(novaInline(line));", adapted)
        self.assertNotIn('<option value="rapido">', adapted)
        self.assertNotIn('id="autoLearn" type="checkbox" disabled', self.original)
        self.assertNotIn('id="exportChatBtn" class="nav-action" type="button" disabled', self.original)

    def test_fail_closed_when_expected_ui_is_changed(self):
        with self.assertRaises(ValueError):
            adapt("<html>unknown UI</html>")

    def test_native_settings_replaces_visible_toolbar(self):
        java = (ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        self.assertNotIn('root.addView(actions)', java)
        self.assertNotIn('root.addView(status)', java)
        self.assertIn('showNativeSettings()', java)
        self.assertIn('"/_nova/android/settings".equals(target.getPath())', java)
        self.assertIn('new Intent(Intent.ACTION_CREATE_DOCUMENT)', java)
        self.assertIn('chooseCredentialImport()', java)
        self.assertIn('runLocalDiagnostics()', java)
        self.assertNotIn('addJavascriptInterface', java)
        self.assertIn('versionCode 22', (ROOT/"android-prototype/app/build.gradle").read_text("utf-8"))

    def test_branded_nova_android_launcher_is_declared(self):
        manifest = (ROOT/"android-prototype/app/src/main/AndroidManifest.xml").read_text("utf-8")
        generator = (ROOT/"tools/generate_nova_launcher_icon.py").read_text("utf-8")
        self.assertIn('android:icon="@mipmap/ic_launcher"', manifest)
        self.assertIn('android:roundIcon="@mipmap/ic_launcher"', manifest)
        self.assertIn('mipmap-{density}', generator)
        self.assertIn('ic_launcher.png', generator)
        self.assertIn('NOVA', generator)
        self.assertNotIn('android:icon="@mipmap/ic_launcher_round_android"', manifest)
        self.assertIn('PAPER = (241, 241, 243, 255)', generator)
        self.assertIn('INK = (22, 22, 24, 255)', generator)
        self.assertNotIn('orbital ring', generator.lower())
        adaptive=(ROOT/"android-prototype/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml").read_text("utf-8")
        self.assertIn('@drawable/nova_launcher_foreground', adaptive)
        self.assertIn('@drawable/nova_launcher_monochrome', adaptive)



if __name__ == "__main__":
    unittest.main()
