"""Android-only happy-path debt regression.

No model calls, no connected sources, no changes to canonical Termux UI.
"""
from pathlib import Path
from html.parser import HTMLParser
import re
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOLS=ROOT/"android-prototype"/"tools"
if (TOOLS/"patch_html.py").is_file():
    sys.path.insert(0,str(TOOLS))
    from patch_html import adapt
else:
    adapt=None


class Elements(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids=set()
        self.labels={}
        self.styles=[]
    def handle_starttag(self,tag,attrs):
        d=dict(attrs)
        if "id" in d:self.ids.add(d["id"])


@unittest.skipUnless(adapt is not None, "Android UI sources not present in Termux installation")
class AndroidUIResilience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=(ROOT/"index.html").read_text("utf-8")
        cls.ui=adapt(cls.source)
        cls.parser=Elements();cls.parser.feed(cls.ui)

    def test_existing_design_and_android_security_contract_remain(self):
        self.assertIn("NOVA VERCEL UI 1.0.8",self.ui)
        self.assertIn('data-nova-theme="paper"',self.ui)
        self.assertIn("id=\"novaThemeToggle\"",self.ui)
        self.assertIn("id=\"novaFreeRouter\"",self.ui)
        self.assertIn("paid_consent:paying",self.ui)
        self.assertIn("window.confirm(",self.ui)
        self.assertIn("search_no_relevant_sources",self.ui)
        self.assertNotIn("nova-ui-state",self.source)
        self.assertIn("html[data-nova-theme]",self.ui)
        self.assertIn("--nv-bg:#0a0a0a",self.ui)
        self.assertIn("--nv-bg:#fafafa",self.ui)
        self.assertIn("function renderFiles(",self.source)

    def test_all_screen_status_nodes_present_once(self):
        self.assertEqual(self.ui.count('id="novaInitialState"'),1)
        self.assertEqual(self.ui.count('id="novaLearningState"'),1)
        for id_ in ("chat","filesList","memoryList","novaMemoryStatus","knowledgeList",
                    "topicsList","candidatesList","lessonsList",
                    "tavilyUsage","openrouterUsage","localUsage",
                    "advisorCatalog","labProjects","novaKnowledgeList"):
            self.assertIn(id_,self.parser.ids)

    def test_file_memory_and_learning_empty_states(self):
        for marker in (
            "Ainda não há ficheiros importados.",
            "Ainda não existem memórias guardadas.",
            "Ainda não existem temas de pesquisa.",
            "Nenhuma correção à espera de aprovação.",
            "Ainda não existem notas de pesquisa.",
            "Ainda não existem regras nem correções avaliadas.",
        ):
            self.assertIn(marker,self.ui)
        self.assertIn("Não foi possível guardar memória:",self.ui)
        self.assertIn("O texto foi preservado para tentar novamente.",self.ui)
        self.assertIn("Não foi possível carregar memórias.",self.ui)
        self.assertIn("A carregar ficheiros…",self.ui)
        self.assertIn("A carregar aprendizagem…",self.ui)
        self.assertIn("Não foi possível atualizar aprendizagem:",self.ui)
        self.assertIn("let novaFilesEpoch=0",self.ui)
        self.assertIn("if(serial===novaFilesEpoch)",self.ui)
        self.assertIn("let novaLearningEpoch=0",self.ui)
        self.assertIn("if(serial!==novaLearningEpoch)return",self.ui)

    def test_chat_never_auto_retries_inference_on_slow_or_failed_send(self):
        self.assertIn("Tentar carregar novamente",self.ui)
        self.assertIn("Não foi possível carregar o histórico",self.ui)
        self.assertIn("A carregar conversas guardadas",self.ui)
        self.assertIn("A resposta está a demorar.",self.ui)
        self.assertIn("A NOVA não repetirá o pedido automaticamente",self.ui)
        self.assertIn("const slowStatus=setTimeout(",self.ui)
        self.assertIn("clearTimeout(slowStatus)",self.ui)
        self.assertIn("showChatDeliveryUnknown(e);",self.ui)
        self.assertNotIn("setTimeout(()=>send()",self.ui)

    def test_advisor_usage_and_lab_pending_empty_and_error(self):
        for marker in (
            "Nenhum modelo disponível nesta listagem.",
            "Falha ao carregar modelos.",
            "A carregar projetos…",
            "Não foi possível carregar projetos:",
            "A carregar limites…",
            "Consulta indisponível.",
        ):
            self.assertIn(marker,self.ui)
        self.assertIn("if(serial!==novaLabEpoch)return",self.ui)
        self.assertIn("button.disabled=true;root.textContent='A carregar projetos",self.ui)

    def test_owner_knowledge_write_failures_preserve_text_and_disable_button(self):
        self.assertIn("A carregar correções aprovadas",self.ui)
        self.assertIn("save.disabled=true;save.textContent='A guardar",self.ui)
        self.assertIn("remove.disabled=true;remove.textContent='A eliminar",self.ui)
        self.assertIn("Os campos foram preservados",self.ui)
        self.assertIn("finally{save.disabled=false",self.ui)
        self.assertIn("finally{remove.disabled=false",self.ui)

    def test_narrow_mobile_long_content_fixes_do_not_recolor_palette(self):
        self.assertIn("@media(max-width:370px)",self.ui)
        self.assertIn("@media(max-height:540px)",self.ui)
        self.assertIn("overflow-wrap:anywhere",self.ui)
        self.assertIn("minmax(0,1fr)",self.ui)
        self.assertIn("overscroll-behavior:contain",self.ui)
        self.assertIn("html[data-nova-theme] .topbar",self.ui)
        self.assertIn("html[data-nova-theme] .message-content",self.ui)
        self.assertNotIn("var(--nv-magic",self.ui)

    def test_native_startup_has_recoverable_loading_and_error_state(self):
        java=(ROOT/"android-prototype/app/src/main/java/pt/novaai/oppo/prototype/MainActivity.java").read_text("utf-8")
        self.assertNotIn("STARTUP_HTML",java)
        self.assertNotIn("loadDataWithBaseURL(",java)
        self.assertIn("FrameLayout root = new FrameLayout(this)",java)
        self.assertIn("startupView = new TextView(this)",java)
        self.assertIn("A iniciar a aplicação",java)
        self.assertIn("web.setVisibility(View.INVISIBLE)",java)
        self.assertIn("view.setVisibility(View.VISIBLE)",java)
        self.assertIn("onReceivedHttpError",java)
        self.assertIn("private void showBootFailure(String detail)",java)
        self.assertIn('setTitle("Não foi possível carregar a NOVA")',java)
        self.assertIn('setPositiveButton("Tentar novamente"',java)
        self.assertIn("worker.execute(this::startEngineRuntime)",java)
        self.assertIn("showBootSplash();",java)
        self.assertIn("if (!Python.isStarted())",java)
        self.assertIn("isFinishing() || isDestroyed()",java)
        self.assertNotIn("worker.execute(() -> {\n            try {\n                if (!Python.isStarted())",java)

    def test_android_keyboard_safe_composer_has_one_resizing_authority(self):
        # The OPPO video shows a double white focus box and an unsized field.
        # The Android adapter must supersede both the legacy 90px JS minimum
        # and the CSS field-sizing/content !important collision.
        self.assertEqual(self.ui.count("function resizeComposer()"),1)
        self.assertIn("--nova-visible-height",self.ui)
        self.assertIn("field-sizing:fixed!important",self.ui)
        self.assertIn("t.style.setProperty('height','43px','important')",self.ui)
        self.assertIn("Math.min(146,Math.floor(visibleHeight*.24))",self.ui)
        self.assertIn("window.visualViewport.addEventListener('resize'",self.ui)
        self.assertIn("html[data-nova-theme] #question:focus-visible",self.ui)
        self.assertIn("outline:0!important",self.ui)
        self.assertNotIn("Math.max(90,max)",self.ui)
        self.assertNotIn("t.style.height='auto'",self.ui)
        self.assertIn("function resizeComposer(){const t=$('question');",self.source)

    def test_mismatched_upstream_fails_closed(self):
        altered=self.source.replace(
            "async function refreshFiles(){renderFiles((await get('/api/files')).attachments)}",
            "async function refreshFilesRenamed(){renderFiles((await get('/api/files')).attachments)}",
            1)
        with self.assertRaisesRegex(ValueError,"anchor"):
            adapt(altered)


if __name__=="__main__":
    unittest.main()
