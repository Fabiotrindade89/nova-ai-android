"""NOVA app authorship and provider-model provenance: local, cost-free fixtures."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server as srv


class IdentityTruthTests(unittest.TestCase):
    def test_exact_self_identity_queries_skip_web_and_old_notes(self):
        for prompt in ('Quem te desenvolveu ?', 'Quem te criou?', 'Quem criou a NOVA AI?',
                       'Qual o modelo que usas?', 'Que modelo usas?'):
            with self.subTest(prompt=prompt):
                self.assertTrue(srv.is_nova_identity_question(prompt))
        for prompt in ('Quem desenvolveu o DeepSeek?', 'Quem criou o Chelsea?',
                       'Pesquisa quem criou a NOVA AI', 'Que modelo saiu hoje?'):
            with self.subTest(prompt=prompt):
                self.assertFalse(srv.is_nova_identity_question(prompt))

    def test_identity_source_and_active_model_are_in_provider_payload(self):
        with tempfile.TemporaryDirectory(prefix='nova-identity-test-') as folder:
            data = Path(folder)
            model_reply = {
                'choices': [{'message': {'content': 'A NOVA é um projeto pessoal.'},
                             'finish_reason': 'stop'}],
                'usage': {'prompt_tokens': 240, 'completion_tokens': 15, 'cost': 0},
            }
            with patch.object(srv, 'DATA', data), \
                 patch.object(srv, 'DB_PATH', data / 'synthetic.sqlite3'), \
                 patch.object(srv, 'KEY_FILE', data / 'missing.key'), \
                 patch.object(srv, 'ddg_search') as ddg, \
                 patch.object(srv.ni, 'collect') as collect, \
                 patch.object(srv, 'knowledge_relevant') as old_notes, \
                 patch.object(srv, 'post_remote', return_value=model_reply) as remote:
                result = srv.generate('Quem te desenvolveu ?', True, 'rapido', deep=True)
                self.assertEqual(result['answer'], 'A NOVA é um projeto pessoal.')
                ddg.assert_not_called()
                collect.assert_not_called()
                old_notes.assert_not_called()
                remote.assert_called_once()
                sent = remote.call_args.args[0]
                self.assertEqual(sent['model'], srv.MODELS['rapido']['id'])
                system = '\n'.join(msg['content'] for msg in sent['messages']
                                   if msg['role'] == 'system')
                self.assertIn('IDENTIDADE CONFIGURADA DESTA INSTÂNCIA NOVA', system)
                self.assertIn('projeto pessoal criado e mantido', system)
                self.assertIn('assistência de ChatGPT e Codex', system)
                self.assertIn(srv.MODELS['rapido']['id'], system)
                self.assertIn('modelo solicitado nesta pergunta à OpenRouter', system)
                self.assertIn('Distingue o autor da aplicação', system)
                self.assertFalse(result['research_requested'])

    def test_explicit_web_research_about_model_still_uses_web(self):
        with tempfile.TemporaryDirectory(prefix='nova-identity-web-') as folder:
            data = Path(folder)
            with patch.object(srv, 'DATA', data), \
                 patch.object(srv, 'DB_PATH', data / 'synthetic.sqlite3'), \
                 patch.object(srv, 'ddg_search', return_value=([], 'fixture', 'no result')) as ddg, \
                 patch.object(srv, 'post_remote') as paid:
                answer = srv.generate('Pesquisa quem criou a NOVA AI', True,
                                      'principal', deep=False)
                self.assertFalse(answer['research_ok'])
                self.assertEqual(answer['cost_usd'], 0)
                ddg.assert_called_once()
                paid.assert_not_called()


if __name__ == '__main__':
    unittest.main()
