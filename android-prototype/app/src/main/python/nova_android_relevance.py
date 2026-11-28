"""NOVA Android 1.0.10: reject search hits unrelated to the owner's question.

This module applies a cheap, deterministic lexical relevance filter to
already-returned search hits. It is NOT fact-checking, model inference,
source trust scoring, web search or an implicit paid request.
"""
from __future__ import annotations
import re
import unicodedata

_STOP = frozenset({
    "quem", "qual", "quais", "como", "onde", "quando", "mais", "menos",
    "algum", "alguma", "quantos", "quantas", "todos", "todas", "com",
    "sobre", "para", "pelo", "pela", "portugal", "portugues", "portugueses",
    "lista", "resposta", "sabes", "dizer", "preciso", "quero", "atual",
    "hoje", "agora", "ultimo", "ultima", "tem", "sao", "pode",
})
_FOOTBALL = frozenset({
    "futebol", "football", "futbol", "benfica", "porto", "sporting",
    "campeonato", "campeonatos", "campeao", "campeoes",
    "titulo", "titulos", "taca", "tacas", "supertaca", "liga", "league",
    "palmares", "trofeu", "trofeus",
})
_FOOTBALL_CONTEXT = frozenset({
    "futebol", "campeonato", "campeonatos", "campeao", "campeoes",
    "titulo", "titulos", "trofeu", "trofeus", "palmares",
})


def terms(text: str) -> set[str]:
    if not isinstance(text, str):
        return set()
    normalized = unicodedata.normalize("NFKD", text.casefold()[:3500])
    normalized = "".join(c for c in normalized if not unicodedata.combining(c))
    return {
        term for term in re.findall(r"[a-z0-9]{3,}", normalized)
        if term not in _STOP and not term.isdigit()
    }


def relevance(question: str, item: dict) -> dict:
    """Reject unrelated items; do not infer article truth from word overlap."""
    query_terms = terms(question)
    if not isinstance(item, dict):
        return {"relevant": False, "matches": 0, "reason": "invalid_result"}
    title = str(item.get("title") or "")
    snippet = str(item.get("snippet") or "")
    doc_terms = terms(title + " " + snippet)
    if not query_terms or not doc_terms:
        return {"relevant": False, "matches": 0, "reason": "missing_terms"}

    football = bool(query_terms & _FOOTBALL_CONTEXT)
    if football:
        # Query expansion is just vocabulary, not a fixed answer or
        # predetermined football result. Portuguese and English may co-exist.
        anchors = (query_terms | _FOOTBALL)
        football_matches = len(doc_terms & _FOOTBALL)
        matches = len(doc_terms & anchors)
        relevant = matches >= 2 and football_matches >= 1
    else:
        matches = len(doc_terms & query_terms)
        # Two independent lexical signals for longer questions.
        required = 1 if len(query_terms) <= 2 else 2
        relevant = matches >= required

    return {
        "relevant": relevant,
        "matches": matches,
        "reason": "topic_overlap" if relevant else "unrelated_search_result",
    }


def topical_followup(query: str, fallback: str, *, year: int) -> str:
    """One more focused SECOND query, never an extra request.

    For a question comparing Portuguese football honours, mentioning clubs
    and separate competitions improves discoverability without pre-selecting
    the winning club. Other searches retain the canonical follow-up.
    """
    t = terms(query)
    if (t & {"futebol", "titulos", "titulo", "campeonatos", "palmares"}
            and re.search(r"(?iu)\b(?:mais|maior|quem|qual|clube)\b", query)):
        # Avoid adding current year if the user explicitly asks history.
        historical = bool(re.search(r"\b(?:19|20)\d{2}\b", query))
        date = "" if historical else " " + str(year)
        return ("Benfica FC Porto Sporting Portugal campeonatos "
                "Taça Supertaça total títulos palmarés" + date)[:145]
    return fallback


def filter_results(question: str, results: list) -> dict:
    """Preserve ordering and source dictionaries; never invent a new URL."""
    if not isinstance(results, list):
        results = []
    accepted = [entry for entry in results if relevance(question, entry)["relevant"]]
    return {
        "sources": accepted,
        "retrieved": len(results),
        "accepted": len(accepted),
        "discarded": len(results) - len(accepted),
        "source_relevance_is_fact_check": False,
    }
