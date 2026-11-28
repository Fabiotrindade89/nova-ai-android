"""Android-only research relevance regression. No live network or model API."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import http.server
import json
import sys
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "android-prototype/app/src/main/python"
if (PY / "integrated_bootstrap.py").is_file() and (
        PY / "nova_android_relevance.py").is_file():
    sys.path.insert(0, str(PY))
    import integrated_bootstrap as beta
    import nova_android_relevance as rel
else:
    beta = None
    rel = None
import server as nova

QUESTION = "Qual é o clube com mais títulos de futebol em Portugal?"
JUNK = [
    {"title":"La última respuesta en español",
     "url":"https://example.org/respuesta",
     "snippet":"respuestas en español sobre otro tema"},
    {"title":"Vídeo no YouTube",
     "url":"https://youtube.com/watch?v=example",
     "snippet":"A última resposta, série de televisão"},
    {"title":"Reel Instagram",
     "url":"https://instagram.com/reel/example",
     "snippet":"A última resposta, dicas e vídeos"},
    {"title":"ENEM: calendário",
     "url":"https://example.com/enem",
     "snippet":"Dicas para provas escolares no Brasil"},
    {"title":"Recuperar conta Google",
     "url":"https://support.google.com/accounts/answer/example",
     "snippet":"Dicas de segurança e palavra-passe"},
    {"title":"Ferramenta de tradução",
     "url":"https://example.net/translation",
     "snippet":"Traduzir textos entre português e espanhol"},
]
RELEVANT = [
    {"title":"Benfica tem 38 campeonatos nacionais",
     "url":"https://example.org/futebol-benfica",
     "snippet":"Benfica e FC Porto no palmarés do futebol em Portugal"},
    {"title":"FC Porto conquista 31.º campeonato em 2025/26",
     "url":"https://example.org/porto",
     "snippet":"FC Porto conquista título nacional da Primeira Liga"},
]


@unittest.skipUnless(beta is not None and rel is not None,
                     "Android package absent from installed Termux smoke fixture")
class RelevanceTests(unittest.TestCase):
    def tearDown(self):
        for field in ("chat","research","question","search_attempts",
                      "search_accepted","search_discarded","model"):
            if hasattr(beta._PAID_REQUEST,field):
                delattr(beta._PAID_REQUEST,field)

    def test_six_unrelated_search_results_all_rejected(self):
        report=rel.filter_results(QUESTION,JUNK)
        self.assertEqual(report["retrieved"],6)
        self.assertEqual(report["accepted"],0)
        self.assertEqual(report["discarded"],6)
        self.assertEqual(report["sources"],[])
        self.assertFalse(report["source_relevance_is_fact_check"])

    def test_relevant_portuguese_results_preserved_without_changed_urls(self):
        report=rel.filter_results(QUESTION,RELEVANT+JUNK)
        self.assertEqual(report["accepted"],2)
        self.assertEqual(report["discarded"],6)
        self.assertEqual(report["sources"],RELEVANT)
        self.assertIs(report["sources"][0],RELEVANT[0])

    def test_football_followup_refines_existing_second_query(self):
        q=QUESTION
        improved=rel.topical_followup(q,q+" documentação oficial",year=2026)
        self.assertIn("Benfica FC Porto Sporting",improved)
        self.assertIn("2026",improved)
        self.assertIn("Taça",improved)
        self.assertLessEqual(len(improved),145)
        unchanged=rel.topical_followup(
            "Como instalar Python no OPPO?", "Python instalação oficial",
            year=2026)
        self.assertEqual(unchanged,"Python instalação oficial")
        past=rel.topical_followup(
            "Qual clube tem mais títulos de futebol em 2018?",
            "original",year=2026)
        self.assertNotIn("2026",past)

    def test_filter_conservative_generic_query_and_no_side_effect(self):
        self.assertTrue(rel.relevance(
            "Quem é o rei de Espanha?",
            {"title":"Filipe VI é rei de Espanha","snippet":""})["relevant"])
        self.assertFalse(rel.relevance(
            "Quem é o rei de Espanha?",JUNK[0])["relevant"])
        self.assertEqual(JUNK[0]["url"],"https://example.org/respuesta")

    def test_only_authenticated_research_chat_is_filtered(self):
        class Stub:
            def __init__(self):self.calls=0
            def web_search(self,query):
                self.calls+=1
                return list(JUNK),"mock",None
        stub=Stub()
        beta._android_relevance_search(stub)
        self.assertEqual(len(stub.web_search("X")[0]),6)
        beta._PAID_REQUEST.chat=True
        beta._PAID_REQUEST.research=True
        beta._PAID_REQUEST.question=QUESTION
        out,engine,error=stub.web_search(QUESTION)
        self.assertEqual(out,[])
        self.assertEqual(engine,"mock")
        self.assertIn("sem relação",error)
        self.assertEqual(beta._PAID_REQUEST.search_attempts,1)
        self.assertEqual(beta._PAID_REQUEST.search_discarded,6)
        self.assertEqual(beta._PAID_REQUEST.search_accepted,0)
        beta._android_relevance_search(stub)
        self.assertEqual(stub.calls,2)  # no added search request

    def test_no_relevant_mutable_sources_blocks_provider_and_cost(self):
        provider_calls=[]
        def fake_web(query):
            return list(JUNK),"mock",None
        def fake_provider(payload):
            provider_calls.append(payload)
            raise AssertionError("must never send model request for junk results")
        with TemporaryDirectory() as folder:
            data=Path(folder)/"nova_data"
            with patch.object(nova,"DATA",data), \
                 patch.object(nova,"DB_PATH",data/"nova.sqlite3"), \
                 patch.object(nova,"web_search",fake_web), \
                 patch.object(nova,"post_remote",fake_provider), \
                 patch.object(nova,"PORT",0):
                beta._android_relevance_search(nova)
                beta._protect_paid_inference(nova)
                handler=beta._handler_class(nova,"relevance-test-secret")
                server=http.server.ThreadingHTTPServer(("127.0.0.1",0),handler)
                nova.PORT=server.server_address[1]
                thread=threading.Thread(target=server.serve_forever,daemon=True)
                thread.start()
                try:
                    body={"message":QUESTION,"research":True,"deep":True,
                          "model":"free_auto"}
                    req=urllib.request.Request(
                        f"http://127.0.0.1:{nova.PORT}/api/chat",method="POST",
                        data=json.dumps(body).encode(),
                        headers={"Content-Type":"application/json",
                                 "Cookie":"nova_session=relevance-test-secret"},
                    )
                    with self.assertRaises(urllib.error.HTTPError) as err:
                        urllib.request.urlopen(req,timeout=7)
                    self.assertEqual(err.exception.code,422)
                    response=json.loads(err.exception.read().decode())
                    self.assertEqual(response["code"],"search_no_relevant_sources")
                    self.assertFalse(response["provider_request_completed"])
                    self.assertFalse(response["automatic_retry"])
                    self.assertIn("sem fontes relevantes",response["error"])
                    self.assertEqual(provider_calls,[])
                    self.assertEqual(nova.spend(),0)
                    self.assertEqual(nova.history(),[])
                finally:
                    server.shutdown()
                    server.server_close()
                    thread.join(timeout=3)


if __name__=="__main__":
    unittest.main()
