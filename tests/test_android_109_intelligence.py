"""NOVA Android 1.0.9 contract tests, offline and zero-provider cost."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
PY = ROOT / "android-prototype/app/src/main/python"
if (PY / "nova_android_intelligence.py").is_file():
    sys.path.insert(0, str(PY))
    import nova_android_intelligence as brain
else:
    brain = None


@unittest.skipUnless(brain is not None, "Android-only module absent from installed Termux copy")
class AndroidIntelligenceTests(unittest.TestCase):

    def test_explicit_manual_model_or_disabled_router_never_switched(self):
        for model in ("free_auto", "free_nemotron", "free_gemma",
                      "paid_luna", "paid_deepseek", "paid_sonnet"):
            for enabled in (False, 0, "true", None):
                with self.subTest(model=model, enabled=enabled):
                    out = brain.route_free("Corrige bug Python", model, enabled)
                    self.assertEqual(out["selected"], model)
                    self.assertFalse(out["automatic_paid"])

    def test_opt_in_router_only_chooses_existing_free_options(self):
        examples = (
            ("Corrige o bug em Python e explica as funções", "free_nemotron"),
            ("Quem é o rei de Espanha?", "free_gemma"),
            ("Quero discutir como aprender filosofia", "free_auto"),
        )
        for prompt, expected in examples:
            with self.subTest(prompt=prompt):
                actual = brain.route_free(prompt, "free_auto", True)
                self.assertEqual(actual["selected"], expected)
                self.assertIn(actual["selected"], brain._ROUTABLE)
                self.assertFalse(actual["automatic_paid"])
        self.assertEqual(
            brain.route_free("Corrige bug Python", "paid_sonnet", True)["selected"],
            "paid_sonnet")

    def test_freshness_never_turns_on_search_or_claims_verification(self):
        for q, category in (
            ("Quantos títulos tem o Benfica este ano?", "desporto"),
            ("Quem é o presidente de Espanha?", "cargos"),
            ("Qual o preço do euro em dólares?", "precos"),
        ):
            with self.subTest(q=q):
                out=brain.freshness_risk(q, False)
                self.assertEqual(out["status"], "not_checked_mutable")
                self.assertEqual(out["category"], category)
                self.assertIn("desligada", out["notice"])
                self.assertIn("não foram verificados", out["notice"])
                self.assertEqual(brain.freshness_risk(q, True)["status"], "web_enabled")
        self.assertEqual(
            brain.freshness_risk("Explica o teorema de Pitágoras", False)["status"],
            "not_applicable")

    def test_device_calendar_answers_without_model_clock_hallucination(self):
        clock = datetime(2026, 11, 13, 17, 20, tzinfo=timezone.utc)
        for query in ("Que dia é hoje ?", "Qual é a data de hoje?",
                      "Em que dia estamos?"):
            with self.subTest(query=query):
                answer = brain.local_calendar_answer(query, now=clock)
                self.assertIn("sexta-feira, 13 de novembro de 2026", answer)
                self.assertIn("relógio do dispositivo", answer)
        for query in ("Que dia foi ontem?", "Hoje é dia de eleições?",
                      "Que dia é hoje na Austrália?"):
            self.assertIsNone(brain.local_calendar_answer(query, now=clock))
        with self.assertRaises(TypeError):
            brain.local_calendar_answer("Que dia é hoje?", now="2026-11-13")

    def test_device_date_and_time_queries_are_answered_locally(self):
        clock = datetime(2026, 11, 22, 17, 11, tzinfo=timezone.utc)
        for query in (
            "Que dia e horas são neste momento ?",
            "Que dia e horas são agora?",
            "Que horas são?",
            "Que horas são agora?",
            "Qual é a hora atual?",
            "Qual é a data e hora atual?",
        ):
            with self.subTest(query=query):
                answer = brain.local_calendar_answer(query, now=clock)
                self.assertIsNotNone(answer)
                self.assertIn("17:11", answer)
                self.assertIn("relógio do dispositivo", answer)
                if "dia e" in query.lower() or "data e" in query.lower():
                    self.assertIn("domingo, 22 de novembro de 2026", answer)
        for query in (
            "Que horas são em Tóquio?",
            "Que dia e horas são em Nova Iorque?",
            "Como ler as horas?",
            "Que dia e horas são amanhã?",
        ):
            with self.subTest(query=query):
                self.assertIsNone(brain.local_calendar_answer(query, now=clock))

    def test_offline_president_snapshot_is_scoped_and_expires(self):
        clock = datetime(2026, 11, 13, 17, 20, tzinfo=timezone.utc)
        explicit = brain.portugal_president_snapshot_answer(
            "Quem é o presidente de Portugal?", now=clock)
        self.assertIn("António José Seguro", explicit)
        self.assertIn("13 de novembro de 2026", explicit)
        self.assertIn("não foi novamente consultada", explicit)
        contextual = brain.portugal_president_snapshot_answer(
            "Quem é o seu presidente?", context="Portugal não tem rei.", now=clock)
        self.assertIn("António José Seguro", contextual)
        self.assertIsNone(brain.portugal_president_snapshot_answer(
            "Quem é o seu presidente?", context="Quem ganhou a Taça de Espanha?",
            now=clock))
        self.assertIsNone(brain.portugal_president_snapshot_answer(
            "Quem é o presidente de Espanha?", context="Portugal", now=clock))
        expired = brain.portugal_president_snapshot_answer(
            "Quem é o presidente de Portugal?",
            now=datetime(2027, 1, 10, tzinfo=timezone.utc))
        self.assertIn("pesquisa online está desligada", expired)
        self.assertNotIn("António José Seguro", expired)
        self.assertIsNone(brain.portugal_president_snapshot_answer(
            "Explica o sistema eleitoral de Portugal", now=clock))

    def test_no_approved_note_is_added_without_explicit_consent(self):
        with sqlite3.connect(":memory:") as con:
            with self.assertRaisesRegex(ValueError, "aprovação explícita"):
                brain.add_note(con,topic="Benfica Porto títulos",
                               fact="Uma correção de valores mutáveis.")
            brain.init_db(con)
            self.assertEqual(brain.list_notes(con),[])
            self.assertEqual(brain.notes_context(con,"Benfica"),"")

    def test_approved_note_persists_is_retrieved_and_deleted(self):
        with TemporaryDirectory() as folder:
            path=Path(folder)/"nova.sqlite3"
            with sqlite3.connect(path) as con:
                n=brain.add_note(con,
                    topic="Benfica FC Porto títulos futebol",
                    fact="Os títulos nacionais devem ser distinguidos dos troféus totais.",
                    source_url="https://www.ligaportugal.pt/",
                    needs_recheck=True,approved=True)
                self.assertEqual(n["origin"],"owner_explicit_approval")
                self.assertEqual(len(brain.list_notes(con)),1)
                text=brain.notes_context(con,"Quantos títulos Benfica Porto?")
                self.assertIn("NÃO verificados independentemente",text)
                self.assertIn("Pode exigir nova verificação",text)
                self.assertEqual(brain.notes_context(con,"A primavera e o verão"),"")
            with sqlite3.connect(path) as con:
                self.assertEqual(len(brain.list_notes(con)),1)
                with self.assertRaisesRegex(ValueError, "confirmação explícita"):
                    brain.delete_note(con,note_id=n["id"],approved=False)
                self.assertEqual(len(brain.list_notes(con)),1)
                brain.delete_note(con,note_id=n["id"],approved=True)
                self.assertEqual(brain.list_notes(con),[])

    def test_note_input_bounds_https_and_untrusted_paths(self):
        with sqlite3.connect(":memory:") as con:
            tests=(
                dict(topic="ok",fact="Informação suficientemente longa."),
                dict(topic="válido",fact="curto"),
                dict(topic="válido",fact="Uma informação longa.",source_url="http://example.com"),
                dict(topic="válido",fact="Uma informação longa.",source_url="https://user:secret@example.com/path"),
                dict(topic="válido",fact="Uma informação longa.",needs_recheck="yes"),
            )
            # The private note table is small, but no file path is accepted.
            for item in tests:
                with self.subTest(item=item):
                    with self.assertRaises(ValueError):
                        brain.add_note(con, approved=True, **item)
            self.assertEqual(brain.list_notes(con),[])

if __name__ == "__main__":
    unittest.main()
