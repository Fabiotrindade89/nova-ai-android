import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class NetFallbackTests(unittest.TestCase):
    def setUp(self):
        # Each network fallback test uses disposable storage; offline does not
        # imply read-only SQLite, so a real installation must never be touched.
        self.sandbox = tempfile.TemporaryDirectory(prefix='nova-network-test-')
        self.addCleanup(self.sandbox.cleanup)
        data = Path(self.sandbox.name)
        for name, value in (
            ('DATA', data),
            ('DB_PATH', data / 'nova.sqlite3'),
            ('KEY_FILE', data / 'nonexistent.key'),
        ):
            patched = patch.object(server, name, value)
            patched.start()
            self.addCleanup(patched.stop)

    def test_storage_isolated_for_network_suite(self):
        self.assertEqual(server.DB_PATH.parent, Path(self.sandbox.name))
        self.assertNotEqual(server.DB_PATH, Path(server.__file__).resolve().parent / 'data' / 'nova.sqlite3')
        with server.db() as connection:
            connection.execute('INSERT INTO chat(role,content) VALUES(?,?)', ('user', 'synthetic'))
            connection.commit()
        self.assertTrue(server.DB_PATH.is_file())

    def test_urllib_dns_failure_curl_fallback(self):
        html='<html><a class="result-link" href="https://example.org/story">Pesquisa real</a><td class="result-snippet">Excerto</td></html>'
        with patch.object(server.urllib.request,'urlopen',side_effect=urllib.error.URLError('Name or service not known')):
            with patch.object(server,'_curl_ddg',return_value=(html,None)) as helper:
                sources,engine,err=server.ddg_search('Qwen3.5')
        self.assertEqual(len(sources),1)
        self.assertEqual(sources[0]['url'],'https://example.org/story')
        self.assertIn('curl',engine)
        self.assertIsNone(err)
        helper.assert_called_once()

    def test_http_403_does_not_use_curl_for_same_endpoint(self):
        error=urllib.error.HTTPError('https://html.duckduckgo.com/html/',403,'Forbidden',{},None)
        with patch.object(server.urllib.request,'urlopen',side_effect=error):
            with patch.object(server,'_curl_ddg') as helper:
                sources,engine,reason=server.ddg_search('x')
        self.assertFalse(sources)
        self.assertIn('HTTP 403',reason)
        helper.assert_not_called()

    def test_curl_uses_https_and_no_shell(self):
        fake=Mock(returncode=0,stdout=b'<html>ok</html>\nNOVA_HTTP_STATUS:200',stderr=b'')
        with patch.object(server.shutil,'which',return_value='/usr/bin/curl'):
            with patch.object(server.subprocess,'run',return_value=fake) as r:
                page,error=server._curl_ddg('x;echo secret','https://html.duckduckgo.com/html/')
        self.assertEqual(page,'<html>ok</html>')
        self.assertIsNone(error)
        args=r.call_args.args[0]
        self.assertIn('--data-urlencode',args)
        self.assertIn('q=x;echo secret',args)
        self.assertNotIn('--insecure',args)
        self.assertNotIn('-k',args)
        self.assertEqual(args[-1],'https://html.duckduckgo.com/html/')
        self.assertFalse(r.call_args.kwargs.get('shell',False))

    def test_no_paid_api_when_search_fails(self):
        with patch.object(server,'ddg_search',return_value=([], 'DuckDuckGo', 'dns failed')):
            with patch.object(server,'post_remote') as paid:
                response=server.generate('Qwen novidades',True,'principal')
        self.assertFalse(response['research_ok'])
        self.assertEqual(response['cost_usd'],0)
        paid.assert_not_called()

if __name__=='__main__':unittest.main()
