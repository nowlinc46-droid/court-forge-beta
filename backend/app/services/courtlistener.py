"""Live CourtListener Public Opinion Search (Zero-Hallucination Case Law Lookup).

Queries https://www.courtlistener.com/api/rest/v4/search/ (public opinions only).
Never invents citations; reports rate-limit, auth, or network status transparently.
"""
from __future__ import annotations

import re
from typing import Any
import httpx

from app.config import settings


COURTLISTENER_SEARCH_URL = "https://www.courtlistener.com/api/rest/v4/search/"

JURISDICTION_COURT_FILTERS: dict[str, str] = {
    "tx_trcp": "tex texapp texcrimapp",
    # Cover all federal courts cleanly (SCOTUS, all federal circuits including CAFC, and all U.S. District Courts)
    "fed_frcp": "",
    "ca_ccp": "cal calctapp",
    "us_univ": "",
}

HTML_TAG_RE = re.compile(r"<[^>]+>")


def _clean_snippet(raw: str) -> str:
    return re.sub(r"\s+", " ", HTML_TAG_RE.sub("", raw or "")).strip()[:280]


async def search_courtlistener_opinions(
    query: str,
    jurisdiction_id: str = "tx_trcp",
    limit: int = 6,
) -> dict[str, Any]:
    q = (query or "").strip()
    if len(q) < 2:
        return {
            "status": "empty_query",
            "query": q,
            "jurisdiction_id": jurisdiction_id,
            "results": [],
            "notice": "Enter at least 2 characters to search verified public court opinions.",
        }

    params: dict[str, str] = {"q": q, "type": "o"}
    court_filter = JURISDICTION_COURT_FILTERS.get(jurisdiction_id, "")
    if court_filter:
        params["court"] = court_filter

    headers: dict[str, str] = {
        "User-Agent": "CourtForge-ProSe-v1/1.0 (+educational-pro-se-tool)",
        "Accept": "application/json",
    }
    if settings.courtlistener_api_token.strip():
        headers["Authorization"] = f"Token {settings.courtlistener_api_token.strip()}"

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.get(COURTLISTENER_SEARCH_URL, params=params, headers=headers)
    except httpx.HTTPError as exc:
        return {
            "status": "network_unavailable",
            "query": q,
            "jurisdiction_id": jurisdiction_id,
            "results": [],
            "notice": f"CourtListener is temporarily unreachable ({type(exc).__name__}). No citations were invented.",
            "manual_search_url": f"https://www.courtlistener.com/?q={q.replace(' ', '+')}&type=o",
        }

    if resp.status_code in (401, 403):
        return {
            "status": "token_required",
            "query": q,
            "jurisdiction_id": jurisdiction_id,
            "results": [],
            "notice": (
                "CourtListener v4 API requires a free API token (set COURTLISTENER_API_TOKEN in backend/.env). "
                "You can also run this exact search directly on CourtListener.com via the link below."
            ),
            "manual_search_url": f"https://www.courtlistener.com/?q={q.replace(' ', '+')}&type=o",
        }

    if resp.status_code == 429:
        return {
            "status": "rate_limited",
            "query": q,
            "jurisdiction_id": jurisdiction_id,
            "results": [],
            "notice": "CourtListener free rate limit reached. Wait a moment or open the search directly on CourtListener.com.",
            "manual_search_url": f"https://www.courtlistener.com/?q={q.replace(' ', '+')}&type=o",
        }

    if resp.status_code != 200:
        return {
            "status": "upstream_error",
            "query": q,
            "jurisdiction_id": jurisdiction_id,
            "results": [],
            "notice": f"CourtListener returned HTTP {resp.status_code}. No citations were invented.",
            "manual_search_url": f"https://www.courtlistener.com/?q={q.replace(' ', '+')}&type=o",
        }

    payload = resp.json()
    raw_results = payload.get("results", [])[: max(1, min(limit, 12))]
    results: list[dict[str, Any]] = []
    for item in raw_results:
        cites = item.get("citation") or []
        citation_str = ", ".join(cites[:2]) if isinstance(cites, list) and cites else "[Citation on Opinion Page]"
        abs_url = item.get("absolute_url") or ""
        full_url = f"https://www.courtlistener.com{abs_url}" if abs_url.startswith("/") else abs_url
        snippet_raw = ""
        opinions = item.get("opinions")
        if isinstance(opinions, list) and opinions:
            snippet_raw = opinions[0].get("snippet") or ""
        else:
            snippet_raw = item.get("snippet") or ""

        results.append({
            "case_name": item.get("caseName") or item.get("caseNameFull") or "Untitled Opinion",
            "citation": citation_str,
            "court": item.get("court") or item.get("court_id") or "Court",
            "date_filed": item.get("dateFiled") or "",
            "snippet": _clean_snippet(snippet_raw),
            "url": full_url,
        })

    return {
        "status": "ok",
        "query": q,
        "jurisdiction_id": jurisdiction_id,
        "count": payload.get("count", len(results)),
        "results": results,
        "notice": "Verified public opinions from CourtListener (Free Law Project). Always verify subsequent case history before citing.",
        "manual_search_url": f"https://www.courtlistener.com/?q={q.replace(' ', '+')}&type=o",
    }
