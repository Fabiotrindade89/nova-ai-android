"""Research quality V4.4: relevance, domain coverage and grounded provenance.

No paid calls, real HTTP, schema changes, or access to operational user files.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import server as nova


class SourceChoiceTests(unittest.TestCase):
    def test_relevant_official_candidate_first_diverse_domains_next(self):
        results=[
            {'title':'Marketing irrelevante','url':'https://blog.example.org/a','snippet':'outro tema'},
            {'title':'Qwen3.5 blog A','url':'https://blog.example.org/b','snippet':'Qwen3.5 lançamento'},
            {'title':'Qwen3.5 model card','url':'https://huggingface.co/Qwen/Qwen3.5','snippet':'Qwen3.5 lançamento oficial'},
            {'title':'Qwen3.5 análise','url':'https://independent.example.net/c','snippet':'Qwen3.5 lançamento'}]
        chosen=nova.source_selection('Qwen3.5 lançamento',results)
        self.assertEqual(len(chosen),4)
        self.assertEqual(chosen[0]['url'],results[2]['url'])
        self.assertEqual({x['url'] for x in chosen},{x['url'] for x in results})
        # The first three records are distinct domains; all links are retained.
        from urllib.parse import urlsplit
        self.assertEqual(len({urlsplit(x['url']).hostname for x in chosen[:3]}),3)

    def test_primary_path_is_candidate_not_fact_check(self):
        found=[{'title':'Qwen3.5','url':'https://huggingface.co/Qwen/Qwen3.5',
                'snippet':'Qwen3.5 data','read_status':'snippet_only'},
               {'title':'Report','url':'https://example.org/2026',
                'snippet':'Qwen3.5 lançamento','read_status':'read_partial'}]
        audit=nova.source_evidence_summary(found)
        self.assertEqual(audit['results'],2)
        self.assertEqual(audit['possible_primary_sources'],1)
        self.assertEqual(audit['pages_partial'],1)
        self.assertEqual(audit['snippet_only'],1)
        self.assertEqual(audit['distinct_domains'],2)
        self.assertFalse(audit['claims_verified_independently'])

    def test_deep_research_keeps_two_queries_one_reader_one_paid_call(self):
        samples=[
            {'title':'opinião','url':'https://blog.example.org/1','snippet':'Qwen3.5'},
            {'title':'official model card','url':'https://huggingface.co/Qwen/Qwen3.5','snippet':'Qwen3.5 lançamento'},
            {'title':'news','url':'https://other.example.org/news','snippet':'Qwen3.5 anúncio'}]
        seen=[]
        def reader(sources,max_articles):
            seen.extend(sources)
            return [dict(src,read_status='snippet_only') for src in sources]
        response={'choices':[{'message':{'content':'Qwen3.5 foi anunciado, segundo os resultados obtidos.'}}],
                  'usage':{'prompt_tokens':500,'completion_tokens':40,'cost':0.0002}}
        with TemporaryDirectory() as folder:
            with (patch.object(nova,'DATA',Path(folder)),
                  patch.object(nova,'DB_PATH',Path(folder)/'synthetic.sqlite'),
                  patch.object(nova,'web_search',return_value=(samples,'Tavily API',None)) as search,
                  patch.object(nova.nr,'read_sources',side_effect=reader) as reads,
                  patch.object(nova,'post_remote',return_value=response) as paid):
                result=nova.generate('Pesquisa Qwen3.5 lançamento',True,'principal',deep=True)
                messages=paid.call_args.args[0]['messages']
        self.assertEqual(search.call_count,2)
        reads.assert_called_once()
        paid.assert_called_once()
        self.assertEqual(seen[0]['url'],'https://huggingface.co/Qwen/Qwen3.5')
        self.assertEqual(result['source_evidence']['results'],3)
        self.assertEqual(result['source_evidence']['pages_read'],0)
        self.assertFalse(result['source_evidence']['claims_verified_independently'])
        self.assertIn('pesquisa Tavily API executada AGORA',messages[-2]['content'])
        self.assertIn('EXCERTO DO MOTOR DE PESQUISA',messages[-1]['content'])

    def test_selection_has_no_side_effects(self):
        results=[{'title':'sample','url':'https://example.org/a','snippet':'short'}]
        before=[dict(x) for x in results]
        with (patch.object(nova,'post_remote') as paid,
              patch.object(nova,'web_search') as search,
              patch.object(nova.nr,'read_sources') as reader):
            nova.source_selection('sample',results)
            nova.source_evidence_summary(results)
        self.assertEqual(results,before)
        paid.assert_not_called()
        search.assert_not_called()
        reader.assert_not_called()


class RelevantKnowledgeTests(unittest.TestCase):
    def test_selected_excerpt_wins_and_duplicate_url_not_repeated(self):
        with TemporaryDirectory() as folder:
            with (patch.object(nova,'DATA',Path(folder)),
                  patch.object(nova,'DB_PATH',Path(folder)/'synthetic.sqlite')):
                with nova.db() as con:
                    records=[
                      ('Python 3.14','Python 3.14 report','https://example.com/a',
                       'Python mudanças gerais','2026-11-11T09:00:00Z',
                       'A biblioteca asyncio mudou as APIs, exemplos de async e await.'),
                      ('Python 3.14 asyncio','Python 3.14 report','https://example.com/a',
                       'Python mudanças gerais','2026-11-10T09:00:00Z',
                       'Nota repetida sobre async e await.'),
                      ('Python 3.14','Python visão geral','https://example.com/b',
                       'Python mudanças gerais','2026-11-11T09:00:00Z',
                       'Outro tema sem relação detalhada.')
                    ]
                    con.executemany('INSERT INTO knowledge(topic,title,url,snippet,fetched_at,page_excerpt) VALUES(?,?,?,?,?,?)',records)
                    con.commit()
                found=nova.knowledge_relevant('Python 3.14 asyncio async',limit=3)
        self.assertEqual(found[0]['url'],'https://example.com/a')
        self.assertEqual(len({x['url'] for x in found}),len(found))
        self.assertLessEqual(len(found),3)

    def test_unrelated_private_notes_never_inserted_as_prior_web_knowledge(self):
        with TemporaryDirectory() as folder:
            with (patch.object(nova,'DATA',Path(folder)),
                  patch.object(nova,'DB_PATH',Path(folder)/'synthetic.sqlite')):
                with nova.db() as con:
                    con.execute("INSERT INTO memories(content) VALUES ('Informação privada de memória de família')")
                retrieved=nova.knowledge_relevant('Python 3.14 asyncio')
        self.assertEqual(retrieved,[])


if __name__=='__main__':
    unittest.main()
