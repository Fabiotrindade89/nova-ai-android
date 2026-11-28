"""Static UI safeguards. Visual correctness needs a real mobile browser."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / 'index.html').read_text(encoding='utf-8')


class TestStableUiContract(unittest.TestCase):
    def test_single_static_ui_patch(self):
        self.assertEqual(PAGE.count('NOVA MONO UI V2'), 1)
        self.assertEqual(PAGE.count('<style>'), 1)
        self.assertEqual(PAGE.count('</style>'), 1)

    def test_monochrome_button_shapes_and_palette(self):
        patch = PAGE.split('/* NOVA MONO UI V2', 1)[1].split('</style>', 1)[0]
        self.assertIn('--bg:#101012', patch)
        self.assertIn('--accent:#f3f3f4', patch)
        self.assertIn('#send{width:44px;height:44px', patch)
        self.assertIn('#toolsToggle{width:43px;height:43px', patch)
        self.assertIn('.navpanel .nav-action{display:flex', patch)
        self.assertNotIn('#a4ead0', patch)
        self.assertNotIn('#71c8aa', patch)

    def test_compact_composer_and_optional_diagnostics(self):
        self.assertIn('NOVA COMPACT V3', PAGE)
        self.assertIn('id="question" rows="1"', PAGE)
        self.assertIn('field-sizing:content', PAGE)
        self.assertIn('<details class="tool-tests">', PAGE)
        self.assertIn('Pesquisa na Web', PAGE)
        self.assertIn('Pesquisa aprofundada', PAGE)
        self.assertIn('Anexar ficheiro', PAGE)
        self.assertIn('selected>DeepSeek Flash</option>', PAGE)
        self.assertIn('class="tool-tests"', PAGE)

    def test_file_names_use_text_not_html(self):
        self.assertIn("name.textContent=f.filename+' · '+f.chars+' caracteres'", PAGE)
        self.assertIn('parent.replaceChildren()', PAGE)

    def test_long_names_have_breaking_layout(self):
        selector = re.search(
            r'#filesList\s+\.entry>\.row>label\s+span\{([^}]*)\}',
            PAGE,
        )
        self.assertIsNotNone(selector)
        rule = selector.group(1)
        self.assertIn('overflow-wrap:anywhere', rule)
        self.assertIn('word-break:break-word', rule)
        self.assertIn('grid-template-columns:minmax(0,1fr)', PAGE)

    def test_mobile_and_accessibility_behaviour(self):
        self.assertIn('@media(max-width:480px)', PAGE)
        self.assertIn('@media(max-width:365px)', PAGE)
        self.assertIn('@media(prefers-reduced-motion:reduce)', PAGE)
        self.assertIn('button:focus-visible', PAGE)
        self.assertIn('aria-label="Enviar mensagem"', PAGE)


if __name__ == '__main__':
    unittest.main()
