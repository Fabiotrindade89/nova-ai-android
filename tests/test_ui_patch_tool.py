"""Offline regression tests for isolated monochrome UI deployment."""
from pathlib import Path
import importlib.util
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
# The release installs runtime files and tests, but intentionally does not
# install developer-only deployment helpers. Run these tests in source checkout;
# do not fail the installed smoke test due to the absent optional helper.
TOOL = ROOT / "tools" / "apply_mono_ui.py"
mod = None
if TOOL.is_file():
    spec = importlib.util.spec_from_file_location("apply_mono_ui", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)


@unittest.skipUnless(mod is not None, "Developer UI updater not shipped in installed runtime")
class MonoUiPatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "index.html").read_text(encoding="utf-8")
        a = cls.source.index(mod.NEW_MARK)
        b = cls.source.index("</style>", a)
        cls.legacy = cls.source[:a] + (
            "/* NOVA STABLE UI POLISH — synthetic old style. */\n"
            ":root{--accent:green}\n"
        ) + cls.source[b:]
        # Exercise migration from the previous OPPO markup, not just re-applying
        # the new style to an already-upgraded DOM.
        for before, after in mod.UI_UPGRADES:
            if cls.legacy.count(after) != 1:
                raise AssertionError("Invalid synthetic fixture")
            cls.legacy = cls.legacy.replace(after, before, 1)

    def test_replaces_old_css_and_preserves_all_markup_js(self):
        actual = mod.create_candidate(self.legacy, self.source)
        self.assertNotIn(mod.OLD_MARK, actual)
        self.assertIn(mod.NEW_MARK, actual)
        self.assertIn("Tabler Icons SVG masks", actual)
        self.assertEqual(
            actual[actual.index("</style>"):],
            self.source[self.source.index("</style>"):],
        )
        self.assertEqual(
            actual[actual.index("<script>"):],
            self.legacy[self.legacy.index("<script>"):],
        )
        self.assertIn('rows="1" placeholder="Pergunta', actual)
        self.assertIn('<details class="tool-tests">', actual)

    def test_idempotent_and_unknown_refused(self):
        actual = mod.create_candidate(self.legacy, self.source)
        self.assertEqual(mod.create_candidate(actual, self.source), actual)
        unknown = self.legacy.replace(mod.OLD_MARK, "/* UNKNOWN UI")
        with self.assertRaisesRegex(ValueError, "desconhecido"):
            mod.create_candidate(unknown, self.source)

    def test_mismatched_interface_control_refused(self):
        invalid = self.legacy.replace('id="send"', 'id="send-elsewhere"')
        with self.assertRaisesRegex(ValueError, "não reconhecidos"):
            mod.create_candidate(invalid, self.source)

    def test_backup_and_only_index_changed(self):
        with tempfile.TemporaryDirectory() as temp:
            app = Path(temp)
            target = app / "index.html"
            target.write_text(self.legacy, encoding="utf-8")
            data = app / "data"
            data.mkdir()
            database = data / "nova.sqlite3"
            database.write_bytes(b"synthetic marker; no database opened")
            old = target.read_bytes()
            new = mod.create_candidate(self.legacy, self.source).encode("utf-8")
            backup = mod.apply(mod.safe_target(app), old, new)
            self.assertEqual(backup.read_bytes(), old)
            self.assertEqual(target.read_bytes(), new)
            self.assertEqual(database.read_bytes(), b"synthetic marker; no database opened")


if __name__ == "__main__":
    unittest.main()
