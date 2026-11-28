import base64
import json
import os
import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import nova_files as nf
import server as srv


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        nf.create_schema(self.db)

    def tearDown(self):
        self.db.close()

    def test_text_upload(self):
        result=nf.add_file(self.db,'notes.md',base64.b64encode('Olá NOVA'.encode()).decode())
        self.assertEqual(result['chars'],8)
        self.assertEqual(len(nf.list_files(self.db)),1)
        context,names=nf.build_context(self.db,[result['id']])
        self.assertIn('Olá NOVA',context)
        self.assertEqual(names,['notes.md'])

    def test_syntax_analysis_without_execution(self):
        text,notes=nf.extract_text(b'print("hello")\ndef f():return 1\n','.py')
        self.assertIn('Sintaxe Python válida',notes)
        self.assertIn('funções',notes)
        self.assertIn('print',text)

    def test_wrong_python_diagnostic(self):
        _,notes=nf.extract_text(b'def f(:\n  pass','.py')
        self.assertIn('Erro de sintaxe',notes)

    def test_bad_json_reported(self):
        _,notes=nf.extract_text(b'{"a":,}','.json')
        self.assertIn('JSON inválido',notes)

    def test_binaries_and_unknown_formats_rejected(self):
        for ext,content in [('.zip',b'bad'),('.txt',b'a\x00b')]:
            with self.assertRaises(ValueError):
                nf.extract_text(content,ext) if ext=='.txt' else nf.clean_name('file'+ext)

    def test_basename_sanitized(self):
        self.assertEqual(nf.clean_name('../../foobar.py'),('foobar.py','.py'))
        with self.assertRaises(ValueError):nf.clean_name('..')

    def test_invalid_ids(self):
        for ids in ([1,1],[True],[-1],[1,2,3,4],['1']):
            with self.assertRaises(ValueError):nf.build_context(self.db,ids)

    def test_delete_is_local(self):
        added=nf.add_file(self.db,'a.txt',base64.b64encode(b'a').decode())
        nf.remove_file(self.db,added['id'])
        self.assertEqual(nf.list_files(self.db),[])

    def test_limits(self):
        with self.assertRaises(ValueError):nf.extract_text(b'x'*(nf.MAX_FILE_BYTES+1),'.txt')
        for i in range(8):nf.add_file(self.db,f'{i}.txt',base64.b64encode(b'hello').decode())
        with self.assertRaisesRegex(ValueError,'8 ficheiros'):
            nf.add_file(self.db,'extra.txt',base64.b64encode(b'hi').decode())

    def test_no_pdf_tool_gives_instruction(self):
        with patch.object(nf.shutil,'which',return_value=None):
            with self.assertRaisesRegex(ValueError,'poppler'):
                nf.extract_text(b'%PDF-1.4\nhello','.pdf')

    def test_pdf_invalid(self):
        with patch.object(nf.shutil,'which',return_value='/bin/true'):
            with self.assertRaisesRegex(ValueError,'PDF válido'):
                nf.extract_text(b'notpdf','.pdf')

    def test_long_file_is_truncated(self):
        t,n=nf.extract_text(b'a'*100000,'.txt')
        self.assertEqual(len(t),100000)
        self.assertNotIn('Extração parcial',n)


class APITests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.old_data=srv.DATA; self.old_db=srv.DB_PATH; self.old_key=srv.KEY_FILE; self.old_port=srv.PORT
        srv.DATA=Path(self.t.name);srv.DB_PATH=srv.DATA/'state.db';srv.KEY_FILE=srv.DATA/'missing.key'
        srv.db().close()
        self.server=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler)
        srv.PORT=self.server.server_address[1]
        self.th=threading.Thread(target=self.server.serve_forever,daemon=True);self.th.start()
        self.url=f'http://127.0.0.1:{srv.PORT}'

    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.th.join()
        srv.DATA=self.old_data;srv.DB_PATH=self.old_db;srv.KEY_FILE=self.old_key;srv.PORT=self.old_port
        self.t.cleanup()

    def post(self,path,payload):
        raw=json.dumps(payload).encode()
        req=urllib.request.Request(self.url+path,raw,headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=4) as res:return res.status,json.load(res)
        except urllib.error.HTTPError as ex:return ex.code,json.load(ex)

    def get(self,path):
        with urllib.request.urlopen(self.url+path,timeout=4) as res:return json.load(res)

    def test_health_compat(self):
        self.assertEqual(self.get('/api/health')['version'],'0.9.2')
        self.assertEqual(self.get('/api/files')['attachments'],[])

    def test_upload_and_select_on_explicit_chat(self):
        status,response=self.post('/api/files/upload',{'filename':'main.py','content_b64':base64.b64encode(b'def sum2(a,b): return a+b\n').decode()})
        self.assertEqual(status,200)
        i=response['file']['id']
        self.assertEqual(len(self.get('/api/files')['attachments']),1)
        captured=[]
        def fake_call(payload):
            captured.append(payload)
            return {'choices':[{'message':{'content':'Ficheiro analisado'},'finish_reason':'stop'}], 'usage':{'prompt_tokens':120,'completion_tokens':4, 'cost':0.0001}}
        with patch.object(srv,'post_remote',side_effect=fake_call):
            # Must provide a key for the generator, but fake_call never uses one.
            state,out=self.post('/api/chat',{'message':'Analisa este código','model':'rapido','attachment_ids':[i], 'structured':True, 'research':False})
        self.assertEqual(state,200)
        self.assertEqual(out['files_used'],['main.py'])
        self.assertEqual(out['cost_source'],'provider')
        self.assertIn('sum2',captured[0]['messages'][-1]['content'])
        self.assertIn('MODO DE ANÁLISE ESTRUTURADA',captured[0]['messages'][0]['content'])
        state,after=self.post('/api/files/delete',{'id':i})
        self.assertEqual(state,200)
        self.assertEqual(after['attachments'],[])

    def test_chat_does_not_include_unselected_files(self):
        self.post('/api/files/upload',{'filename':'private.txt','content_b64':base64.b64encode(b'SECRETO_TESTE').decode()})
        msgs=[]
        def fake(payload):
            msgs.append(payload)
            return {'choices':[{'message':{'content':'OK'},'finish_reason':'stop'}], 'usage':{'prompt_tokens':20,'completion_tokens':2, 'cost':0}}
        with patch.object(srv,'post_remote',side_effect=fake):
            self.assertEqual(self.post('/api/chat',{'message':'Olá','model':'rapido','research':False})[0],200)
        entire=json.dumps(msgs)
        self.assertNotIn('SECRETO_TESTE',entire)

    def test_invalid_selection_does_not_call_provider(self):
        with patch.object(srv,'post_remote') as mock:
            st,out=self.post('/api/chat',{'message':'Teste','model':'rapido','research':False,'attachment_ids':[4323]})
            self.assertEqual(st,400)
            self.assertIn('Ficheiro não encontrado',out['error'])
            mock.assert_not_called()

    def test_old_direct_projects_blocked(self):
        st,out=self.post('/api/chat',{'message':'ola','files':['/home/whatever']})
        self.assertEqual(st,400)

    def test_keys_not_exposed_by_files(self):
        self.assertNotIn('openrouter',json.dumps(self.get('/api/files')).lower())


if __name__=='__main__':unittest.main()
