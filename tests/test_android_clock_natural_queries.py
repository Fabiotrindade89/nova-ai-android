"""NOVA Android: real OPPO natural date/time questions; no network or credentials."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from pathlib import Path
import sys
import unittest

PY = Path(__file__).resolve().parents[1] / "android-prototype/app/src/main/python"
if (PY / "nova_android_intelligence.py").is_file():
    sys.path.insert(0, str(PY))
    import nova_android_intelligence as brain
else:
    brain = None


@unittest.skipUnless(brain is not None, "Android-only source absent in Termux smoke")
class NaturalDeviceClockTests(unittest.TestCase):
    def test_exact_oppo_phrases_use_device_clock_not_remote_model(self):
        instant = datetime(2026, 11, 22, 20, 59, tzinfo=timezone.utc)
        cases = {
            "Tens acesso a data de hoje ?": ("domingo, 22 de novembro de 2026",),
            "Tens acesso à data de hoje?": ("domingo, 22 de novembro de 2026",),
            "E agora consegues ver as horas e data ?":
                ("domingo, 22 de novembro de 2026", "20:59"),
            "E agora consegues ver as horas e a data?":
                ("domingo, 22 de novembro de 2026", "20:59"),
            "Consegues dizer-me a data e as horas atuais?":
                ("domingo, 22 de novembro de 2026", "20:59"),
            "Já tens acesso à hora atual?": ("20:59",),
            "Sabes a data de hoje?": ("domingo, 22 de novembro de 2026",),
            "Podes consultar as horas agora?": ("20:59",),
        }
        for question, fragments in cases.items():
            with self.subTest(question=question):
                result = brain.local_calendar_answer(question, now=instant)
                self.assertIsInstance(result, str)
                for fragment in fragments:
                    self.assertIn(fragment, result)
                self.assertIn("relógio do dispositivo", result)

    def test_no_clock_hijack_for_other_places_or_other_meanings(self):
        instant = datetime(2026, 11, 22, 20, 59, tzinfo=timezone.utc)
        examples = (
            "Tens acesso à data de nascimento do presidente?",
            "Tens acesso à data de amanhã?",
            "Tens acesso à data do documento?",
            "E agora consegues ver as horas em Tóquio?",
            "E agora consegues ver a data em Nova Iorque?",
            "Sabes o que significa data e hora em Python?",
            "Consegues calcular as horas extras?",
            "Quanto tempo falta para a meia-noite?",
            "E agora?",
            "Que horas são em Lisboa?",
        )
        for question in examples:
            with self.subTest(question=question):
                self.assertIsNone(brain.local_calendar_answer(question, now=instant))

    def test_local_timezone_is_used_for_local_time(self):
        clock = datetime(2026, 11, 22, 21, 59,
                         tzinfo=timezone(timedelta(hours=1)))
        result = brain.local_calendar_answer(
            "E agora consegues ver as horas e data?", now=clock)
        self.assertIn("21:59", result)
        self.assertIn("domingo, 22 de novembro de 2026", result)


if __name__ == "__main__":
    unittest.main()
