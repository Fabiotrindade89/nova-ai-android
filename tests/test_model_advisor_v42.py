"""Offline acceptance: model recommendations never execute remote requests."""
import json
from pathlib import Path
from unittest.mock import patch
import unittest

import server as nova


class LocalModelAdvisorTests(unittest.TestCase):
    def test_model_catalog_matches_current_config_without_secrets(self):
        with (patch.object(nova, "post_remote") as paid,
              patch.object(nova, "key") as key,
              patch.object(nova, "tavily_key") as search):
            report=nova.model_catalog()
        self.assertEqual({m["key"] for m in report["models"]},set(nova.MODELS))
        self.assertFalse(report["auto_switch"])
        self.assertEqual(report["price_basis"],"tarifas_configuradas_nao_confirmadas_em_tempo_real")
        for m in report["models"]:
            self.assertEqual(m["model_id"],nova.MODELS[m["key"]]["id"])
            self.assertEqual(m["availability"],"not_checked")
            self.assertEqual(m["configured_input_usd_per_million"],nova.MODELS[m["key"]]["input"])
            self.assertEqual(m["configured_output_usd_per_million"],nova.MODELS[m["key"]]["output"])
        key.assert_not_called()
        paid.assert_not_called()
        search.assert_not_called()

    def test_advisor_never_auto_switches_or_generates(self):
        with (patch.object(nova, "post_remote") as paid,
              patch.object(nova, "generate") as gen,
              patch.object(nova, "web_search") as web):
            for task in nova.MODEL_TASKS:
                for priority in nova.MODEL_PRIORITIES:
                    for sensitive in (False,True):
                        with self.subTest(task=task,priority=priority,sensitive=sensitive):
                            advice=nova.model_advice(task,priority,sensitive)
                            self.assertIn(advice["recommended_key"],nova.MODELS)
                            self.assertFalse(advice["auto_switch"])
                            self.assertEqual(advice["paid_api_calls"],0)
                            self.assertEqual(advice["basis"],"heuristica_local_nao_benchmark")
                            if sensitive:
                                self.assertFalse(advice["recommended_key"].startswith("free_"))
                                self.assertTrue(all(not k.startswith("free_") for k in advice["alternatives"]))
            paid.assert_not_called()
            gen.assert_not_called()
            web.assert_not_called()

    def test_free_priority_and_sensitive_data_constraint(self):
        free=nova.model_advice("programacao","gratuito",False)
        self.assertEqual(free["recommended_key"],"free_nemotron")
        self.assertIn("dispon",free["warning"])
        general=nova.model_advice("conversa","gratuito",False)
        self.assertEqual(general["recommended_key"],"free_gemma")
        sensitive=nova.model_advice("programacao","gratuito",True)
        self.assertEqual(sensitive["recommended_key"],"economico")
        self.assertIn("sensíveis",sensitive["warning"])

    def test_invalid_task_priority_sensitive_type_rejected(self):
        for args in (("hacking","equilibrio",False),
                     ("conversa","creditos-ilimitados",False),
                     ("conversa","gratuito","false"),
                     ("conversa","economia",None)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):
                    nova.model_advice(*args)

    def test_provider_failure_codes_sanitized_no_retry(self):
        expect={400:"invalid_request",401:"authentication",402:"billing",
                403:"permission",404:"model_unavailable",413:"context_too_large",
                429:"rate_limit",500:"upstream",503:"upstream",599:"upstream"}
        for code,kind in expect.items():
            with self.subTest(code=code):
                state=nova.provider_http_failure(code)
                self.assertEqual(state["reason_code"],kind)
                self.assertFalse(state["automatic_retry"])
                self.assertIn("HTTP "+str(code),state["error"])
                self.assertNotIn("Bearer",str(state))
                if code>=500:
                    self.assertEqual(state["request_status"],"unknown")

    def test_model_advice_get_route_and_origin_guard_present(self):
        source=(Path(__file__).resolve().parents[1]/"server.py").read_text(encoding="utf-8")
        self.assertIn("elif route=='/api/models/advice':",source)
        self.assertIn("if not self.trusted_request():return self.json",source)
        self.assertIn("self.json({'catalog': model_catalog()",source)


class ModelAdvisorUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ui=(Path(__file__).resolve().parents[1]/"index.html").read_text(encoding="utf-8")

    def test_ui_explicit_opt_in_not_silent_switch(self):
        self.assertIn('id="modelAdvisorBtn"',self.ui)
        self.assertIn('id="modelAdvisorDrawer"',self.ui)
        self.assertIn('id="advisorSensitive"',self.ui)
        self.assertIn('id="applyRecommendedModel"',self.ui)
        self.assertIn("if(!adviserModelKey)return;",self.ui)
        self.assertIn("$('model').value=adviserModelKey;",self.ui)
        self.assertIn("updateFreeModelNotice",self.ui)
        self.assertIn("Não são testes de desempenho",self.ui)

    def test_ui_no_provider_network_or_paid_api(self):
        self.assertEqual(self.ui.count("get('/api/models/advice'+q)"),1)
        self.assertIn("Aconselhamento local, sem chamada ao modelo",self.ui)
        self.assertNotIn("get('https://openrouter.ai",self.ui)
        self.assertNotIn("fetch('https://openrouter.ai",self.ui)

    def test_ui_preserves_v4_and_usage_dashboard(self):
        for needle in ('id="jumpLatest"','id="usageDrawer"',
                       'id="refreshUsage"',"className='provenance-disclosure'",
                       'id="freeModelNotice"','chatDeliveryReceipt',
                       'showChatDeliveryUnknown'):
            self.assertIn(needle,self.ui)


if __name__=='__main__':
    unittest.main()
