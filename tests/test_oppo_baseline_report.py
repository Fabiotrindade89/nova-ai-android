"""Synthetic, offline tests of the OPPO read-only baseline reporter."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "oppo_baseline_report.py"
reporter = None
if TOOL.is_file():
    spec = importlib.util.spec_from_file_location("oppo_baseline_report", TOOL)
    reporter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reporter)


@unittest.skipUnless(reporter is not None, "Developer-only OPPO collector not installed")
class BaselineProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.src, self.app = root / "source", root / "app"
        self.src.mkdir()
        self.app.mkdir()
        for name in reporter.TRACKED:
            code = (b'<style></style><script>const test = 1;</script>'
                    if name == "index.html" else b"synthetic code fixture")
            (self.src / name).write_bytes(code)
            (self.app / name).write_bytes(code)
        (self.app / "data").mkdir()
        (self.app / "data/openrouter.key").write_text("NEVER_INCLUDE_THIS_TOKEN")
        (self.app / "data/nova.sqlite3").write_text("NEVER_INCLUDE_DATABASE_TEXT")

    def test_match_without_reading_sensitive_data(self):
        result = reporter.report(self.src, self.app)
        text = json.dumps(result, ensure_ascii=False)
        self.assertTrue(result["ready_to_claim_exact_git_baseline"])
        self.assertTrue(result["nine_modules_present"])
        self.assertTrue(result["database_present"])
        self.assertTrue(result["ui"]["javascript_matches_candidate"])
        self.assertNotIn("NEVER_INCLUDE", text)
        self.assertNotIn("openrouter.key", text)

    def test_detect_different_server_without_rewriting(self):
        path = self.app / "server.py"
        path.write_text("different synthetic server")
        result = reporter.report(self.src, self.app)
        self.assertFalse(result["server_matches_candidate"])
        self.assertFalse(result["ready_to_claim_exact_git_baseline"])
        self.assertEqual(path.read_text(), "different synthetic server")

    def test_symlinked_tracked_code_refused(self):
        path = self.app / "server.py"
        path.unlink()
        path.symlink_to(self.src / "server.py")
        with self.assertRaisesRegex(ValueError, "simbólico"):
            reporter.report(self.src, self.app)

    def test_cannot_self_compare(self):
        with self.assertRaisesRegex(ValueError, "não podem ser iguais"):
            reporter.report(self.app, self.app)


if __name__ == "__main__":
    unittest.main()
