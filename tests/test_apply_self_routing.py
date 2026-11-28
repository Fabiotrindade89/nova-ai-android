"""Offline tests for the exact-hash, code-only NOVA OPPO patcher."""
import hashlib
import importlib.util
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "apply_self_routing.py"
patcher = None
if TOOL.is_file():
    spec = importlib.util.spec_from_file_location("apply_self_routing", TOOL)
    patcher = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(patcher)


@unittest.skipUnless(patcher is not None, "Developer-only guarded patcher not installed")
class GuardedRuntimePatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.app, self.source_dir = base / "app", base / "source"
        self.app.mkdir()
        self.source_dir.mkdir()
        self.old = b"print('baseline synthetic server')\n"
        self.new = (
            b"def upload_state(): pass\n"
            b"def is_nova_identity_question(): pass\n"
            b"def is_self_capability_question(): pass\n"
            b"SELF_CAPABILITY_CONTEXT='test'\n"
            b"SELF_CAPABILITY_CURRENT_FACTS='test'\n"
            b"def _self_capability_prompt_history(): pass\n"
        )
        self.server = self.app / "server.py"
        self.server.write_bytes(self.old)
        self.source_file = self.source_dir / "server.py"
        self.source_file.write_bytes(self.new)
        data = self.app / "data"
        data.mkdir()
        self.db = data / "nova.sqlite3"
        self.db.write_bytes(b"DO_NOT_CHANGE_PRIVATE_SQLITE")
        self.key = data / "openrouter.key"
        self.key.write_bytes(b"DO_NOT_CHANGE_PRIVATE_KEY")
        self.orig = patch.multiple(
            patcher,
            SOURCE=self.source_file,
            SUPPORTED_BASES={
                hashlib.sha256(self.old).hexdigest(): "PR4 synthetic",
                hashlib.sha256(b"previous synthetic build").hexdigest(): "Previous synthetic",
            },
            CANDIDATE_SHA256=hashlib.sha256(self.new).hexdigest(),
        )
        self.orig.start()
        self.addCleanup(self.orig.stop)

    def test_source_is_exact_sha_and_contains_pr4_contracts(self):
        self.assertEqual(patcher.validate_source(), self.new)
        self.source_file.write_bytes(self.new + b"# extra\n")
        with self.assertRaisesRegex(ValueError, "não corresponde"):
            patcher.validate_source()

    def test_update_and_rollback_preserve_private_data(self):
        with patch.object(patcher, "ensure_stopped") as stopped:
            message = patcher.update(self.server, self.new, 18767)
            self.assertIn("APLICADO", message)
            backups = list((self.app / ".nova-code-backups").glob("server-*.py"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), self.old)
            self.assertEqual(self.server.read_bytes(), self.new)
            self.assertEqual(self.db.read_bytes(), b"DO_NOT_CHANGE_PRIVATE_SQLITE")
            self.assertEqual(self.key.read_bytes(), b"DO_NOT_CHANGE_PRIVATE_KEY")
            result = patcher.rollback(self.server, backups[0].name, 18767)
            self.assertEqual(result, "ROLLBACK OK")
            self.assertEqual(self.server.read_bytes(), self.old)
            self.assertEqual(stopped.call_count, 2)

    def test_previous_candidate_also_supported_with_verified_rollback(self):
        earlier = b"previous synthetic build"
        self.server.write_bytes(earlier)
        with patch.object(patcher, "ensure_stopped"):
            message = patcher.update(self.server, self.new, 18767)
            self.assertIn("APLICADO", message)
            backups = list((self.app / ".nova-code-backups").glob("server-*.py"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), earlier)
            self.assertEqual(patcher.rollback(self.server, backups[0].name, 18767),
                             "ROLLBACK OK")
        self.assertEqual(self.server.read_bytes(), earlier)
        self.assertEqual(self.db.read_bytes(), b"DO_NOT_CHANGE_PRIVATE_SQLITE")

    def test_unknown_server_refused_without_writing(self):
        self.server.write_bytes(b"unknown runtime")
        with patch.object(patcher, "ensure_stopped") as stopped:
            with self.assertRaisesRegex(ValueError, "diferente"):
                patcher.update(self.server, self.new, 18767)
            stopped.assert_not_called()
        self.assertFalse((self.app / ".nova-code-backups").exists())

    def test_rollback_requires_expected_source_and_backup(self):
        with patch.object(patcher, "ensure_stopped"):
            patcher.update(self.server, self.new, 18767)
            with self.assertRaisesRegex(ValueError, "Nome de backup"):
                patcher.rollback(self.server, "../../anything.py", 18767)
            backup = next((self.app / ".nova-code-backups").glob("server-*.py"))
            backup.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "não corresponde"):
                patcher.rollback(self.server, backup.name, 18767)
            self.assertEqual(self.server.read_bytes(), self.new)


if __name__ == "__main__":
    unittest.main()
