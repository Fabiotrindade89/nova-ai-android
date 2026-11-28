"""Protect the real NOVA SQLite database during all offline regressions."""
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from evaluations.run_tests import offline_guard, _sqlite_disposable_path


class OfflineSQLiteGuardTests(unittest.TestCase):
    def test_memory_is_allowed(self):
        self.assertTrue(_sqlite_disposable_path(':memory:'))
        offline_guard('sqlite3.connect', (':memory:',))

    def test_disposable_sqlite_works(self):
        with tempfile.TemporaryDirectory(prefix='nova-guard-') as folder:
            path = Path(folder) / 'fixture.sqlite3'
            self.assertTrue(_sqlite_disposable_path(path))
            offline_guard('sqlite3.connect', (str(path),))
            offline_guard('sqlite3.connect', (path.as_uri() + '?mode=ro',))
            with sqlite3.connect(path) as con:
                con.execute('CREATE TABLE evidence(value TEXT)')
                con.execute('INSERT INTO evidence(value) VALUES(?)', ('synthetic',))
                self.assertEqual(con.execute('SELECT value FROM evidence').fetchone(), ('synthetic',))

    def test_installation_and_checkout_database_are_blocked(self):
        root = Path(__file__).resolve().parents[1]
        for path in (root / 'data' / 'nova.sqlite3',
                     Path.home() / 'NOVA_OPPO_AI_v0_3' / 'data' / 'nova.sqlite3',
                     Path.home() / 'nova-v1-rc-test' / 'data' / 'nova.sqlite3'):
            with self.subTest(path=str(path)):
                self.assertFalse(_sqlite_disposable_path(path))
                with self.assertRaisesRegex(OSError, 'SQLite access outside'):
                    offline_guard('sqlite3.connect', (str(path),))

    def test_symlinked_installation_data_is_blocked_in_disposable_area(self):
        with tempfile.TemporaryDirectory(prefix='nova-guard-symlink-') as tmp:
            base = Path(tmp)
            checkout = base / 'synthetic-checkout'
            checkout.mkdir()
            destination = base / 'other-data'
            destination.mkdir()
            (checkout / 'data').symlink_to(destination, target_is_directory=True)
            operational = checkout / 'data' / 'nova.sqlite3'
            for name in (operational, operational.as_uri() + '?mode=ro',
                         destination / 'nova.sqlite3'):
                with self.subTest(path=str(name)):
                    self.assertFalse(_sqlite_disposable_path(name, suite_root=checkout))
            ordinary = base / 'fixture.sqlite3'
            self.assertTrue(_sqlite_disposable_path(ordinary, suite_root=checkout))

    def test_tmpdir_inside_checkout_allows_only_dedicated_fixtures(self):
        with tempfile.TemporaryDirectory(prefix='nova-guard-inside-') as tmp:
            checkout = Path(tmp) / 'synthetic-installation'
            sandbox = checkout / 'fixtures-tmp' / 'evaluation-workspace'
            sandbox.mkdir(parents=True)
            with patch.dict(os.environ, {'NOVA_EVAL_TMP_ROOT': str(sandbox)}):
                fixture = sandbox / 'sample.sqlite3'
                self.assertTrue(_sqlite_disposable_path(fixture, suite_root=checkout))
                for forbidden in (checkout / 'data/nova.sqlite3',
                                  checkout / 'fixtures-tmp' / 'other.sqlite3'):
                    self.assertFalse(_sqlite_disposable_path(forbidden, suite_root=checkout))

    def test_sqlite_uri_is_not_allowlisted(self):
        for raw in ('file:real.sqlite3', 'file::memory:?cache=shared', '', '../data/nova.sqlite3',
                    (Path.home() / 'NOVA_OPPO_AI_v0_3/data/nova.sqlite3').as_uri() + '?mode=ro'):
            with self.subTest(uri=raw):
                self.assertFalse(_sqlite_disposable_path(raw))
                with self.assertRaisesRegex(OSError, 'SQLite access outside'):
                    offline_guard('sqlite3.connect', (raw,))


if __name__ == '__main__':
    unittest.main()
