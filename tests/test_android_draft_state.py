"""Exercise private composer state through the authenticated HTTP transport."""
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import threading
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tests.test_android_backup_restore import android, server


@unittest.skipUnless(android is not None, "Android runtime absent in Termux smoke")
class AndroidDraftStateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        (self.root / "nova_data").mkdir()
        self.enterContext(patch.multiple(android, _ROOT=self.root, _HTTPD=object()))
        self.open_runtime()

    def open_runtime(self):
        handler = android._handler_class(server, "synthetic-session")
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_port}/_nova/draft"
        thread = threading.Thread(target=self.httpd.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)

    def request(self, state=None, authenticated=True):
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["Cookie"] = "nova_session=synthetic-session"
        body = json.dumps(state).encode() if state is not None else None
        with patch.object(server, "PORT", self.httpd.server_port):
            with urlopen(Request(self.url, body, headers), timeout=3) as response:
                return json.load(response)

    def test_draft_and_unknown_attempt_survive_new_port_without_resend(self):
        initial = {"draft": "", "attempts": []}
        self.assertEqual(self.request(), initial)
        draft = {"draft": "  rascunho B  \n  linha 2  \n", "attempts": [
            {"id": "a1", "text": "  mensagem A  "}]}
        with patch.object(server, "post_remote", side_effect=AssertionError("unexpected inference")):
            self.request(draft)
            self.open_runtime()
            self.assertEqual(self.request(), draft)
            self.request(initial)
            self.assertEqual(self.request(), initial)

    def test_unauthenticated_and_malformed_input_do_not_change_draft(self):
        valid = {"draft": "B", "attempts": []}
        self.request(valid)
        for state, authenticated, expected in (
            (None, False, 403), (valid, False, 403),
            ({"draft": ["B"], "attempts": []}, True, 400),
            ({"draft": "B", "attempts": [{"id": "a", "text": ""}]}, True, 400),
            ({"draft": "B" * 7501, "attempts": []}, True, 400),
            ({"draft": "\ud800", "attempts": []}, True, 400),
        ):
            with self.subTest(status=expected):
                with self.assertRaises(HTTPError) as caught:
                    self.request(state, authenticated)
                caught.exception.close()
                self.assertEqual(caught.exception.code, expected)
        self.assertEqual(self.request(), valid)
