"""No-network/no-provider tests for NOVA 0.7."""
import json
import sqlite3
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import nova_codelab as nl
import nova_investigate as ni
import server as srv


class ResearchTests(unittest.TestCase):
    def test_multi_search_and_read(self):
        queries=[]
        def fake(q):
            queries.append(q)
            if len(queries)==1:
                return ([{'title':'A','url':'https://example.org/a','snippet':'x'}], 'DuckDuckGo', None)
            return ([{'title':'A again','url':'https://example.org/a','snippet':'x'},
                     {'title':'B','url':'https://another.example.com/b','snippet':'y'}], 'DuckDuckGo', None)
        def reader(items,max_articles):
            self.assertEqual(max_articles,4)
            return [{**item,'read_status':'read','page_excerpt':'Sample'} for item in items]
        results,logs=ni.collect('Qwen3.5 lançamento',fake,reader)
        self.assertEqual(len(results),2)
        self.assertEqual(len(logs),2)
        self.assertIn('oficial',queries[1])
        self.assertEqual(ni.disclosure(results,logs)['pages_read'],2)

    def test_search_outage_does_not_call_paid_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(tmp);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'missing.key'
            try:
                with patch.object(srv,'ddg_search',return_value=([],'DDG','DNS falhou')),\
                     patch.object(srv,'post_remote') as paid:
                    r=srv.generate('Últimas notícias Qwen',True,'rapido',deep=True)
                    self.assertFalse(r['research_ok']);self.assertEqual(r['cost_usd'],0)
                    paid.assert_not_called()
            finally:srv.DATA,srv.DB_PATH,srv.KEY_FILE=old

    def test_default_web_on_in_ui_and_server(self):
        ui=(Path(__file__).resolve().parents[1]/'index.html').read_text()
        self.assertIn('id="research" checked',ui)
        self.assertIn("body.get('research', True) is True",(Path(__file__).resolve().parents[1]/'server.py').read_text())


class LabTests(unittest.TestCase):
    def test_proposal_code_syntax_and_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            con=sqlite3.connect(':memory:');nl.init(con)
            files=nl.parse_proposal('{"files":[{"path":"src/main.py","content":"print(123)"},{"path":"README.md","content":"Olá"}]}')
            prop=nl.create_proposal(con,'Cria uma aplicação mínima',files,'mock')
            project_root=Path(folder)/'data'/'lab'/'projects'
            self.assertFalse(project_root.exists())
            with self.assertRaisesRegex(ValueError,'aprovação'):nl.apply(con,project_root,prop['id'],False)
            self.assertFalse(project_root.exists())
            result=nl.apply(con,project_root,prop['id'],True)
            self.assertEqual((project_root/result['project_id']/'src/main.py').read_text(),'print(123)')
            self.assertIn('sintaxe_ok',[i['status'] for i in result['checks']])
            with self.assertRaisesRegex(ValueError,'já aplicada'):nl.apply(con,project_root,prop['id'],True)
            con.close()

    def test_reject_traversal_and_unsupported_types(self):
        for value in ('../x.py','/root/script.py','a/../b.py','evil.py/ok.py','.ssh/key.txt','hello.exe','src\\file.py'):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):nl.safe_path(value)
        with self.assertRaises(ValueError):nl.parse_proposal('{"files":[{"path":"x.py","content":"a"},{"path":"x.py","content":"b"}]}')
        with self.assertRaises(ValueError):nl.parse_proposal('not-json')

    def test_symlink_target_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);con=sqlite3.connect(':memory:');nl.init(con)
            proposal=nl.create_proposal(con,'Test symlink',[{'path':'a.py','content':'x=2'}],'mock')
            (base/'data').mkdir()
            (base/'outside').mkdir()
            (base/'data'/'lab').symlink_to(base/'outside')
            with self.assertRaisesRegex(ValueError,'link simbólico'):nl.apply(con,base/'data'/'lab'/'projects',proposal['id'],True)
            self.assertEqual(list((base/'outside').iterdir()),[])
            con.close()

    def test_bad_syntax_is_reported_not_executed(self):
        checks=nl.checks([{'path':'mal.py','content':'print('}, {'path':'broken.json','content':'{'}])
        self.assertEqual([c['status'] for c in checks],['erro_sintaxe','erro_sintaxe'])

    def test_proposal_paid_once_and_recorded(self):
        with tempfile.TemporaryDirectory() as folder:
            old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(folder);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'missing.key'
            try:
                output={'choices':[{'message':{'content':'{"files":[{"path":"main.py","content":"print(1)"}]}'},'finish_reason':'stop'}],
                        'usage':{'prompt_tokens':400,'completion_tokens':80,'cost':0.0002}}
                with patch.object(srv,'post_remote',return_value=output) as remote:
                    res=srv.propose_lab('Cria um programa Python de teste','principal')
                    self.assertEqual(remote.call_count,1)
                    self.assertEqual(res['proposal']['status'],'pending')
                    self.assertGreater(srv.spend(),0)
                    self.assertFalse((srv.DATA/'lab'/'projects').exists())
            finally:srv.DATA,srv.DB_PATH,srv.KEY_FILE=old

if __name__=='__main__':unittest.main()

class PersistentCitationsTests(unittest.TestCase):
    def test_source_links_survive_reload_and_model_history_clean(self):
        with tempfile.TemporaryDirectory() as folder:
            old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(folder);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'missing.key'
            try:
                fake_sources=[{'title':'Fonte','url':'https://example.org/a','snippet':'abc','read_status':'read','page_excerpt':'Content'}]
                output={'choices':[{'message':{'content':'[1] A fonte explica a questão.'}}],
                        'usage':{'prompt_tokens':300,'completion_tokens':45,'cost':0.0001}}
                with patch.object(srv.ni,'collect',return_value=(fake_sources,[{'query':'test','engine':'DDG','count':1,'error':None}])),\
                     patch.object(srv,'post_remote',return_value=output):
                    ans=srv.generate('Testa uma fonte online',True,'principal',deep=True)
                self.assertEqual(ans['pages_read'],1)
                self.assertEqual(srv.history(10,with_sources=True)[-1]['sources'][0]['url'],'https://example.org/a')
                self.assertNotIn('sources',srv.history(10)[-1])
            finally:srv.DATA,srv.DB_PATH,srv.KEY_FILE=old

class CodeLabHTTPTests(unittest.TestCase):
    def test_propose_apply_http_does_not_touch_other_project(self):
        import threading, urllib.request
        from http.server import ThreadingHTTPServer
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder); external=base/'NEXUS';external.mkdir();(external/'keep.txt').write_text('INTOCÁVEL')
            old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT)
            srv.DATA=base/'nova';srv.DB_PATH=srv.DATA/'nova.sqlite3';srv.KEY_FILE=srv.DATA/'none'
            server=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler);srv.PORT=server.server_address[1]
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def send(route,body):
                raw=json.dumps(body).encode()
                req=urllib.request.Request(f'http://127.0.0.1:{srv.PORT}'+route,data=raw,headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req,timeout=5) as res:return json.load(res)
            try:
                output={'choices':[{'message':{'content':'{"files":[{"path":"demo.py","content":"print(42)"}]}'},'finish_reason':'stop'}],
                        'usage':{'prompt_tokens':80,'completion_tokens':60,'cost':0.00001}}
                with patch.object(srv,'post_remote',return_value=output):
                    p=send('/api/lab/propose',{'prompt':'Cria uma demonstração Python simples e curta','model':'principal'})
                ident=p['proposal']['id']
                self.assertFalse((srv.DATA/'lab'/'projects').exists())
                ans=send('/api/lab/apply',{'id':ident,'approved':True})
                self.assertTrue(ans['ok'])
                self.assertEqual((external/'keep.txt').read_text(),'INTOCÁVEL')
                self.assertTrue((srv.DATA/'lab'/'projects'/ans['project_id']/'demo.py').is_file())
            finally:
                server.shutdown();server.server_close();thread.join(timeout=5)
                srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT=old

class WebFallbackTests(unittest.TestCase):
    def test_ordinary_chat_falls_back_when_ddg_unreachable(self):
        with tempfile.TemporaryDirectory() as folder:
            old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE)
            srv.DATA=Path(folder);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'none'
            try:
                reply={'choices':[{'message':{'content':'Olá, em que posso ajudar?'}}],
                       'usage':{'prompt_tokens':50,'completion_tokens':10,'cost':0.00003}}
                with patch.object(srv.ni,'collect',return_value=([],[{'query':'Olá','engine':'DDG','count':0,'error':'DNS'}])),\
                     patch.object(srv,'post_remote',return_value=reply) as remote:
                    result=srv.generate('Olá',True,'principal',deep=True)
                self.assertEqual(remote.call_count,1)
                self.assertFalse(result['research_ok'])
                self.assertIn('Olá',result['answer'])
            finally:srv.DATA,srv.DB_PATH,srv.KEY_FILE=old
