"""Synthetic tests: release changes only approved code files, never OPPO data."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "upgrade_oppo_release.py"
updater = None
if TOOL.is_file():
    spec = importlib.util.spec_from_file_location("upgrade_oppo_release", TOOL)
    updater = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(updater)


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


@unittest.skipUnless(updater is not None, "Developer-only updater not shipped to installed runtime")
class OppoReleaseUpdateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.source, self.app = base / "candidate", base / "NOVA_V1_APP"
        self.source.mkdir()
        self.app.mkdir()
        self.old_server = b"print('previous synthetic server')\n"
        self.new_server = b"def launch():\n    return 'release'\n"
        self.old_html = b"<html>previous OPPO</html>\n"
        self.new_html = (
            b"<html>NOVA COMPACT V3 NOVA MONO UI V2 upload_state "
            b"chatDeliveryReceipt showChatDeliveryUnknown NOVA CLEAN CHAT V4 "
            b'id="jumpLatest" provenance-disclosure id="modelAdvisorDrawer" '
            b'id="applyRecommendedModel" id="exportChatBtn" model-compact</html>\n'
        )
        for name, old, new in (
            ("server.py", self.old_server, self.new_server),
            ("index.html", self.old_html, self.new_html),
            ("nova_files.py", b"unchanged module\n", b"unchanged module\n"),
            ("nova_uploads.py", b"same uploader\n", b"same uploader\n"),
        ):
            (self.app / name).write_bytes(old)
            (self.source / name).write_bytes(new)
        (self.app / "data").mkdir()
        self.database = self.app / "data" / "nova.sqlite3"
        self.database.write_bytes(b"PRIVATE_SQLITE_WAL_BYTES_UNTOUCHED")
        self.secret = self.app / "data" / "openrouter_key"
        self.secret.write_bytes(b"SECRET_NOT_TO_BE_READ")
        self.backups = self.app / updater.BACKUP_DIRNAME
        self.mocks = patch.multiple(
            updater,
            SOURCE=self.source,
            EXPECTED_SOURCE={
                "server.py": digest(self.new_server),
                "index.html": digest(self.new_html),
            },
            KNOWN_ORIGINS={
                "server.py": (digest(self.old_server), digest(self.new_server)),
                "index.html": (digest(self.old_html), digest(self.new_html)),
            },
            RUNTIME_MODULES=("nova_files.py", "nova_uploads.py"),
        )
        self.mocks.start()
        self.addCleanup(self.mocks.stop)

    def test_preview_is_read_only_and_no_backup(self):
        old_files = ((self.app / "server.py").read_bytes(),
                     (self.app / "index.html").read_bytes())
        result = updater.inspect(self.app)
        self.assertEqual(result["server.py"], digest(self.old_server))
        self.assertEqual(result["index.html"], digest(self.old_html))
        self.assertFalse(self.backups.exists())
        self.assertEqual(((self.app / "server.py").read_bytes(),
                          (self.app / "index.html").read_bytes()), old_files)

    def test_success_backup_rollback_and_private_data_unchanged(self):
        with patch.object(updater, "stopped") as gate:
            done = updater.install(self.app, 18767)
            self.assertEqual(done["status"], "installed")
            self.assertEqual((self.app / "server.py").read_bytes(), self.new_server)
            self.assertEqual((self.app / "index.html").read_bytes(), self.new_html)
            self.assertEqual((self.app / "nova_uploads.py").read_bytes(), b"same uploader\n")
            self.assertEqual(self.database.read_bytes(), b"PRIVATE_SQLITE_WAL_BYTES_UNTOUCHED")
            self.assertEqual(self.secret.read_bytes(), b"SECRET_NOT_TO_BE_READ")
            backup = self.backups / done["backup"]
            self.assertEqual((backup / "server.py").read_bytes(), self.old_server)
            self.assertEqual((backup / "index.html").read_bytes(), self.old_html)
            self.assertEqual(json.loads((backup / "manifest.json").read_text())["status"], "installed")
            restored = updater.rollback(self.app, done["backup"], 18767)
            self.assertEqual(restored["status"], "rolled_back")
            self.assertEqual((self.app / "server.py").read_bytes(), self.old_server)
            self.assertEqual((self.app / "index.html").read_bytes(), self.old_html)
            self.assertEqual(self.database.read_bytes(), b"PRIVATE_SQLITE_WAL_BYTES_UNTOUCHED")
            self.assertEqual(gate.call_count, 2)

    def test_unknown_html_refused_before_backup(self):
        (self.app / "index.html").write_bytes(b"<html>unknown local modifications</html>")
        with self.assertRaisesRegex(ValueError, "HOLD: index.html"):
            updater.inspect(self.app)
        self.assertEqual((self.app / "server.py").read_bytes(), self.old_server)
        self.assertFalse(self.backups.exists())

    def test_css_only_v3_drift_allowed_with_exact_dom_javascript(self):
        previous = (b'<html><style>/* NOVA MONO UI V2 */\n'
                    b'/* NOVA COMPACT V3 */\nbody{color:white}</style>'
                    b'<body><button id="send">Enviar</button>'
                    b'<script>const uploadState = 1;</script></body></html>\n')
        self.assertNotIn(digest(previous), updater.KNOWN_ORIGINS["index.html"])
        self.assertIsNotNone(updater.v3_layout_digest(previous))
        with patch.object(updater, "KNOWN_V3_LAYOUT_SHA256",
                          updater.v3_layout_digest(previous)):
            self.assertTrue(updater.is_approved_v3_css_only(previous))
            installed = self.app / "index.html"
            installed.write_bytes(previous)
            self.assertEqual(updater.inspect(self.app)["index.html"], digest(previous))
            with patch.object(updater, "stopped"):
                result = updater.install(self.app, 18767)
                self.assertEqual(result["status"], "installed")
                backup = self.backups / result["backup"]
                self.assertEqual((backup / "index.html").read_bytes(), previous)
                self.assertEqual((self.app / "index.html").read_bytes(), self.new_html)
                self.assertEqual(updater.rollback(self.app, result["backup"], 18767)["status"],
                                 "rolled_back")
            self.assertEqual((self.app / "index.html").read_bytes(), previous)
            self.assertEqual(self.database.read_bytes(), b"PRIVATE_SQLITE_WAL_BYTES_UNTOUCHED")
            self.assertEqual(self.secret.read_bytes(), b"SECRET_NOT_TO_BE_READ")

    def test_v3_layout_pin_rejects_javascript_and_dom_changes(self):
        page = (b'<html><style>/* NOVA MONO UI V2 */\n'
                b'/* NOVA COMPACT V3 */body{color:white}</style>'
                b'<body><button id="send">Enviar</button>'
                b'<script>const uploadState = 1;</script></body></html>\n')
        with patch.object(updater, "KNOWN_V3_LAYOUT_SHA256",
                          updater.v3_layout_digest(page)):
            installed = self.app / "index.html"
            for changed in (
                page.replace(b"uploadState = 1", b"uploadState = 2"),
                page.replace(b'id="send"', b'id="send-evil"'),
                page.replace(b">Enviar<", b">Remover<"),
                page.replace(b"/* NOVA COMPACT V3 */", b"/* unknown theme */"),
                page.replace(b"</style>", b"</style></style>"),
            ):
                with self.subTest(change=changed[-60:]):
                    installed.write_bytes(changed)
                    with self.assertRaisesRegex(ValueError, "HOLD: index.html"):
                        updater.inspect(self.app)
                    self.assertFalse(self.backups.exists())
            installed.write_bytes(page.replace(b"white", b"black"))
            self.assertEqual(updater.inspect(self.app)["index.html"],
                             digest(installed.read_bytes()))

    def test_unknown_server_refused_before_backup(self):
        (self.app / "server.py").write_bytes(b"unrecognized version")
        with patch.object(updater, "stopped") as gate:
            with self.assertRaisesRegex(ValueError, "HOLD: server.py"):
                updater.install(self.app, 18767)
            gate.assert_not_called()
        self.assertFalse(self.backups.exists())

    def test_local_module_drift_refused(self):
        (self.app / "nova_uploads.py").write_bytes(b"locally changed")
        with self.assertRaisesRegex(ValueError, "Módulo instalado diferente"):
            updater.inspect(self.app)

    def test_symlinked_code_refused(self):
        path = self.app / "server.py"
        path.unlink()
        path.symlink_to(self.source / "server.py")
        with self.assertRaisesRegex(ValueError, "simbólico"):
            updater.inspect(self.app)

    def test_partial_exception_restores_both_files(self):
        real_write = updater.write_atomic
        fired = [False]

        def controlled_failure(path, blob, mode=0o600):
            if path.name == "index.html" and not fired[0]:
                fired[0] = True
                raise OSError("synthetic interruption on second file")
            return real_write(path, blob, mode)

        with patch.object(updater, "stopped"), patch.object(updater, "write_atomic", side_effect=controlled_failure):
            with self.assertRaisesRegex(OSError, "synthetic interruption"):
                updater.install(self.app, 18767)
        self.assertEqual((self.app / "server.py").read_bytes(), self.old_server)
        self.assertEqual((self.app / "index.html").read_bytes(), self.old_html)
        self.assertEqual(self.database.read_bytes(), b"PRIVATE_SQLITE_WAL_BYTES_UNTOUCHED")
        folders = list(self.backups.glob("update-*"))
        self.assertEqual(len(folders), 1)
        self.assertEqual(json.loads((folders[0] / "manifest.json").read_text())["status"],
                         "failed_reverted")

    def test_partial_crash_manifest_allows_explicit_recovery(self):
        with patch.object(updater, "stopped"):
            done = updater.install(self.app, 18767)
            folder = self.backups / done["backup"]
            manifest = folder / "manifest.json"
            state = json.loads(manifest.read_text())
            state["status"] = "preparing"
            manifest.write_text(json.dumps(state))
            (self.app / "index.html").write_bytes(self.old_html)
            recovered = updater.rollback(self.app, done["backup"], 18767)
        self.assertEqual(recovered["status"], "rolled_back")
        self.assertEqual((self.app / "server.py").read_bytes(), self.old_server)
        self.assertEqual((self.app / "index.html").read_bytes(), self.old_html)

    def test_idempotent_noop_does_not_stop_service(self):
        with patch.object(updater, "stopped"):
            updater.install(self.app, 18767)
        with patch.object(updater, "stopped") as gate:
            self.assertEqual(updater.install(self.app, 18767)["status"], "unchanged")
            gate.assert_not_called()

    def test_rollback_rejects_tampered_backup_and_wrong_name(self):
        with patch.object(updater, "stopped"):
            done = updater.install(self.app, 18767)
        with self.assertRaisesRegex(ValueError, "Identificador"):
            updater.rollback(self.app, "../escape", 18767)
        (self.backups / done["backup"] / "server.py").write_bytes(b"tampered")
        with patch.object(updater, "stopped"):
            with self.assertRaisesRegex(ValueError, "Backup corrompido"):
                updater.rollback(self.app, done["backup"], 18767)
        self.assertEqual((self.app / "server.py").read_bytes(), self.new_server)

    def test_candidate_sha_pinned(self):
        self.assertEqual(updater.candidate()["server.py"], self.new_server)
        (self.source / "server.py").write_bytes(self.new_server + b"# changed\n")
        with self.assertRaisesRegex(ValueError, "Versão de origem não auditada"):
            updater.candidate()


@unittest.skipUnless(updater is not None, "Developer-only release checker not installed")
class PinnedV4CheckoutTests(unittest.TestCase):
    def test_real_source_bytes_match_release_pins(self):
        raw = updater.candidate()
        self.assertEqual(set(raw), {"server.py", "index.html"})
        for name, blob in raw.items():
            self.assertEqual(digest(blob), updater.EXPECTED_SOURCE[name])
        self.assertIn(b"NOVA CLEAN CHAT V4", raw["index.html"])
        self.assertIn(b"def tavily_search(", raw["server.py"])
        self.assertIn(b"'free_auto':", raw["server.py"])


if __name__ == "__main__":
    unittest.main()
