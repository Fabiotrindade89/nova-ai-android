"""End-to-end smoke in a synthetic installation, outside test discovery.

Kept separate from tests/ because the installed smoke runs that suite itself.
No phone, real data, credentials, packages or live providers are used.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import termux_installer as installer
from evaluations.engine import source_digest


class InstalledSmokeTests(unittest.TestCase):
    def test_installed_copy_without_git_has_explicit_provenance(self):
        with tempfile.TemporaryDirectory(prefix='nova-installed-smoke-') as tmp:
            target = Path(tmp) / 'installed-nova'
            with patch.object(installer, 'ensure_stopped'), patch.dict(os.environ):
                os.environ.pop('NOVA_DATA_DIR', None)
                installer.install(target)
            self.assertFalse((target / '.git').exists())
            expected_digest = source_digest(target)
            # Strip inherited Git selectors and API credentials; only synthetic data.
            env = {k: v for k, v in os.environ.items()
                   if not k.startswith('GIT_') and k != 'OPENROUTER_API_KEY'}
            env['NOVA_OFFLINE'] = '1'
            # Exercise the common Termux configuration in which TMPDIR points
            # inside the installed checkout. The offline runner must isolate
            # installer targets in a sibling, never weaken plan() safeguards.
            fixture_temp = target / 'fixtures-tmp'
            fixture_temp.mkdir()
            env['TMPDIR'] = str(fixture_temp)
            done = subprocess.run(['bash', 'evaluations/termux_smoke.sh'], cwd=target,
                                  env=env, capture_output=True, text=True, timeout=180)
            self.assertEqual(done.returncode, 0, done.stdout[-2000:] + done.stderr[-2000:])
            self.assertNotIn('fatal:', done.stderr)
            report = json.loads((target / 'reports/termux-evaluation.json').read_text())
            regression = json.loads((target / 'reports/regression.json').read_text())
            self.assertEqual(report['source']['revision'], 'oppo-installed-copy')
            self.assertEqual(report['source']['code_digest'], expected_digest)
            self.assertEqual(report['model']['status'], 'not_run')
            self.assertTrue(all(r['status'] == 'not_run' for r in report['model']['results']))
            self.assertTrue(all(r['status'] == 'passed' for r in report['deterministic']['results']))
            self.assertEqual(report['costs']['live_provider_calls'], 0)
            self.assertEqual(report['costs']['local_run_usd'], 0)
            self.assertEqual(regression['provider_calls'], 0)
            self.assertEqual(regression['external_network'], 'blocked')
            self.assertEqual(regression['failures'], [])
            self.assertEqual(regression['errors'], [])
            evidence = {'kind': 'installed_smoke_regression', 'git_metadata': False,
                        'exit_code': done.returncode, 'git_fatal_error': False,
                        'source': report['source'], 'model_status': report['model']['status'],
                        'costs': report['costs'], 'installed_regression': regression,
                        'deterministic_passed': len(report['deterministic']['results'])}
            (ROOT / 'reports').mkdir(exist_ok=True)
            (ROOT / 'reports/installed-smoke.json').write_text(json.dumps(evidence, indent=2) + '\n')


if __name__ == '__main__':
    unittest.main(verbosity=2)
