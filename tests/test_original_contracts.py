"""Original OPPO schema, WAL and file preservation using synthetic data only."""
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
import server
import termux_installer as installer

class OriginalContractTests(unittest.TestCase):
    def test_nine_modules_unchanged(self):
        contract=json.loads((installer.SOURCE/'evaluations/baseline_contracts.json').read_text())
        names=[n for n in contract['sha256'] if n.startswith('nova_')]
        self.assertEqual(len(names),9)
        for name in names:
            self.assertEqual(hashlib.sha256((installer.SOURCE/name).read_bytes()).hexdigest(),contract['sha256'][name])

    def test_full_original_schema_wal_install_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'isolated-nova';data=target/'data';data.mkdir(parents=True)
            (target/'server.py').write_bytes((installer.SOURCE/'server.py').read_bytes())
            db=data/'nova.sqlite3'
            with patch.object(server,'DATA',data),patch.object(server,'DB_PATH',db):
                con=server.db()
                con.execute('PRAGMA wal_autocheckpoint=0')
                con.execute("INSERT INTO memories(content) VALUES('synthetic memory')")
                con.execute("INSERT INTO chat(role,content) VALUES('assistant','synthetic answer')")
                con.execute("INSERT INTO knowledge(topic,title,url,snippet,fetched_at) VALUES('Python','Synthetic','https://example.org','synthetic','2026-01-01')")
                server.nf.add_file_raw(con,'synthetic.txt',b'synthetic document')
                proposal=server.nl.create_proposal(con,'synthetic',[{'path':'a.py','content':'x=1'}],'fixture')
                project=server.nl.apply(con,data/'lab/projects',proposal['id'],True)
                server.ql.save_feedback(con,1,-1,'Distingue dados de inferências.',True)
                server.ql.decide_lesson(con,server.ql.lessons(con)[0]['id'],'approve')
                server.trans.record(con,'fixture','answered','stop',0)
                con.commit()
                snapshot='\n'.join(con.iterdump())
                self.assertTrue(Path(str(db)+'-wal').exists())
                with patch.object(installer,'ensure_stopped'):
                    installed=installer.install(target)
                self.assertEqual('\n'.join(con.iterdump()),snapshot)
                con.execute("INSERT INTO memories(content) VALUES('after')");con.commit();con.close()
                code=data/'lab/projects'/project['project_id']/'a.py'
                code.write_text('x=2')
                with patch.object(installer,'ensure_stopped'):
                    self.assertEqual(installer.install(target)['status'],'unchanged')
                    installer.rollback(target,installed['backup'])
                with sqlite3.connect(db) as restored:
                    self.assertEqual('\n'.join(restored.iterdump()),snapshot)
                self.assertEqual(code.read_text(),'x=1')
                backup=target/'.nova-backups'/installed['backup']
                self.assertEqual((backup/'post-install-data/lab/projects'/project['project_id']/'a.py').read_text(),'x=2')
                with sqlite3.connect(backup/'post-install.sqlite3') as post:
                    self.assertEqual(post.execute('SELECT count(*) FROM memories').fetchone()[0],2)

    def test_cross_install_and_symlink_data_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'other';target.mkdir();(target/'server.py').write_text('# another application')
            with self.assertRaisesRegex(ValueError,'cruzada'): installer.plan(target)
            (target/'server.py').write_bytes((installer.SOURCE/'server.py').read_bytes())
            (target/'data').symlink_to(Path(tmp),target_is_directory=True)
            with self.assertRaisesRegex(ValueError,'simbólicos'): installer.plan(target)

    def test_active_port_refused(self):
        class FakeSocket:
            def close(self): pass
        with tempfile.TemporaryDirectory() as tmp,patch.object(installer.socket,'create_connection',return_value=FakeSocket()):
            with self.assertRaisesRegex(ValueError,'ocupada'): installer.ensure_stopped(Path(tmp))
