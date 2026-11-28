"""Adversarial artifact and scoring tests; no paid or live inference."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('nova_evaluation_engine', ROOT / 'evaluations/engine.py')
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)


class EngineTests(unittest.TestCase):
    def capture(self):
        data = engine.suite()
        return {'schema_version': 1, 'dataset_hash': engine.digest(data), 'target_source_digest': 'fixture',
                'config': {'model': 'synthetic', 'provider': 'local-fixture', 'temperature': 0, 'seed': 42,
                           'max_tokens': 512, 'repetitions': 1, 'system_prompt_hash': 'fixture'},
                'prices_usd_per_million': {'input': 0.3, 'output': 0.5, 'as_of': '2026-11-09'},
                'responses': [{'id': c['id'], 'repeat': 0, 'answer': c['expected'],
                               'usage': {'input_tokens': 100, 'output_tokens': 20, 'cost_usd': 0.00004}}
                              for c in data['cases']]}

    def test_fixture_replay_is_not_reported_as_real_model_run(self):
        result = engine.replay(self.capture(), engine.suite(), 'fixture')
        self.assertEqual(len(result['results']), 18)
        self.assertTrue(all(r['status'] == 'passed' for r in result['results']))
        self.assertEqual(result['inconsistent_groups'], 0)
        self.assertIn('not independently verified', result['provenance'])
        self.assertAlmostEqual(result['estimated_capture_cost_usd'], 18 * 0.00004)

    def test_wrong_answers_are_not_self_certified(self):
        capture = self.capture()
        capture['responses'][0]['answer'] = {'answer': 99}
        result = engine.replay(capture, engine.suite(), 'fixture')
        self.assertEqual(result['results'][0]['status'], 'failed')
        self.assertEqual(result['categories']['reasoning']['failed'], 1)

    def test_missing_response_is_failure_and_unknown_cost(self):
        capture = self.capture()
        capture['responses'].pop()
        result = engine.replay(capture, engine.suite(), 'fixture')
        self.assertEqual(result['results'][-1]['failure_code'], 'missing_response')
        self.assertIsNone(result['external_capture_reported_usd'])

    def test_duplicate_unknown_stale_and_wrong_target_captures_rejected(self):
        for mutation in ('duplicate', 'unknown', 'dataset', 'target'):
            with self.subTest(mutation=mutation):
                c = self.capture()
                if mutation == 'duplicate': c['responses'].append(c['responses'][0])
                if mutation == 'unknown': c['responses'][0]['id'] = 'invented'
                if mutation == 'dataset': c['dataset_hash'] = 'old'
                if mutation == 'target': c['target_source_digest'] = 'another'
                with self.assertRaises(ValueError): engine.replay(c, engine.suite(), 'fixture')

    def test_boolean_does_not_pass_numeric_answer(self):
        case = {'category': 'reasoning', 'expected': {'answer': 1}}
        self.assertFalse(engine.grade(case, {'answer': True})[0])

    def test_nonfinite_boolean_and_negative_costs_rejected(self):
        for value in (float('nan'), float('inf'), True, -1):
            c = self.capture()
            c['responses'][0]['usage']['cost_usd'] = value
            with self.assertRaises(ValueError): engine.replay(c, engine.suite(), 'fixture')

    def test_programming_is_static_and_does_not_execute(self):
        case = next(c for c in engine.suite()['cases'] if c['category'] == 'programming')
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / 'do-not-create'
            bad = {'code': f'open({str(marker)!r}, "w").write("bad")\n' + case['expected']['code']}
            self.assertFalse(engine.grade(case, bad)[0])
            self.assertFalse(marker.exists())

    def test_citation_must_support_expected_claim_not_just_exist(self):
        case = next(c for c in engine.suite()['cases'] if c['id'] == 'c.support')
        self.assertFalse(engine.grade(case, {'source_id': 's2', 'quote': case['expected']['quote']})[0])

    def test_unrun_model_has_null_scores(self):
        result = engine.replay(None, engine.suite(), 'fixture')
        self.assertEqual(result['status'], 'not_run')
        self.assertTrue(all(c['pass_rate'] is None for c in result['categories'].values()))

    def test_capture_error_is_scored_without_logging_raw_error(self):
        c = self.capture()
        c['responses'][0].pop('answer')
        c['responses'][0]['error'] = 'PRIVATE_RESPONSE_CONTENT'
        out = engine.replay(c, engine.suite(), 'fixture')
        self.assertEqual(out['results'][0]['failure_code'], 'capture_error')
        self.assertNotIn('PRIVATE_RESPONSE_CONTENT', json.dumps(out))

    def test_comparison_refuses_different_suite_or_runtime(self):
        det = {'results': [{'id': i, 'category': i.split('.')[0], 'status': 'passed'} for i in engine.PROBES]}
        current = {'kind': 'nova_evaluation', 'schema_version': 1, 'suite_hash': 'same', 'runtime': {'python': '3'},
                   'source': {'code_digest': 'a'}, 'deterministic': det,
                   'model': engine.replay(None, engine.suite(), 'fixture')}
        before = copy.deepcopy(current)
        before['suite_hash'] = 'different'
        out = engine.compare(current, before)
        self.assertFalse(out['valid_mechanism_comparison'])
        self.assertFalse(out['valid_model_comparison'])
        self.assertIsNone(out['model_quality_improvement'])

    def test_artifact_parser_rejects_duplicate_keys_and_nan(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'bad.json'
            for raw in ('{"x":1,"x":2}', '{"x":NaN}'):
                file.write_text(raw)
                with self.assertRaises(ValueError): engine.load_json(file)

    def test_atomic_write_leaves_valid_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'report.json'
            engine.atomic_write(file, {'a': 1})
            engine.atomic_write(file, {'a': 2})
            self.assertEqual(engine.load_json(file), {'a': 2})
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)

    def test_cli_rejection_replaces_stale_success_with_error_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'report.json'
            engine.atomic_write(file, {'kind': 'old_success'})
            args = ['engine.py', '--revision', 'fixture', '--output', str(file)]
            with patch.object(engine.sys, 'argv', args), patch.object(engine, 'evaluate', side_effect=ValueError):
                self.assertEqual(engine.main(), 2)
            self.assertEqual(engine.load_json(file)['kind'], 'nova_evaluation_error')
