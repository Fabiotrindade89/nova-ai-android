"""Demonstrated audit regressions: dates, malformed URLs, billing and uploads."""
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import server
import nova_uploads as uploads


class ReliabilityTests(unittest.TestCase):
    def test_news_request_stops_when_search_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'DATA', Path(tmp)), patch.object(server, 'DB_PATH', Path(tmp)/'test.sqlite3'):
            with patch.object(server, 'ddg_search', return_value=([], 'fixture', 'unavailable')), patch.object(server, 'post_remote') as remote:
                self.assertFalse(server.generate('Novidades Qwen', True, 'principal')['research_ok'])
                remote.assert_not_called()

    def test_query_removes_plural_news_prefix(self):
        self.assertEqual(server.search_query_for_message('Pesquisa as últimas novidades do Qwen'), 'Qwen')

    def test_greeting_does_not_research_or_retrieve_stale_notes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'DATA', Path(tmp)), patch.object(server, 'DB_PATH', Path(tmp) / 'test.sqlite3'):
            with server.db() as con:
                con.execute('INSERT INTO knowledge(topic,title,url,snippet,fetched_at) VALUES(?,?,?,?,?)',
                            ('Ola', 'Irrelevante OLA', 'https://example.org/ola', 'Resultados antigos', server.utc_iso()))
                con.commit()
            with patch.dict(server.os.environ, {'NOVA_OFFLINE': '1'}), patch.object(server, 'ddg_search') as search, patch.object(server, 'knowledge_relevant') as notes:
                with self.assertRaisesRegex(ValueError, 'offline'):
                    server.generate('Olá!', True, 'principal')
                search.assert_not_called()
                notes.assert_not_called()
            with server.db() as con:
                self.assertEqual(con.execute('SELECT count(*) FROM knowledge').fetchone()[0], 1)

    def test_explicit_web_request_still_researches(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server, 'DATA', Path(tmp)), patch.object(server, 'DB_PATH', Path(tmp) / 'test.sqlite3'):
            with patch.object(server, 'ddg_search', return_value=([], 'fixture', 'unavailable')) as search, patch.object(server, 'post_remote') as paid:
                response = server.generate('Pesquisa novidades sobre o termo Ola', True, 'principal', deep=False)
                search.assert_called_once()
                self.assertFalse(response['research_ok'])
                paid.assert_not_called()

    def test_greeting_classifier_is_strict(self):
        for greeting in ('Ola', 'Olá!', 'bom dia', 'Boa tarde.', 'oi', 'Hello'):
            self.assertTrue(server.is_simple_greeting(greeting), greeting)
        for request in ('Olá, pesquisa os dados', 'Ola procura noticias', 'Bom dia, que horas são?', 'Pesquisa olá'):
            self.assertFalse(server.is_simple_greeting(request), request)

    def test_code_lab_path_is_installation_relative(self):
        html = (Path(server.__file__).parent / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn('~/NOVA_OPPO_AI_v0_3/data/lab/projects/', html)
        self.assertIn('data/lab/projects/', html)

    def test_launcher_uses_selected_port(self):
        text=(Path(server.__file__).parent/'iniciar.sh').read_text()
        self.assertIn('NOVA_PORT', text)
        self.assertNotIn('127.0.0.1:8765', text)

    def test_malformed_sources_do_not_break_search(self):
        self.assertEqual(server.clean_sources([None, {'url': 'https://['}, {'url': 'https://example.com:bad'}, {'url': 'https://example.com/\nBAD'}]), [])

    def test_boolean_usage_tokens_are_not_treated_as_one(self):
        self.assertEqual(server._nonnegative_int(True, 100), 100)

    def test_expired_upload_is_cancelled_without_recursion(self):
        with tempfile.TemporaryDirectory() as tmp:
            uid = uploads.start(tmp, 'synthetic.txt', 10)['upload_id']
            uploads._ACTIVE[uid]['created'] -= uploads.EXPIRE_SECONDS + 1
            uploads._cleanup()
            with self.assertRaisesRegex(ValueError, 'expirado'): uploads._state(uid)
            self.assertNotIn(uid, uploads._ACTIVE)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_naive_legacy_learning_dates_are_handled(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(server, 'DATA', Path(tmp)), patch.object(server, 'DB_PATH', Path(tmp) / 'test.sqlite3'):
                server.add_topic('Python synthetic')
                with server.db() as con:
                    con.execute('UPDATE learning_topics SET last_run=?', (datetime.now(timezone.utc).replace(tzinfo=None).isoformat(),))
                    con.commit()
                with patch.object(server, 'ddg_search') as search:
                    self.assertEqual(server.learn_cycle()['updated'], [])
                    search.assert_not_called()

    def test_offline_mode_blocks_provider_before_reading_key(self):
        with patch.dict(server.os.environ, {'NOVA_OFFLINE': '1'}), patch.object(server, 'key') as key:
            with self.assertRaisesRegex(ValueError, 'offline'): server.post_remote({})
            key.assert_not_called()
