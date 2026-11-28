"""NOVA Android v0.3 experimental *opt-in* free-model inference.

The v0.2 native chat/notes database remains local and separate from Termux.
Only the most recently saved user message is sent to OpenRouter after an
explicit, per-request UI confirmation. No notes, files, history, or API keys
are persisted by this module. No background work, fallback or retry.
"""
from __future__ import annotations

import json
import re
import socket
import urllib.error
import urllib.request

import native_engine as native

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
FREE_MODEL_ID = "openrouter/free"
MAX_RESPONSE_BYTES = 80_000
MAX_REPLY_CHARS = 5000
HTTP_TIMEOUT_SECONDS = 35


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Do not follow redirects with an Authorization bearer token."""
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        raise ValueError("Redirecionamento da API bloqueado.")


def _recent_user_message(files_dir):
    with native.closing(native._connection(files_dir)) as con:
        row = con.execute(
            "SELECT body,kind FROM local_messages ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if not row:
        raise ValueError("Guarda primeiro uma mensagem de teste.")
    if row[1] == "resposta_ia_gratis":
        raise ValueError("Esta mensagem já recebeu resposta. Guarda uma nova pergunta.")
    question = row[0]
    if not isinstance(question, str) or not 1 <= len(question) <= native.MAX_MESSAGE_CHARS:
        raise ValueError("Mensagem guardada inválida para envio.")
    return question


def latest_question_preview(files_dir):
    """A short, safe preview to show before a third-party request."""
    question = _recent_user_message(files_dir)
    return json.dumps({
        "last_user_message": question[:180],
        "truncated_preview": len(question) > 180,
        "provider": "OpenRouter",
        "model": FREE_MODEL_ID,
        "transmits_only_last_message": True,
        "transmits_memories": False,
        "transmits_history": False,
        "inference_cost_expected_usd": 0,
        "inference_cost_verified": False,
        "no_automatic_retry": True,
    }, ensure_ascii=False)


def _openrouter_once(question, key, opener=None):
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{15,240}", key):
        raise ValueError("Chave OpenRouter inválida. Não a escrevas no chat.")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("Não há uma pergunta válida para o modelo.")

    payload = {
        "model": FREE_MODEL_ID,
        "stream": False,
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": (
                "És a NOVA, um assistente pessoal. Responde em português europeu, "
                "diretamente. Distingue factos de incertezas. Não afirmes ter "
                "pesquisado ou lido ficheiros. Não tens acesso a notas anteriores."
            )},
            {"role": "user", "content": question},
        ],
    }
    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + key,
            "User-Agent": "NOVA-Android-Private-Prototype/0.3",
        },
    )
    transport = opener if opener is not None else urllib.request.build_opener(_NoRedirect())
    try:
        with transport.open(request, timeout=HTTP_TIMEOUT_SECONDS) as response:
            if getattr(response, "status", 200) != 200:
                raise RuntimeError("O fornecedor devolveu um estado inesperado.")
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise RuntimeError("A resposta excedeu o limite de segurança.")
        body = json.loads(raw.decode("utf-8"))
        choices = body.get("choices") if isinstance(body, dict) else None
        if not isinstance(choices, list) or not choices:
            raise RuntimeError("Resposta da API sem conteúdo.")
        msg = choices[0].get("message")
        answer = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(answer, str) or not answer.strip():
            raise RuntimeError("O modelo não devolveu uma resposta textual.")
        if len(answer) > MAX_REPLY_CHARS:
            raise RuntimeError("A resposta foi demasiado extensa para este protótipo.")
        model = body.get("model", FREE_MODEL_ID)
        if not isinstance(model, str) or len(model) > 160:
            model = FREE_MODEL_ID
        # Do not return usage or raw provider data: the prototype does not
        # account for API billing and must not imply confirmed zero cost.
        return {"answer": answer.strip(), "model": model}
    except urllib.error.HTTPError as error:
        raise RuntimeError(
            "OpenRouter HTTP " + str(error.code) +
            ". Pedido não repetido. Confirma limites no portal do fornecedor."
        ) from None
    except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
        raise RuntimeError(
            "Falha de rede/timeout. O pedido pode ter chegado ao fornecedor. "
            "Não o repetimos automaticamente."
        ) from None
    except (UnicodeError, json.JSONDecodeError, ValueError):
        raise RuntimeError("Resposta da API inválida ou redirecionamento bloqueado.") from None


def respond_to_latest(files_dir, key):
    """One explicit request, one saved assistant reply after success only."""
    question = _recent_user_message(files_dir)
    reply = _openrouter_once(question, key)
    saved = native.save_assistant_reply(files_dir, reply["answer"])
    return json.dumps({
        "status": "answer_saved",
        "provider": "OpenRouter",
        "model_used": reply["model"],
        "model_requested": FREE_MODEL_ID,
        "free_pricing_expected": True,
        "cost_confirmed": False,
        "automatic_retry": False,
        "data": json.loads(saved),
    }, ensure_ascii=False)
