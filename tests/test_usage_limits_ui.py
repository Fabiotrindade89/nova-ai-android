"""Quota dashboard: read-only provider APIs, no paid inference, no secrets."""
import json
import math
from pathlib import Path
from unittest.mock import patch
import tempfile
import unittest
import urllib.error

import server as nova


class FakeResponse:
    status=200
    def __init__(self,payload):
        self.payload=json.dumps(payload).encode('utf-8')
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self,n):return self.payload[:n]


class ProviderUsageTests(unittest.TestCase):
    def test_both_providers_and_free_daily_quota(self):
        tavily={'account':{'current_plan':'Researcher','plan_usage':49,
                           'plan_limit':1000,'paygo_usage':0},
                'key':{'usage':36,'limit':200}}
        openrouter={'data':{'usage_monthly':1.25,'limit':10.0,
                            'limit_remaining':8.75,'limit_reset':'monthly',
                            'free_model_daily_requests':{'used':12,'limit':50,'remaining':38},
                            'rate_limit':{'requests':1000,'interval':'1h'}}}
        calls=[]
        def fake_open(req,timeout):
            self.assertEqual(req.get_method(),'GET')
            self.assertEqual(timeout,9)
            calls.append(req.full_url)
            self.assertIn('Bearer ',req.get_header('Authorization'))
            return FakeResponse(tavily if req.full_url==nova.TAVILY_USAGE_URL else openrouter)
        with tempfile.TemporaryDirectory() as folder:
            with (patch.dict(nova.os.environ, {'NOVA_OFFLINE': '0'}),
                  patch.object(nova,'DATA',Path(folder)),
                  patch.object(nova,'DB_PATH',Path(folder)/'synthetic.sqlite'),
                  patch.object(nova,'tavily_key',return_value='tvly-SYNTHETIC_HIDDEN'),
                  patch.object(nova,'key',return_value='sk-or-SYNTHETIC_HIDDEN'),
                  patch.object(nova.urllib.request,'urlopen',side_effect=fake_open),
                  patch.object(nova,'post_remote') as paid,
                  patch.object(nova,'web_search') as search):
                result=nova.usage_limits()
        paid.assert_not_called()
        search.assert_not_called()
        self.assertEqual(calls,[nova.TAVILY_USAGE_URL,nova.OPENROUTER_KEY_INFO_URL])
        self.assertEqual(result['tavily']['account']['remaining_credits'],951)
        self.assertEqual(result['tavily']['key']['remaining_credits'],164)
        self.assertEqual(result['openrouter']['key']['spend_remaining_usd'],8.75)
        self.assertEqual(result['openrouter']['free_models']['remaining'],38)
        self.assertEqual(result['openrouter']['key']['limit_reset'],'monthly')
        self.assertTrue(result['no_inference'])
        self.assertNotIn('SYNTHETIC_HIDDEN',json.dumps(result))
        self.assertNotIn('rate_limit',json.dumps(result))

    def test_usage_cache_retains_timestamp_and_avoids_repeated_provider_gets(self):
        synthetic={'checked_at_utc':'2026-11-11T09:00:00Z',
                   'tavily':{'status':'ok','account':{'remaining_credits':999}},
                   'openrouter':{'status':'ok','key':{'monthly_used_usd':0}},
                   'no_inference':True,'no_search':True,'cached':False}
        cache={'fingerprint':None,'at':None,'report':None}
        clock=[100.0]
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'0'}),
              patch.object(nova,'USAGE_CACHE',cache),
              patch.object(nova.time,'monotonic',side_effect=lambda:clock[0]),
              patch.object(nova,'tavily_key',return_value='tvly-SYNTHETIC_PRIVATE'),
              patch.object(nova,'key',return_value='sk-or-SYNTHETIC_PRIVATE'),
              patch.object(nova,'_tavily_usage',return_value=synthetic['tavily']) as tavily,
              patch.object(nova,'_openrouter_usage',return_value=synthetic['openrouter']) as router,
              patch.object(nova,'spend',return_value=0.15)):
            first=nova.usage_limits()
            clock[0]=101.0
            second=nova.usage_limits()
            self.assertFalse(first['cached'])
            self.assertTrue(second['cached'])
            self.assertEqual(first['checked_at_utc'],second['checked_at_utc'])
            self.assertEqual(tavily.call_count,1)
            self.assertEqual(router.call_count,1)
            clock[0]=191.0
            third=nova.usage_limits()
            self.assertFalse(third['cached'])
            self.assertEqual(tavily.call_count,2)
            self.assertEqual(router.call_count,2)
        self.assertNotIn('SYNTHETIC_PRIVATE',json.dumps([first,second,third]))

    def test_usage_cache_invalidated_when_key_changes(self):
        keys=['first-secret','second-secret']
        cache={'fingerprint':None,'at':None,'report':None}
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'0'}),
              patch.object(nova,'USAGE_CACHE',cache),
              patch.object(nova.time,'monotonic',return_value=100),
              patch.object(nova,'tavily_key',side_effect=lambda:keys[0]),
              patch.object(nova,'key',return_value='router-secret'),
              patch.object(nova,'_tavily_usage',return_value={'status':'ok'}) as tavily,
              patch.object(nova,'_openrouter_usage',return_value={'status':'ok'}) as router,
              patch.object(nova,'spend',return_value=0)):
            nova.usage_limits()
            keys[0]='second-secret'
            second=nova.usage_limits()
            self.assertFalse(second['cached'])
            self.assertEqual(tavily.call_count,2)
            self.assertEqual(router.call_count,2)
        self.assertNotIn('secret',json.dumps(second))

    def test_missing_optional_caps_not_invented(self):
        with (patch.object(nova,'tavily_key',return_value='fake'),
              patch.object(nova,'key',return_value='fake'),
              patch.object(nova.urllib.request,'urlopen',side_effect=[
                  FakeResponse({'account':{'current_plan':'Researcher',
                                            'plan_usage':2,'plan_limit':1000},
                                'key':{'usage':2,'limit':None}}),
                  FakeResponse({'data':{'usage_monthly':0.01,'limit':None,
                                        'limit_remaining':None}})])):
            t=nova._tavily_usage()
            o=nova._openrouter_usage()
        self.assertEqual(t['status'],'ok')
        self.assertIsNone(t['key']['remaining_credits'])
        self.assertIsNone(t['key']['limit_credits'])
        self.assertEqual(o['status'],'ok')
        self.assertIsNone(o['key']['spend_limit_usd'])
        self.assertIsNone(o['key']['spend_remaining_usd'])
        self.assertIsNone(o['free_models'])

    def test_provider_error_is_sanitized_and_other_provider_still_checked(self):
        exception=urllib.error.HTTPError(nova.TAVILY_USAGE_URL,429,
                            'tvly-SYNTHETIC_IN_ERROR','',None)
        with (patch.object(nova,'tavily_key',return_value='tvly-SYNTHETIC'),
              patch.object(nova,'key',return_value='sk-or-SYNTHETIC'),
              patch.object(nova.urllib.request,'urlopen',side_effect=[
                   exception,FakeResponse({'data':{'usage_monthly':0}})])):
            t=nova._tavily_usage()
            o=nova._openrouter_usage()
        self.assertEqual(t['status'],'unavailable')
        self.assertEqual(t['error'],'HTTP 429')
        self.assertEqual(o['status'],'ok')
        self.assertNotIn('SYNTHETIC',json.dumps([t,o]))

    def test_invalid_numbers_do_not_become_fake_remaining(self):
        for value in (True,float('nan'),float('inf'),-1,'100',None):
            with self.subTest(value=str(value)):
                self.assertIsNone(nova._quota_number(value))
        self.assertIsNone(nova._quota_remaining(None,50))
        self.assertEqual(nova._quota_remaining(10,30),0)

    def test_offline_makes_zero_remote_calls_and_reads_no_keys(self):
        with (patch.dict(nova.os.environ,{'NOVA_OFFLINE':'1'}),
              patch.object(nova,'key') as key,
              patch.object(nova,'tavily_key') as tavily,
              patch.object(nova.urllib.request,'urlopen') as remote):
            response=nova.usage_limits()
        self.assertEqual(response['openrouter']['status'],'offline')
        self.assertEqual(response['tavily']['status'],'offline')
        remote.assert_not_called()
        key.assert_not_called()
        tavily.assert_not_called()

    def test_no_key_has_informative_status(self):
        with (patch.object(nova,'tavily_key',return_value=''),
              patch.object(nova,'key',return_value=''),
              patch.object(nova.urllib.request,'urlopen') as remote):
            self.assertEqual(nova._tavily_usage()['status'],'not_configured')
            self.assertEqual(nova._openrouter_usage()['status'],'not_configured')
        remote.assert_not_called()


class UsageUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page=(Path(__file__).resolve().parents[1]/'index.html').read_text(encoding='utf-8')
        cls.server=(Path(__file__).resolve().parents[1]/'server.py').read_text(encoding='utf-8')

    def test_menu_drawer_manual_refresh_only(self):
        self.assertIn('id="usageBtn"',self.page)
        self.assertIn('id="usageDrawer"',self.page)
        self.assertIn('id="refreshUsage"',self.page)
        self.assertIn("get('/api/usage/limits')",self.page)
        self.assertEqual(self.page.count("get('/api/usage/limits')"),1)
        self.assertIn("'usageBtn').onclick",self.page)
        self.assertIn("'refreshUsage').onclick",self.page)
        self.assertNotIn("usage_limits()\n",self.server.split("def do_GET",1)[0])

    def test_backend_route_does_not_leak_credentials(self):
        self.assertIn("elif route=='/api/usage/limits':",self.server)
        self.assertNotIn("token':",self.server.split('def usage_limits():')[1].split('class Handler')[0])
        self.assertIn("self.trusted_request()",self.server)

    def test_frontend_has_separate_official_and_estimated_displays(self):
        self.assertIn("result.tavily||{}",self.page)
        self.assertIn("result.openrouter||{}",self.page)
        self.assertIn("result.local||{}",self.page)
        self.assertIn("Não disponível",self.page)
        self.assertIn("limite diário",self.page)
        self.assertIn("local",self.page)


if __name__=='__main__':
    unittest.main()
