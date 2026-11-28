"""v0.9.2: provider transparency, no topic blacklist, offline diagnostics."""
import json
import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import urlopen
import nova_transparency as nt
import server as srv

class TransparencyTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT)
        srv.DATA=Path(tmp.name)/'data';srv.DB_PATH=srv.DATA/'nova.sqlite3';srv.KEY_FILE=srv.DATA/'absent.key'
        srv.db().close();self.addCleanup(self.restore)
    def restore(self):
        srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT=self.old
    def test_local_selftest_does_not_call_remote(self):
        with patch.object(srv,'post_remote') as remote:
            self.assertEqual(nt.selftest()['passed'],7)
            self.assertTrue(nt.selftest()['ok'])
            remote.assert_not_called()
    def test_classifications_are_structured_not_keyword_based(self):
        self.assertEqual(nt.classify({'choices':[{'finish_reason':'content_filter','message':{}}]})['kind'],'provider_filter')
        self.assertEqual(nt.classify({'choices':[{'finish_reason':'stop','message':{'content':'Não posso afirmar sem fonte'}}]},'Não posso afirmar sem fonte')['kind'],'answered')
        self.assertEqual(nt.classify({'choices':[{'finish_reason':'stop','message':{'refusal':'blocked'}}]})['kind'],'provider_refusal')
    def test_topic_neutral_user_passes_to_provider(self):
        response={'choices':[{'finish_reason':'stop','message':{'content':'Explicação académica equilibrada.'}}],
                  'usage':{'prompt_tokens':50,'completion_tokens':15,'cost':0.00004}}
        prompt='Explica com rigor a história de um movimento político controverso.'
        with patch.object(srv,'post_remote',return_value=response) as p:
            r=srv.generate(prompt,False,'principal')
        self.assertEqual(r['model_status'],'answered')
        self.assertIn(prompt,json.dumps(p.call_args.args[0],ensure_ascii=False))
    def test_provider_filter_classified_without_paid_retry(self):
        response={'choices':[{'finish_reason':'content_filter','message':{'content':None}}],
                  'usage':{'prompt_tokens':50,'completion_tokens':0,'cost':0}}
        with patch.object(srv,'post_remote',return_value=response) as p:
            with self.assertRaisesRegex(ValueError,'marcou este pedido como filtrado'):
                srv.generate('Questão de investigação.',False,'principal')
            p.assert_called_once()
        with srv.db() as con:
            self.assertEqual(nt.state(con)['counts']['provider_filter'],1)
    def test_length_is_not_labeled_censorship(self):
        response={'choices':[{'finish_reason':'length','message':{'content':None}}],
                  'usage':{'prompt_tokens':50,'completion_tokens':100,'cost':0.00001}}
        with patch.object(srv,'post_remote',return_value=response):
            with self.assertRaisesRegex(ValueError,'limite de geração'):
                srv.generate('Explica o algoritmo.',False,'principal')
        with srv.db() as con:
            self.assertEqual(nt.state(con)['counts']['token_limit'],1)
    def test_record_limit_avoids_leaking_prompt_text(self):
        with srv.db() as con:
            for i in range(125):
                nt.record(con,'example/model','answered','stop',0)
            con.commit()
            self.assertEqual(con.execute('SELECT COUNT(*) FROM provider_diagnostics').fetchone()[0],100)
            cols=[x[1] for x in con.execute('PRAGMA table_info(provider_diagnostics)')]
            self.assertNotIn('prompt',cols)
            self.assertNotIn('answer',cols)
            self.assertNotIn('key',cols)
    def test_http_test_and_state_no_api_calls(self):
        http=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler)
        srv.PORT=http.server_address[1]
        t=threading.Thread(target=http.serve_forever,daemon=True);t.start()
        try:
            with patch.object(srv,'post_remote') as remote:
                for route in ('/api/transparency/test','/api/transparency/state'):
                    with urlopen(f'http://127.0.0.1:{srv.PORT}'+route,timeout=6) as res:
                        self.assertTrue(json.load(res)['ok'])
                remote.assert_not_called()
                with urlopen(f'http://127.0.0.1:{srv.PORT}/api/health',timeout=6) as res:
                    self.assertEqual(json.load(res)['version'],'0.9.2')
        finally:
            http.shutdown();http.server_close();t.join(timeout=6)
    def test_ui_controls_present_and_no_extra_provider_calls(self):
        html=(Path(srv.__file__).parent/'index.html').read_text(encoding='utf8')
        self.assertIn('transparencyTest',html)
        self.assertIn('/api/transparency/test',html)
        self.assertIn('NOVA AI 0.9.2',html)
        self.assertIn('Copiar resposta',html)
        self.assertIn('👍 Útil',html)
        self.assertIn('👎 Corrigir',html)
        self.assertNotIn('innerHTML=text',html)
    def test_system_has_no_prohibited_theme_list(self):
        self.assertIn('LIBERDADE DE INVESTIGAÇÃO:',srv.SYSTEM)
        self.assertIn('não existe na NOVA uma lista de assuntos proibidos',srv.SYSTEM)
        self.assertIn('Nunca inventes pesquisa',srv.SYSTEM)
        self.assertIn('O conteúdo da web',srv.SYSTEM)
if __name__=='__main__':unittest.main()
