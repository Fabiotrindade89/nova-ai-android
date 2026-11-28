"""NOVA 0.9 supervised learning loop: offline security/cost regression."""
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import nova_qualityloop as ql
import server as srv

class LearningTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.old=(srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT)
        srv.DATA=Path(self.temp.name)/'NOVA';srv.DB_PATH=srv.DATA/'nova.sqlite3';srv.KEY_FILE=srv.DATA/'no_api_key'
        srv.db().close()
        self.addCleanup(self.reset)
    def reset(self):
        srv.DATA,srv.DB_PATH,srv.KEY_FILE,srv.PORT=self.old

    def response(self,text='A fonte [1] apoia a resposta.'):
        with srv.db() as con:
            con.execute("INSERT INTO chat(role,content) VALUES('user','Podes ajudar?')")
            ident=con.execute('INSERT INTO chat(role,content) VALUES(?,?)',('assistant',text)).lastrowid
            con.commit()
            return ident

    def test_feedback_and_explicit_promotion(self):
        ident=self.response()
        with srv.db() as con:
            ql.save_feedback(con,ident,-1,'Distingue pesquisa recente de memória antiga.',True)
            self.assertEqual(ql.approved_instructions(con),[])
            self.assertEqual(ql.metrics(con)['pending_rules'],1)
            lesson=ql.lessons(con)[0]
            ql.decide_lesson(con,lesson['id'],'approve')
            self.assertIn('Distingue pesquisa',ql.approved_instructions(con)[0])
            ql.decide_lesson(con,lesson['id'],'remove')
            self.assertEqual(ql.approved_instructions(con),[])

    def test_invalid_votes_and_no_other_roles(self):
        ident=self.response()
        with srv.db() as con:
            for args in [(1,1), (ident,0), (True,-1),(ident,True)]:
                with self.assertRaises(ValueError):ql.save_feedback(con,*args)
            with self.assertRaises(ValueError):ql.save_feedback(con,ident,-1,'curto',True)
            with self.assertRaises(ValueError):ql.save_feedback(con,ident,-1,'a'*351,False)
            self.assertEqual(ql.metrics(con)['rated_responses'],0)

    def test_alerts_never_auto_activate_and_no_facts_auto_verified(self):
        ident=self.response()
        quality={'warnings':['A resposta afirma que não houve pesquisa, mas o servidor recolheu fontes neste pedido.',
                              'A resposta menciona referências sem correspondência nos links recolhidos: [9].']}
        with srv.db() as con:
            ql.capture_mechanical_errors(con,quality,ident)
            ql.capture_mechanical_errors(con,quality,ident)
            self.assertEqual(len(ql.approved_instructions(con)),0)
            lessons=ql.lessons(con)
            self.assertEqual(len(lessons),2)
            self.assertTrue(all(item['occurrences']==2 for item in lessons))

    def test_runtime_uses_only_approved_rules_in_prompt(self):
        ident=self.response()
        response={'choices':[{'message':{'content':'Resposta baseada em modelo simulado.'}}],
                  'usage':{'prompt_tokens':100,'completion_tokens':20,'cost':0.0001}}
        with srv.db() as con:
            ql.save_feedback(con,ident,-1,'Se faltarem fontes, não afirmes que verificaste o resultado.',True)
            item=ql.lessons(con)[0]
        with patch.object(srv,'post_remote',return_value=response) as paid:
            with patch.object(srv,'ddg_search',return_value=([],None,'offline')):
                srv.generate('Explica o conceito de memória.',False,'principal')
            self.assertNotIn('Se faltarem fontes, não afirmes',json.dumps(paid.call_args.args[0],ensure_ascii=False))
        with srv.db() as con:ql.decide_lesson(con,item['id'],'approve')
        with patch.object(srv,'post_remote',return_value=response) as paid:
            srv.generate('Explica o conceito de memória.',False,'principal')
            self.assertIn('Se faltarem fontes, não afirmes',json.dumps(paid.call_args.args[0],ensure_ascii=False))
        self.assertEqual(len(srv.history(8,with_sources=True)),6)
        self.assertTrue(any(row.get('feedback') for row in srv.history(8,with_sources=True)))

    def test_http_feedback_cost_zero_and_state(self):
        ident=self.response()
        server=ThreadingHTTPServer(('127.0.0.1',0),srv.Handler)
        srv.PORT=server.server_address[1]
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            root=f'http://127.0.0.1:{srv.PORT}'
            def post(route,data):
                req=urllib.request.Request(root+route,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(req,timeout=6) as r:return json.load(r)
            with patch.object(srv,'post_remote') as paid:
                with urllib.request.urlopen(root+'/api/quality/test',timeout=6) as res:
                    self.assertTrue(json.load(res)['ok'])
                out=post('/api/quality/feedback',{'chat_id':ident,'rating':-1,'comment':'Responde com fontes verificadas.','propose_rule':True})
                self.assertEqual(out['cost_usd'],0)
                with urllib.request.urlopen(root+'/api/quality/state',timeout=6) as res:
                    state=json.load(res)
                self.assertEqual(state['metrics']['pending_rules'],1)
                paid.assert_not_called()
                with self.assertRaises(urllib.error.HTTPError):post('/api/quality/feedback',{'chat_id':12345,'rating':1})
                paid.assert_not_called()
            with urllib.request.urlopen(root+'/api/health',timeout=6) as res:
                self.assertEqual(json.load(res)['version'],'0.9.2')
        finally:
            server.shutdown();server.server_close();thread.join(timeout=6)

    def test_local_selftest(self):
        result=ql.selftest()
        self.assertTrue(result['ok'])
        self.assertEqual(result['passed'],6)

if __name__=='__main__':unittest.main()
