"""Response-first instructions are sent to the provider without hiding web provenance."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server as srv


class AnswerPriorityTests(unittest.TestCase):
    def test_research_prompt_answers_factual_question_before_diagnostics(self):
        with tempfile.TemporaryDirectory(prefix='nova-answer-priority-') as folder:
            root = Path(folder)
            example_sources = [{
                'title': 'Official result', 'url': 'https://www.fifa.com/example',
                'snippet': 'Chelsea won the final', 'read_status': 'read',
                'read_at': '2026-07-13T18:00:00+00:00',
                'page_excerpt': 'Chelsea won the final 3-0.',
                'published_at': None,
            }]
            search_details = [{'query': '2025 world club title',
                               'engine': 'fixture', 'count': 1, 'error': None}]
            simulated = {
                'choices': [{'message': {'content': 'Chelsea.'}, 'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 150, 'completion_tokens': 10, 'cost': 0},
            }
            with patch.object(srv, 'DATA', root), \
                 patch.object(srv, 'DB_PATH', root / 'nova.sqlite3'), \
                 patch.object(srv, 'KEY_FILE', root / 'no-key'), \
                 patch.object(srv.ni, 'collect', return_value=(example_sources, search_details)), \
                 patch.object(srv, 'post_remote', return_value=simulated) as remote:
                result = srv.generate(
                    'Quem foi o campeão mundial de clubes em 2025?',
                    True, 'principal', deep=True)
                self.assertEqual(result['answer'], 'Chelsea.')
                self.assertEqual(remote.call_count, 1)
                messages = remote.call_args.args[0]['messages']
                provenance = [m['content'] for m in messages
                              if m['role'] == 'system' and
                              'ESTADO VERIFICADO PELO SERVIDOR' in m['content']]
                self.assertEqual(len(provenance), 1)
                self.assertIn('começa por responder diretamente à pergunta', provenance[0])
                self.assertIn('não abras a resposta com contagens de pesquisas', provenance[0])
                self.assertIn('o servidor da NOVA pesquisou', provenance[0])
                self.assertIn('1 link(s)', provenance[0])  # synthetic source provenance


if __name__ == '__main__':
    unittest.main()
