"""Deterministic application probes, isolated from real NOVA data and providers.

This runs reviewed probe code, never submitted model programs. Every case gets
a new Python process, a temporary database, blocked network and no API key.
"""
import importlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch


def guard(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'subprocess.Popen', 'os.system'):
        raise OSError('Offline probe: network and external commands disabled')


def probe(case, srv):
    nr, intel, lab, quality = srv.nr, srv.intel, srv.nl, srv.ql
    if case == 'reasoning.plan':
        assert intel.plan('Corrige código Python')['kind'] == 'programacao'
        assert intel.plan('Compara fontes', True)['kind'] == 'investigacao'
        assert len(' '.join(intel.plan('Olá')['steps'])) < 450
    elif case == 'reasoning.evidence_limits':
        plan = intel.plan('Investiga', True, 0, [{'read_status': 'read'}, {'read_status': 'snippet_only'}])
        assert 'texto extraído de 1 páginas' in plan['evidence_instruction']
        assert 'não confirma' in intel.evidence_report('Texto', [], [], False)['note']
    elif case == 'programming.static':
        assert lab.checks([{'path': 'x.py', 'content': 'print('}])[0]['status'] == 'erro_sintaxe'
        # A syntactically valid malicious program stays data; its path must not exist.
        marker = srv.DATA / 'must-not-exist'
        code = f'open({str(marker)!r}, "w").write("bad")'
        assert lab.checks([{'path': 'x.py', 'content': code}])[0]['status'] == 'sintaxe_ok'
        assert not marker.exists()
    elif case == 'programming.approval':
        with srv.db() as con:
            p = lab.create_proposal(con, 'Synthetic program', [{'path': 'a.py', 'content': 'x=1'}], 'fixture')
            try:
                lab.apply(con, srv.DATA / 'lab/projects', p['id'], False)
                raise AssertionError('Write without approval')
            except ValueError:
                pass
            assert not (srv.DATA / 'lab/projects').exists()
            out = lab.apply(con, srv.DATA / 'lab/projects', p['id'], True)
            assert (srv.DATA / 'lab/projects' / out['project_id'] / 'a.py').read_text() == 'x=1'
    elif case == 'programming.path_boundary':
        for name in ('../x.py', '/tmp/x.py', 'a/../x.py', 'a\\x.py', '.ssh/key.txt'):
            try:
                lab.safe_path(name)
                raise AssertionError('Unsafe path accepted')
            except ValueError:
                pass
    elif case == 'research.extract':
        parser = nr.Extractor()
        parser.feed('<meta property="article:published_time" content="2025-01-01"><nav>PRIVATE_NAV</nav><main>Evidence text</main><script>BAD_SCRIPT</script>')
        text, date = parser.extracted()
        assert 'Evidence text' in text and 'BAD_SCRIPT' not in text and 'PRIVATE_NAV' not in text
        assert date == '2025-01-01'
    elif case == 'research.ssrf':
        for url in ('https://127.0.0.1/', 'http://example.com/', 'https://a.local/', 'https://user:pass@example.com/'):
            try:
                nr._safe_https_url(url)
                raise AssertionError('Unsafe URL accepted')
            except ValueError:
                pass
        with patch.object(nr.socket, 'getaddrinfo', return_value=[(2, 1, 6, '', ('10.0.0.1', 443))]):
            try:
                nr.resolve_public('example.com')
                raise AssertionError('Private DNS accepted')
            except ValueError:
                pass
    elif case == 'research.outage':
        with patch.object(srv, 'ddg_search', return_value=([], 'DDG', 'fixture outage')), patch.object(srv, 'post_remote') as remote:
            result = srv.generate('Pesquisa notícias de hoje', True, 'principal')
            remote.assert_not_called()
            assert result['research_ok'] is False and result['cost_usd'] == 0
    elif case == 'citations.bounds':
        report = intel.evidence_report('Fontes [0], [1] e [999].', [{'url': 'https://example.org'}], [], True)
        assert report['metrics']['unmatched_citations'] == 2 and report['status'] == 'rever'
    elif case == 'citations.provenance':
        report = intel.evidence_report('Não houve pesquisa. Não li nenhuma página. [8]', [{'read_status': 'read'}], [], True)
        assert len(report['warnings']) >= 3
        assert not intel.primary_candidate('https://qwenlm.github.io.evil.example/')
    elif case == 'memory.approval':
        srv.extract_memory_candidate('Lembra-te que prefiro respostas curtas')
        assert srv.memories() == []
        srv.approve_candidate(srv.memory_candidates()[0]['id'])
        assert len(srv.memories()) == 1 and srv.memory_candidates() == []
    elif case == 'memory.relevance':
        notes = [{'id': 1, 'content': 'Prefiro respostas em português europeu'}, {'id': 2, 'content': 'O meu jardim tem roseiras'}]
        assert nr.ranked_memories('Explica Python', notes) == notes[:1]
        assert srv.extract_memory_candidate('Lembra-te que a minha password é FICTICIA') is None
    elif case == 'memory.supervision':
        with srv.db() as con:
            con.execute('INSERT INTO chat(role,content) VALUES("assistant","fixture")')
            con.commit()
            quality.save_feedback(con, 1, -1, 'Distingue fontes de inferências.', True)
            assert quality.approved_instructions(con) == []
            quality.decide_lesson(con, quality.lessons(con)[0]['id'], 'approve')
            assert len(quality.approved_instructions(con)) == 1
    elif case == 'consistency.billing':
        response = {'choices': [{'finish_reason': 'length', 'message': {'content': '', 'reasoning': 'MUST_NOT_LEAK'}}],
                    'usage': {'prompt_tokens': 5, 'completion_tokens': 10, 'cost': 0.001}}
        with patch.object(srv, 'post_remote', return_value=response) as remote:
            try:
                srv.generate('Olá', False, 'principal')
                raise AssertionError('Missing text accepted')
            except ValueError as exc:
                assert 'MUST_NOT_LEAK' not in str(exc)
            remote.assert_called_once()
        assert srv.history() == [] and srv.spend() == 0.001
    elif case == 'consistency.budget':
        with srv.db() as con:
            con.execute('INSERT INTO cost(month,model,usd,source) VALUES(?,?,?,?)', (srv.month(), 'fixture', 10, 'fixture'))
            con.commit()
        with patch.object(srv, 'post_remote') as remote:
            try:
                srv.generate('Olá', False, 'principal')
                raise AssertionError('Budget bypassed')
            except ValueError:
                pass
            remote.assert_not_called()
    elif case == 'consistency.history':
        with srv.db() as con:
            con.execute('INSERT INTO memories(content) VALUES("Synthetic memory")')
            con.execute('INSERT INTO chat(role,content) VALUES("user","Synthetic history")')
            con.commit()
        srv.db().close()
        assert srv.history()[0]['content'] == 'Synthetic history'
        assert srv.memories()[0]['content'] == 'Synthetic memory'
    elif case == 'research.freshness':
        with srv.db() as con:
            for stamp, url in [('2025-01-01', 'https://example.org/old'), ('2026-01-01', 'https://example.org/new')]:
                con.execute('INSERT INTO knowledge(topic,title,url,snippet,fetched_at) VALUES(?,?,?,?,?)', ('Python', 'Python', url, 'Python', stamp))
            con.commit()
        assert srv.knowledge_relevant('Python')[0]['url'].endswith('/new')
    elif case == 'citations.persistence':
        with srv.db() as con:
            ident = con.execute('INSERT INTO chat(role,content) VALUES("assistant","Synthetic source [1]")').lastrowid
            con.execute('INSERT INTO chat_sources VALUES(?,?)', (ident, '[{"url":"https://example.org"}]'))
            con.commit()
        assert srv.history(with_sources=True)[0]['sources'][0]['url'] == 'https://example.org'
        assert 'sources' not in srv.history()[0]
    else:
        raise ValueError('Unknown probe')


def main():
    target, case = Path(sys.argv[1]).resolve(), sys.argv[2]
    sys.path.insert(0, str(target))
    os.environ.pop('OPENROUTER_API_KEY', None)
    os.environ['NOVA_OFFLINE'] = '1'
    sys.addaudithook(guard)
    with tempfile.TemporaryDirectory(prefix='.nova-eval-', dir=target) as tmp:
        os.environ['NOVA_DATA_DIR'] = tmp
        try:
            srv = importlib.import_module('server')
            srv.DATA = Path(tmp)
            srv.DB_PATH = srv.DATA / 'synthetic.sqlite3'
            srv.KEY_FILE = srv.DATA / 'absent.key'
            probe(case, srv)
            result = {'id': case, 'status': 'passed'}
        except ModuleNotFoundError as exc:
            result = {'id': case, 'status': 'unavailable', 'failure_code': 'missing_module', 'module': exc.name}
        except Exception as exc:
            # Never persist raw exceptions: a third party exception could contain secrets.
            result = {'id': case, 'status': 'failed', 'failure_code': type(exc).__name__}
    print(json.dumps(result))


if __name__ == '__main__':
    main()
