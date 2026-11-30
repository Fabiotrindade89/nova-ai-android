"""NOVA Android standalone 1.1.0: authenticated local server, sandboxed data.

Packages the existing NOVA Python runtime and HTML from the same repository
revision. No Termux imports or paths, no auto-learning thread, no credentials
baked into the APK. Only the native host may initialize the HTTP session.
"""
import io
from collections import Counter
from contextlib import closing
from functools import wraps
import json
import os
import re
from pathlib import Path
import secrets
import sqlite3
import tempfile
import threading
import math
from datetime import datetime, timezone
import urllib.parse
import local_chat
import nova_android_intelligence as brain
import nova_android_relevance as relevance
from http import cookies
from http.server import ThreadingHTTPServer

_HTTPD = None
_SESSION = None
_LAUNCH = None
_PORT = None
_LOCK = threading.RLock()
_ROOT = None
_ACTIVE_REQUESTS = 0
_RESTORING = False
_BACKUP_MAX_BYTES = 70_000_000
_RESTORE_POINT = "nova_restore_rollback.sqlite3"
_REQUIRED_BACKUP_TABLES = {"chat", "memories", "cost", "settings"}
_DRAFT_MAX_BYTES = 412_000

# Paid access is explicit and scoped to the current authenticated /api/chat
# request. No lab, learning, background worker or other endpoint can spend.
_PAID_REQUEST = threading.local()
_PAID_MONTH_ESTIMATE_CAP_USD = 8.0
_PAID_CALL_ESTIMATE_CAP_USD = 0.15
_PAID_MODELS = {
    "paid_luna": {
        "id": "openai/gpt-6-luna", "input": 0.10, "output": 0.50,
        "name": "GPT-6 Luna · pago",
        "description": "Conversa e tarefas gerais de baixo custo. Confirma cada envio.",
    },
    "paid_deepseek": {
        "id": "deepseek/deepseek-v4.1-flash", "input": 0.13, "output": 0.52,
        "name": "DeepSeek V4.1 Flash · pago",
        "description": "Programação e análises económicas. Confirma cada envio.",
    },
    "paid_sonnet": {
        "id": "anthropic/claude-sonnet-5.5", "input": 2.0, "output": 10.0,
        "name": "Claude Sonnet 5.5 · pago",
        "description": "Análises difíceis e programação exigente; custo superior. Confirma cada envio.",
    },
}


_FREE_MODELS = {
    "free_nemotron": ("nvidia/nemotron-3-ultra-550b-a55b:free", "Nemotron Ultra · grátis",
                      "Alternativa para texto e raciocínio."),
    "free_ernie": ("baidu/ernie-5.5-flash-preview:free", "ERNIE 5.5 Flash · grátis",
                   "Escolha online inicial. Pré-visualização para texto."),
    "free_super_vl": ("nvidia/nemotron-3.5-super-vl:free", "Nemotron 3.5 Super VL · grátis",
                      "A NOVA utiliza a entrada de texto deste modelo."),
    "free_lightning": ("nvidia/nemotron-3.5-lightning:free", "Nemotron 3.5 Lightning · grátis",
                       "Alternativa para texto."),
    "free_gemma": ("google/gemma-4-26b-a4b-it:free", "Gemma 4 26B · grátis",
                   "A NOVA utiliza a entrada de texto deste modelo."),
    "free_gemma_31b": ("google/gemma-4-31b-it:free", "Gemma 4 31B · grátis",
                       "A NOVA utiliza a entrada de texto deste modelo."),
    "free_auto": ("openrouter/free", "Gratuito · automático",
                  "A OpenRouter escolhe um modelo gratuito disponível."),
}
_FREE_IDS = frozenset(model[0] for model in _FREE_MODELS.values())


def _register_android_free_models(nova):
    for key, (model_id, label, description) in _FREE_MODELS.items():
        nova.MODELS[key] = {"id": model_id, "input": 0.0, "output": 0.0,
                            "reserve_in": 0.0, "reserve_out": 0.0}
        nova.MODEL_LABELS[key] = (label, description)


def _register_android_paid_models(nova):
    # Add Android-only aliases; never mutate the canonical repository source.
    for name, entry in _PAID_MODELS.items():
        nova.MODELS[name] = {
            "id": entry["id"], "input": entry["input"], "output": entry["output"],
            "reserve_in": entry["input"] * 1.5,
            "reserve_out": entry["output"] * 1.5,
        }
        nova.MODEL_LABELS[name] = (entry["name"], entry["description"])


def _paid_request_estimate(payload, entry):
    """Conservative local estimate, NOT a provider billing guarantee."""
    approx_input = max(250, math.ceil(
        len(json.dumps(payload.get("messages", []), ensure_ascii=False)) / 2
    ))
    completion = int(payload.get("max_tokens", 4096))
    if completion < 1 or completion > 4096:
        raise ValueError("Limite de geração pago inválido.")
    estimate = (
        approx_input * entry["input"] * 1.5 +
        completion * entry["output"] * 1.5
    ) / 1_000_000
    return estimate


def _guard_paid_budget(nova, payload, model_id):
    allowed = getattr(_PAID_REQUEST, "model", None)
    entry = _PAID_MODELS.get(allowed)
    if not entry or model_id != entry["id"]:
        raise ValueError("Modelo pago bloqueado: é necessária confirmação neste envio.")
    estimated = _paid_request_estimate(payload, entry)
    if estimated > _PAID_CALL_ESTIMATE_CAP_USD:
        raise ValueError(
            "Pedido pago demasiado grande para o limite conservador de 0,15 USD "
            "estimados por envio. Reduz o histórico, anexos ou complexidade."
        )
    if nova.spend() + estimated > _PAID_MONTH_ESTIMATE_CAP_USD:
        raise ValueError(
            "Travão local de 8 USD estimados por mês atingido. "
            "Consulta o limite real da chave na OpenRouter. "
            "Não houve chamada paga."
        )
    return estimated


def _pdf_reader(raw):
    if not raw.startswith(b"%PDF-"):
        raise ValueError("PDF inválido.")
    try:
        from pypdf import PdfReader
        pdf = PdfReader(io.BytesIO(raw), strict=False)
        if pdf.is_encrypted:
            raise ValueError("PDF protegido por palavra-passe.")
        texts = []
        count = 0
        for page in pdf.pages[:150]:
            text = page.extract_text() or ""
            if text:
                left = 800_000 - count
                if left <= 0:
                    break
                texts.append(text[:left])
                count += min(len(text), left)
        complete = "\n".join(texts).strip()
        if not complete:
            raise ValueError("PDF sem texto digital extraível. OCR indisponível.")
        return complete, "Texto PDF digital extraído no Android por pypdf, até 150 páginas; sem OCR."
    except ValueError:
        raise
    except Exception:
        raise ValueError("Não foi possível extrair texto deste PDF no Android.") from None


def _known_free(model):
    return isinstance(model, str) and model in _FREE_IDS


_FACT_QUERY = re.compile(
    r"(?iu)^\s*(?:quem(?:\s+[eé])?|qual(?:\s+[eé])?|quais\s+s[aã]o|"
    r"quando|onde|quantos?|o\s+que\s+[eé])\b"
)
_DETAIL_REQUEST = re.compile(
    r"(?iu)\b(?:explica|explica-me|detalha|desenvolve|aprofund|"
    r"compara|analisa|análise|lista|enumera|tabela|passo\s+a\s+passo|"
    r"fontes|cita|referências|metodologia|pesquisa)\b"
)

_ANSWER_STYLE = (
    "ORIENTAÇÃO EDITORIAL DA NOVA ANDROID (aplica-se apenas à resposta, não é dado web): "
    "Responde em português europeu e começa imediatamente pela informação pedida. "
    "Adapta o comprimento à complexidade e às instruções explícitas do utilizador. "
    "Não incluas automaticamente listas, contexto histórico, biografias, curiosidades, "
    "estatísticas da pesquisa nem um relatório de proveniência. "
    "O painel expansível Fontes e verificações já mostra os detalhes técnicos da pesquisa. "
    "Se pesquisaste, usa apenas fontes efetivamente presentes nos dados deste pedido; "
    "dá prioridade a documentos primários ou páginas institucionais pertinentes "
    "quando existirem e apoia afirmações verificáveis com referências [n] corretas. "
    "Não inventes fontes, leitura, validação oficial nem certeza independente. "
    "Se a pesquisa não trouxe documentação primária, evita conclusões categóricas "
    "quando isso alterar a resposta, mas não faças um relatório metodológico por defeito. "
    "Se o utilizador pedir explicação longa, comparação, análise, fontes ou método, "
    "responde com o detalhe efetivamente solicitado. "
)
_SHORT_FACT_STYLE = (
    "ESTA PERGUNTA É FACTUAL, CURTA E DIRETA: responde tipicamente em uma ou duas "
    "frases, até cerca de 65 palavras, incluindo o contexto essencial e uma "
    "referência válida quando necessária. Sem títulos, listas, tópicos adicionais "
    "ou notas de proveniência técnica. Não omitas uma incerteza material. "
)

_PRIMARY_DOMAIN_ROOTS = (
    "casareal.es", "presidencia.pt", "gov.pt", "portugal.gov.pt",
    "gov.br", "gov.uk", "gob.es", "gov", "europa.eu",
    "who.int", "un.org", "ine.pt", "dre.pt",
)


def _source_is_likely_institutional(url):
    # Domain patterns only rank reading candidates; they NEVER prove truth.
    try:
        parsed = urllib.parse.urlsplit(url)
        host = (parsed.hostname or "").lower().rstrip(".")
        if parsed.scheme != "https" or not host or parsed.username or parsed.password:
            return False
        return any(host == domain or host.endswith("." + domain)
                   for domain in _PRIMARY_DOMAIN_ROOTS)
    except (TypeError, ValueError):
        return False


def _android_prioritize_sources(nova):
    original = nova.source_selection
    if getattr(original, "_nova_android_source_priority", False):
        return

    def source_selection(query, candidates):
        baseline = original(query, candidates)
        # Preserve canonical relevance ranking and domain diversity. Only
        # move *relevant* institutional domains ahead of ordinary publishers.
        # No search, fetching, source removal or fake source labels.
        seen = set()
        distinct, repeats = [], []
        for entry in baseline:
            try:
                host = (urllib.parse.urlsplit(str(entry.get("url") or "")).hostname or "").lower()
            except (TypeError, ValueError):
                host = ""
            if host and host in seen:
                repeats.append(entry)
            else:
                distinct.append(entry)
                if host:
                    seen.add(host)
        def priority(entry):
            score = nova.nr.relevance_score(query, "",
                      str(entry.get("title") or ""), str(entry.get("snippet") or ""))
            return _source_is_likely_institutional(entry.get("url")) and score >= 3
        return sorted(distinct, key=lambda entry: not priority(entry)) + repeats

    source_selection._nova_android_source_priority = True
    nova.source_selection = source_selection


def _android_editorial_prompt(messages):
    if not isinstance(messages, list) or not messages:
        return None
    last = messages[-1]
    if not isinstance(last, dict) or last.get("role") != "user":
        return None
    original = str(last.get("content") or "").rsplit(
        "PEDIDO ORIGINAL DO UTILIZADOR:\n", 1
    )[-1]
    question = original.strip()
    simple = (len(question) <= 140 and bool(_FACT_QUERY.search(question))
              and not _DETAIL_REQUEST.search(question))
    return _ANSWER_STYLE + (_SHORT_FACT_STYLE if simple else "")


def _android_focus_followup(nova):
    original = nova.ni.followup_query
    if getattr(original, "_nova_android_focused", False):
        return

    def focused(query):
        default = original(query)
        if not (getattr(_PAID_REQUEST, "chat", False)
                and getattr(_PAID_REQUEST, "research", False)):
            return default
        question = getattr(_PAID_REQUEST, "question", "") or query
        return relevance.topical_followup(
            question, default, year=datetime.now(timezone.utc).year)

    focused._nova_android_focused = True
    nova.ni.followup_query = focused


def _android_relevance_search(nova):
    """Filter web hits before they reach research_context or page readers.

    A request-scoped filter keeps Termux, diagnostic searches and background
    operations untouched. A zero-relevance response is NOT called a successful
    web search, even when a provider delivered 6 unrelated URLs.
    """
    original = nova.web_search
    if getattr(original, "_nova_android_relevance", False):
        return

    def filtered_search(query):
        found, engine, error = original(query)
        if not getattr(_PAID_REQUEST, "chat", False) or not getattr(
                _PAID_REQUEST, "research", False):
            return found, engine, error
        question = getattr(_PAID_REQUEST, "question", "") or query
        report = relevance.filter_results(question, found)
        _PAID_REQUEST.search_attempts = getattr(_PAID_REQUEST, "search_attempts", 0) + 1
        _PAID_REQUEST.search_discarded = getattr(_PAID_REQUEST, "search_discarded", 0) + report["discarded"]
        _PAID_REQUEST.search_accepted = getattr(_PAID_REQUEST, "search_accepted", 0) + report["accepted"]
        if report["accepted"]:
            return report["sources"], engine, error
        if report["retrieved"]:
            return [], engine, "Resultados recebidos, mas sem relação demonstrada com a pergunta."
        return [], engine, error

    filtered_search._nova_android_relevance = True
    nova.web_search = filtered_search


def _android_local_chat_reply(nova, message, answer, *, origin, research, switched, freshness):
    """Persist a deterministic answer with the same chat receipt as model replies.

    No model, browsing, background retries or spend accounting is performed.
    The answer is a local device value or an explicitly dated offline snapshot.
    """
    with nova.db() as con:
        con.execute("INSERT INTO chat(role,content) VALUES(?,?)", ("user", message))
        cur = con.execute("INSERT INTO chat(role,content) VALUES(?,?)",
                          ("assistant", answer))
        con.commit()
        chat_id = cur.lastrowid
    return {
        "answer": answer,
        "sources": [],
        "pages_read": 0,
        "source_evidence": None,
        "searches": [],
        "search_engine": None,
        "research_requested": bool(research),
        "research_ok": None,
        "search_error": None,
        "search_query": None,
        "cost_usd": 0,
        "cost_source": "android_" + origin,
        "month_spend_estimate_usd": nova.spend(),
        "files_used": [],
        "model_status": "local_answer",
        "chat_id": chat_id,
        "routing": switched,
        "freshness": freshness,
        "automatic_paid": False,
        "local_provenance": origin,
        "local_verified_at": ("2026-11-13" if origin == "dated_official_snapshot" else None),
        "local_source_url": (brain._PORTUGAL_PRESIDENT_OFFICIAL_SOURCE
                             if origin == "dated_official_snapshot" else None),
        "web_fetched_this_turn": False,
    }


def _android_intelligence_generate(nova):
    """Route only opted-in free_auto chats; attach provenance diagnostics.

    The same request thread owns its router and freshness metadata.
    Private saved memories are excluded from Android requests.
    """
    original = nova.generate
    if getattr(original, "_nova_android_intelligence", False):
        return
    memories = getattr(nova, "memories", None)
    if memories is not None and not getattr(memories, "_nova_android_private", False):
        def private_memories():
            # Other loopback requests can still list and manage saved memories.
            return [] if getattr(_PAID_REQUEST, "exclude_saved_memories", False) else memories()
        private_memories._nova_android_private = True
        nova.memories = private_memories

    def guided_generate(message, research, model_name, *args, **kwargs):
        chat = getattr(_PAID_REQUEST, "chat", False) is True
        switched = brain.route_free(
            message, model_name,
            getattr(_PAID_REQUEST, "auto_router", False) if chat else False)
        chosen = switched["selected"]
        freshness = brain.freshness_risk(message, research)
        if chat:
            local = brain.local_calendar_answer(message)
            origin = "device_clock"
            if local is None and research is not True:
                # Only resolve an ambiguous "seu presidente" if the recent
                # conversation actually refers to Portugal.
                previous = nova.history()
                relevant = previous[-4:] if isinstance(previous, list) else []
                context = " ".join(
                    str(item.get("content") or "")
                    for item in relevant
                    if isinstance(item, dict) and item.get("role") in ("user", "assistant")
                )
                local = brain.portugal_president_snapshot_answer(
                    message, context=context)
                origin = "dated_official_snapshot"
            if local is not None:
                return _android_local_chat_reply(
                    nova, message, local, origin=origin, research=research,
                    switched=switched, freshness=freshness)
        previous = getattr(_PAID_REQUEST, "exclude_saved_memories", False)
        _PAID_REQUEST.exclude_saved_memories = True
        try:
            result = original(message, research, chosen, *args, **kwargs)
        finally:
            _PAID_REQUEST.exclude_saved_memories = previous
        if chat and isinstance(result, dict):
            result["routing"] = switched
            result["freshness"] = freshness
            result["automatic_paid"] = False
            if research:
                result["search_relevance"] = {
                    "search_calls": getattr(_PAID_REQUEST, "search_attempts", 0),
                    "accepted_results": getattr(_PAID_REQUEST, "search_accepted", 0),
                    "discarded_results": getattr(_PAID_REQUEST, "search_discarded", 0),
                    "relevance_is_factual_verification": False,
                }
        return result

    guided_generate._nova_android_intelligence = True
    nova.generate = guided_generate


def _protect_paid_inference(nova):
    original = nova.post_remote
    if getattr(original, "_nova_android_paid_gate", False):
        return

    def guarded(payload):
        if not isinstance(payload, dict):
            raise ValueError("Pedido ao modelo inválido.")
        model_id = payload.get("model")
        is_free = _known_free(model_id)
        if not is_free and model_id not in {
            entry["id"] for entry in _PAID_MODELS.values()
        }:
            raise ValueError("Modelo não autorizado nesta APK.")

        outbound = dict(payload)
        if is_free:
            if any(key in outbound for key in ("models", "route", "provider", "preset")):
                raise ValueError("O pedido gratuito exige um único modelo autorizado.")
            outbound["provider"] = {
                "max_price": {"prompt": 0, "completion": 0, "request": 0},
            }
            if model_id != "openrouter/free":
                outbound["provider"]["allow_fallbacks"] = False
        # Prevent hidden reasoning from consuming the full output budget.
        # The estimate below is checked *against this actual request*.
        outbound["max_tokens"] = 4096
        guideline = _android_editorial_prompt(outbound.get("messages"))
        if guideline is not None:
            # External research is never enabled here. We only *describe*
            # freshness uncertainty when the user explicitly disabled it.
            messages = list(outbound["messages"])
            original_text = str(messages[-1].get("content", "")).rsplit(
                "PEDIDO ORIGINAL DO UTILIZADOR:\n", 1)[-1].strip()
            if getattr(_PAID_REQUEST, "chat", False) is True:
                status = brain.freshness_risk(
                    original_text, getattr(_PAID_REQUEST, "research", True))
                if status["status"] == "not_checked_mutable":
                    guideline += (
                        " SEM PESQUISA NESTE TURNO: dados sobre "
                        + status["category"] + " podem ter mudado. "
                        "Não atribuas atualização, confirmação ou números "
                        "atuais sem uma fonte já presente e válida. "
                        "Quando necessário, identifica a incerteza de forma breve. "
                        "Nunca inicies pesquisa nem sugiras que a executaste."
                    )
                try:
                    with nova.db() as con:
                        approved = brain.notes_context(con, original_text)
                except Exception:
                    # Note retrieval must never interrupt ordinary chat.
                    approved = ""
                if approved:
                    guideline += "\n" + approved
            messages.insert(len(messages) - 1, {"role": "system", "content": guideline})
            outbound["messages"] = messages

        if (getattr(_PAID_REQUEST, "chat", False)
                and getattr(_PAID_REQUEST, "research", False)
                and getattr(_PAID_REQUEST, "search_attempts", 0) > 0
                and getattr(_PAID_REQUEST, "search_accepted", 0) == 0
                and brain.freshness_risk(
                    getattr(_PAID_REQUEST, "question", ""), False
                )["status"] == "not_checked_mutable"):
            # The canonical server would otherwise fall back to the model's
            # potentially stale knowledge after receiving zero usable hits.
            # Abort BEFORE sending the request and incurring model charges.
            raise ValueError(
                "Pesquisa sem fontes relevantes para confirmar uma informação "
                "que pode ter mudado. A NOVA não enviou o pedido ao modelo. "
                "Podes tentar uma pergunta mais específica ou desativar "
                "a pesquisa, sabendo que a resposta não estará atualizada."
            )
        if not is_free:
            _guard_paid_budget(nova, outbound, model_id)
            # Sonnet is a thinking model: low effort avoids unnecessarily
            # burning the entire output budget on trivial prompts.
            if model_id == _PAID_MODELS["paid_sonnet"]["id"]:
                outbound["reasoning"] = {"effort": "low"}
        try:
            return original(outbound)
        except ValueError as exc:
            if str(exc).startswith("Falta a chave OpenRouter."):
                raise ValueError(
                    "OpenRouter não configurado. Abre Menu → "
                    "Definições da aplicação → Configurar OpenRouter."
                ) from None
            raise

    guarded._nova_android_paid_gate = True
    nova.post_remote = guarded


def _during_request(method):
    @wraps(method)
    def guarded(self):
        global _ACTIVE_REQUESTS
        with _LOCK:
            available = not _RESTORING
            if available:
                _ACTIVE_REQUESTS += 1
        if not available:
            return self.json({"error": "Restauro local em curso.",
                              "provider_request_completed": False}, 503)
        try:
            return method(self)
        finally:
            with _LOCK:
                _ACTIVE_REQUESTS -= 1
    return guarded


def _validate_draft(state):
    if not isinstance(state, dict) or set(state) != {"draft", "attempts"}:
        raise ValueError("Rascunho inválido.")
    draft, attempts = state["draft"], state["attempts"]
    if (not isinstance(draft, str) or len(draft) > 7500
            or not isinstance(attempts, list) or len(attempts) > 8):
        raise ValueError("Rascunho inválido.")
    draft.encode("utf-8")  # Reject unpaired surrogates before storing the state.
    seen = set()
    for attempt in attempts:
        if not isinstance(attempt, dict) or set(attempt) != {"id", "text"}:
            raise ValueError("Envio guardado inválido.")
        identity, text = attempt["id"], attempt["text"]
        if (not isinstance(identity, str) or not re.fullmatch(r"[a-z0-9-]{1,36}", identity)
                or identity in seen or not isinstance(text, str) or not 0 < len(text) <= 7500):
            raise ValueError("Envio guardado inválido.")
        text.encode("utf-8")
        seen.add(identity)
    return state


def _composer_state(state=None):
    path = _ROOT / "nova_data" / "composer.json"
    with _LOCK:
        try:
            if state is None:
                return _validate_draft(json.loads(path.read_bytes()))
        except FileNotFoundError:
            return {"draft": "", "attempts": []}
        state = _validate_draft(state)
        temp = path.with_suffix(".tmp")
        try:
            with temp.open("w", encoding="ascii") as output:
                json.dump(state, output, ensure_ascii=True, separators=(",", ":"))
                output.flush()
                os.fsync(output.fileno())
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        return {"saved": True}


def _ui_preferences(nova):
    with closing(nova.db()) as con:
        row = con.execute("SELECT v FROM settings WHERE k='android_ui_preferences'").fetchone()
    if row is None:
        return None
    try:
        prefs = json.loads(row[0])
        return {"research": prefs.get("research") is True,
                "theme": "paper" if prefs.get("theme") == "paper" else "dark"}
    except (AttributeError, ValueError):
        return None


def _handler_class(nova, session):
    class AuthenticatedHandler(nova.Handler):
        def json(self, data, status=200):
            # The canonical server records provider usage before rejecting
            # an empty result. Its generic 400 is NOT an unconfirmed network
            # failure: we received an OpenRouter response with no final text.
            # A completed empty response is not an uncertain network failure.
            # Paid requests can still count toward the provider's real bill.
            detail = data.get('error') if isinstance(data, dict) else None
            if (status == 400 and isinstance(detail, str) and
                detail.startswith("Pesquisa sem fontes relevantes")):
                return super().json({
                    "error": detail[:450],
                    "code": "search_no_relevant_sources",
                    "provider_request_completed": False,
                    "automatic_retry": False,
                }, 422)
            if (status == 400 and isinstance(detail, str) and
                (detail.startswith("Travão local de 8 USD") or
                 detail.startswith("Pedido pago demasiado grande") or
                 detail.startswith("Limite de geração pago inválido"))):
                return super().json({
                    "error": detail[:450],
                    "code": "paid_budget_blocked",
                    "provider_request_completed": False,
                    "automatic_retry": False,
                }, 422)
            if (status == 400 and isinstance(detail, str) and
                detail.startswith('Resposta sem texto final (')):
                diagnostic = detail.split('O consumo do pedido', 1)[0].strip()
                paid = getattr(_PAID_REQUEST, "model", None) in _PAID_MODELS
                if paid:
                    wording = (
                        "O modelo pago terminou sem resposta visível. "
                        + diagnostic[:220] + " "
                        "A operação pode ter sido contabilizada pela OpenRouter; "
                        "consulta o histórico e a utilização. "
                        "Não foi feita segunda chamada."
                    )
                else:
                    wording = (
                        "O modelo gratuito terminou sem resposta visível. "
                        + diagnostic[:220] + " "
                        "O pedido pode ter consumido quota gratuita; "
                        "não foi feita segunda chamada. Podes escolher outro "
                        "modelo gratuito no seletor."
                    )
                replacement = {
                    "error": wording[:500],
                    "code": "paid_model_empty" if paid else "free_model_empty",
                    "provider_request_completed": True,
                    "automatic_retry": False,
                }
                return super().json(replacement, 422)
            return super().json(data, status)

        def trusted_request(self):
            if not super().trusted_request():
                return False
            value = self.headers.get("Cookie", "")
            try:
                jar = cookies.SimpleCookie()
                jar.load(value)
                token = jar.get("nova_session")
                received = token.value if token else ""
            except cookies.CookieError:
                return False
            return secrets.compare_digest(received, session)

        @_during_request
        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == "/_nova/session":
                args = urllib.parse.parse_qs(parsed.query)
                supplied = args.get("token", [])
                # The bootstrap endpoint is secret-based and one-time
                # per app runtime; never reveals the token in an error.
                global _LAUNCH
                # The URL bootstrap code is single-use. Session cookies have
                # a separate secret and cannot be guessed from this URL.
                with _LOCK:
                    valid = (
                        len(supplied) == 1 and
                        _LAUNCH is not None and
                        secrets.compare_digest(supplied[0], _LAUNCH) and
                        nova.Handler.trusted_request(self)
                    )
                    if valid:
                        _LAUNCH = None
                if valid:
                    self.send_response(303)
                    self.send_header(
                        "Set-Cookie",
                        "nova_session=" + session +
                        "; HttpOnly; SameSite=Strict; Path=/"
                    )
                    self.send_header("Location", "/")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Referrer-Policy", "no-referrer")
                    self.end_headers()
                    return
                self.send_error(403)
                return
            if parsed.path.startswith("/_nova/local/"):
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                if parsed.path == "/_nova/local/status":
                    return self.json(dict(local_chat.status(), preferences=_ui_preferences(nova)))
                if parsed.path == "/_nova/local/result":
                    keys = urllib.parse.parse_qs(parsed.query).get("turn", [])
                    if len(keys) == 1:
                        try:
                            return self.json(local_chat.public_result(keys[0]))
                        except local_chat.LocalError as error:
                            return self.json({"error": str(error), "code": error.code}, 400)
                    return self.json({"error": "Identificador inválido.", "code": "invalid_request"}, 400)
                return self.json({"error": "Rota local inexistente."}, 404)
            if parsed.path == "/api/lab":
                return self.json({"error": "Laboratório desativado."}, 404)
            if (parsed.path in ("/api/usage/limits", "/api/models/live",
                               "/api/search/test", "/api/research/test")
                    and local_chat.offline_selected()):
                return self.json({"error": "Pesquisa e fornecedores disponíveis em modo Cloud.",
                                  "code": "local_mode_no_network"}, 409)
            if parsed.path == "/_nova/draft":
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                try:
                    return self.json(_composer_state())
                except (OSError, ValueError):
                    return self.json({"error": "Rascunho local indisponível."}, 500)
            if parsed.path == "/_nova/knowledge":
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                with nova.db() as con:
                    return self.json({"notes": brain.list_notes(con),
                                      "provider_calls": 0,
                                      "learning": "owner_approval_only"})
            return super().do_GET()

        @_during_request
        def do_POST(self):
            path = urllib.parse.urlsplit(self.path).path
            if path == "/_nova/preferences":
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                    return self.json({"error": "É exigido Content-Type: application/json"}, 415)
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= size <= 128:
                        raise ValueError("preferences_size")
                    prefs = json.loads(self.rfile.read(size))
                    if (not isinstance(prefs, dict) or set(prefs) != {"research", "theme"}
                            or type(prefs["research"]) is not bool
                            or prefs["theme"] not in ("dark", "paper")):
                        raise ValueError("preferences_values")
                    with nova.db() as con:
                        con.execute("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)",
                                    ("android_ui_preferences", json.dumps(prefs)))
                    return self.json(prefs)
                except (ValueError, RecursionError):
                    return self.json({"error": "Preferências inválidas."}, 400)
                except sqlite3.Error:
                    return self.json({"error": "Preferências indisponíveis."}, 503)
            if path.startswith("/_nova/local/"):
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                    return self.json({"error": "É exigido Content-Type: application/json"}, 415)
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 1 <= size <= 40_000:
                        raise ValueError("invalid_length")
                    body = json.loads(self.rfile.read(size))
                    if not isinstance(body, dict):
                        raise ValueError("invalid_body")
                    if path == "/_nova/local/start":
                        with _LOCK:
                            result = local_chat.start(body)
                        return self.json(result, 202)
                    if path == "/_nova/local/cancel":
                        return self.json(local_chat.cancel(body.get("turn")))
                    if path == "/_nova/local/mode":
                        return self.json(local_chat.set_mode(body.get("mode")))
                    if path == "/_nova/local/model":
                        if set(body) != {"action", "sha256"} or size > 128:
                            raise ValueError("invalid_model_action")
                        return self.json(local_chat.manage_model(body["action"], body["sha256"]))
                    return self.json({"error": "Rota local inexistente."}, 404)
                except local_chat.LocalError as error:
                    status = 409 if error.code == "engine_busy" else 400
                    return self.json({"error": str(error), "code": error.code}, status)
                except (ValueError, TypeError, RecursionError):
                    return self.json({"error": "Pedido local inválido.", "code": "invalid_request"}, 400)
                except Exception:
                    return self.json({"error": "Operação local interrompida. Consulta o histórico.",
                                      "code": "local_failure"}, 503)
            if path.startswith("/api/lab/"):
                return self.json({"error": "Laboratório desativado."}, 404)
            if path in ("/api/chat", "/api/learning/run") and local_chat.offline_selected():
                return self.json({"error": "Escolhe Cloud para usar os fornecedores online.",
                                  "code": "local_mode_no_network", "provider_request_completed": False}, 409)
            if path == "/api/chat/clear":
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                with _LOCK:
                    if local_chat.busy():
                        return self.json({"error": "Para a resposta local antes de apagar a conversa."}, 409)
                    return super().do_POST()
            if path == "/_nova/draft":
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                    return self.json({"error": "É exigido Content-Type: application/json"}, 415)
                try:
                    size = int(self.headers.get("Content-Length", "0"))
                    if not 0 < size <= _DRAFT_MAX_BYTES:
                        return self.json({"error": "Tamanho de rascunho inválido."}, 413)
                    state = _validate_draft(json.loads(self.rfile.read(size)))
                    return self.json(_composer_state(state))
                except (ValueError, RecursionError):
                    return self.json({"error": "Rascunho inválido."}, 400)
                except OSError:
                    return self.json({"error": "Não foi possível guardar o rascunho local."}, 500)
            if path == "/api/learning/toggle":
                self.send_error(403, "Aprendizagem automática desativada no Android")
                return
            if path in ("/_nova/knowledge/add", "/_nova/knowledge/delete"):
                if not self.trusted_request():
                    return self.json({"error": "Sessão não autorizada."}, 403)
                if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                    return self.json({"error": "É exigido Content-Type: application/json"}, 415)
                try:
                    n = int(self.headers.get("Content-Length", "0"))
                    if n < 1 or n > 2500:
                        return self.json({"error": "Pedido inválido ou demasiado grande."}, 413)
                    data = json.loads(self.rfile.read(n))
                    if not isinstance(data, dict):
                        raise ValueError("É exigido um objeto JSON.")
                    with nova.db() as con:
                        if path.endswith("/add"):
                            result = brain.add_note(
                                con, topic=data.get("topic"), fact=data.get("fact"),
                                source_url=data.get("source_url", ""),
                                needs_recheck=data.get("needs_recheck", True),
                                approved=data.get("approved") is True)
                        else:
                            brain.delete_note(con, note_id=data.get("id"),
                                              approved=data.get("approved") is True)
                            result = {"ok": True}
                    return self.json({"result": result, "provider_calls": 0})
                except (ValueError, TypeError, OverflowError) as exc:
                    return self.json({"error": str(exc)[:250]}, 400)
            if path != "/api/chat":
                return super().do_POST()

            # Inspect one authenticated chat request before handing it to
            # the canonical Handler. Restore the exact bytes to its reader.
            # Only an exact paid_consent:true on this request unlocks the
            # selected *allowlisted* paid model.
            if not self.trusted_request():
                return self.json({"error": "Sessão não autorizada."}, 403)
            if self.headers.get("Content-Type", "").split(";")[0].strip().lower() != "application/json":
                return super().do_POST()
            try:
                n = int(self.headers.get("Content-Length", "0"))
            except (ValueError, TypeError):
                return self.json({"error": "Tamanho de pedido inválido."}, 400)
            if n < 1 or n > 30_000:
                return self.json({"error": "Pedido demasiado grande ou vazio."}, 413)
            raw = self.rfile.read(n)
            try:
                body = json.loads(raw)
            except (TypeError, ValueError):
                return self.json({"error": "JSON inválido."}, 400)
            if not isinstance(body, dict):
                return self.json({"error": "Pedido tem de ser um objeto JSON."}, 400)
            model = body.get("model", "rapido")
            if not isinstance(model, str) or model.startswith("local"):
                return self.json({"error": "Seleciona um modelo Cloud válido.",
                                  "provider_request_completed": False}, 400)
            if model in _PAID_MODELS and body.get("paid_consent") is not True:
                return self.json({
                    "error": "Este modelo pago exige confirmação explícita neste envio.",
                    "code": "paid_consent_required",
                    "provider_request_completed": False,
                }, 403)
            self.rfile = io.BytesIO(raw)
            try:
                _PAID_REQUEST.model = model if model in _PAID_MODELS else None
                _PAID_REQUEST.chat = True
                _PAID_REQUEST.research = body.get("research", True) is True
                _PAID_REQUEST.question = body.get("message", "")
                _PAID_REQUEST.search_attempts = 0
                _PAID_REQUEST.search_accepted = 0
                _PAID_REQUEST.search_discarded = 0
                _PAID_REQUEST.auto_router = body.get("auto_router") is True
                return super().do_POST()
            finally:
                _PAID_REQUEST.model = None
                _PAID_REQUEST.chat = False
                _PAID_REQUEST.research = True
                _PAID_REQUEST.question = ""
                _PAID_REQUEST.search_attempts = 0
                _PAID_REQUEST.search_accepted = 0
                _PAID_REQUEST.search_discarded = 0
                _PAID_REQUEST.auto_router = False

        def log_message(self, fmt, *args):
            # Do not leak the launch URL/session token to Android logs.
            return

    return AuthenticatedHandler


def start(files_dir):
    """Idempotently start a loopback HTTP server. Returns secret launch URL.

    The native activity must copy index.html from its own APK assets into
    files_dir before calling this function.
    """
    global _HTTPD, _SESSION, _LAUNCH, _PORT, _ROOT
    with _LOCK:
        if _HTTPD is not None:
            # New activity (e.g. screen rotation): mint a fresh single-use
            # bootstrap URL without replacing the existing session cookie.
            _LAUNCH = secrets.token_urlsafe(32)
            return "http://127.0.0.1:%d/_nova/session?token=%s" % (_PORT, _LAUNCH)
        # Android getFilesDir() is the trusted root supplied by the native
        # activity. Chaquopy's HOME may vary between runtime versions, so
        # comparing against the inherited environment caused false failures.
        root = Path(files_dir).resolve(strict=True)
        if not root.is_dir() or not (root / "index.html").is_file():
            raise ValueError("Diretório Android inválido ou interface ausente.")
        os.environ["HOME"] = str(root)
        os.environ["NOVA_ANDROID_APP"] = "1"
        import server as nova
        nova.ROOT = root
        nova.DATA = root / "nova_data"
        nova.DB_PATH = nova.DATA / "nova.sqlite3"
        # Do not read Termux files or persist provider credentials here.
        nova.KEY_FILE = nova.DATA / "__not_used_openrouter_key"
        nova.TAVILY_KEY_FILE = nova.DATA / "__not_used_tavily_key"
        nova.nf._read_pdf = _pdf_reader
        _register_android_free_models(nova)
        _register_android_paid_models(nova)
        _android_focus_followup(nova)
        _android_relevance_search(nova)
        _android_intelligence_generate(nova)
        _protect_paid_inference(nova)
        _android_prioritize_sources(nova)
        _android_free_advice(nova)
        with nova.db() as con:
            brain.init_db(con)
        local_chat.configure(str(root))
        nova.set_learning_enabled(False)
        token = secrets.token_urlsafe(32)
        _SESSION = token
        _LAUNCH = secrets.token_urlsafe(32)
        cls = _handler_class(nova, token)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), cls)
        httpd.daemon_threads = True
        port = httpd.server_address[1]
        nova.PORT = port
        _HTTPD = httpd
        _PORT = port
        _ROOT = root
        threading.Thread(
            target=httpd.serve_forever,
            daemon=True,
            name="nova-android-local-server"
        ).start()
        return "http://127.0.0.1:%d/_nova/session?token=%s" % (port, _LAUNCH)


def _android_data_directory():
    if _HTTPD is None or _ROOT is None:
        raise ValueError("A NOVA ainda não arrancou.")
    import server as nova
    root = (_ROOT / "nova_data").resolve()
    if not root.is_dir() or nova.DATA.resolve() != root:
        raise ValueError("Pasta de dados Android inválida.")
    return root


def backup_database_file():
    """Create an SQLite-consistent backup, not a raw copy of a live WAL file.

    It is *plaintext* private application data including conversations, memory,
    imported document text, source notes and usage. API keys are Android
    Keystore entries and are never part of this backup.
    The native host copies this file through a user-chosen SAF destination,
    then removes the temporary private copy.
    """
    import server as nova
    root = _android_data_directory()
    # Reject excessive backups before making copies (SQLite file sizes can
    # exceed row-content lengths). Keep the phone's storage predictable.
    if nova.DB_PATH.stat().st_size > _BACKUP_MAX_BYTES:
        raise ValueError("Base de dados demasiado grande para a exportação móvel.")
    fd, path = tempfile.mkstemp(prefix="nova_backup_", suffix=".sqlite3", dir=root)
    try:
        os.fchmod(fd, 0o600)
        os.close(fd)
        fd = -1
        with nova.db() as source, closing(sqlite3.connect(path)) as destination:
            page_count = source.execute("PRAGMA page_count").fetchone()[0]
            page_size = source.execute("PRAGMA page_size").fetchone()[0]
            if page_count * page_size > _BACKUP_MAX_BYTES:
                raise ValueError("Base de dados demasiado grande para a exportação móvel.")
            source.backup(destination, pages=128, sleep=0.05)
            destination.execute("DROP TRIGGER IF EXISTS local_turns_chat_delete")
            destination.execute("PRAGMA journal_mode=DELETE").fetchone()
            result = destination.execute("PRAGMA quick_check(1)").fetchone()
            if not result or result[0] != "ok":
                raise ValueError("Integridade da cópia de segurança não confirmada.")
        size = os.path.getsize(path)
        if size < 4096 or size > _BACKUP_MAX_BYTES:
            raise ValueError("Cópia de segurança inválida ou excessiva.")
        return path
    except Exception:
        try:
            if fd >= 0:
                os.close(fd)
        finally:
            Path(path).unlink(missing_ok=True)
        raise


def _sqlite_identifier(name):
    return '"' + name.replace('"', '""') + '"'


def _restore_rows(source, name, columns):
    selectors = ", ".join(_sqlite_identifier(column[1]) for column in columns)
    for row in source.execute(f"SELECT {selectors} FROM {_sqlite_identifier(name)}"):
        for column, value in zip(columns, row):
            field = column[1]
            affinity = column[2]
            if value is None:
                continue  # The live schema enforces NOT NULL and CHECK.
            if (affinity == "TEXT" and not isinstance(value, str)
                    or affinity == "INTEGER" and not isinstance(value, int)
                    or affinity == "REAL" and
                    (not isinstance(value, (int, float)) or not math.isfinite(value))):
                raise ValueError("Valor incompatível com a base de dados NOVA.")
            if name == "knowledge" and field == "url":
                parsed = urllib.parse.urlsplit(value)
                if parsed.scheme not in ("http", "https") or not parsed.hostname:
                    raise ValueError("URL incompatível com a base de dados NOVA.")
            if name == "chat_sources" and field == "sources_json":
                entries = json.loads(value)
                if not isinstance(entries, list) or any(not isinstance(item, dict) for item in entries):
                    raise ValueError("Fontes da conversa incompatíveis com a NOVA.")
        yield row


def _restore_usage(source, live, table, columns):
    # Keep all observed charges. Take the multiset union without IDs, which
    # can collide across copies. Restoring a snapshot twice is idempotent.
    fields = ", ".join(_sqlite_identifier(column[1]) for column in columns)
    saved = Counter(live.execute(f"SELECT {fields} FROM {table}"))
    for row in _restore_rows(source, "cost", columns):
        if row[2] is None or row[2] < 0:
            raise ValueError("Registo de utilização inválido.")
        if saved[row]:
            saved[row] -= 1
        else:
            live.execute(f"INSERT INTO {table} ({fields}) VALUES (?,?,?,?,?,?)", row)


def _restore_tables(source, live):
    live_tables = {name for _, name, kind, *_ in live.execute("PRAGMA table_list")
                   if kind == "table" and not name.startswith("sqlite_")}
    imported_tables = set()
    for _, name, kind, *_ in source.execute("PRAGMA table_list"):
        if name in ("sqlite_schema", "sqlite_temp_schema", "sqlite_sequence"):
            continue
        if kind != "table" or name not in live_tables:
            raise ValueError("O ficheiro contém objetos incompatíveis com a NOVA.")
        imported_tables.add(name)
    if (not _REQUIRED_BACKUP_TABLES <= imported_tables or
            source.execute("SELECT 1 FROM sqlite_schema WHERE type='trigger'").fetchone()):
        raise ValueError("O ficheiro não corresponde a uma cópia NOVA suportada.")
    for name in sorted(live_tables):
        table = _sqlite_identifier(name)
        expected = list(live.execute(f"PRAGMA table_xinfo({table})"))
        if name != "cost":
            live.execute(f"DELETE FROM {table}")
        if name not in imported_tables:
            continue
        incoming = list(source.execute(f"PRAGMA table_xinfo({table})"))
        # Older exports can lack nullable columns or columns with defaults.
        known = {column[1]: column[2:] for column in expected}
        present = {column[1]: column[2:] for column in incoming}
        if (any(known.get(key) != column for key, column in present.items()) or
                any(key not in present and (pk or (required and default is None))
                    for key, (_, required, default, pk, _) in known.items())):
            raise ValueError("Esquema de cópia NOVA incompatível.")
        if name == "cost":
            if len(incoming) != len(expected):
                raise ValueError("Esquema de utilização NOVA incompatível.")
            _restore_usage(source, live, table, expected[1:])
            continue
        fields = ", ".join(_sqlite_identifier(column[1]) for column in incoming)
        placeholders = ",".join("?" for _ in incoming)
        live.executemany(f"INSERT INTO {table} ({fields}) VALUES ({placeholders})",
                         _restore_rows(source, name, incoming))
    live.execute("INSERT INTO settings(k,v) VALUES('auto_learning','0') "
                 "ON CONFLICT(k) DO UPDATE SET v='0'")


def restore_database_file(staged_file):
    """Restore rows into the trusted local schema, with one private undo point."""
    global _RESTORING
    import server as nova
    root = _android_data_directory()
    path = Path(staged_file)
    if (path.parent != root or not path.name.startswith("nova_restore_")
            or path.suffix != ".sqlite3" or path.is_symlink()
            or not path.is_file() or not 4096 <= path.stat().st_size <= _BACKUP_MAX_BYTES):
        raise ValueError("Cópia de segurança ausente, inválida ou demasiado grande.")
    with _LOCK:
        if _ACTIVE_REQUESTS or _RESTORING or local_chat.busy():
            raise ValueError("Aguarda o fim do pedido em curso antes de restaurar.")
        _RESTORING = True
    rollback = None
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as source:
            source.execute("PRAGMA trusted_schema=OFF")
            if source.execute("PRAGMA integrity_check(1)").fetchone() != ("ok",):
                raise ValueError("A cópia de segurança está danificada.")
            rollback = Path(backup_database_file())
            with nova.db() as live:
                live.execute("BEGIN IMMEDIATE")
                _restore_tables(source, live)
                if live.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                    raise ValueError("Integridade do restauro não confirmada.")
                # Publish the snapshot before committing. A failure during
                # the commit leaves the live SQLite transaction recoverable.
                source.close()
                rollback.replace(root / _RESTORE_POINT)
    except (OSError, sqlite3.Error, RecursionError):
        raise ValueError("Não foi possível validar ou aplicar a cópia NOVA.") from None
    finally:
        try:
            if rollback is not None:
                rollback.unlink(missing_ok=True)
        finally:
            with _LOCK:
                _RESTORING = False


def restore_previous_database():
    restore_database_file(str(_android_data_directory() / _RESTORE_POINT))


def _android_free_advice(nova):
    old = nova.model_advice
    if getattr(old, "_nova_android_free_only", False):
        return
    old_catalog = nova.model_catalog

    def model_advice(task='conversa', priority='equilibrio', sensitive=False):
        result = old(task, priority, sensitive)
        if sensitive:
            chosen = "free_auto"
            warning = (
                "A NOVA Android usa inferência remota. Não envies informação "
                "confidencial sem confirmar a política do fornecedor."
            )
        else:
            chosen = "free_ernie"
            warning = (
                "A disponibilidade dos modelos gratuitos não é garantida. "
                "A sugestão não executa IA e não ativa modelos pagos."
            )
        result.update(
            recommended_key=chosen,
            alternatives=[k for k in _FREE_MODELS
                          if k != chosen],
            warning=warning,
            note="Sugestão local gratuita. Os três modelos pagos só são usados após escolha e confirmação explícitas.",
        )
        return result

    def model_catalog():
        catalog = old_catalog()
        allowed = set(_PAID_MODELS) | set(_FREE_MODELS)
        if isinstance(catalog, dict):
            return {**catalog,
                "models": [m for m in catalog.get("models", [])
                           if isinstance(m, dict) and m.get("key") in allowed],
                "price_basis": "preços de referência, sujeitos a alteração na OpenRouter"}
        # Support isolated unit-test catalog stubs.
        return [m for m in catalog if isinstance(m, dict) and
                (m.get("key") in allowed or m.get("free") is True)]

    model_advice._nova_android_free_only = True
    nova.model_advice = model_advice
    nova.model_catalog = model_catalog


def set_credentials(openrouter_key, tavily_key):
    """Values are decrypted by Android Keystore and held only in RAM."""
    if not all(isinstance(value, str) for value in (openrouter_key, tavily_key)):
        raise ValueError("Credenciais inválidas.")
    if len(openrouter_key) > 300 or len(tavily_key) > 300:
        raise ValueError("Credenciais demasiado longas.")
    if openrouter_key:
        os.environ["OPENROUTER_API_KEY"] = openrouter_key.strip()
    else:
        os.environ.pop("OPENROUTER_API_KEY", None)
    if tavily_key:
        os.environ["TAVILY_API_KEY"] = tavily_key.strip()
    else:
        os.environ.pop("TAVILY_API_KEY", None)
    return json.dumps({
        "openrouter_configured": bool(openrouter_key.strip()),
        "tavily_configured": bool(tavily_key.strip()),
        "stored_in_python_files": False,
        "native_keystore_required": True,
    })


def local_status():
    return json.dumps({
        "active": _HTTPD is not None,
        "bound_to_loopback": True,
        "session_cookie_required": True,
        "automatic_learning_disabled": True,
        "paid_models_blocked": False,
        "paid_models_explicit_only": True,
        "router_free_only": True,
        "router_opt_in": True,
        "offline_freshness_warning": True,
        "approved_owner_knowledge": True,
        "paid_local_month_estimate_cap_usd": _PAID_MONTH_ESTIMATE_CAP_USD,
        "paid_local_per_request_estimate_cap_usd": _PAID_CALL_ESTIMATE_CAP_USD,
        "termux_data_access": False,
        "android_data_directory": "private_app_only",
        "pdf_engine": "pypdf_text_only",
        "model_calls_in_diagnostic": 0,
    })


def export_chat_json():
    if _HTTPD is None:
        raise ValueError("A NOVA ainda não arrancou.")
    import server as nova
    return json.dumps(nova.export_chat(), ensure_ascii=False, indent=2)


def diagnostics_json():
    """Local-only native diagnostics, never includes chat text or API keys.

    This function is called by the Android activity over the Python bridge;
    it does not expose an extra HTTP endpoint or send any network traffic.
    """
    report = {
        "version": "1.1.0",
        "server_started": _HTTPD is not None,
        "loopback_only": bool(_HTTPD and _HTTPD.server_address[0] == "127.0.0.1"),
        "session_cookie_required": True,
        "termux_data_access": False,
        "paid_models_blocked": False,
        "paid_models_explicit_only": True,
        "paid_local_month_estimate_cap_usd": _PAID_MONTH_ESTIMATE_CAP_USD,
        "paid_local_per_request_estimate_cap_usd": _PAID_CALL_ESTIMATE_CAP_USD,
        "openrouter_configured": bool(os.environ.get("OPENROUTER_API_KEY", "").strip()),
        "tavily_configured": bool(os.environ.get("TAVILY_API_KEY", "").strip()),
        "database_integrity": "not_checked",
        "history_rows": None,
        "memory_rows": None,
        "knowledge_rows": None,
        "attachment_rows": None,
        "database_bytes": None,
        "backup_available": _HTTPD is not None,
    }
    if _HTTPD is None:
        return json.dumps(report, ensure_ascii=False)
    import server as nova
    try:
        with nova.db() as con:
            result = con.execute("PRAGMA quick_check(1)").fetchone()
            report["database_integrity"] = "ok" if result and result[0] == "ok" else "failed"
            report["history_rows"] = int(con.execute("SELECT COUNT(*) FROM chat").fetchone()[0])
            report["memory_rows"] = int(con.execute("SELECT COUNT(*) FROM memories").fetchone()[0])
            report["knowledge_rows"] = int(con.execute("SELECT COUNT(*) FROM knowledge").fetchone()[0])
            report["attachment_rows"] = int(con.execute("SELECT COUNT(*) FROM attachments").fetchone()[0])
            report["database_bytes"] = int(nova.DB_PATH.stat().st_size)
    except Exception:
        report["database_integrity"] = "error"
    return json.dumps(report, ensure_ascii=False)
