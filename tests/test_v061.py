"""Incremental tests for NOVA 0.6.1. No internet, no paid calls."""
import base64
import json
import sqlite3
import tempfile
import unittest
import urllib.error
import urllib.request
import threading
from pathlib import Path
from unittest.mock import patch
from http.server import ThreadingHTTPServer

import nova_files as nf
import nova_uploads as nu
import server as srv


class LongFileTests(unittest.TestCase):
    def setUp(self):
        self.con=sqlite3.connect(':memory:')
        nf.create_schema(self.con)

    def tearDown(self):self.con.close()

    def test_long_android_generated_name_is_shortened_not_rejected(self):
        weird=('ilide.info-pri'+'abc'*150+'c3efe664.pdf')
        name,ext=nf.clean_name(weird)
        self.assertEqual(ext,'.pdf')
        self.assertLessEqual(len(name),240)
        self.assertTrue(name.endswith('.pdf'))
        self.assertTrue(name.startswith('ilide.info-pri'))
        self.assertEqual(nf.clean_name('some\u200bdocument.pdf')[0],'somedocument.pdf')

    def test_path_and_control_chars_not_preserved(self):
        self.assertEqual(nf.clean_name('..\\folder\\test\x00.pdf')[0],'test.pdf')
        with self.assertRaises(ValueError):nf.clean_name('weird.exe')

    def test_limit_by_type(self):
        self.assertEqual(nf.limit_for_ext('.pdf'),30_000_000)
        self.assertEqual(nf.limit_for_ext('.txt'),12_000_000)
        with self.assertRaises(ValueError):nf.extract_text(b'a'*(12_000_001),'.txt')

    def test_more_than_previous_60000_chars_preserved(self):
        text,notes=nf.extract_text(b'x'*250_000,'.txt')
        self.assertEqual(len(text),250_000)
        self.assertNotIn('Extração parcial',notes)

    def test_cap_extraction_disclosed(self):
        text,notes=nf.extract_text(b'x'*900_000,'.txt')
        self.assertEqual(len(text),800_000)
        self.assertIn('Extração parcial',notes)

    def test_relevant_excerpt_far_inside_long_document(self):
        body=('Uma secção de introdução sem informação relevante.\n'*1600+'\n'
              'A solução do bloqueio de escalabilidade chama-se QUARTZOAZUL e requer três índices.\n'
              + 'Concluído.\n'*500)
        added=nf.add_file_raw(self.con,'a.txt',body.encode())
        context,names=nf.build_context(self.con,[added['id']],query='Qual a solução de escalabilidade QUARTZOAZUL?')
        self.assertIn('QUARTZOAZUL',context)
        self.assertIn('apenas excertos',context)
        self.assertLess(len(context),nf.MAX_CONTEXT_TOTAL)
        self.assertEqual(names,['a.txt'])

    def test_unselected_files_not_context(self):
        a=nf.add_file_raw(self.con,'a.txt',b'PRIVATE_TOKEN_X')
        b=nf.add_file_raw(self.con,'b.txt',b'PUBLIC_Y')
        txt,_=nf.build_context(self.con,[b['id']],query='PUBLIC_Y')
        self.assertNotIn('PRIVATE_TOKEN_X',txt)
        self.assertIn('PUBLIC_Y',txt)

    def test_chunked_receipt_and_deletion(self):
        with tempfile.TemporaryDirectory() as d:
            source=b'abcdef'*400000
            s=nu.start(d,'../'+('muito-longo-'*30)+'projeto.txt',len(source))
            uid=s['upload_id']
            for offset in range(0,len(source),nu.CHUNK_BYTES):
                chunk=source[offset:offset+nu.CHUNK_BYTES]
                result=nu.append(uid,offset,base64.b64encode(chunk).decode())
            self.assertEqual(result['received'],len(source))
            item=nu.finish(uid,self.con)
            self.assertTrue(item['filename'].endswith('projeto.txt'))
            self.assertEqual(item['chars'],800_000)
            self.assertIn('Extração parcial',item['notes'])
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_chunk_must_be_sequential_and_within_size(self):
        with tempfile.TemporaryDirectory() as d:
            uid=nu.start(d,'hello.txt',5)['upload_id']
            with self.assertRaises(ValueError):nu.append(uid,1,base64.b64encode(b'abc').decode())
            with self.assertRaises(ValueError):nu.append(uid,0,base64.b64encode(b'abcdef').decode())
            with self.assertRaises(ValueError):nu.finish(uid,self.con)
            self.assertTrue(nu.cancel(uid)['cancelled'])
            self.assertEqual(list(Path(d).iterdir()),[])

    def test_pdf_13_pages_with_poppler_if_present(self):
        import shutil
        if not shutil.which('pdftotext'):self.skipTest('Poppler not installed in test environment')
        try:
            from reportlab.pdfgen import canvas
        except ImportError:
            self.skipTest('reportlab unavailable')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'test.pdf';c=canvas.Canvas(str(p))
            for i in range(14):
                c.drawString(40,720,f'Pagina-{i+1} PROVA_CODIGO_621');c.showPage()
            c.save()
            text,notes=nf.extract_text(p.read_bytes(),'.pdf')
            self.assertIn('Pagina-14',text)
            self.assertIn('150',notes)


class HTTPUploadTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old_data=srv.DATA;self.old_db=srv.DB_PATH;self.old_key=srv.KEY_FILE;self.old_port=srv.PORT
        srv.DATA=Path(self.tmp.name);srv.DB_PATH=srv.DATA/'db.sqlite3';srv.KEY_FILE=srv.DATA/'missing.key'
        srv.db().close()
        self.web=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler)
        srv.PORT=self.web.server_address[1]
        self.thread=threading.Thread(target=self.web.serve_forever,daemon=True);self.thread.start()
        self.url='http://127.0.0.1:'+str(srv.PORT)

    def tearDown(self):
        self.web.shutdown();self.web.server_close();self.thread.join()
        for uid in list(nu._ACTIVE):nu.cancel(uid)
        srv.DATA=self.old_data;srv.DB_PATH=self.old_db;srv.KEY_FILE=self.old_key;srv.PORT=self.old_port
        self.tmp.cleanup()

    def post(self,path,body):
        raw=json.dumps(body).encode()
        req=urllib.request.Request(self.url+path,raw,headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req,timeout=10) as res:return res.status,json.load(res)
        except urllib.error.HTTPError as err:return err.code,json.load(err)

    def test_upload_multiple_chunks_via_api(self):
        data=('investigação técnica ' * 105000).encode('utf-8')
        st,obj=self.post('/api/files/upload/start',{'filename':'Android-2026-'+('a'*400)+'.txt','size':len(data)})
        self.assertEqual(st,200)
        uid=obj['upload_id']
        part_size=obj['chunk_bytes']
        for offset in range(0,len(data),part_size):
            chunk=data[offset:offset+part_size]
            status,res=self.post('/api/files/upload/chunk',{'upload_id':uid,'offset':offset,'content_b64':base64.b64encode(chunk).decode()})
            self.assertEqual(status,200)
        st,res=self.post('/api/files/upload/finish',{'upload_id':uid})
        self.assertEqual(st,200)
        self.assertEqual(res['file']['chars'],nf.MAX_TEXT_CHARS)
        self.assertIn('Extração parcial',res['file']['notes'])
        self.assertLessEqual(len(res['file']['filename']),240)
        self.assertEqual(len(res['attachments']),1)
        self.assertEqual(list((srv.DATA/'upload_tmp').glob('nova_part_*')),[])

    def test_malformed_or_oversized_chunk_rejected(self):
        _,obj=self.post('/api/files/upload/start',{'filename':'t.txt','size':5})
        uid=obj['upload_id']
        st,_=self.post('/api/files/upload/chunk',{'upload_id':uid,'offset':False,'content_b64':base64.b64encode(b'abc').decode()})
        self.assertEqual(st,400)
        st,_=self.post('/api/files/upload/chunk',{'upload_id':uid,'offset':0,'content_b64':'___'})
        self.assertEqual(st,400)
        self.post('/api/files/upload/cancel',{'upload_id':uid})

    def test_no_auto_projects(self):
        st,_=self.post('/api/chat',{'message':'Olha para a pasta NEXUS','project':'~/nexus'})
        self.assertEqual(st,400)


if __name__=='__main__':unittest.main()
