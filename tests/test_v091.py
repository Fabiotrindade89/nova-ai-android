"""NOVA 0.9.1: local UI and style regressions (no provider calls)."""
from pathlib import Path
import unittest
import server

ROOT=Path(server.__file__).resolve().parent

class ChatPolishTests(unittest.TestCase):
    def test_release_version_and_style(self):
        self.assertIn('ESTILO DE RESPOSTA:',server.SYSTEM)
        self.assertIn('fluidez e naturalidade',server.SYSTEM)
        self.assertIn('0.9.2',(ROOT/'index.html').read_text(encoding='utf-8'))

    def test_safe_markdown_rendering_is_text_node_based(self):
        text=(ROOT/'index.html').read_text(encoding='utf-8')
        self.assertIn('function novaMarkdown(input)',text)
        self.assertIn('document.createTextNode(',text)
        self.assertIn("['http:','https:'].includes(parsed.protocol)",text)
        self.assertNotIn('body.innerHTML=text',text)
        self.assertNotIn('body.innerHTML = text',text)

    def test_feedback_buttons_render_for_saved_history(self):
        text=(ROOT/'index.html').read_text(encoding='utf-8')
        self.assertIn('const savedId=Number(chatId)',text)
        self.assertIn('chat_id:savedId',text)
        self.assertIn('👍 Útil',text)
        self.assertIn('👎 Corrigir',text)
        self.assertIn('Copiar resposta',text)

    def test_table_and_fenced_code_support(self):
        text=(ROOT/'index.html').read_text(encoding='utf-8')
        self.assertIn("document.createElement('table')",text)
        self.assertIn("document.createElement('pre')",text)
        self.assertIn('md-table-scroll',text)

    def test_no_paid_selfcheck_added(self):
        text=(ROOT/'index.html').read_text(encoding='utf-8')
        self.assertNotIn('/api/quality/feedback?paid=true',text)
        self.assertIn('data/lab/projects/',text)

if __name__=='__main__':unittest.main()
