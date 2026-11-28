"""Static and contract tests for the no-retry chat-delivery UI.

The Browser smoke separately exercises the same flow with intercepted HTTP,
without making model calls.
"""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "index.html").read_text(encoding="utf-8")


class ChatDeliveryUIContract(unittest.TestCase):
    def test_only_one_chat_post_in_send_handler(self):
        send = HTML.split("async function send(){", 1)[1].split("$('research').onchange=", 1)[0]
        self.assertEqual(send.count("api('/api/chat'"), 1)
        self.assertIn("showChatDeliveryUnknown(e)", send)
        self.assertIn("const delivery=chatDeliveryReceipt(response)", send)

    def test_unknown_is_not_a_claim_of_no_charge(self):
        begin = HTML.split("function showChatDeliveryUnknown(error){", 1)[1]
        block = begin.split("async function send(){", 1)[0]
        self.assertIn("pode ter sido processada e cobrada", block)
        self.assertIn("A NOVA não repetiu o pedido", block)
        self.assertIn("reason_code:'reply_unconfirmed'", HTML)
        self.assertIn("status:'unknown'", HTML)
        self.assertIn("cost_usd:null", HTML)
        self.assertNotIn("api('/api/chat'", block)

    def test_history_check_is_existing_get_only(self):
        block = HTML.split("function showChatDeliveryUnknown(error){", 1)[1].split("async function send(){", 1)[0]
        self.assertIn("get('/api/state')", block)
        self.assertIn("Consultar histórico (sem nova chamada ao modelo)", block)
        self.assertIn("Isto não prova que correspondam à tentativa perdida", block)
        self.assertIn("const records=Array.isArray(state.messages)", block)
        self.assertNotIn("location.reload()", block)
        self.assertNotIn("api('/api/chat'", block)

    def test_confirmed_result_is_source_backed_and_visible(self):
        self.assertIn("reason_code:'chat_id_confirmed'", HTML)
        self.assertIn("saved.dataset.chatDeliveryState=delivery.status", HTML)
        self.assertIn("saved.dataset.reasonCode=delivery.reason_code", HTML)
        self.assertIn("status:'response_received'", HTML)

    def test_no_new_backend_contract(self):
        self.assertNotIn('/api/chat/status', HTML)
        self.assertNotIn("localStorage.setItem('nova_pending_chat'", HTML)
        self.assertEqual(len(re.findall(r"async function send\(\)", HTML)), 1)


if __name__ == "__main__":
    unittest.main()
