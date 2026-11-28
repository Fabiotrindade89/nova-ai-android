"""Regression cases for OPPO report: dead URL, large Wikipedia, unused third result."""
import io
import pathlib
import sys
import unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import nova_research as nr
import server

ARTICLE='<html><body><main><h1>Release</h1><p>'+('Dados sobre o modelo e contexto tecnico. '*45)+'</p></main></body></html>'

class _Response:
    def __init__(self,body):
        self.body=io.BytesIO(body)
        from email.message import Message
        self.headers=Message();self.headers['Content-Type']='text/html; charset=utf-8'
    def __enter__(self):return self
    def __exit__(self,*args):pass
    def read(self,n):return self.body.read(n)

class ReaderFallbackTests(unittest.TestCase):
    def test_large_page_is_partial_not_discarded(self):
        big=('<html><main>'+ARTICLE+('<p>WIKI</p>'*230000)+'</main></html>').encode()
        class Opener:
            def open(self,req,timeout):return _Response(big)
        with patch.object(nr.urllib.request,'build_opener',return_value=Opener()):
            body,truncated=nr._fetch_https('https://en.wikipedia.org/wiki/Qwen','en.wikipedia.org',['208.80.154.224'])
        self.assertTrue(truncated)
        self.assertLessEqual(len(body),nr.MAX_HTML_BYTES)
        with patch.object(nr,'resolve_public',return_value=['208.80.154.224']),\
             patch.object(nr,'_fetch_https',return_value=(body,truncated)):
            item=nr.read_article('https://en.wikipedia.org/wiki/Qwen')
        self.assertEqual(item['read_status'],'read_partial')
        self.assertIn('Release',item['page_excerpt'])
        self.assertIn('parcial',item['read_error'])

    def test_retry_after_404_and_keep_statuses(self):
        sources=[
            {'title':'dead','url':'https://broken.example/p','snippet':'none'},
            {'title':'wiki','url':'https://pt.wikipedia.org/wiki/Qwen','snippet':'launch'},
            {'title':'third','url':'https://news.example/article','snippet':'launch'},
            {'title':'fourth','url':'https://blog.example/news','snippet':'launch'},
        ]
        def fetch(url):
            if 'broken.example' in url:return {'url':url,'read_status':'unavailable','read_error':'HTTP 404','read_at':None,'page_excerpt':'','published_at':None}
            return {'url':url,'read_status':'read_partial' if 'wikipedia' in url else 'read',
                    'page_excerpt':'verificado apenas como texto extraído','read_error':None,'published_at':None,'read_at':'2026-11-08'}
        with patch.object(nr,'read_article',side_effect=fetch) as reader:
            records=nr.read_sources(sources,max_articles=2)
        self.assertEqual(reader.call_count,3)
        self.assertEqual([r['read_status'] for r in records],['unavailable','read_partial','read','snippet_only'])

    def test_cap_network_attempts_even_if_all_fail(self):
        sources=[{'url':f'https://host{i}.example/page','title':'T','snippet':'S'} for i in range(20)]
        with patch.object(nr,'read_article',return_value={'read_status':'unavailable','read_error':'test'}) as reader:
            records=nr.read_sources(sources,max_articles=3)
        self.assertLessEqual(reader.call_count,nr.MAX_SOURCE_ATTEMPTS)
        self.assertTrue(any(r['read_status']=='snippet_only' for r in records))

    def test_partial_results_are_sent_to_model_labeled_partial(self):
        sources=[{'title':'wiki','url':'https://pt.wikipedia.org/wiki/Qwen','snippet':'test'}]
        article=dict(sources[0],read_status='read_partial',page_excerpt=ARTICLE,
                     read_at='2026-11-08',published_at='2026-02-16',read_error='partial')
        context=server.research_context([article])
        self.assertIn('DOCUMENTO TRUNCADO',context)
        self.assertIn('2026-02-16',context)

if __name__=='__main__':unittest.main()
