"""Offline Android backup acceptance with disposable SQLite fixtures."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import server

PYTHON = Path(__file__).resolve().parents[1] / "android-prototype/app/src/main/python"
if (PYTHON / "integrated_bootstrap.py").is_file():
    sys.path.insert(0, str(PYTHON))
    import integrated_bootstrap as android
else:
    android = None


@unittest.skipUnless(android is not None, "Android runtime absent in Termux smoke")
class AndroidBackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.data = self.root / "nova_data"
        self.db = self.data / "nova.sqlite3"
        self.enterContext(patch.multiple(server, DATA=self.data, DB_PATH=self.db))
        self.enterContext(patch.multiple(android, _ROOT=self.root, _HTTPD=object()))
        self.enterContext(patch.dict(os.environ, {"OPENROUTER_API_KEY": "synthetic-test-only"}))
        with server.db() as con:
            android.brain.init_db(con)
            con.execute("INSERT INTO chat(role,content) VALUES('user','histórico anterior')")
            con.execute("INSERT INTO memories(content) VALUES('memória anterior')")
            con.execute("INSERT INTO cost(month,model,usd,source) VALUES('2026-11','a',0.1,'test')")
        self.backup = Path(android.backup_database_file())
        self.staging = self.data / "nova_restore_fixture.sqlite3"
        self.staging.write_bytes(self.backup.read_bytes())
        with server.db() as con:
            con.execute("UPDATE chat SET content='histórico atual'")
            con.execute("UPDATE memories SET content='memória atual'")
            con.execute("INSERT INTO cost(month,model,usd,source) VALUES('2026-11','a',0.2,'test')")

    def rows(self):
        with server.db() as con:
            return tuple(con.execute(query).fetchall() for query in (
                "SELECT content FROM chat", "SELECT content FROM memories",
                "SELECT usd FROM cost ORDER BY usd"))

    def test_export_restore_and_undo_preserve_keystore_and_usage(self):
        android.restore_database_file(str(self.staging))
        self.assertEqual(self.rows(), ([("histórico anterior",)], [("memória anterior",)],
                                      [(0.1,), (0.2,)]))
        self.assertEqual(os.environ["OPENROUTER_API_KEY"], "synthetic-test-only")
        self.assertNotIn(b"synthetic-test-only", self.backup.read_bytes())
        android.restore_previous_database()
        self.assertEqual(self.rows(), ([("histórico atual",)], [("memória atual",)],
                                      [(0.1,), (0.2,)]))

    def test_local_history_snapshot_restores_with_trusted_live_trigger(self):
        history = android.local_chat.history
        receipt = history.begin_chat(self.root, "local-turn", "pergunta sintética", "a" * 64)
        history.update_chat(self.root, "local-turn", "resposta local", "finished")
        exported = android.backup_database_file()
        self.staging.write_bytes(Path(exported).read_bytes())
        with server.db() as con:
            con.execute("DELETE FROM chat")
        android.restore_database_file(str(self.staging))
        with server.db() as con:
            self.assertIn("resposta local", con.execute(
                "SELECT content FROM chat WHERE id=?", (receipt["chat_id"],)).fetchone()[0])
            self.assertEqual(con.execute("SELECT status FROM local_turns_v1").fetchone(), ("finished",))
            con.execute("DELETE FROM chat")
            self.assertEqual(con.execute("SELECT COUNT(*) FROM local_turns_v1").fetchone(), (0,))

    def test_invalid_database_is_rejected_without_changing_live_data_or_undo(self):
        before = self.rows()
        self.staging.write_bytes(b"not a database")
        with self.assertRaises(ValueError):
            android.restore_database_file(str(self.staging))
        self.assertEqual(self.rows(), before)
        with self.assertRaises(ValueError):
            android.restore_previous_database()

    def test_trigger_and_unknown_schema_rejected(self):
        before = self.rows()
        for statement in ("CREATE TRIGGER unexpected AFTER INSERT ON chat BEGIN SELECT 1; END",
                          "CREATE TABLE unexpected(id INTEGER)"):
            with self.subTest(statement=statement):
                self.staging.write_bytes(self.backup.read_bytes())
                with closing(sqlite3.connect(self.staging)) as con, con:
                    con.execute(statement)
                with self.assertRaises(ValueError):
                    android.restore_database_file(str(self.staging))
                self.assertEqual(self.rows(), before)

    def test_restore_rejects_malformed_row_after_entering_transaction(self):
        before = self.rows()
        with closing(sqlite3.connect(self.staging)) as con, con:
            con.execute("UPDATE memories SET content=x'00'")
        with self.assertRaises(ValueError):
            android.restore_database_file(str(self.staging))
        self.assertEqual(self.rows(), before)

    def test_backup_rejects_non_web_knowledge_link(self):
        before = self.rows()
        with closing(sqlite3.connect(self.staging)) as con, con:
            con.execute("INSERT INTO knowledge(topic,title,url,snippet,fetched_at) "
                        "VALUES('teste','Local','file:///fixture.txt','texto','2026-11-23')")
        with self.assertRaisesRegex(ValueError, "URL incompatível"):
            android.restore_database_file(str(self.staging))
        self.assertEqual(self.rows(), before)

    def test_rejects_restore_while_loopback_request_is_active(self):
        with patch.object(android, "_ACTIVE_REQUESTS", 1, create=True):
            with self.assertRaisesRegex(ValueError, "pedido"):
                android.restore_database_file(str(self.staging))

    def test_legacy_snapshot_and_repeated_restore(self):
        with closing(sqlite3.connect(self.staging)) as con, con:
            con.execute("DROP TABLE nova_owner_notes")
            con.execute("ALTER TABLE knowledge DROP COLUMN published_at")
            con.execute("INSERT INTO cost(month,model,usd,source) VALUES('2026-11','b',0.3,'test')")
        for _ in range(2):
            android.restore_database_file(str(self.staging))
            self.assertEqual(self.rows()[2], [(0.1,), (0.2,), (0.3,)])
        with server.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM nova_owner_notes").fetchone(), (0,))
