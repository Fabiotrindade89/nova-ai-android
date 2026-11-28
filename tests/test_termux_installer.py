"""Synthetic local installer tests. Never install on the attached OPPO."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import termux_installer as installer
import server


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.target = Path(self.tmp.name) / 'installation'
        self.addCleanup(patch.stopall)
        patch.object(installer, 'ensure_stopped').start()

    def test_dry_run_does_not_create_target(self):
        info = installer.plan(self.target)
        self.assertFalse(info['starts_server'])
        self.assertFalse(self.target.exists())

    def test_install_and_rollback_preserve_data_and_old_code(self):
        (self.target / 'data').mkdir(parents=True)
        old = self.target / 'server.py'
        old.write_bytes((installer.SOURCE/'server.py').read_bytes())
        original_code=old.read_text()
        old.chmod(0o640)
        marker = self.target / 'data/keep.txt'
        marker.write_text('synthetic local data')
        db = self.target / 'data/nova.sqlite3'
        with sqlite3.connect(db) as con:
            con.execute('CREATE TABLE memories(id INTEGER PRIMARY KEY,content TEXT UNIQUE NOT NULL)')
            con.execute('INSERT INTO memories(content) VALUES("before")')
        result = installer.install(self.target)
        self.assertEqual(result['status'], 'installed')
        with sqlite3.connect(db) as con:
            con.execute('INSERT INTO memories(content) VALUES("after")')
        installer.rollback(self.target, result['backup'])
        self.assertEqual(old.read_text(), original_code)
        self.assertEqual(old.stat().st_mode & 0o777, 0o640)
        self.assertEqual(marker.read_text(), 'synthetic local data')
        with sqlite3.connect(db) as con:
            self.assertEqual(con.execute('SELECT content FROM memories').fetchall(), [('before',)])
        post = self.target / '.nova-backups' / result['backup'] / 'post-install.sqlite3'
        with sqlite3.connect(post) as con:
            self.assertEqual(con.execute('SELECT count(*) FROM memories').fetchone()[0], 2)
        self.assertFalse((self.target / 'nova_research.py').exists())

    def test_rollback_refuses_user_edits_before_changing_any_file(self):
        result = installer.install(self.target)
        modified = self.target / 'server.py'
        modified.write_text('# new user change')
        with self.assertRaisesRegex(ValueError, 'alterado'): installer.rollback(self.target, result['backup'])
        self.assertEqual(modified.read_text(), '# new user change')
        self.assertTrue((self.target / 'nova_research.py').exists())

    def test_symlink_targets_refused(self):
        outside = Path(self.tmp.name) / 'outside'
        outside.mkdir()
        self.target.symlink_to(outside)
        with self.assertRaises(ValueError): installer.install(self.target)
        self.assertEqual(list(outside.iterdir()), [])

    def test_source_target_overlap_refused(self):
        for target in (installer.SOURCE, installer.SOURCE / 'child', installer.SOURCE.parent):
            with self.assertRaises(ValueError): installer.plan(target)

    def test_unknown_existing_schema_refused_before_code_changes(self):
        (self.target / 'data').mkdir(parents=True)
        (self.target / 'server.py').write_bytes((installer.SOURCE/'server.py').read_bytes())
        with sqlite3.connect(self.target / 'data/nova.sqlite3') as con:
            con.execute('CREATE TABLE attachments(unknown_layout TEXT)')
        with self.assertRaisesRegex(ValueError, 'incompatível'): installer.install(self.target)
        self.assertEqual((self.target / 'server.py').read_bytes(), (installer.SOURCE/'server.py').read_bytes())
        self.assertFalse((self.target / '.nova-backups').exists())

    def test_modified_sqlite_backup_refused_before_changes(self):
        (self.target/'data').mkdir(parents=True)
        (self.target/'server.py').write_bytes((installer.SOURCE/'server.py').read_bytes())
        with sqlite3.connect(self.target/'data/nova.sqlite3') as con:
            con.execute('CREATE TABLE memories(id INTEGER PRIMARY KEY,content TEXT UNIQUE NOT NULL)')
        result=installer.install(self.target)
        backup=self.target/'.nova-backups'/result['backup']/'nova.sqlite3'
        backup.write_bytes(b'corrupt')
        with self.assertRaisesRegex(ValueError,'SQLite alterado'):
            installer.rollback(self.target,result['backup'])
        self.assertTrue((self.target/'nova_files.py').exists())

    def test_backup_cannot_be_reused_at_another_path(self):
        import shutil
        result=installer.install(self.target)
        other=self.target.parent/'other'
        shutil.copytree(self.target,other)
        with self.assertRaisesRegex(ValueError,'outra instalação'):
            installer.rollback(other,result['backup'])
        self.assertTrue((other/'server.py').exists())

    def test_mid_install_failure_restores_original_code(self):
        self.target.mkdir()
        (self.target / 'server.py').write_bytes((installer.SOURCE/'server.py').read_bytes())
        original_copy = installer.copy_file
        def fail(source, target, mode=0o600):
            if target == self.target / 'index.html':
                raise OSError('synthetic write failure')
            return original_copy(source, target, mode)
        with patch.object(installer, 'copy_file', side_effect=fail):
            with self.assertRaises(OSError): installer.install(self.target)
        self.assertEqual((self.target / 'server.py').read_bytes(), (installer.SOURCE/'server.py').read_bytes())
        self.assertFalse((self.target / 'nova_files.py').exists())
