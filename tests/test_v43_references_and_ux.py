"""NOVA V4.3: model-catalog lookups, quota semantics, export and compact UX.

All network calls mocked. No real credentials, provider calls or paid inference.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import urllib.error
import unittest

import server as nova


class FakeResponse:
    status = 200
    def __init__(self, data):
        self.data=json.dumps(data).encode("utf-8")
    def __enter__(self): return self
    def __exit__(self,*args):return False
    def read(self,size):return self.data[:size]


class LiveCatalogTests(unittest.TestCase):
    def test_real_model_catalog_price_and_cache_no_paid_call(self):
        cache={}
        called=[]
        model_id=nova.MODELS['rapido']['id']
        def fake_open(req,timeout):
            called.append((req.get_method(), req.full_url,timeout))
            self.assertEqual(req.get_method(),'GET')
            self.assertTrue(req.full_url.startswith('https://openrouter.ai/api/v1/model/'))
            self.assertIn('Bearer ',req.get_header('Authorization'))
            return FakeResponse({'data':{
                'id':model_id,'context_length':128000,
                'pricing':{'prompt':'0.00000013','completion':'0.00000052','request':'0'}
            }})
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'0'}),
              patch.object(nova,'MODEL_INFO_CACHE',cache),
              patch.object(nova,'key',return_value='sk-or-SYNTHETIC_PRIVATE'),
              patch.object(nova.urllib.request,'urlopen',side_effect=fake_open),
              patch.object(nova,'post_remote') as paid,
              patch.object(nova,'web_search') as search):
            first=nova.model_live_info('rapido')
            again=nova.model_live_info('rapido')
        self.assertEqual(first['status'],'catalog_listed')
        self.assertFalse(first['cached'])
        self.assertTrue(again['cached'])
        self.assertEqual(first['pricing']['input_usd_per_million'],0.13)
        self.assertEqual(first['pricing']['output_usd_per_million'],0.52)
        self.assertEqual(first['pricing']['request_usd'],0)
        self.assertEqual(first['context_length'],128000)
        self.assertEqual(len(called),1)
        self.assertEqual(first['available_for_request'],'not_verified')
        self.assertNotIn('SYNTHETIC_PRIVATE',json.dumps(first))
        paid.assert_not_called()
        search.assert_not_called()

    def test_free_router_never_calls_provider_or_reads_secret(self):
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'0'}),
              patch.object(nova,'key') as key,
              patch.object(nova.urllib.request,'urlopen') as web):
            status=nova.model_live_info('free_auto')
        self.assertEqual(status['status'],'dynamic_router')
        key.assert_not_called()
        web.assert_not_called()

    def test_offline_never_reads_key_or_network(self):
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'1'}),
              patch.object(nova,'key') as key,
              patch.object(nova.urllib.request,'urlopen') as web):
            state=nova.model_live_info('free_gemma')
        self.assertEqual(state['status'],'offline')
        key.assert_not_called()
        web.assert_not_called()

    def test_model_key_strict_allowlist(self):
        for value in ('../../chat','not-a-model','https://example.com',''):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):nova.model_live_info(value)

    def test_provider_404_safe_no_secret_and_cache(self):
        e=urllib.error.HTTPError('https://openrouter.ai/api/v1/model/test',404,
                                 'private-sk-or-v1','',None)
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'0'}),
              patch.object(nova,'MODEL_INFO_CACHE',{}),
              patch.object(nova,'key',return_value='sk-or-private'),
              patch.object(nova.urllib.request,'urlopen',side_effect=e)):
            state=nova.model_live_info('free_gemma')
        self.assertEqual(state['status'],'unavailable')
        self.assertEqual(state['error'],'HTTP 404')
        self.assertNotIn('private',json.dumps(state))

    def test_fixed_request_price_not_mixed_with_per_token_units(self):
        self.assertEqual(nova._price_per_request('0.015'),0.015)
        self.assertEqual(nova._price_per_request('0'),0)
        for value in (True,'NaN','-3',None,'broken'):
            with self.subTest(value=str(value)):
                self.assertIsNone(nova._price_per_request(value))

    def test_nonfinite_and_negative_prices_are_unknown(self):
        for price in (True,'NaN','Infinity','-0.2',None,'broken',1.1):
            with self.subTest(price=price):
                self.assertIsNone(nova._price_per_million(price))
        self.assertEqual(nova._price_per_million('0'),0.0)
        self.assertEqual(nova._price_per_million('0.00000003'),0.03)


class QuotaMeaningTests(unittest.TestCase):
    def test_openrouter_null_key_cap_has_no_unlimited_balance_claim(self):
        raw={'data':{'usage_monthly':0.048,'limit':None,'limit_remaining':None,
                     'free_model_daily_requests':{'used':3,'limit':50,'remaining':47},
                     'effective_budget':{'scope':'api_key','limit_usd':10.0,
                                         'remaining_usd':9.95}}}
        with (patch.object(nova,'key',return_value='synthetic'),
              patch.object(nova,'_usage_get',return_value=raw)):
            x=nova._openrouter_usage()
        self.assertEqual(x['key']['limit_status'],'no_key_cap')
        self.assertIsNone(x['key']['spend_remaining_usd'])
        self.assertEqual(x['key']['effective_budget']['remaining_usd'],9.95)

    def test_unreported_vs_null_quota(self):
        for data,status in [
            ({'usage_monthly':0.01},'unreported'),
            ({'usage_monthly':0.01,'limit':None},'no_key_cap'),
            ({'usage_monthly':0.01,'limit':5},'limited')
        ]:
            with self.subTest(data=data):
                with (patch.object(nova,'key',return_value='synthetic'),
                      patch.object(nova,'_usage_get',return_value={'data':data})):
                    got=nova._openrouter_usage()
                self.assertEqual(got['key']['limit_status'],status)

    def test_tavily_key_without_own_limit_keeps_account_limit(self):
        data={'account':{'plan_usage':3,'plan_limit':1000,'current_plan':'Researcher'},
              'key':{'usage':3,'limit':None}}
        with (patch.object(nova,'tavily_key',return_value='synthetic'),
              patch.object(nova,'_usage_get',return_value=data)):
            got=nova._tavily_usage()
        self.assertEqual(got['key']['limit_status'],'not_set')
        self.assertEqual(got['account']['remaining_credits'],997)
        self.assertIsNone(got['key']['remaining_credits'])


class SafeExportTests(unittest.TestCase):
    def test_export_only_chat_and_no_memories_keys_cost_or_files(self):
        with TemporaryDirectory() as folder:
            base=Path(folder)
            with (patch.object(nova,'DATA',base),
                  patch.object(nova,'DB_PATH',base/'synthetic.sqlite3')):
                with nova.db() as con:
                    con.execute("INSERT INTO chat(role,content,ts) VALUES (?,?,?)",
                                ('user','Pergunta sintética','2026-11-11 08:00:00'))
                    con.execute("INSERT INTO chat(role,content,ts) VALUES (?,?,?)",
                                ('assistant','Resposta sintética','2026-11-11 08:00:01'))
                    con.execute("INSERT INTO memories(content) VALUES (?)",
                                ('SECRETO-EM-MEMORIA',))
                    con.execute("INSERT INTO cost(month,model,usd,source) VALUES (?,?,?,?)",
                                ('2026-11','private-billing',0.2,'DEBIT-PRIVATE'))
                    con.commit()
                report=nova.export_chat()
        self.assertEqual(report['format'],'nova-chat-export-v1')
        self.assertEqual(report['message_count'],2)
        self.assertEqual(report['messages'][0]['role'],'user')
        contents=json.dumps(report)
        self.assertNotIn('SECRETO-EM-MEMORIA',contents)
        self.assertNotIn('DEBIT-PRIVATE',contents)
        self.assertNotIn('private-billing',contents)
        self.assertFalse(report['truncated'])

    def test_export_reports_older_records_without_deleting_them(self):
        with TemporaryDirectory() as folder:
            base=Path(folder)
            with (patch.object(nova,'DATA',base),
                  patch.object(nova,'DB_PATH',base/'synthetic.sqlite3')):
                with nova.db() as con:
                    con.executemany("INSERT INTO chat(role,content) VALUES (?,?)",
                                    [('user','linha '+str(i)) for i in range(12)])
                    con.commit()
                report=nova.export_chat(5)
                with nova.db() as con:
                    total=con.execute("SELECT COUNT(*) FROM chat").fetchone()[0]
        self.assertEqual(report['message_count'],5)
        self.assertEqual(report['total_chat_rows'],12)
        self.assertTrue(report['truncated'])
        self.assertEqual(report['messages'][-1]['content'],'linha 11')
        self.assertEqual(total,12)


class ModelUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui=(Path(__file__).resolve().parents[1]/'index.html').read_text('utf-8')
        cls.server=(Path(__file__).resolve().parents[1]/'server.py').read_text('utf-8')

    def test_catalog_compact_and_no_live_provider_call_on_load(self):
        self.assertIn("className='model-compact'",self.ui)
        self.assertIn("document.createElement('details')",self.ui)
        self.assertIn("get('/api/models/live?key='+encodeURIComponent(item.key))",self.ui)
        self.assertEqual(self.ui.count("get('/api/models/live?key='+encodeURIComponent(item.key))"),1)
        self.assertIn("check.addEventListener('click'",self.ui)
        self.assertIn("available_for_request",self.server)

    def test_sensitive_filter_invalidates_old_choice(self):
        self.assertIn("function invalidateAdvisor()",self.ui)
        self.assertIn("adviserSequence++",self.ui)
        self.assertIn("if(serial!==adviserSequence)return;",self.ui)
        self.assertIn("if($('advisorSensitive').checked&&adviserModelKey.startsWith('free_'))",self.ui)

    def test_local_export_is_explicit_and_download_only(self):
        self.assertIn('id="exportChatBtn"',self.ui)
        self.assertIn("window.confirm(",self.ui)
        self.assertIn("get('/api/chat/export')",self.ui)
        self.assertIn("URL.createObjectURL(blob)",self.ui)
        self.assertIn("URL.revokeObjectURL(url)",self.ui)
        self.assertIn("elif route=='/api/chat/export':",self.server)

    def test_limits_disambiguated_in_ui(self):
        self.assertIn('Sem teto próprio da chave',self.ui)
        self.assertIn('Não é o saldo da conta',self.ui)
        self.assertIn('report.cached',self.ui)


if __name__=='__main__':unittest.main()
