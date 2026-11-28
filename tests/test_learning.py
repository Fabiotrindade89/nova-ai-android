import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

FAKE=[{'title':'Qwen report','url':'https://example.org/qwen','snippet':'Notícia datada sobre Qwen3.5'}]

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=(server.DATA,server.DB_PATH,server.KEY_FILE,server.PORT)
        server.DATA=Path(self.tmp.name)/'data'
        server.DB_PATH=server.DATA/'nova.sqlite3'
        server.KEY_FILE=server.DATA/'openrouter.key'
        server.db().close()
    def tearDown(self):
        server.DATA,server.DB_PATH,server.KEY_FILE,server.PORT=self.old
        self.tmp.cleanup()

    def test_new_models_are_available_without_paid_background_calls(self):
        self.assertEqual(server.MODELS['rapido']['id'],'deepseek/deepseek-v4.1-flash')
        self.assertEqual(server.MODELS['premium']['id'],'anthropic/claude-sonnet-5.5')
        self.assertGreater(server.MODELS['premium']['output'],server.MODELS['rapido']['output'])

    def test_add_topic_and_retrieve_dated_sources(self):
        server.add_topic('novidades Qwen3.5')
        self.assertEqual(len(server.learning_topics()),1)
        server.store_research('novidades Qwen3.5',FAKE)
        count,recent=server.knowledge_stats()
        self.assertEqual(count,1)
        self.assertEqual(recent[0]['url'],'https://example.org/qwen')
        self.assertEqual(len(server.knowledge_relevant('novidades Qwen3.5')),1)

    def test_autonomous_learning_uses_search_only_and_respects_interval(self):
        server.add_topic('notícias inteligência artificial')
        with patch.object(server,'ddg_search',return_value=(FAKE,'DuckDuckGo Lite',None)) as ddg:
            with patch.object(server,'post_remote') as remote:
                result=server.learn_cycle()
                again=server.learn_cycle()
        self.assertEqual(len(result['updated']),1)
        self.assertEqual(len(again['updated']),0)
        ddg.assert_called_once()
        remote.assert_not_called()
        self.assertEqual(server.spend(),0)

    def test_disable_autonomous_learning(self):
        server.add_topic('novidades modelos de IA')
        server.set_learning_enabled(False)
        with patch.object(server,'ddg_search') as ddg:
            out=server.learn_cycle(force=True)
        self.assertFalse(out['ok'])
        ddg.assert_not_called()

    def test_memory_is_pending_until_approved(self):
        server.extract_memory_candidate('Lembra-te que prefiro respostas curtas')
        self.assertEqual(len(server.memories()),0)
        cand=server.memory_candidates()
        self.assertEqual(len(cand),1)
        server.approve_candidate(cand[0]['id'])
        self.assertEqual(len(server.memories()),1)
        self.assertEqual(server.memory_candidates(),[])

    def test_sensitive_memory_not_queued(self):
        self.assertIsNone(server.extract_memory_candidate('Lembra-te que a minha password é 123456'))
        self.assertIsNone(server.extract_memory_candidate('Lembra-te que sk-or-v1-ABCD é segredo'))
        self.assertEqual(server.memory_candidates(),[])

    def test_source_snippet_not_treated_as_verified_fact(self):
        server.store_research('Qwen3.5 factos e novidades',FAKE)
        response={'choices':[{'message':{'content':'Há uma nota anterior, mas não foi verificada.'}}],
                  'usage':{'prompt_tokens':230,'completion_tokens':10,'cost':0.0001}}
        with patch.object(server,'post_remote',return_value=response) as remote:
            result=server.generate('O que sabes de Qwen3.5 factos e novidades?',False,'principal')
        system='\n'.join(m['content'] for m in remote.call_args.args[0]['messages'])
        self.assertIn('NOTAS DE PESQUISA ANTERIOR',system)
        self.assertIn('não são factos confirmados nem fontes atuais',system)
        self.assertEqual(result['cost_source'],'provider')

    def test_project_access_removed_from_public_api(self):
        app=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        server.PORT=app.server_address[1]
        th=threading.Thread(target=app.serve_forever,daemon=True);th.start()
        url='http://127.0.0.1:'+str(server.PORT)
        try:
            with self.assertRaises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(url+'/api/project/files?name=nexus')
            self.assertEqual(err.exception.code,404)
            req=urllib.request.Request(url+'/api/chat',method='POST',
                data=json.dumps({'message':'olá','project':'nexus'}).encode('utf-8'),
                headers={'Content-Type':'application/json'})
            with self.assertRaises(urllib.error.HTTPError) as err:
                urllib.request.urlopen(req)
            self.assertEqual(err.exception.code,400)
        finally:
            app.shutdown();app.server_close()

    def test_http_learning_api(self):
        app=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        server.PORT=app.server_address[1]
        th=threading.Thread(target=app.serve_forever,daemon=True);th.start()
        url='http://127.0.0.1:'+str(server.PORT)
        def send(path,body):
            req=urllib.request.Request(url+path,method='POST',
                data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
            with urllib.request.urlopen(req,timeout=6) as r:return json.load(r)
        try:
            result=send('/api/learning/topic',{'topic':'investigação científica atual'})
            self.assertEqual(len(result['topics']),1)
            data=json.load(urllib.request.urlopen(url+'/api/learning/state'))
            self.assertTrue(data['enabled'])
            self.assertEqual(len(data['topics']),1)
            toggled=send('/api/learning/toggle',{'enabled':False})
            self.assertFalse(toggled['enabled'])
        finally:
            app.shutdown();app.server_close()

if __name__=='__main__':unittest.main()
