"""Offline regression tests for web provenance and primary-source prioritization."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import nova_investigate as ni
import server as srv


class ResearchProvenanceTests(unittest.TestCase):
    def test_qwen_followup_search_official_domain_and_priority(self):
        searches=[]
        def search(query):
            searches.append(query)
            if len(searches)==1:
                return ([{'title':'Notícia','url':'https://news.example.org/article','snippet':'terceiros'}], 'DDG',None)
            return ([{'title':'Model card Qwen','url':'https://huggingface.co/Qwen/Qwen3.5-4B','snippet':'model card'}], 'DDG',None)
        seen=[]
        def reader(sources,max_articles):
            seen.extend(sources)
            return [{**src, 'read_status':'read','page_excerpt':'texto da página', 'read_at':'2026-11-09T07:00Z'} for src in sources]
        sources,logs=ni.collect('Qwen3.5 lançamento',search,reader)
        self.assertEqual(len(logs),2)
        self.assertIn('site:huggingface.co/Qwen',searches[1])
        self.assertEqual(seen[0]['url'],'https://huggingface.co/Qwen/Qwen3.5-4B')
        self.assertEqual(len(sources),2)

    def test_generic_followup_unchanged(self):
        self.assertIn('documentação oficial',ni.followup_query('história da meteorologia'))
        self.assertFalse(ni.official_candidate('https://blog.example.com/news'))
        self.assertFalse(ni.official_candidate('https://huggingface.co/unrelated/model'))

    def test_new_search_provenance_beats_stale_history(self):
        with tempfile.TemporaryDirectory() as folder:
            before=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(folder);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'none.key'
            try:
                with srv.db() as con:
                    con.execute('INSERT INTO chat(role,content) VALUES(?,?)',('assistant','Eu nunca pesquisei nem posso navegar.'))
                    con.commit()
                sources=[{'title':'Fonte A','url':'https://example.org/a','snippet':'texto web',
                          'read_status':'read','page_excerpt':'texto efetivamente extraído','read_at':'2026-11-09T07:00Z',
                          'published_at':'','read_error':None},
                         {'title':'Fonte B','url':'https://other.example.org/b','snippet':'outro excerto',
                          'read_status':'snippet_only','page_excerpt':''}]
                data={'choices':[{'message':{'content':'O servidor pesquisou hoje.'}}],
                      'usage':{'prompt_tokens':300,'completion_tokens':20,'cost':0.0001}}
                with patch.object(srv.ni,'collect',return_value=(sources,[{'query':'q','count':2,'error':None,'engine':'DDG'}])),\
                     patch.object(srv,'post_remote',return_value=data) as paid:
                    out=srv.generate('Pesquisa Qwen3.5',True,'principal',deep=True)
                payload=paid.call_args.args[0]
                messages=payload['messages']
                self.assertEqual(messages[-2]['role'],'system')
                self.assertIn('pesquisa DuckDuckGo executada AGORA',messages[-2]['content'])
                self.assertIn('1 página(s) com texto extraído',messages[-2]['content'])
                self.assertEqual(messages[-1]['role'],'user')
                self.assertIn('PEDIDO ORIGINAL DO UTILIZADOR',messages[-1]['content'])
                self.assertIn('TEXTO DE PÁGINA EXTRAÍDO PELO SERVIDOR',messages[-1]['content'])
                self.assertNotIn('texto efetivamente extraído',messages[-2]['content'])
                self.assertNotIn('texto efetivamente extraído',messages[0]['content'])
                self.assertEqual(out['pages_read'],1)
                self.assertEqual(out['research_ok'],True)
                self.assertGreater(srv.spend(),0)
            finally:
                srv.DATA,srv.DB_PATH,srv.KEY_FILE=before

    def test_offline_search_failure_still_free(self):
        with tempfile.TemporaryDirectory() as folder:
            before=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(folder);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'none.key'
            try:
                with patch.object(srv.ni,'collect',return_value=([],[{'query':'q','count':0,'error':'DNS','engine':'DDG'}])),\
                     patch.object(srv,'post_remote') as paid:
                    out=srv.generate('Pesquisa o Qwen atual',True,'principal',deep=True)
                paid.assert_not_called()
                self.assertEqual(out['cost_usd'],0)
                self.assertFalse(out['research_ok'])
            finally:
                srv.DATA,srv.DB_PATH,srv.KEY_FILE=before

if __name__=='__main__':unittest.main()
