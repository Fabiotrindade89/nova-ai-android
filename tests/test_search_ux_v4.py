"""Offline regressions for supported low-cost search, free models and clean chat."""
from pathlib import Path
from unittest.mock import patch
import json
import tempfile
import unittest
import urllib.error

import server as nova

ROOT=Path(__file__).resolve().parents[1]


class Response:
    status=200
    def __init__(self, payload):
        self.payload=json.dumps(payload).encode("utf-8")
    def __enter__(self):return self
    def __exit__(self,*args):return False
    def read(self, limit):return self.payload[:limit]


class SearchUpgradeTests(unittest.TestCase):
    def test_tavily_basic_search_no_raw_content_and_bounded_results(self):
        fixture={"results":[
            {"title":"ESA official","url":"https://www.esa.int","content":"European Space Agency"},
            {"title":"Unsafe local","url":"http://127.0.0.1:18767/secret","content":"never send"},
            {"title":"Bad scheme","url":"javascript:alert(1)","content":"never send"}
        ]}
        sent=[]
        def fake_open(req,timeout):
            sent.append(req)
            return Response(fixture)
        with (patch.object(nova,"tavily_key",return_value="tvly-SYNTHETIC_NOT_A_SECRET"),
              patch.object(nova.urllib.request,"urlopen",side_effect=fake_open)):
            found,engine,error=nova.tavily_search("ESA domain")
        self.assertEqual(engine,"Tavily API")
        self.assertIsNone(error)
        self.assertEqual(found[0]["url"],"https://www.esa.int")
        self.assertLessEqual(len(found),6)
        self.assertEqual(len(sent),1)
        req=sent[0]
        self.assertEqual(req.full_url,nova.TAVILY_SEARCH_URL)
        payload=json.loads(req.data)
        self.assertEqual(payload["search_depth"],"basic")
        self.assertFalse(payload["include_raw_content"])
        self.assertFalse(payload["include_answer"])
        self.assertFalse(payload["include_images"])
        self.assertEqual(payload["max_results"],6)
        self.assertNotIn("tvly-SYNTHETIC",str(payload))

    def test_tavily_preferred_and_ddg_not_called_when_successful(self):
        page=[{"title":"official","url":"https://www.esa.int","snippet":"ESA"}]
        with (patch.object(nova,"tavily_key",return_value="dummy"),
              patch.object(nova,"tavily_search",return_value=(page,"Tavily API",None)) as primary,
              patch.object(nova,"ddg_search") as fallback):
            result=nova.web_search("ESA")
        self.assertEqual(result[1],"Tavily API")
        primary.assert_called_once_with("ESA")
        fallback.assert_not_called()

    def test_tavily_http_202_or_429_falls_back_without_evasion(self):
        page=[{"title":"official","url":"https://www.esa.int","snippet":"ESA"}]
        for code in (202,429):
            with self.subTest(code=code):
                with (patch.object(nova,"tavily_key",return_value="dummy"),
                      patch.object(nova,"tavily_search",return_value=([],"Tavily","HTTP "+str(code))),
                      patch.object(nova,"ddg_search",return_value=(page,"DuckDuckGo",None)) as ddg):
                    got=nova.web_search("ESA")
                self.assertEqual(got[1],"DuckDuckGo")
                ddg.assert_called_once()

    def test_no_tavily_key_uses_existing_ddg(self):
        with (patch.object(nova,"tavily_key",return_value=""),
              patch.object(nova,"tavily_search") as primary,
              patch.object(nova,"ddg_search",return_value=([],"DuckDuckGo","HTTP 202")) as ddg):
            sources,engine,error=nova.web_search("ESA")
        self.assertEqual(sources,[])
        self.assertIn("HTTP 202",error)
        primary.assert_not_called()
        ddg.assert_called_once()

    def test_explicit_search_failure_blocks_provider_and_paid_cost(self):
        with tempfile.TemporaryDirectory() as folder:
            with (patch.object(nova,"DATA",Path(folder)),
                  patch.object(nova,"DB_PATH",Path(folder)/"synthetic.sqlite3"),
                  patch.object(nova,"web_search",return_value=([],"Tavily + DDG","HTTP 202")) as web,
                  patch.object(nova,"post_remote") as paid):
                out=nova.generate("Pesquisa na internet domínio oficial da ESA",
                                  True,"rapido",deep=False)
        self.assertFalse(out["research_ok"])
        self.assertEqual(out["sources"],[])
        self.assertEqual(out["cost_usd"],0)
        self.assertIn("INDISPONÍVEL",out["answer"])
        paid.assert_not_called()
        web.assert_called_once()

    def test_free_models_pricing_and_selected_ids(self):
        self.assertEqual({name for name in nova.MODELS if name.startswith("free_")},
                         {"free_auto","free_nemotron","free_gemma"})
        ids={nova.MODELS[k]["id"] for k in nova.MODELS if k.startswith("free_")}
        self.assertEqual(ids,{"openrouter/free",
                              "nvidia/nemotron-3-ultra-550b-a55b:free",
                              "google/gemma-4-26b-a4b-it:free"})
        for k in ("free_auto","free_nemotron","free_gemma"):
            selected=nova.MODELS[k]
            self.assertTrue(all(selected[field]==0 for field in
                                ("input","output","reserve_in","reserve_out")))
            cost,source,_,_=nova.usage_cost({"usage":{"prompt_tokens":200,
                             "completion_tokens":400}},selected,200,400)
            self.assertEqual(cost,0)
            self.assertEqual(source,"estimate")

    def test_offline_mode_never_loads_tavily_key(self):
        with (patch.dict(nova.os.environ,{"NOVA_OFFLINE":"1",
                                          "TAVILY_API_KEY":"tvly-SYNTHETIC"}),
              patch.object(nova,"TAVILY_KEY_FILE",Path("/nonexistent"))):
            self.assertEqual(nova.tavily_key(),"")


class CleanUIContractTests(unittest.TestCase):
    def test_free_options_and_private_data_notice(self):
        html=(ROOT/"index.html").read_text(encoding="utf-8")
        for name in ("free_auto","free_nemotron","free_gemma"):
            self.assertIn('value="'+name+'"',html)
        self.assertIn('id="freeModelNotice"',html)
        self.assertIn("updateFreeModelNotice()",html)
        self.assertIn('id="model"',html)

    def test_sources_collapsed_and_copy_clean(self):
        html=(ROOT/"index.html").read_text(encoding="utf-8")
        self.assertIn("className='provenance-disclosure'",html)
        self.assertIn("summary.textContent='Fontes e verificações'",html)
        self.assertIn("const content=String(text); // Resposta simples",html)
        self.assertIn('Copiar com fontes',html)
        self.assertIn("node.append(extra)",html)

    def test_jump_latest_and_processing_not_final_output(self):
        html=(ROOT/"index.html").read_text(encoding="utf-8")
        self.assertIn('id="jumpLatest"',html)
        self.assertIn("jumpLatest.addEventListener('click'",html)
        self.assertIn("chat.addEventListener('scroll'",html)
        self.assertIn("const follow=role==='user'||nearLatest()",html)
        self.assertIn("wait.classList.add('message-processing')",html)
        self.assertIn("wait.remove()",html)
        self.assertIn("showChatDeliveryUnknown(e)",html)


if __name__=="__main__":
    unittest.main()
