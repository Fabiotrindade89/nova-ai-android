"""Additive upload-state projection: deterministic UX/DX/AX contract, no provider."""
import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import nova_uploads as nu
import server as srv


class UploadStateProjectionTests(unittest.TestCase):
    def test_states_have_stable_conservative_actions(self):
        receiving = srv.upload_state('receiving', received=0, total=4)
        self.assertEqual(receiving['status'], 'receiving')
        self.assertEqual(receiving['allowed_actions'], ['append', 'cancel'])
        self.assertEqual(receiving['reason_code'], 'upload_started')
        self.assertEqual(receiving['cost_usd'], 0)
        self.assertEqual(receiving['source'], 'local_upload')

        ready = srv.upload_state('ready_to_finish', received=4, total=4)
        self.assertEqual(ready['allowed_actions'], ['finish', 'cancel'])
        self.assertNotIn('append', ready['allowed_actions'])

        committed = srv.upload_state('imported', file_id=14)
        self.assertEqual(committed['file_id'], 14)
        self.assertEqual(committed['allowed_actions'], ['inspect_attachments'])
        self.assertFalse(committed['recoverable'])

        inactive = srv.upload_state('not_active')
        self.assertEqual(inactive['next_step'], 'inspect_before_retry')
        self.assertIn('inspect_attachments', inactive['allowed_actions'])
        self.assertNotIn('finish', inactive['allowed_actions'])
        self.assertNotIn('cancel', inactive['allowed_actions'])
        self.assertIsNone(inactive['received'])
        self.assertIsNone(inactive['total'])

        with self.assertRaises(KeyError):
            srv.upload_state('extracting')

    def test_ui_discloses_unknown_finish_result_without_silent_retry(self):
        ui = (Path(srv.__file__).parent / 'index.html').read_text(encoding='utf-8')
        self.assertIn('function uploadStateLabel(state,fallback)', ui)
        self.assertIn('finishAttempted=true', ui)
        self.assertIn('Confirma a lista de ficheiros antes de tentar novamente', ui)
        self.assertEqual(ui.count("api('/api/files/upload/finish'"), 1)


class UploadStateHTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='nova-state-http-')
        self.addCleanup(self.temp.cleanup)
        data = Path(self.temp.name)
        for name, value in (
            ('DATA', data),
            ('DB_PATH', data / 'nova.sqlite3'),
            ('KEY_FILE', data / 'no-api-key'),
        ):
            patcher = patch.object(srv, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        srv.db().close()
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), srv.Handler)
        port_patcher = patch.object(srv, 'PORT', self.server.server_address[1])
        port_patcher.start()
        self.addCleanup(port_patcher.stop)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.close_server)
        self.url = 'http://127.0.0.1:' + str(self.server.server_address[1])

    def close_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=4)
        for upload_id in list(nu._ACTIVE):
            nu.cancel(upload_id)

    def post(self, route, payload):
        body = json.dumps(payload).encode('utf-8')
        request = urllib.request.Request(
            self.url + route, data=body,
            headers={'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, json.load(response)
        except urllib.error.HTTPError as response:
            return response.code, json.load(response)

    def test_start_chunk_finish_preserves_existing_api_and_file(self):
        start_code, start = self.post('/api/files/upload/start',
                                      {'filename': 'sample.txt', 'size': 5})
        self.assertEqual(start_code, 200)
        self.assertIn('upload_id', start)
        self.assertIn('chunk_bytes', start)
        self.assertEqual(start['upload_state']['status'], 'receiving')
        self.assertEqual(start['upload_state']['received'], 0)
        self.assertEqual(start['upload_state']['total'], 5)
        upload_id = start['upload_id']

        code, first = self.post('/api/files/upload/chunk',
                                {'upload_id': upload_id, 'offset': 0,
                                 'content_b64': base64.b64encode(b'ab').decode()})
        self.assertEqual(code, 200)
        self.assertEqual(first['received'], 2)
        self.assertEqual(first['total'], 5)
        self.assertEqual(first['upload_state']['status'], 'receiving')

        code, invalid = self.post('/api/files/upload/chunk',
                                  {'upload_id': upload_id, 'offset': 0,
                                   'content_b64': base64.b64encode(b'abc').decode()})
        self.assertEqual(code, 400)
        self.assertIn('Posição inválida', invalid['error'])

        code, complete = self.post('/api/files/upload/chunk',
                                   {'upload_id': upload_id, 'offset': 2,
                                    'content_b64': base64.b64encode(b'cde').decode()})
        self.assertEqual(code, 200)
        self.assertEqual(complete['received'], 5)
        self.assertEqual(complete['upload_state']['status'], 'ready_to_finish')
        self.assertEqual(complete['upload_state']['allowed_actions'], ['finish', 'cancel'])

        code, finished = self.post('/api/files/upload/finish', {'upload_id': upload_id})
        self.assertEqual(code, 200)
        self.assertTrue(finished['ok'])
        self.assertEqual(finished['file']['id'], finished['upload_state']['file_id'])
        self.assertEqual(finished['upload_state']['status'], 'imported')
        self.assertEqual(len(finished['attachments']), 1)

        code, repeated = self.post('/api/files/upload/finish', {'upload_id': upload_id})
        self.assertEqual(code, 400)
        self.assertIn('expirado ou não encontrado', repeated['error'])
        with srv.db() as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM attachments').fetchone()[0], 1)

    def test_cancel_and_repeat_cannot_claim_success(self):
        _, started = self.post('/api/files/upload/start',
                                {'filename': 'cancel.txt', 'size': 1})
        upload_id = started['upload_id']
        code, first = self.post('/api/files/upload/cancel', {'upload_id': upload_id})
        self.assertEqual(code, 200)
        self.assertTrue(first['cancelled'])
        self.assertEqual(first['upload_state']['status'], 'cancelled')
        self.assertEqual(first['upload_state']['allowed_actions'], ['choose_again'])

        code, second = self.post('/api/files/upload/cancel', {'upload_id': upload_id})
        self.assertEqual(code, 200)
        self.assertFalse(second['cancelled'])
        self.assertEqual(second['upload_state']['status'], 'not_active')
        self.assertEqual(second['upload_state']['next_step'], 'inspect_before_retry')

        code, failed = self.post('/api/files/upload/chunk',
                                 {'upload_id': upload_id, 'offset': 0,
                                  'content_b64': base64.b64encode(b'x').decode()})
        self.assertEqual(code, 400)
        self.assertIn('expirado ou não encontrado', failed['error'])
        with srv.db() as connection:
            self.assertEqual(connection.execute('SELECT count(*) FROM attachments').fetchone()[0], 0)

    def test_finish_before_total_keeps_session_and_returns_legacy_error(self):
        _, started = self.post('/api/files/upload/start',
                                {'filename': 'unfinished.txt', 'size': 5})
        upload_id = started['upload_id']
        code, result = self.post('/api/files/upload/finish', {'upload_id': upload_id})
        self.assertEqual(code, 400)
        self.assertIn('Envio incompleto', result['error'])
        self.assertIn(upload_id, nu._ACTIVE)
        code, cancelled = self.post('/api/files/upload/cancel', {'upload_id': upload_id})
        self.assertEqual(code, 200)
        self.assertTrue(cancelled['cancelled'])


if __name__ == '__main__':
    unittest.main()
