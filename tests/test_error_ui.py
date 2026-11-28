"""User-facing errors must not masquerade as rateable AI answers."""
from pathlib import Path
import unittest
import server


class ErrorMessageUXTests(unittest.TestCase):
    def test_api_errors_are_system_notices_without_model_feedback(self):
        html = (Path(server.__file__).resolve().parent / 'index.html').read_text(encoding='utf-8')
        self.assertIn("role==='assistant'?'NOVA':'SISTEMA'", html)
        self.assertIn("if(role==='assistant' && text!=='A processar…')", html)
        self.assertIn("const node=message('system','Não foi possível confirmar o resultado deste envio:", html)
        self.assertIn("showChatDeliveryUnknown(e)", html)
        self.assertIn("node.dataset.chatDeliveryState=receipt.status", html)
        self.assertNotIn("message('assistant','Erro: '+e.message)", html)

    def test_success_is_preserved_if_refresh_fails(self):
        html = (Path(server.__file__).resolve().parent / 'index.html').read_text(encoding='utf-8')
        self.assertIn("message('assistant',response.answer,response.sources||[]", html)
        self.assertIn("catch(e){$('status').textContent='Resposta recebida; atualização dos painéis falhou:", html)
        self.assertEqual(html.count("response=await api('/api/chat'"), 1)
        error_branch = html[html.index("catch(e){\n   wait.remove();"):]
        self.assertNotIn("response=await api('/api/chat'", error_branch)

if __name__ == '__main__':
    unittest.main()
