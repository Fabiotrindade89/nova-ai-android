"""Run reviewed repository tests offline. Not a sandbox for arbitrary code."""
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import parse_qs, unquote, urlsplit


def _sqlite_disposable_path(database, suite_root=None):
    """Allow only the runner's own ephemeral SQLite workspace.

    Also protect the installation's data path before and after symlink
    resolution, including when TMPDIR is itself under the checkout.
    """
    if database == ':memory:':
        return True
    if not isinstance(database, (str, bytes, os.PathLike)):
        return False
    try:
        raw = os.fsdecode(os.fspath(database))
        if not raw:
            return False
        if raw.startswith('file:'):
            parsed = urlsplit(raw)
            options = parse_qs(parsed.query, keep_blank_values=True)
            if (parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost')
                    or not parsed.path.startswith('/') or options != {'mode': ['ro']}
                    or parsed.fragment):
                return False
            raw = unquote(parsed.path)
        candidate = Path(raw)
        if not candidate.is_absolute():
            return False
        designated = os.environ.get('NOVA_EVAL_TMP_ROOT')
        if not designated:
            return False
        allow_root = Path(designated).resolve()
        physical = candidate.resolve()
        checkout = (Path(suite_root) if suite_root is not None
                    else Path(__file__).resolve().parents[1]).resolve()
        data_path = checkout / 'data'
        # Check lexical origin and destination, independently: symlinks must
        # not re-label an installation database as a disposable fixture.
        if (candidate.is_relative_to(data_path)
                or physical.is_relative_to(data_path.resolve())):
            return False
        return physical != allow_root and physical.is_relative_to(allow_root)
    except (OSError, ValueError, TypeError, RuntimeError):
        return False


def offline_guard(event, args):
    if event == 'sqlite3.connect':
        if not args or not _sqlite_disposable_path(args[0]):
            raise OSError('SQLite access outside disposable evaluation storage blocked')
    if event in ('socket.connect', 'socket.getaddrinfo'):
        address = args[1] if event == 'socket.connect' else args[0]
        host = address[0] if isinstance(address, tuple) else address
        if host not in ('127.0.0.1', 'localhost', '::1'):
            raise OSError('External network disabled by offline evaluation')
    if event == 'os.system':
        raise OSError('Shell execution disabled by offline evaluation')
    if event == 'subprocess.Popen':
        command=args[1]
        static_node=(Path(str(args[0])).name == 'node' and list(command[1:]) == ['--check','-'])
        if Path(str(args[0])).name != 'pdftotext' and not static_node:
            raise OSError('External commands disabled by offline evaluation')


def run(root, output=None):
    os.environ.pop('OPENROUTER_API_KEY', None)
    os.environ['NOVA_OFFLINE'] = '1'
    sys.path.insert(0, str(root))
    # Isolate every standard tempfile fixture to a fresh private workspace;
    # TMPDIR may itself be inside the installed checkout, which is allowed.
    # Explicit sibling of the installed source: TMPDIR can point inside the
    # checkout and would otherwise make installer fixtures overlap source code.
    # A sibling disposable directory is separate from the installation tree.
    with tempfile.TemporaryDirectory(prefix='nova-eval-suite-', dir=Path(root).resolve().parent) as sandbox:
        previous = os.environ.get('NOVA_EVAL_TMP_ROOT')
        previous_tempdir = tempfile.tempdir
        os.environ['NOVA_EVAL_TMP_ROOT'] = sandbox
        tempfile.tempdir = sandbox
        try:
            sys.addaudithook(offline_guard)
            suite = unittest.defaultTestLoader.discover(str(root / 'tests'))
            result = unittest.TextTestRunner(verbosity=2).run(suite)
        finally:
            tempfile.tempdir = previous_tempdir
            if previous is None:
                os.environ.pop('NOVA_EVAL_TMP_ROOT', None)
            else:
                os.environ['NOVA_EVAL_TMP_ROOT'] = previous
    report = {'kind': 'offline_regression', 'tests_run': result.testsRun,
              'failures': [{'test': str(test), 'detail': trace[-2500:]} for test, trace in result.failures],
              'errors': [{'test': str(test), 'detail': trace[-2500:]} for test, trace in result.errors],
              'skipped': [{'test': str(test), 'reason': reason} for test, reason in result.skipped],
              'passed': result.testsRun - len(result.failures) - len(result.errors) - len(result.skipped),
              'external_network': 'blocked', 'provider_calls': 0, 'actual_cost_usd': 0}
    if output:
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return result.wasSuccessful()


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    sys.exit(0 if run(root, root / 'reports' / 'regression.json') else 1)
