"""Regression: NOVA must not research job interviews when asked about itself."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import server


REPLY = {'choices': [{'message': {'content': 'Sou a NOVA, uma aplicação pessoal.'}}],
         'usage': {'prompt_tokens': 45, 'completion_tokens': 30, 'cost': 0.0001}}


class SelfCapabilitiesSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        data = Path(self.temp.name)
        p1 = patch.object(server, 'DATA', data)
        p2 = patch.object(server, 'DB_PATH', data / 'nova.sqlite3')
        p1.start()
        p2.start()
        self.addCleanup(p1.stop)
        self.addCleanup(p2.stop)

    def test_self_questions_recognized_conservatively(self):
        positives = (
            'Quais são os teus pontos fortes e fracos?',
            'O que és capaz de fazer?',
            'NOVA, quais são as tuas capacidades?',
            'Quais são as limitações da NOVA AI?',
            'Que ferramentas tens?',
            'O que consegues fazer?',
        )
        for message in positives:
            with self.subTest(message=message):
                self.assertTrue(server.is_self_capability_question(message))
        negatives = (
            'Dá-me exemplos de pontos fortes e fracos numa entrevista de emprego',
            'Quais são os meus pontos fortes e fracos?',
            'Como melhorar as minhas capacidades de comunicação?',
            'Quais as capacidades do ChatGPT?',
            'Pesquisa as capacidades da NOVA na internet',
            'Consulta fontes sobre as limitações da NOVA',
            'Quero investigar as capacidades da NOVA com fontes',
        )
        for message in negatives:
            with self.subTest(message=message):
                self.assertFalse(server.is_self_capability_question(message))

    def test_default_web_skipped_but_provider_receives_true_local_capabilities(self):
        with (patch.object(server, 'ddg_search') as search,
              patch.object(server.ni, 'collect') as collect,
              patch.object(server, 'knowledge_relevant') as notes,
              patch.object(server, 'post_remote', return_value=REPLY) as provider):
            response = server.generate(
                'Quais são os teus pontos fortes e fracos?',
                True, 'principal', deep=True,
            )
        search.assert_not_called()
        collect.assert_not_called()
        notes.assert_not_called()
        self.assertIsNone(response['search_query'])
        self.assertEqual(response['sources'], [])
        self.assertFalse(response['research_requested'])
        messages = provider.call_args.args[0]['messages']
        system = '\n'.join(m['content'] for m in messages if m['role'] == 'system')
        self.assertIn('SQLite entre', system)
        self.assertIn('Não cites fontes de pesquisa antiga', system)
        self.assertNotIn('DADOS WEB DESTE TURNO', system)
        self.assertEqual(response['answer'], 'Sou a NOVA, uma aplicação pessoal.')

    def test_real_world_compound_nova_identity_question_uses_local_config(self):
        question = ('Quem criou e mantém a aplicação NOVA? '
                    'Distingue o criador da aplicação, o modelo de IA e a OpenRouter.')
        self.assertTrue(server.is_nova_identity_question(question))
        with (patch.object(server, 'ddg_search') as search,
              patch.object(server.ni, 'collect') as collect,
              patch.object(server, 'post_remote', return_value=REPLY) as provider):
            response = server.generate(question, True, 'rapido', deep=False)
        search.assert_not_called()
        collect.assert_not_called()
        self.assertIsNone(response['search_query'])
        self.assertFalse(response['research_requested'])
        self.assertEqual(response['sources'], [])
        messages = provider.call_args.args[0]['messages']
        facts = [m['content'] for m in messages if m['role'] == 'system'
                 and 'FACTOS DA INSTÂNCIA LOCAL NOVA' in m['content']]
        self.assertEqual(len(facts), 1)
        self.assertIn('seu proprietário', facts[0])
        self.assertIn('ChatGPT e Codex', facts[0])
        self.assertIn('deepseek/deepseek-v4.1-flash', facts[0])
        self.assertIn('OpenRouter', facts[0])
        self.assertEqual(messages[-1]['role'], 'user')

    def test_identity_classifier_preserves_explicit_web_and_unrelated_queries(self):
        negatives = (
            'Pesquisa na internet quem criou a aplicação NOVA',
            'Quem criou a nova lei em Portugal?',
            'Quem criou a NOVA SBE?',
            'Quem criou a nova empresa no Porto?',
            'Qual o modelo da nova escola de arquitetura?',
        )
        for question in negatives:
            with self.subTest(question=question):
                self.assertFalse(server.is_nova_identity_question(question))
        positives = (
            'Quem criou a NOVA?',
            'Quem criou e mantém a aplicação NOVA?',
            'Quem desenvolveu a NOVA AI e qual modelo usas?',
        )
        for question in positives:
            with self.subTest(question=question):
                self.assertTrue(server.is_nova_identity_question(question))

    def test_no_old_job_search_notes_injected(self):
        with server.db() as con:
            con.execute(
                'INSERT INTO knowledge(topic,title,url,snippet,fetched_at) VALUES(?,?,?,?,?)',
                ('pontos fortes fracos', 'Entrevistas de emprego',
                 'https://example.org/entrevistas', 'Perguntas de RH',
                 server.utc_iso()),
            )
            con.commit()
        with (patch.object(server, 'ddg_search') as search,
              patch.object(server, 'post_remote', return_value=REPLY) as provider):
            server.generate('Quais os teus pontos fortes e fracos?', True, 'principal')
        search.assert_not_called()
        all_messages = '\n'.join(m['content'] for m in provider.call_args.args[0]['messages'])
        self.assertNotIn('Entrevistas de emprego', all_messages)
        with server.db() as con:
            self.assertEqual(con.execute('SELECT COUNT(*) FROM knowledge').fetchone()[0], 1)

    def test_local_memory_facts_override_old_false_assistant_description(self):
        outdated = ('Não tenho memória persistente entre conversas; '
                    'a aplicação precisaria de memória persistente como upgrade.')
        with server.db() as con:
            con.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('user',
                        'Que capacidades tens?'))
            con.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('assistant', outdated))
            con.commit()
        with (patch.object(server, 'post_remote', return_value=REPLY) as provider,
              patch.object(server, 'ddg_search') as search):
            answer = server.generate('Quais são os teus pontos fortes e fracos?',
                                     True, 'principal')
        search.assert_not_called()
        self.assertEqual(answer['sources'], [])
        msgs = provider.call_args.args[0]['messages']
        self.assertFalse(any(item['role'] == 'assistant' and outdated in item['content']
                             for item in msgs))
        current_facts = [i for i, item in enumerate(msgs)
                         if 'ESTADO VERIFICADO DO RUNTIME NOVA' in item['content']]
        self.assertEqual(len(current_facts), 1)
        self.assertEqual(current_facts[0], len(msgs) - 2)
        self.assertEqual(msgs[-1]['role'], 'user')
        self.assertIn('APLICAÇÃO NOVA TEM memória persistente', msgs[-2]['content'])
        self.assertIn('até 12 mensagens recentes', msgs[-2]['content'])
        with server.db() as con:
            prior = con.execute("SELECT COUNT(*) FROM chat WHERE content = ?", (outdated,)).fetchone()[0]
        self.assertEqual(prior, 1, 'Never mutate user chat history to repair a prompt')

    def test_unrelated_chat_keeps_existing_history(self):
        previous = 'Não tenho memória persistente entre conversas.'
        with server.db() as con:
            con.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('assistant', previous))
            con.commit()
        with patch.object(server, 'post_remote', return_value=REPLY) as provider:
            server.generate('Dá-me uma receita de sopa', False, 'principal')
        msgs = provider.call_args.args[0]['messages']
        self.assertTrue(any(i.get('content') == previous for i in msgs))
        self.assertFalse(any('ESTADO VERIFICADO DO RUNTIME NOVA' in i['content'] for i in msgs))

    def test_explicit_search_still_allowed(self):
        with (patch.object(server, 'ddg_search', return_value=([], 'fixture', 'unavailable')) as search,
              patch.object(server, 'post_remote') as provider):
            response = server.generate(
                'Pesquisa na internet as capacidades da NOVA', True,
                'principal', deep=False,
            )
        search.assert_called_once()
        provider.assert_not_called()
        self.assertFalse(response['research_ok'])
        self.assertEqual(response['cost_usd'], 0)

    def test_job_interview_question_still_searches(self):
        with (patch.object(server, 'ddg_search', return_value=([], 'fixture', 'unavailable')) as search,
              patch.object(server, 'post_remote', return_value=REPLY)):
            server.generate('Pontos fortes e fracos numa entrevista de emprego', True, 'principal', deep=False)
        search.assert_called_once()


if __name__ == '__main__':
    unittest.main()
