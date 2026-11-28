import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class ProviderResponseTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory()
        self.old=(server.DATA,server.DB_PATH,server.KEY_FILE)
        server.DATA=Path(self.t.name)/'data'
        server.DB_PATH=server.DATA/'nova.sqlite3'
        server.KEY_FILE=server.DATA/'openrouter.key'
        server.db().close()
    def tearDown(self):
        server.DATA,server.DB_PATH,server.KEY_FILE=self.old
        self.t.cleanup()

    def test_reasoning_only_length_is_reported_and_billed_no_chat(self):
        provider={
            'choices':[{'finish_reason':'length','message':{
                'role':'assistant','content':'','reasoning':'private sensitive reasoning'}}],
            'usage':{'prompt_tokens':250,'completion_tokens':1400,'cost':0.00321,
                     'completion_tokens_details':{'reasoning_tokens':1399}}
        }
        with patch.object(server,'post_remote',return_value=provider) as call:
            with self.assertRaisesRegex(ValueError,'limite de geração atingido') as exc:
                server.generate('Explica este conceito',False,'rapido')
        self.assertEqual(call.call_args[0][0]['reasoning'],{'effort':'low'})
        self.assertEqual(call.call_args[0][0]['max_tokens'],3200)
        self.assertNotIn('private sensitive',str(exc.exception))
        self.assertEqual(server.history(),[])
        self.assertAlmostEqual(server.spend(),0.00321)
        with server.db() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM cost').fetchone()[0],1)

    def test_success_follows_empty_then_visible_text(self):
        provider={'choices':[{'finish_reason':'stop','message':{'content':None,'reasoning':'not final'}},
                             {'finish_reason':'stop','message':{'content':[{'type':'output_text','text':'Resposta correta.'}]}}],
                  'usage':{'prompt_tokens':50,'completion_tokens':300,'cost':0.001}}
        with patch.object(server,'post_remote',return_value=provider):
            res=server.generate('Olá?',False,'principal')
        self.assertEqual(res['answer'],'Resposta correta.')
        self.assertEqual(len(server.history()),2)
        self.assertAlmostEqual(server.spend(),0.001)

    def test_empty_reasoning_only_without_usage_conservative_estimate(self):
        with patch.object(server,'post_remote',return_value={'choices':[{'finish_reason':'stop','message':{'content':[],'reasoning_details':[{'text':'do not reveal'}]}}]}):
            with self.assertRaisesRegex(ValueError,'conteúdo final ausente') as e:
                server.generate('Olá?',False,'principal')
        self.assertNotIn('do not reveal',str(e.exception))
        self.assertEqual(server.history(),[])
        self.assertGreater(server.spend(),0)

    def test_response_with_missing_choices_can_count_cost(self):
        with patch.object(server,'post_remote',return_value={'choices':[], 'usage':{'cost':0.006,'prompt_tokens':42,'completion_tokens':0}}):
            with self.assertRaisesRegex(ValueError,'conteúdo final ausente'):
                server.generate('Teste?',False,'economico')
        self.assertEqual(server.history(),[])
        self.assertAlmostEqual(server.spend(),0.006)

    def test_no_automatic_retry_and_budget_cap(self):
        with server.db() as con:
            con.execute('INSERT INTO cost(month,model,usd,source) VALUES(?,?,?,?)',(server.month(),'test',9.9999,'test'))
            con.commit()
        with patch.object(server,'post_remote') as remote:
            with self.assertRaisesRegex(ValueError,'orçamento'):
                server.generate('Questão',False,'rapido')
            remote.assert_not_called()

    def test_usage_works_with_zero_tokens_and_bool_cost_rejected(self):
        cost,source,tin,tout=server.usage_cost({'usage':{'prompt_tokens':0,'completion_tokens':0,'cost':True}},server.MODELS['rapido'],100,3200)
        self.assertEqual((tin,tout),(0,0))
        self.assertEqual((cost,source),(0.0,'estimate'))

    def test_content_non_string_metadata_never_used_as_answer(self):
        answer,reason,tokens=server.visible_answer({'choices':[{'message':{'content':[{'type':'reasoning','text':'secret'},{'type':'text','text':'final'}]}}]})
        self.assertEqual(answer,'final')
        self.assertNotIn('secret',answer)

if __name__=='__main__':unittest.main()
