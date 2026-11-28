import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import server

class NOVATests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.base=Path(self.tmp.name)
        self.originals=(server.DATA,server.DB_PATH,server.KEY_FILE,server.PORT)
        server.DATA=self.base/'data'
        server.DB_PATH=server.DATA/'nova.sqlite3'
        server.KEY_FILE=server.DATA/'openrouter.key'
        server.db().close()
    def tearDown(self):
        (server.DATA,server.DB_PATH,server.KEY_FILE,server.PORT)=self.originals
        self.tmp.cleanup()
    def test_initial_state_and_memory(self):
        self.assertEqual(server.history(),[])
        self.assertEqual(server.memories(),[])
        self.assertEqual(server.spend(),0)
        self.assertEqual(server.clean_sources([{'title':'T','url':'javascript:alert(1)'}]),[])
        self.assertEqual(len(server.clean_sources([{'title':'A','url':'https://example.com','snippet':'X'}])),1)
    def test_ddg_html_parser(self):
        p=server.DDGHTML()
        p.feed('<a class="result__a" href="https://example.com">Example</a><a class="result__snippet">Trecho</a>')
        self.assertEqual(p.results[0]['title'],'Example')
        self.assertEqual(p.results[0]['snippet'],'Trecho')
    def test_generation_with_spend_and_mocked_provider(self):
        server.KEY_FILE.write_text('sk-or-v1-test-only')
        with patch.object(server,'post_remote',return_value={'choices':[{'message':{'content':'A resposta.'}}],
                   'usage':{'prompt_tokens':100,'completion_tokens':20,'cost':0.0002}}) as mockpost:
            result=server.generate('Como estás?',False,'principal')
            self.assertEqual(result['answer'],'A resposta.')
            self.assertEqual(result['cost_source'],'provider')
            self.assertAlmostEqual(server.spend(),0.0002)
            self.assertEqual(len(server.history()),2)
            self.assertEqual(mockpost.call_args[0][0]['model'],'deepseek/deepseek-v3.2')
        with patch.object(server,'post_remote',side_effect=RuntimeError('failure')):
            before=len(server.history())
            with self.assertRaises(RuntimeError):server.generate('falha',False,'principal')
            self.assertEqual(len(server.history()),before)
    def test_budget_blocks_without_call(self):
        with server.db() as con:
            con.execute('INSERT INTO cost(month,model,usd,source) VALUES(?,?,?,?)',
                        (server.month(),'x',9.999999,'test'))
            con.commit()
        with patch.object(server,'post_remote') as mockpost:
            with self.assertRaisesRegex(ValueError,'orçamento'):server.generate('olá',False,'avancado')
            mockpost.assert_not_called()
    def test_no_project_specific_tools_exist(self):
        self.assertFalse(hasattr(server,'project_root'))
        self.assertFalse(hasattr(server,'list_project_files'))
        self.assertFalse(hasattr(server,'file_context'))
        with self.assertRaisesRegex(ValueError,'independente'):
            server.generate('Lê ficheiros',False,'principal',project_name='nexus')

    def test_http_endpoints_without_real_api(self):
        app=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        server.PORT=app.server_address[1]
        th=threading.Thread(target=app.serve_forever,daemon=True);th.start()
        base=f'http://127.0.0.1:{server.PORT}'
        def post(path,payload,headers=None):
            req=urllib.request.Request(base+path,data=json.dumps(payload).encode(),
                  headers={'Content-Type':'application/json',**(headers or {})},method='POST')
            with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
        try:
            with urllib.request.urlopen(base) as r:self.assertIn(b'NOVA AI',r.read())
            self.assertTrue(json.load(urllib.request.urlopen(base+'/api/health'))['running'])
            self.assertEqual(len(post('/api/memory',{'content':'PT-PT'})['memories']),1)
            server.KEY_FILE.write_text('sk-or-v1-not-a-real-key')
            with patch.object(server,'post_remote',return_value={'choices':[{'message':{'content':'Olá.'}}],
                      'usage':{'prompt_tokens':20,'completion_tokens':20,'cost':.0001}}):
                response=post('/api/chat',{'message':'Olá','model':'economico','research':False})
            self.assertEqual(response['answer'],'Olá.')
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                post('/api/chat',{'message':'Teste'},headers={'Origin':'https://malicious.example'})
            self.assertEqual(ctx.exception.code,403)
            self.assertEqual(post('/api/chat/clear',{})['ok'],True)
            self.assertEqual(json.load(urllib.request.urlopen(base+'/api/state'))['messages'],[])
        finally:
            app.shutdown();app.server_close()

if __name__=='__main__':unittest.main()
