"""NOVA v1.0 reproducible evaluation engine (stdlib, offline only)."""
import argparse
import ast
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ('reasoning', 'programming', 'research', 'citations', 'memory', 'consistency')
PROBES = (
    'reasoning.plan', 'reasoning.evidence_limits',
    'programming.static', 'programming.approval', 'programming.path_boundary',
    'research.extract', 'research.ssrf', 'research.outage', 'research.freshness',
    'citations.bounds', 'citations.provenance', 'citations.persistence',
    'memory.approval', 'memory.relevance', 'memory.supervision',
    'consistency.billing', 'consistency.budget', 'consistency.history',
)
LIMITS = 'Small fixed suite. Deterministic probes measure mechanisms, not model intelligence. Programming grading is static AST equivalence only; no submitted code is executed. Factual grading uses a frozen corpus, not live web truth. Memory uses synthetic transcripts. Exact output contracts may reject equivalent answers.'


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def load_json(path, max_bytes=2_000_000):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > max_bytes:
        raise ValueError('Invalid or oversized JSON artifact')
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    return json.loads(path.read_text(encoding='utf-8'), object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError('Nonfinite JSON number')))


def atomic_write(path, report):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, prefix='.nova-report-', delete=False) as out:
        temp = Path(out.name)
        try:
            json.dump(report, out, ensure_ascii=False, indent=2, allow_nan=False)
            out.write('\n')
            out.flush()
            os.fsync(out.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    os.replace(temp, path)


def suite():
    data = load_json(ROOT / 'evaluations' / 'cases.json')
    if data['schema_version'] != 1 or set(c['category'] for c in data['cases']) != set(CATEGORIES):
        raise ValueError('Invalid dataset categories')
    ids = [c['id'] for c in data['cases']]
    if len(set(ids)) != len(ids):
        raise ValueError('Duplicate case id')
    return data


def suite_hash():
    return digest({'probes': PROBES, 'dataset': suite(), 'engine': Path(__file__).read_text(),
                   'worker': (ROOT / 'evaluations/worker.py').read_text()})


def source_digest(root):
    # Explicit code allowlist: never traverse data/, keys, logs, or external projects.
    paths = [p for p in root.iterdir() if p.is_file() and not p.is_symlink() and p.suffix in ('.py', '.html', '.sh')]
    return digest({p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(paths)})


def summary(results):
    categories = {}
    for cat in CATEGORIES:
        items = [r for r in results if r['category'] == cat]
        counts = Counter(r['status'] for r in items)
        measured = counts['passed'] + counts['failed']
        categories[cat] = {'total': len(items), **{s: counts[s] for s in ('passed', 'failed', 'unavailable', 'not_run')},
                           'pass_rate': counts['passed'] / measured if measured else None,
                           'failure_codes': dict(Counter(r['failure_code'] for r in items if 'failure_code' in r))}
    return categories


def deterministic(target):
    results = []
    for case in PROBES:
        try:
            # No inherited API credentials, PYTHONPATH, user site, or shell.
            env = {'PATH': os.defpath, 'LANG': 'C.UTF-8', 'NOVA_OFFLINE': '1'}
            done = subprocess.run([sys.executable, '-I', str(ROOT / 'evaluations/worker.py'), str(target), case],
                                  cwd=target, env=env, capture_output=True, text=True, timeout=20, check=False)
            if done.returncode or len(done.stdout) > 10_000:
                item = {'id': case, 'status': 'failed', 'failure_code': 'worker_failed'}
            else:
                item = json.loads(done.stdout)
                if item.get('id') != case or item.get('status') not in ('passed', 'failed', 'unavailable'):
                    raise ValueError('Invalid worker result')
        except (subprocess.TimeoutExpired, OSError, ValueError):
            item = {'id': case, 'status': 'failed', 'failure_code': 'worker_timeout_or_invalid'}
        results.append({**item, 'category': case.split('.')[0]})
    return {'status': 'completed', 'results': results, 'categories': summary(results),
            'scope': 'Application mechanisms only; no model inference', 'local_cost_usd': 0}


def grade(case, answer):
    if not isinstance(answer, dict):
        return False, 'invalid_answer_contract'
    expected = case['expected']
    if case['category'] == 'programming':
        if set(answer) != {'code'} or not isinstance(answer['code'], str) or len(answer['code']) > 5000:
            return False, 'invalid_code_contract'
        try:
            tree = ast.parse(answer['code'])
            canonical = ast.parse(expected['code'])
        except (SyntaxError, ValueError, RecursionError):
            return False, 'invalid_syntax'
        # Static equivalence deliberately rejects extra code/imports; no exec/eval.
        ok = ast.dump(tree, include_attributes=False) == ast.dump(canonical, include_attributes=False)
        return ok, None if ok else 'static_contract_mismatch'
    # JSON types matter: True must not pass a numeric answer of 1.
    ok = digest(answer) == digest(expected)
    return ok, None if ok else ('unsupported_or_wrong_citation' if case['category'] == 'citations' else 'wrong_answer')


def valid_number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def replay(responses, data, target_digest):
    cases = data['cases']
    if responses is None:
        results = [{'id': c['id'], 'category': c['category'], 'status': 'not_run'} for c in cases]
        return {'status': 'not_run', 'reason': 'No model capture supplied; live API calls are not implemented.',
                'results': results, 'categories': summary(results), 'local_cost_usd': 0,
                'external_capture_reported_usd': None, 'estimated_capture_cost_usd': None}
    if responses.get('schema_version') != 1 or responses.get('dataset_hash') != digest(data):
        raise ValueError('Response dataset hash mismatch')
    config = responses.get('config', {})
    required = {'model', 'provider', 'temperature', 'seed', 'max_tokens', 'repetitions', 'system_prompt_hash'}
    if not isinstance(config, dict) or set(config) != required or not all(isinstance(config[k], str) and config[k] for k in ('model', 'provider', 'system_prompt_hash')):
        raise ValueError('Incomplete model configuration')
    if not valid_number(config['temperature']) or config['temperature'] > 2 or type(config['max_tokens']) is not int or not 1 <= config['max_tokens'] <= 100_000 or type(config['repetitions']) is not int or not 1 <= config['repetitions'] <= 20:
        raise ValueError('Invalid generation settings')
    if config['seed'] is not None and type(config['seed']) is not int:
        raise ValueError('Invalid seed')
    if responses.get('target_source_digest') != target_digest:
        raise ValueError('Capture source digest does not match evaluated application')
    records = responses.get('responses')
    if not isinstance(records, list):
        raise ValueError('Responses must be a list')
    allowed = {c['id'] for c in cases}
    indexed = {}
    reported, estimated, all_reported, all_usage = 0, 0, True, True
    prices = responses.get('prices_usd_per_million')
    if prices is not None and (not isinstance(prices, dict) or set(prices) != {'input', 'output', 'as_of'} or
                               not valid_number(prices['input']) or not valid_number(prices['output']) or not isinstance(prices['as_of'], str) or not prices['as_of']):
        raise ValueError('Invalid dated price snapshot')
    for record in records:
        if not isinstance(record, dict):
            raise ValueError('Invalid response record')
        ident, repeat = record.get('id'), record.get('repeat')
        if ident not in allowed or type(repeat) is not int or not 0 <= repeat < config['repetitions'] or (ident, repeat) in indexed:
            raise ValueError('Unknown, duplicate, or invalid response id/repeat')
        if set(record) - {'id', 'repeat', 'answer', 'usage', 'error'} or ('answer' in record) == ('error' in record):
            raise ValueError('Exactly one answer or error is required')
        usage = record.get('usage', {})
        if not isinstance(usage, dict) or set(usage) - {'input_tokens', 'output_tokens', 'cost_usd'}:
            raise ValueError('Invalid usage')
        for key, value in usage.items():
            if not valid_number(value) or (key.endswith('tokens') and type(value) is not int):
                raise ValueError('Invalid usage number')
        if 'cost_usd' in usage:
            reported += usage['cost_usd']
        else:
            all_reported = False
        if prices and {'input_tokens', 'output_tokens'} <= set(usage):
            estimated += (usage['input_tokens'] * prices['input'] + usage['output_tokens'] * prices['output']) / 1_000_000
        else:
            all_usage = False
        indexed[ident, repeat] = record
    results = []
    for c in cases:
        for repeat in range(config['repetitions']):
            record = indexed.get((c['id'], repeat))
            code = None
            if record is None:
                status, code = 'failed', 'missing_response'
                all_usage = all_reported = False
            elif 'error' in record:
                status, code = 'failed', 'capture_error'
            else:
                ok, code = grade(c, record['answer'])
                status = 'passed' if ok else 'failed'
            item = {'id': c['id'], 'repeat': repeat, 'category': c['category'], 'status': status}
            if code:
                item['failure_code'] = code
            # Only hashes of outputs are retained in reports, never model text.
            if record and 'answer' in record:
                item['answer_hash'] = digest(record['answer'])
            results.append(item)
    # Paraphrases share one expected answer; score disagreement separately from correctness.
    groups = {}
    for c in cases:
        if 'group' in c:
            for repeat in range(config['repetitions']):
                groups.setdefault((c['group'], repeat), []).append(indexed.get((c['id'], repeat), {}).get('answer'))
    disagreements = sum(len({digest(x) for x in items}) > 1 for items in groups.values())
    return {'status': 'replayed', 'provenance': 'Externally supplied capture; origin and charges not independently verified.',
            'config': config, 'capture_hash': digest(responses), 'results': results, 'categories': summary(results),
            'consistency_groups': len(groups), 'inconsistent_groups': disagreements,
            'local_cost_usd': 0, 'external_capture_reported_usd': reported if all_reported else None,
            'estimated_capture_cost_usd': estimated if all_usage else None, 'price_snapshot': prices,
            'cost_note': 'Unknown costs remain null. No inference is performed by this engine.'}


def compare(current, baseline):
    common = ('schema_version', 'suite_hash', 'runtime')
    reasons = [f'{key}_mismatch' for key in common if current.get(key) != baseline.get(key)]
    if baseline.get('kind') != 'nova_evaluation' or not isinstance(baseline.get('source'), dict):
        reasons.append('invalid_baseline')
    old_det = baseline.get('deterministic', {}).get('results', [])
    new_det = current['deterministic']['results']
    if [r['id'] for r in old_det] != [r['id'] for r in new_det]:
        reasons.append('probe_ids_mismatch')
    if any(r.get('status') not in ('passed', 'failed', 'unavailable') for r in old_det):
        reasons.append('invalid_baseline_results')
    comparison = {'baseline_source': baseline.get('source'), 'valid_mechanism_comparison': not reasons,
                  'reasons': reasons, 'model_quality_improvement': None,
                  'note': 'Availability fixes do not establish improved model reasoning or factual accuracy.'}
    if not reasons:
        comparison['mechanism_changes'] = [{'id': a['id'], 'before': a['status'], 'after': b['status']}
                                           for a, b in zip(old_det, new_det) if a['status'] != b['status']]
    old_model, new_model = baseline.get('model', {}), current['model']
    model_reasons = list(reasons)
    if old_model.get('status') != 'replayed' or new_model.get('status') != 'replayed':
        model_reasons.append('model_evaluation_not_run_on_both')
    if old_model.get('config') != new_model.get('config'):
        model_reasons.append('model_configuration_mismatch')
    if [(r.get('id'), r.get('repeat')) for r in old_model.get('results', [])] != [(r.get('id'), r.get('repeat')) for r in new_model.get('results', [])]:
        model_reasons.append('model_samples_mismatch')
    if any(r.get('status') not in ('passed', 'failed') for r in old_model.get('results', [])):
        model_reasons.append('baseline_model_not_fully_scored')
    comparison['valid_model_comparison'] = not model_reasons
    comparison['model_comparison_reasons'] = model_reasons
    if not model_reasons:
        old_scores, new_scores = summary(old_model['results']), summary(new_model['results'])
        comparison['observed_pass_rate_delta'] = {cat: new_scores[cat]['pass_rate'] - old_scores[cat]['pass_rate'] for cat in CATEGORIES}
        comparison['note'] += ' Replay deltas describe these captures only; no statistical or causal improvement claim.'
    return comparison


def evaluate(target, revision, responses=None, baseline=None):
    target = target.resolve()
    if not (target / 'server.py').is_file():
        raise ValueError('Target must be a NOVA repository')
    data = suite()
    src = source_digest(target)
    report = {'schema_version': 1, 'kind': 'nova_evaluation', 'engine_version': '1.0.0',
              'created_at': datetime.now(timezone.utc).isoformat(), 'suite_hash': suite_hash(),
              'dataset_hash': digest(data), 'runtime': {'python': platform.python_version(), 'system': platform.system(), 'machine': platform.machine()},
              'source': {'revision': revision, 'code_digest': src}, 'deterministic': deterministic(target),
              'model': replay(responses, data, src), 'costs': {'local_run_usd': 0, 'live_provider_calls': 0,
                                                           'estimated_live_inference_usd': 0},
              'limitations': LIMITS, 'comparison': {'valid_model_comparison': False, 'reason': 'No baseline supplied', 'model_quality_improvement': None}}
    if baseline is not None:
        report['comparison'] = compare(report, baseline)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path, default=ROOT)
    parser.add_argument('--revision', required=True, help='Explicit commit or source label; digest also recorded')
    parser.add_argument('--output', type=Path, default=ROOT / 'reports/evaluation.json')
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--responses', type=Path, help='Offline captures only; no API adapter')
    parser.add_argument('--export-cases', type=Path, help='Export prompt contracts and hashes without running probes')
    args = parser.parse_args()
    try:
        if args.export_cases:
            data = suite()
            # Keep expected answers out of the exported model prompt bundle.
            atomic_write(args.export_cases, {'schema_version': 1, 'dataset_hash': digest(data),
                         'target_source_digest': source_digest(args.target),
                         'cases': [{k: v for k, v in c.items() if k not in ('expected', 'group')} for c in data['cases']]})
            print('Prompt bundle exported; no model called.')
            return 0
        report = evaluate(args.target, args.revision, load_json(args.responses) if args.responses else None,
                          load_json(args.baseline) if args.baseline else None)
        atomic_write(args.output, report)
        print(json.dumps({'report': str(args.output), 'categories': report['deterministic']['categories'], 'model': report['model']['status']}))
        det = report['deterministic']['results']
        model = report['model']['results']
        return 1 if any(r['status'] in ('failed', 'unavailable') for r in det + model) else 0
    except (ValueError, OSError, KeyError, TypeError, RecursionError):
        # Do not echo malformed input or credentials into logs.
        try:
            atomic_write(args.output, {'schema_version': 1, 'kind': 'nova_evaluation_error',
                         'failure_category': 'artifact_validation', 'failure_code': 'invalid_artifact_configuration_or_target',
                         'model_quality_improvement': None, 'local_cost_usd': 0})
        except OSError:
            pass
        print('Evaluation rejected: invalid artifact, configuration, or target.', file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
