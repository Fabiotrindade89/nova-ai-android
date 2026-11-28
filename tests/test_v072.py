"""V0.7.2 offline Code Lab audit tests: no remote calls, no dynamic execution."""
import json
from pathlib import Path
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import nova_codelab as nl
import nova_lab_audit as na
import server as srv

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name);self.root=self.base/'data'/'lab'/'projects'
        self.con=sqlite3.connect(':memory:');self.addCleanup(self.con.close)
        nl.init(self.con)
    def create(self,files):
        prop=nl.create_proposal(self.con,'Projeto teste',files,'mock')
        return nl.apply(self.con,self.root,prop['id'],True)['project_id']
    def test_valid_html_assets_and_no_execution(self):
        ident=self.create([{'path':'index.html','content':'<!doctype html><html><head><meta name="viewport" content="width=device-width"></head><body><script src="app.js"></script></body></html>'},
                           {'path':'app.js','content':'document.body.textContent="Teste";'},
                           {'path':'README.md','content':'Projeto teste'}])
        result=na.audit(self.con,self.root,ident)
        self.assertEqual(result['counts']['error'],0)
        self.assertEqual(result['counts']['warning'],0)
        self.assertEqual(result['cost_usd'],0)
        self.assertIn('Não foi executado',result['execution'])
        self.assertEqual(len(na.list_projects(self.con)),1)
    def test_reports_broken_reference_and_syntax(self):
        ident=self.create([{'path':'index.html','content':'<html><head></head><body><script src="missing.js"></script></body></html>'},
                           {'path':'main.py','content':'print('}])
        report=na.audit(self.con,self.root,ident)
        self.assertGreaterEqual(report['counts']['warning'],2)
        self.assertGreaterEqual(report['counts']['error'],1)
        self.assertIn('missing.js',str(report['issues']))
    def test_invalid_project_no_path_escape(self):
        with self.assertRaises(ValueError):na.audit(self.con,self.root,'../../nexus')
        with self.assertRaises(ValueError):na.audit(self.con,self.root,'projeto_'+'a'*20)
    def test_symlink_to_external_file_refused(self):
        ident=self.create([{'path':'main.py','content':'x=1'}])
        p=self.root/ident/'main.py';p.unlink();secret=self.base/'outside.py';secret.write_text('EXTERNAL')
        p.symlink_to(secret)
        with self.assertRaises(ValueError):na.audit(self.con,self.root,ident)
        self.assertEqual(secret.read_text(),'EXTERNAL')
    def test_blocks_secrets_before_remote_improvement(self):
        ident=self.create([{'path':'app.py','content':'TOKEN="sk-or-v1-'+'a'*40+'"'}])
        report=na.audit(self.con,self.root,ident)
        self.assertTrue(report['suspected_secrets'])
        with self.assertRaisesRegex(ValueError,'credencial'):
            na.improvement_context(self.con,self.root,ident)
    def test_read_only_context_contains_all_small_files(self):
        ident=self.create([{'path':'app.py','content':'x=2'}])
        context=na.improvement_context(self.con,self.root,ident)
        self.assertIn('ARQUIVO app.py',context)
        self.assertIn('x=2',context)
    def test_refuse_large_remote_context(self):
        ident=self.create([{'path':'app.py','content':'x='+'2'*28000}])
        with self.assertRaisesRegex(ValueError,'extenso'):
            na.improvement_context(self.con,self.root,ident)

class HTTPAuditTests(unittest.TestCase):
    def test_audit_free_and_improvement_explicit_paid_and_new_project_only(self):
        with tempfile.TemporaryDirectory() as folder:
            base=Path(folder);original=base/'NEXUS';original.mkdir();(original/'keep.txt').write_text('PRESERVAR')
            old=srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT
            srv.DATA=base/'nova';srv.DB_PATH=srv.DATA/'nova.sqlite3';srv.KEY_FILE=srv.DATA/'none'
            with srv.db() as con:
                proposal=nl.create_proposal(con,'test',[{'path':'main.py','content':'print(1)'}],'mock')
                applied=nl.apply(con,srv.DATA/'lab'/'projects',proposal['id'],True)
            server=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler);srv.PORT=server.server_address[1]
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            def req(route,body):
                raw=json.dumps(body).encode()
                r=urllib.request.Request('http://127.0.0.1:'+str(srv.PORT)+route,data=raw,headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(r,timeout=10) as res:return json.load(res)
            try:
                with patch.object(srv,'post_remote') as paid:
                    a=req('/api/lab/audit',{'project_id':applied['project_id']})
                    self.assertEqual(a['cost_usd'],0);paid.assert_not_called()
                    with self.assertRaises(urllib.error.HTTPError):
                        req('/api/lab/improve',{'project_id':applied['project_id'],'approved_to_send':False})
                    paid.assert_not_called()
                response={'choices':[{'message':{'content':'{"files":[{"path":"main.py","content":"print(2)"}]}'}}],
                          'usage':{'prompt_tokens':300,'completion_tokens':30,'cost':0.00001}}
                with patch.object(srv,'post_remote',return_value=response) as paid:
                    suggested=req('/api/lab/improve',{'project_id':applied['project_id'],'approved_to_send':True,'model':'principal'})
                    paid.assert_called_once()
                self.assertEqual(suggested['proposal']['status'],'pending')
                self.assertEqual((srv.DATA/'lab'/'projects'/applied['project_id']/'main.py').read_text(),'print(1)')
                self.assertEqual((original/'keep.txt').read_text(),'PRESERVAR')
            finally:
                server.shutdown();server.server_close();thread.join(timeout=5)
                srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT=old

if __name__=='__main__':unittest.main()
