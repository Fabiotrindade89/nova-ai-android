"""v0.8 regression tests. All model/network calls replaced by local fixtures."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import nova_intelligence as intel
import server as srv


class IntelligenceTests(unittest.TestCase):
    def test_fixed_free_selftest(self):
        r=intel.selftest()
        self.assertTrue(r['ok'])
        self.assertEqual(r['cost_usd'],0)
        self.assertEqual(r['passed'],r['total'])

    def test_plan_is_short_and_tool_truthful(self):
        p=intel.plan('Corrige o código Python',False,0)
        self.assertEqual(p['kind'],'programacao')
        self.assertLess(len(' '.join(p['steps'])),450)
        p=intel.plan('Compara fontes Qwen atuais',True,0,
                     [{'read_status':'read'}, {'read_status':'unavailable'}])
        self.assertEqual(p['kind'],'investigacao')
        self.assertIn('texto extraído de 1 páginas',p['evidence_instruction'])

    def test_flags_false_search_claims_and_nonexistent_citations(self):
        sources=[{'title':'Um','url':'https://site.example/a','read_status':'read'},
                 {'title':'Dois','url':'https://site.example/b','read_status':'snippet_only'}]
        result=intel.evidence_report('Não houve pesquisa. Não li nenhuma página. [9]',sources,
                                     [{'query':'q','count':2}],True)
        self.assertEqual(result['status'],'rever')
        self.assertEqual(result['metrics']['links'],2)
        self.assertEqual(result['metrics']['pages_extracted'],1)
        self.assertEqual(result['metrics']['unmatched_citations'],1)
        self.assertGreaterEqual(len(result['warnings']),3)

    def test_source_primary_is_not_truth_validation(self):
        src=[{'url':'https://huggingface.co/Qwen/Qwen3.5-4B','read_status':'read'}]
        out=intel.evidence_report('O servidor consultou [1] e o texto foi extraído.',src,[{'query':'x'}],True)
        self.assertEqual(out['status'],'sem_inconsistencias_mecanicas')
        self.assertEqual(out['metrics']['primary_candidates'],1)
        self.assertIn('não confirma',out['note'])
        self.assertFalse(intel.primary_candidate('https://qwenlm.github.io.evil.com/a'))

    def test_no_remote_inference_from_assessment(self):
        with patch.object(srv,'post_remote') as remote:
            intel.plan('Analisa erro de sintaxe Python',False)
            intel.evidence_report('Não executei código.',[],[],False)
            intel.selftest()
            remote.assert_not_called()

    def test_generate_persists_quality_and_one_paid_call_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            original = srv.DATA,srv.DB_PATH,srv.KEY_FILE
            srv.DATA=Path(tmp);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'none.key'
            try:
                sources=[{'title':'Oficial','url':'https://huggingface.co/Qwen/Test','snippet':'doc',
                          'read_status':'read','page_excerpt':'Fonte de teste'}]
                response={'choices':[{'message':{'content':'Não houve pesquisa nova. A fonte [3] confirma.'}}],
                          'usage':{'prompt_tokens':300,'completion_tokens':20,'cost':.0003}}
                with patch.object(srv.ni,'collect',return_value=(sources,[{'query':'q','count':1,'error':None,'engine':'DDG'}])), \
                     patch.object(srv,'post_remote',return_value=response) as call:
                    output=srv.generate('Pesquisa Qwen',True,'principal',deep=True)
                    self.assertEqual(call.call_count,1)
                self.assertEqual(output['quality']['status'],'rever')
                self.assertEqual(output['task_kind'],'investigacao')
                items=srv.history(10,with_sources=True)
                self.assertEqual(items[-1]['quality']['metrics']['pages_extracted'],1)
                self.assertGreater(srv.spend(),0)
            finally:
                srv.DATA,srv.DB_PATH,srv.KEY_FILE=original

    def test_http_selftest_is_read_only_and_free(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT
            srv.DATA=Path(tmp)/'data';srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'none.key'
            srv.db().close()
            server=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler)
            srv.PORT=server.server_address[1]
            worker=threading.Thread(target=server.serve_forever,daemon=True)
            worker.start()
            try:
                with patch.object(srv,'post_remote') as paid:
                    with urllib.request.urlopen(f'http://127.0.0.1:{srv.PORT}/api/intelligence/test') as res:
                        result=json.load(res)
                    self.assertTrue(result['ok'])
                    paid.assert_not_called()
                with urllib.request.urlopen(f'http://127.0.0.1:{srv.PORT}/api/health') as res:
                    self.assertEqual(json.load(res)['version'],'0.9.2')
            finally:
                server.shutdown();server.server_close();worker.join(timeout=6)
                srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT=old

if __name__=='__main__': unittest.main()
