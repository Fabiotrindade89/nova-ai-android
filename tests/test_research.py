import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class SearchPatchTests(unittest.TestCase):
    def setUp(self):
        # Search tests may generate synthetic chat, cost, or knowledge records.
        # All database and key-file accesses must stay inside a disposable
        # temporary directory, including when tests run individually.
        self.sandbox = tempfile.TemporaryDirectory(prefix='nova-search-test-')
        self.addCleanup(self.sandbox.cleanup)
        root = Path(self.sandbox.name)
        for field, value in (
            ('DATA', root),
            ('DB_PATH', root / 'nova.sqlite3'),
            ('KEY_FILE', root / 'no-real-key'),
        ):
            patcher = patch.object(server, field, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_search_test_data_is_isolated(self):
        self.assertNotEqual(server.DB_PATH, Path(server.__file__).resolve().parent / 'data' / 'nova.sqlite3')
        self.assertEqual(server.DB_PATH.parent, Path(self.sandbox.name))
        with server.db() as con:
            con.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('user', 'synthetic only'))
            con.commit()
        self.assertTrue(server.DB_PATH.is_file())

    def test_search_terms_discard_instructions(self):
        q=server.search_query_for_message('Pesquisa na internet as últimas novidades do modelo Qwen3.5. Indica fontes e datas.')
        self.assertIn('Qwen3.5',q)
        self.assertNotIn('Indica fontes',q)

    def test_lite_html_parser(self):
        html='''<html><a class="result-link" href="https://example.org/story">Artigo real</a><td class="result-snippet">Excerto do artigo</td></html>'''
        p=server.DDGHTML();p.feed(html)
        self.assertEqual(p.results[0]['url'],'https://example.org/story')
        self.assertEqual(p.results[0]['snippet'],'Excerto do artigo')

    def test_search_failure_never_calls_paid_api(self):
        with patch.object(server,'ddg_search',return_value=([],'DuckDuckGo','HTML sem resultados')):
            with patch.object(server,'post_remote') as paid:
                r=server.generate('Novidades Qwen3.5',True,'principal')
                self.assertFalse(r['research_ok'])
                self.assertIn('PESQUISA INDISPONÍVEL',r['answer'])
                self.assertEqual(r['cost_usd'],0)
                paid.assert_not_called()

    def test_found_sources_are_used_in_prompt(self):
        sample=[{'title':'Anúncio oficial','url':'https://www.example.com/qwen','snippet':'Anunciado em fevereiro'}]
        response={'choices':[{'message':{'content':'Resumo [1].'}}],
                  'usage':{'prompt_tokens':150,'completion_tokens':30,'cost':0.0001}}
        with patch.object(server,'ddg_search',return_value=(sample,'DuckDuckGo HTML',None)):
            with patch.object(server,'post_remote',return_value=response) as paid:
                with patch.object(server,'history',return_value=[]), patch.object(server,'memories',return_value=[]):
                    with patch.object(server,'spend',return_value=0), patch.object(server.nr,'read_sources',side_effect=lambda rows,**kw: [dict(r,read_status='snippet_only') for r in rows]):
                        result=server.generate('Notícias Qwen3.5',True,'principal')
                self.assertTrue(result['research_ok'])
                sent=paid.call_args.args[0]
                self.assertIn('https://www.example.com/qwen','\n'.join(m['content'] for m in sent['messages']))
                self.assertIn('DADOS WEB DESTE TURNO','\n'.join(m['content'] for m in sent['messages']))

    def test_diagnostic_is_keyless(self):
        with patch.object(server,'ddg_search',return_value=([{'title':'Title','url':'https://example.com','snippet':'Text'}],'DuckDuckGo HTML',None)):
            with patch.object(server,'post_remote') as paid:
                out=server.search_test()
                self.assertTrue(out['ok'])
                self.assertEqual(out['result_count'],1)
                self.assertEqual(out['cost_usd'],0)
                paid.assert_not_called()

if __name__=='__main__':unittest.main()
