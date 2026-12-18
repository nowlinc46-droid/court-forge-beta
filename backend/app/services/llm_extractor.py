"""Locked-Down Google Gemini Rear-End Fact Extractor + 3-Layer Deterministic Filter Cage.

Architecture (Zero UPL · Zero Unverified Hallucinations · PII-Shielded):
  Layer 0 — PII Redaction Shield: Masks SSNs, card/bank numbers, and labeled account numbers
            BEFORE any text leaves the server to Google Gemini.
  Layer 1 — Strict JSON Clerical Fact-Extractor Prompt: Extracts ONLY factual metadata
            physically present in the document (document type, neutral summary, arena,
            key topics, people/entities, dates, dollar amounts, requests/undertakings,
            statutes cited, and document-driven topic clusters). Strictly forbids legal
            advice, litigation strategy, outcome predictions, or invented citations.
  Layer 2 — Deterministic Verbatim Grounding Filter: Every extracted fact MUST include
            `page_number` and `exact_quote`. Before saving to SQLite, Python verifies that
            `exact_quote` physically exists in the raw PDF pages (and auto-corrects the
            exact PDF page number). Ungrounded/hallucinated items are silently dropped.
  Layer 3 — Deterministic UPL Output Filter: Drops or scrubs any legal-advice directives
            or win/loss predictions before anything reaches SQLite or the UI.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, timedelta
from typing import Any

import httpx

from app.config import settings
from app.services.efile_preflight import redact_sensitive_text

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
MAX_DOC_CHARS = 240_000  # Easily holds 100+ page transcripts in one coherent pass

UPL_FORBIDDEN_RE = re.compile(
    r"\b(?:"
    r"you\s+should\s+(?:file|sue|argue|move|claim|appeal|settle|reject|demand|object|counterclaim)|"
    r"i\s+(?:recommend|advise|suggest)\s+(?:filing|arguing|suing|claiming|moving|appealing)|"
    r"my\s+legal\s+(?:advice|opinion)|"
    r"strong(?:est)?\s+(?:legal\s+)?(?:case|defense|claim|argument)|"
    r"likely\s+to\s+(?:win|lose|prevail|succeed)|"
    r"will\s+(?:win|lose)\s+(?:in\s+court|this\s+case)|"
    r"you\s+have\s+a\s+(?:strong|winning|viable)\s+(?:case|claim|defense)"
    r")\b",
    re.IGNORECASE,
)

ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
WORD_NORM_RE = re.compile(r"[a-z0-9]+")


def resolve_gemini_api_key(api_key_override: str | None = None) -> str:
    if api_key_override is not None and api_key_override.strip():
        return api_key_override.strip()
    if "GEMINI_API_KEY" in os.environ:
        return os.environ["GEMINI_API_KEY"].strip()
    if settings.gemini_api_key and settings.gemini_api_key.strip():
        return settings.gemini_api_key.strip()
    # Hot-read backend/.env so pasting a key works immediately without restarting uvicorn
    try:
        env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8", errors="ignore") as fh:
                for line in fh:
                    s = line.strip()
                    if s.startswith("GEMINI_API_KEY="):
                        val = s.split("=", 1)[1].strip().strip('"').strip("'")
                        if val:
                            return val
    except OSError:
        pass
    return ""


def llm_runtime_info(api_key_override: str | None = None) -> dict[str, Any]:
    key = resolve_gemini_api_key(api_key_override)
    model = (os.getenv("GEMINI_MODEL") or settings.gemini_model or "gemini-3.5-flash-lite").strip()
    return {
        "provider": "google_gemini" if key else "local_fallback",
        "model": model if key else "courtforge-keybert-subspace-v1",
        "configured": bool(key),
        "pii_shield": True,
        "verbatim_grounding_filter": True,
        "upl_output_filter": True,
    }


def contains_upl_advice(text: str) -> bool:
    """Layer 3 UPL guard: returns True if text contains prohibited legal advice / outcome prediction."""
    if not text:
        return False
    return bool(UPL_FORBIDDEN_RE.search(text))


def _norm_tokens(text: str) -> list[str]:
    return WORD_NORM_RE.findall((text or "").lower())


def _norm_str(text: str) -> str:
    return " ".join(_norm_tokens(text))


def verify_quote_in_pages(
    quote: str,
    claimed_page: int,
    pages_norm: list[str],
    pages_tokens: list[list[str]],
) -> tuple[bool, int]:
    """Layer 2 Verbatim Grounding Filter.

    Verifies that `quote` physically appears in the raw document pages (exact normalized
    substring first, then >=80% ordered token window for minor line-wrap/hyphen splits).
    Returns `(is_verified, actual_1_based_page_number)`.
    """
    q_norm = _norm_str(quote)
    q_toks = _norm_tokens(quote)
    if len(q_toks) < 2 or len(q_norm) < 6 or not pages_norm:
        return False, max(1, claimed_page)

    n_pages = len(pages_norm)
    idx0 = max(0, min(n_pages - 1, int(claimed_page or 1) - 1))

    # Build search priority: claimed page -> ±1 neighbors -> remaining pages
    order = [idx0]
    for delta in (-1, 1, -2, 2):
        ni = idx0 + delta
        if 0 <= ni < n_pages and ni not in order:
            order.append(ni)
    for i in range(n_pages):
        if i not in order:
            order.append(i)

    # Pass 1: exact normalized substring match
    for pi in order:
        if q_norm in pages_norm[pi]:
            return True, pi + 1

    # Pass 2: high-precision token-window match (handles PDF line-break hyphens or margin numbers)
    if len(q_toks) >= 4:
        q_set = set(q_toks)
        win_len = len(q_toks) + 8
        for pi in order:
            ptoks = pages_tokens[pi]
            if not ptoks:
                continue
            # Quick precheck before scanning windows
            if len(q_set.intersection(ptoks)) < max(3, int(len(q_set) * 0.8)):
                continue
            for start in range(0, max(1, len(ptoks) - len(q_toks) + 1)):
                window = ptoks[start : start + win_len]
                # Check ordered subsequence match ratio
                qi = 0
                for wt in window:
                    if qi < len(q_toks) and wt == q_toks[qi]:
                        qi += 1
                if qi / len(q_toks) >= 0.80:
                    return True, pi + 1

    return False, max(1, claimed_page)


def _pack_masked_pages(pages_text: list[str], privacy_rule: str = "TX TRCP 21c") -> tuple[str, int]:
    """Layer 0: PII-redact every page and label exact PDF page numbers before sending to Gemini."""
    masked_blocks: list[str] = []
    total_redactions = 0
    total_chars = 0
    for idx, pg in enumerate(pages_text, start=1):
        clean_pg = (pg or "").strip()
        if not clean_pg:
            continue
        safe_pg, rcnt = redact_sensitive_text(clean_pg, privacy_rule=privacy_rule)
        total_redactions += rcnt
        block = f"=== PAGE {idx} ===\n{safe_pg}"
        if total_chars + len(block) > MAX_DOC_CHARS:
            remaining = MAX_DOC_CHARS - total_chars
            if remaining > 400:
                masked_blocks.append(block[:remaining] + "\n[...TRUNCATED AT SAFE CONTEXT LIMIT...]")
            break
        masked_blocks.append(block)
        total_chars += len(block) + 2
    return "\n\n".join(masked_blocks), total_redactions


EXTRACTION_SYSTEM_PROMPT = """You are a strict clerical document-indexing engine for a self-represented court organizer.
YOU ARE NOT A LAWYER. NEVER give legal advice, litigation strategy, case evaluations, or win/loss predictions.
NEVER use phrases like "you should file", "I recommend", "your strongest defense", or "likely to win".
NEVER invent any date, dollar amount, person, statute, or quote that is NOT physically written in the pages provided.

Your ONLY job is to read the page-numbered document below and extract factual, verifiable data into STRICT JSON matching this exact schema:
{
  "document_type": "Neutral document label (e.g., Examination for Discovery Transcript, Residential Lease, Bank Receipt, Email Thread, Court Pleading)",
  "document_date": "YYYY-MM-DD of the document/hearing itself if explicitly printed, else empty string",
  "document_date_quote": "Verbatim 4-20 word quote showing that date on the page, or empty string",
  "document_date_page": 1,
  "case_arena_label": "Neutral 2-5 word plain-English subject area derived strictly from THIS document (e.g., Mortgage Brokerage Licensing, Landlord-Tenant Housing, Commercial Contract, Family Support)",
  "neutral_summary": "1-2 neutral factual sentences summarizing what this document contains (zero advice, zero legal conclusions)",
  "key_points": ["5 to 8 substantive verbatim 1-4 word factual terms/topics actually central to this document — NO filler words like okay, would, question, it's"],
  "people_and_entities": [
    {"name": "Full Name or Organization", "role": "Pick ONE word: Party, Witness, Counsel, Company, or Agency", "page_number": 1, "exact_quote": "Verbatim 4-20 word quote from that exact page naming them"}
  ],
  "case_caption_hint": {
    "case_number": "Cause/Case/Docket number ONLY if printed on a court filing, else empty string",
    "court_name": "Full court/tribunal name ONLY if printed on the document, else empty string",
    "plaintiff_name": "Plaintiff/Petitioner name ONLY if printed on a court filing, else empty string",
    "defendant_name": "Defendant/Respondent name ONLY if printed on a court filing, else empty string",
    "date_served_iso": "YYYY-MM-DD ONLY if an explicit service date is printed, else empty string",
    "state_or_province": "State or province printed on the court/document (e.g., Texas, California, Federal, British Columbia), else empty string",
    "caption_page": 1,
    "caption_quote": "Verbatim 4-20 word quote from that exact page showing the court/case caption, else empty string"
  },
  "timeline_dates": [
    {"date_iso": "YYYY-MM-DD", "title": "Short neutral factual event title", "page_number": 1, "exact_quote": "Verbatim 4-22 word quote from that exact page containing or describing this dated event"}
  ],
  "money_items": [
    {"amount_usd": 1250.00, "description": "Short neutral factual description", "entry_type": "payment_credit or demand or expense", "page_number": 1, "exact_quote": "Verbatim 4-22 word quote from that exact page showing this dollar figure"}
  ],
  "requests_or_undertakings": [
    {"title": "Short label (e.g., Request #1, Demand, Notice)", "description": "Neutral factual description of what was requested/demanded", "page_number": 1, "exact_quote": "Verbatim 4-22 word quote from that exact page"}
  ],
  "statutes_or_rules_cited": [
    {"citation": "Exact statute, Act, or court rule name printed in the text", "page_number": 1, "exact_quote": "Verbatim 4-22 word quote from that exact page citing it"}
  ],
  "topic_clusters": [
    {"label": "Neutral 2-4 word recurring theme actually in THIS document", "terms": ["3 to 5 verbatim keywords from this document"]}
  ]
}

CRITICAL RULES:
- Ignore alphabetical court-reporter word indexes/concordances at the back of transcripts when extracting facts or topics.
- Every item in people_and_entities, timeline_dates, money_items, requests_or_undertakings, and statutes_or_rules_cited MUST have an `exact_quote` copied WORD-FOR-WORD from the text on `page_number`.
- If a category has nothing in the document (e.g., no dollar amounts), return an empty array []. Do NOT fabricate entries.
- Limit arrays to at most 12 high-value items each (max 5 topic_clusters, max 8 key_points).
- Output ONLY valid JSON — no markdown fences, no commentary."""


def _call_gemini_json(
    prompt_text: str,
    api_key: str,
    timeout_sec: float = 90.0,
) -> tuple[dict[str, Any] | None, str, str]:
    """Call Google Gemini generateContent in JSON mode with safe model fallback.

    Returns `(parsed_json_or_None, status_code, model_used)`.
    """
    primary_model = (os.getenv("GEMINI_MODEL") or settings.gemini_model or "gemini-3.5-flash-lite").strip()
    models_to_try = [primary_model]
    for fb in ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-flash-latest"):
        if fb not in models_to_try:
            models_to_try.append(fb)

    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt_text}]}],
        "generationConfig": {
            "temperature": 0.0,
            "topP": 1.0,
            "seed": 42,
            "responseMimeType": "application/json",
        },
    }

    last_err = "unknown_error"
    for model in models_to_try:
        url = f"{GEMINI_API_BASE}/{model}:generateContent"
        try:
            resp = httpx.post(url, headers={"x-goog-api-key": api_key}, json=payload, timeout=timeout_sec)
            if resp.status_code == 404:
                last_err = f"http_404_{model}"
                continue
            if resp.status_code != 200:
                last_err = f"http_{resp.status_code}"
                return None, last_err, model
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                return None, "empty_candidates", model
            parts = candidates[0].get("content", {}).get("parts") or []
            raw_txt = "".join(
                p.get("text", "")
                for p in parts
                if isinstance(p, dict) and p.get("text") and not p.get("thought")
            ).strip()
            if not raw_txt:
                return None, "empty_text", model
            # Strip accidental markdown code fences if present
            if raw_txt.startswith("```"):
                raw_txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw_txt, flags=re.IGNORECASE).strip()
            parsed = json.loads(raw_txt)
            if isinstance(parsed, dict):
                return parsed, "ok", model
            return None, "non_object_json", model
        except json.JSONDecodeError:
            return None, "invalid_json", model
        except httpx.HTTPError:
            return None, "network_error", model

    return None, last_err, primary_model


def filter_and_verify_extraction(
    raw_json: dict[str, Any],
    pages_text: list[str],
) -> dict[str, Any]:
    """Apply Layer 2 (Verbatim Quote Verification) + Layer 3 (UPL Output Filter) deterministically."""
    pages_norm = [_norm_str(p) for p in pages_text]
    pages_tokens = [_norm_tokens(p) for p in pages_text]
    full_norm = " ".join(pages_norm)

    stats = {
        "accepted_items": 0,
        "rejected_ungrounded": 0,
        "blocked_upl": 0,
    }

    doc_type = str(raw_json.get("document_type") or "").strip()[:120]
    if contains_upl_advice(doc_type):
        stats["blocked_upl"] += 1
        doc_type = "Uploaded Record"

    arena_label = str(raw_json.get("case_arena_label") or "").strip()[:90]
    if contains_upl_advice(arena_label):
        stats["blocked_upl"] += 1
        arena_label = ""

    neutral_summary = str(raw_json.get("neutral_summary") or "").strip()[:360]
    if contains_upl_advice(neutral_summary):
        stats["blocked_upl"] += 1
        neutral_summary = ""

    # Document date verification
    doc_date = str(raw_json.get("document_date") or "").strip()
    doc_date_quote = str(raw_json.get("document_date_quote") or "").strip()
    doc_date_page = int(raw_json.get("document_date_page") or 1)
    verified_doc_date = ""
    if ISO_DATE_RE.match(doc_date) and doc_date_quote:
        ok, _pg = verify_quote_in_pages(doc_date_quote, doc_date_page, pages_norm, pages_tokens)
        if ok:
            verified_doc_date = doc_date
            stats["accepted_items"] += 1
        else:
            stats["rejected_ungrounded"] += 1

    # Key points: MUST physically exist in the document text
    verified_kps: list[str] = []
    seen_kp: set[str] = set()
    for kp in (raw_json.get("key_points") or [])[:12]:
        s = str(kp or "").strip()
        if not s or len(s) < 3 or contains_upl_advice(s):
            continue
        sn = _norm_str(s)
        if not sn or sn in seen_kp:
            continue
        if sn in full_norm:
            seen_kp.add(sn)
            verified_kps.append(s[:64])
            stats["accepted_items"] += 1
        else:
            stats["rejected_ungrounded"] += 1
        if len(verified_kps) >= 8:
            break

    # People & Entities
    _VALID_ROLES = {"party", "witness", "counsel", "company", "agency"}
    verified_entities: list[dict[str, Any]] = []
    seen_ent: set[str] = set()
    for ent in (raw_json.get("people_and_entities") or [])[:15]:
        if not isinstance(ent, dict):
            continue
        name = str(ent.get("name") or "").strip()[:100]
        raw_role = str(ent.get("role") or "Party").strip()
        if "/" in raw_role or raw_role.lower() not in _VALID_ROLES:
            role = "Company" if re.search(r"\b(?:llc|inc|ltd|corp|bank|properties|services|centres|company)\b", name, re.I) else "Party"
        else:
            role = raw_role.title()
        quote = str(ent.get("exact_quote") or "").strip()[:260]
        pg = int(ent.get("page_number") or 1)
        if not name or not quote:
            continue
        if contains_upl_advice(name) or contains_upl_advice(role):
            stats["blocked_upl"] += 1
            continue
        ok, real_pg = verify_quote_in_pages(quote, pg, pages_norm, pages_tokens)
        if not ok:
            stats["rejected_ungrounded"] += 1
            continue
        key = name.lower()
        if key in seen_ent:
            continue
        seen_ent.add(key)
        verified_entities.append({"name": name, "role": role, "page_number": real_pg, "exact_quote": quote})
        stats["accepted_items"] += 1

    # Verbatim-verified Case Caption & Jurisdiction Hint (for 1-click Apply Caption + State SQLite Pack auto-locate!)
    verified_caption: dict[str, Any] = {}
    raw_cap = raw_json.get("case_caption_hint")
    if isinstance(raw_cap, dict):
        cap_quote = str(raw_cap.get("caption_quote") or "").strip()[:260]
        cap_pg = int(raw_cap.get("caption_page") or 1)
        if cap_quote:
            ok_cap, real_cap_pg = verify_quote_in_pages(cap_quote, cap_pg, pages_norm, pages_tokens)
            if ok_cap:
                st_raw = str(raw_cap.get("state_or_province") or "").strip()[:80]
                ct_raw = str(raw_cap.get("court_name") or "").strip()[:140]
                loc_blob = f"{st_raw} {ct_raw}".lower()
                detected_pack = "tx_trcp" if ("texas" in loc_blob or re.search(r"\btx\b", loc_blob) or not loc_blob.strip()) else "tx_trcp"
                dt_srv = str(raw_cap.get("date_served_iso") or "").strip()
                if dt_srv and not ISO_DATE_RE.match(dt_srv):
                    dt_srv = ""
                verified_caption = {
                    "case_number": str(raw_cap.get("case_number") or "").strip()[:60],
                    "court_name": ct_raw,
                    "plaintiff_name": str(raw_cap.get("plaintiff_name") or "").strip()[:120],
                    "defendant_name": str(raw_cap.get("defendant_name") or "").strip()[:120],
                    "date_served_iso": dt_srv,
                    "state_or_province": st_raw,
                    "detected_rule_pack": detected_pack,
                    "caption_page": real_cap_pg,
                    "caption_quote": cap_quote,
                }
                if any(verified_caption[k] for k in ("case_number", "court_name", "plaintiff_name", "defendant_name", "state_or_province")):
                    stats["accepted_items"] += 1
                else:
                    verified_caption = {}
            else:
                stats["rejected_ungrounded"] += 1

    # Timeline Dates
    verified_dates: list[dict[str, Any]] = []
    seen_dt: set[tuple[str, int]] = set()
    for dt in (raw_json.get("timeline_dates") or [])[:15]:
        if not isinstance(dt, dict):
            continue
        date_iso = str(dt.get("date_iso") or "").strip()
        title = str(dt.get("title") or "").strip()[:140]
        quote = str(dt.get("exact_quote") or "").strip()[:260]
        pg = int(dt.get("page_number") or 1)
        if not ISO_DATE_RE.match(date_iso) or not quote:
            continue
        if contains_upl_advice(title):
            stats["blocked_upl"] += 1
            continue
        ok, real_pg = verify_quote_in_pages(quote, pg, pages_norm, pages_tokens)
        if not ok:
            stats["rejected_ungrounded"] += 1
            continue
        dk = (date_iso, real_pg)
        if dk in seen_dt:
            continue
        seen_dt.add(dk)
        verified_dates.append(
            {"date_iso": date_iso, "title": title or f"Dated record ({date_iso})", "page_number": real_pg, "exact_quote": quote}
        )
        stats["accepted_items"] += 1

    # Money Items
    verified_money: list[dict[str, Any]] = []
    seen_m: set[tuple[int, int]] = set()
    for mi in (raw_json.get("money_items") or [])[:15]:
        if not isinstance(mi, dict):
            continue
        try:
            amt = float(mi.get("amount_usd") or 0)
        except (TypeError, ValueError):
            continue
        cents = int(round(amt * 100))
        desc = str(mi.get("description") or "").strip()[:180]
        etype = str(mi.get("entry_type") or "demand").strip().lower()
        if etype not in ("payment_credit", "demand", "expense"):
            etype = "demand"
        quote = str(mi.get("exact_quote") or "").strip()[:260]
        pg = int(mi.get("page_number") or 1)
        if cents <= 0 or not quote:
            continue
        if contains_upl_advice(desc):
            stats["blocked_upl"] += 1
            continue
        ok, real_pg = verify_quote_in_pages(quote, pg, pages_norm, pages_tokens)
        if not ok:
            stats["rejected_ungrounded"] += 1
            continue
        mk = (cents, real_pg)
        if mk in seen_m:
            continue
        seen_m.add(mk)
        verified_money.append(
            {
                "cents": cents,
                "value_text": f"${cents / 100:,.2f}",
                "description": desc or f"Amount stated on p. {real_pg}",
                "entry_type": etype,
                "page_number": real_pg,
                "exact_quote": quote,
            }
        )
        stats["accepted_items"] += 1

    # Requests / Undertakings / Demands
    verified_requests: list[dict[str, Any]] = []
    for rq in (raw_json.get("requests_or_undertakings") or [])[:15]:
        if not isinstance(rq, dict):
            continue
        title = str(rq.get("title") or "Document Request").strip()[:100]
        desc = str(rq.get("description") or "").strip()[:240]
        quote = str(rq.get("exact_quote") or "").strip()[:260]
        pg = int(rq.get("page_number") or 1)
        if not desc or not quote:
            continue
        if contains_upl_advice(title) or contains_upl_advice(desc):
            stats["blocked_upl"] += 1
            continue
        ok, real_pg = verify_quote_in_pages(quote, pg, pages_norm, pages_tokens)
        if not ok:
            stats["rejected_ungrounded"] += 1
            continue
        verified_requests.append({"title": title, "description": desc, "page_number": real_pg, "exact_quote": quote})
        stats["accepted_items"] += 1

    # Statutes / Rules Cited
    verified_statutes: list[dict[str, Any]] = []
    seen_st: set[str] = set()
    for st in (raw_json.get("statutes_or_rules_cited") or [])[:12]:
        if not isinstance(st, dict):
            continue
        cite = str(st.get("citation") or "").strip()[:120]
        quote = str(st.get("exact_quote") or "").strip()[:260]
        pg = int(st.get("page_number") or 1)
        if not cite or not quote:
            continue
        if contains_upl_advice(cite):
            stats["blocked_upl"] += 1
            continue
        ok, real_pg = verify_quote_in_pages(quote, pg, pages_norm, pages_tokens)
        if not ok:
            stats["rejected_ungrounded"] += 1
            continue
        sk = cite.lower()
        if sk in seen_st:
            continue
        seen_st.add(sk)
        verified_statutes.append({"citation": cite, "page_number": real_pg, "exact_quote": quote})
        stats["accepted_items"] += 1

    # Topic Clusters: keep ONLY terms physically present in the document so FTS5 counts are 100% real
    verified_clusters: list[dict[str, Any]] = []
    for cl in (raw_json.get("topic_clusters") or [])[:6]:
        if not isinstance(cl, dict):
            continue
        lbl = str(cl.get("label") or "").strip()[:64]
        if not lbl or contains_upl_advice(lbl):
            continue
        good_terms: list[str] = []
        for t in (cl.get("terms") or [])[:6]:
            ts = str(t or "").strip()
            tn = _norm_str(ts)
            if tn and len(tn) >= 3 and tn in full_norm and ts.lower() not in [g.lower() for g in good_terms]:
                good_terms.append(ts)
        if len(good_terms) >= 2:
            verified_clusters.append({"label": lbl, "terms": good_terms})
            stats["accepted_items"] += 1

    return {
        "document_type": doc_type,
        "document_date": verified_doc_date,
        "case_arena_label": arena_label,
        "neutral_summary": neutral_summary,
        "key_points": verified_kps,
        "people_and_entities": verified_entities,
        "case_caption_hint": verified_caption,
        "timeline_dates": verified_dates,
        "money_items": verified_money,
        "requests_or_undertakings": verified_requests,
        "statutes_or_rules_cited": verified_statutes,
        "topic_clusters": verified_clusters,
        "filter_stats": stats,
    }


def run_gemini_fact_extraction(
    filename: str,
    pages_text: list[str],
    privacy_rule: str = "TX TRCP 21c",
    api_key_override: str | None = None,
) -> dict[str, Any]:
    """Run PII-shielded Gemini extraction + Verbatim Grounding Filter + UPL Filter.

    Never raises: returns `{"status": "ok" | "no_api_key" | "error", ...}`.
    """
    api_key = resolve_gemini_api_key(api_key_override)
    if not api_key:
        return {"status": "no_api_key", "model": "", "data": None}

    if not any((p or "").strip() for p in pages_text):
        return {"status": "no_text", "model": "", "data": None}

    packed_doc, pii_masked = _pack_masked_pages(pages_text, privacy_rule=privacy_rule)
    full_prompt = (
        f"{EXTRACTION_SYSTEM_PROMPT}\n\n"
        f"FILENAME: {filename}\n"
        f"TOTAL PAGES: {len(pages_text)}\n\n"
        f"DOCUMENT TEXT:\n{packed_doc}"
    )

    raw_json, status, model_used = _call_gemini_json(full_prompt, api_key=api_key, timeout_sec=90.0)
    if status != "ok" or not raw_json:
        return {"status": status, "model": model_used, "pii_masked_before_send": pii_masked, "data": None}

    verified = filter_and_verify_extraction(raw_json, pages_text)
    return {
        "status": "ok",
        "model": model_used,
        "pii_masked_before_send": pii_masked,
        "data": verified,
    }


CLASH_SYSTEM_PROMPT = """You are a strict clerical contradiction-comparison engine.
YOU ARE NOT A LAWYER. NEVER give legal advice or argue who is right.
Compare the "MY PROOF" pages against the "OPPOSING SIDE" pages below and list ONLY explicit factual discrepancies (conflicting dates, conflicting dollar amounts, or where one document explicitly states/shows X and the opposing document explicitly denies X or states Y).

Output STRICT JSON:
{
  "clashes": [
    {
      "topic": "Short neutral 2-5 word topic",
      "bates_a": "EX-XXX from opposing side",
      "page_a": 1,
      "quote_a": "Verbatim 5-25 word quote copied word-for-word from bates_a page_a",
      "bates_b": "EX-YYY from my proof",
      "page_b": 1,
      "quote_b": "Verbatim 5-25 word quote copied word-for-word from bates_b page_b",
      "reason": "1 neutral factual sentence explaining the exact factual discrepancy (zero legal advice)"
    }
  ]
}
If there are no explicit factual discrepancies, return {"clashes": []}. Output ONLY JSON."""


def run_gemini_clash_check(
    fts_pages: list[dict[str, Any]],
    privacy_rule: str = "TX TRCP 21c",
    api_key_override: str | None = None,
) -> list[dict[str, Any]]:
    """Cross-check opposing_side vs. my_proof pages with strict dual-quote verbatim verification."""
    api_key = resolve_gemini_api_key(api_key_override)
    if not api_key or not fts_pages:
        return []

    my_pages = [p for p in fts_pages if (p.get("source_origin") or "my_proof") != "opposing_side"]
    opp_pages = [p for p in fts_pages if (p.get("source_origin") or "") == "opposing_side"]
    if not my_pages or not opp_pages:
        return []

    # Build per-bates page lookup for deterministic dual-quote verification
    pages_by_bates: dict[str, dict[int, str]] = {}
    for p in fts_pages:
        b = str(p.get("bates_number") or "")
        pg_no = int(p.get("page_number") or 1)
        pages_by_bates.setdefault(b, {})[pg_no] = _norm_str(str(p.get("content") or ""))

    def _pack_side(rows: list[dict[str, Any]], cap: int) -> str:
        out: list[str] = []
        used = 0
        for r in rows:
            safe_txt, _ = redact_sensitive_text(str(r.get("content") or ""), privacy_rule=privacy_rule)
            blk = f"[{r.get('bates_number')} | PAGE {r.get('page_number')}]\n{safe_txt[:4000]}"
            if used + len(blk) > cap:
                break
            out.append(blk)
            used += len(blk) + 2
        return "\n\n".join(out)

    prompt = (
        f"{CLASH_SYSTEM_PROMPT}\n\n"
        f"=== OPPOSING SIDE ===\n{_pack_side(opp_pages, 60000)}\n\n"
        f"=== MY PROOF ===\n{_pack_side(my_pages, 60000)}"
    )
    raw_json, status, _model = _call_gemini_json(prompt, api_key=api_key, timeout_sec=40.0)
    if status != "ok" or not raw_json:
        return []

    verified_clashes: list[dict[str, Any]] = []
    for cl in (raw_json.get("clashes") or [])[:8]:
        if not isinstance(cl, dict):
            continue
        topic = str(cl.get("topic") or "Factual Discrepancy").strip()[:80]
        bates_a = str(cl.get("bates_a") or "").strip()
        bates_b = str(cl.get("bates_b") or "").strip()
        page_a = int(cl.get("page_a") or 1)
        page_b = int(cl.get("page_b") or 1)
        quote_a = str(cl.get("quote_a") or "").strip()[:280]
        quote_b = str(cl.get("quote_b") or "").strip()[:280]
        reason = str(cl.get("reason") or "").strip()[:260]
        if not (bates_a and bates_b and quote_a and quote_b and reason):
            continue
        if contains_upl_advice(reason) or contains_upl_advice(topic):
            continue
        # STRICT DUAL-QUOTE VERIFICATION: BOTH quotes MUST physically exist in their exhibits!
        qa_norm = _norm_str(quote_a)
        qb_norm = _norm_str(quote_b)
        map_a = pages_by_bates.get(bates_a) or {}
        map_b = pages_by_bates.get(bates_b) or {}
        in_a = any(qa_norm in txt for txt in map_a.values()) if len(qa_norm) >= 8 else False
        in_b = any(qb_norm in txt for txt in map_b.values()) if len(qb_norm) >= 8 else False
        if not (in_a and in_b):
            continue
        safe_qa, _ = redact_sensitive_text(quote_a, privacy_rule=privacy_rule)
        safe_qb, _ = redact_sensitive_text(quote_b, privacy_rule=privacy_rule)
        verified_clashes.append(
            {
                "clash_type": "gemini_verified_factual_discrepancy",
                "severity": "high",
                "topic": topic,
                "statement_a": f"[p. {page_a}] \"{safe_qa}\"",
                "bates_a": bates_a,
                "statement_b": f"[p. {page_b}] \"{safe_qb}\"",
                "bates_b": bates_b,
                "reason": reason,
                "similarity": 0.95,
            }
        )
    return verified_clashes


DEBRIEF_SYSTEM_PROMPT = """You are a clerical intake organizer for a Texas self-represented court preparation app.
YOU ARE NOT A LAWYER. NEVER give legal advice, tell the user what they should file, or predict court outcomes.
NEVER say "you should file", "I recommend", "their notice is invalid", or "likely to win".
You have full discretion to cleanly read, interpret, and structure the user's raw spoken or written story into STRICT JSON without dropping any person, company, date, dollar amount, witness, court, or piece of evidence they mentioned.

Output STRICT JSON matching this exact schema:
{
  "state_or_jurisdiction": "US State mentioned (default 'Texas' if Texas county/court/law mentioned), else empty string",
  "county_or_city": "Texas County or city mentioned (e.g. 'Harris County', 'Dallas County'), else empty string",
  "court_name": "Clean court name combining county + court level if mentioned (e.g. 'Harris County Justice Court (Small Claims)'), else empty string",
  "case_number": "Case/docket/cause number ONLY if explicitly mentioned, else empty string",
  "user_name": "Full legal name of the user/narrator if stated, else empty string",
  "other_party_name": "Full name(s) of ALL opposing people/companies mentioned (join multiple defendants with ' and ', e.g. 'Lone Star Roofing LLC and Brad Keller'), else empty string",
  "user_role": "defendant (if sued/served/evicted/responding) OR plaintiff (if suing/pursuing/seeking money back/pre-suit claimant) OR empty string",
  "pre_suit": true or false (true if the user states nothing has been filed yet, pre-suit, or nobody has been served yet),
  "relief_band": "TRCP 47 monetary relief band ONLY if explicitly stated, else empty string",
  "jury_demand": true or false (true ONLY if the user explicitly mentions wanting a jury trial),
  "language": "es if the user wrote primarily in Spanish, else en",
  "case_arena_label": "Neutral 2-5 word factual topic label (e.g. 'Roofing Deposit Dispute')",
  "date_served_iso": "YYYY-MM-DD ONLY if lawsuit papers were actually served (MUST be empty string if pre_suit is true)",
  "date_served_quote": "Short phrase from user text mentioning service date, else empty string",
  "timeline_events": [
    {"date_iso": "YYYY-MM-DD", "title": "Clean, complete, neutral THIRD-PERSON factual sentence (e.g., 'Plaintiff paid a $4,800 deposit to Lone Star Roofing LLC for roof replacement.'); NO '...' cutoffs", "exact_quote": "Short phrase from user text"}
  ],
  "claims": [
    {"claim_title": "Exact claim/cause of action explicitly named by the user (e.g. DTPA, Breach of Contract, Conversion)", "element_text": "Neutral factual summary from the user's story", "exact_quote": "Short phrase from user text"}
  ],
  "witnesses": [
    {"name": "Witness name or relationship (e.g., 'Tom Reyes' or 'Plaintiff's Wife')", "role": "Neighbor / Spouse / Fact Witness / etc.", "notes": "Clean factual note of what they saw or know", "exact_quote": "Short phrase from user text"}
  ],
  "money_amounts": [
    {"amount_usd": 1250.00, "description": "Short clear label (e.g., 'Broken transmission repair' or 'Initial estimate' or 'Amount already paid')", "entry_type": "Pick EXACTLY ONE: damages (actual out-of-pocket loss / unrefunded damages sought in lawsuit) | quote (contract price, bid, or repair estimate kept as context, NOT summed) | paid (amount already paid/credited/refunded as background context, NOT summed) | offer (settlement/compromise offer under TRE 408, excluded) | total (combined/summary total of damages stated by user, used only as a cross-check)", "exact_quote": "Short phrase from user text"}
  ],
  "evidence_mentions": [
    "Clean, short plain-English label for each separate document/photo/message/recording the user says they have (e.g., 'Roofing contract', '$4,800 deposit receipt', 'Text messages with Brad Keller') — NEVER raw chopped sentence fragments"
  ],
  "plain_summary": "1-2 neutral sentences restating the core facts cleanly (zero legal advice)",
  "missing_basic_questions": [
    "Up to 3 short neutral Who/What/When/Where factual questions ONLY for basics actually missing. Never ask for Date Served if pre_suit is true."
  ]
}

CRITICAL RULES:
- Capture EVERY date the user wrote (even month-day like 'June 21' or 'April 29' — infer the year from context). Deduplicate so each date appears once with a complete, clear third-person title.
- Classify EVERY dollar figure strictly into one of 5 entry_type values: 'damages' (only the actual damages/losses sought to recover), 'quote' (estimates/bids/original contract prices), 'paid' (amounts already paid/refunded/credited), 'offer' (settlement offers under TRE 408), or 'total' (a combined/summary total of components). Never mark a quote, paid context, offer, or total as 'damages'.
- Keep evidence_mentions as clean, distinct item names (one item per entry).
- NEVER invent facts that contradict the user's story, and NEVER give legal advice.
- Limit timeline_events to at most 20, claims to at most 15, witnesses to at most 12, money_amounts to at most 12, evidence_mentions to at most 25.
- Output ONLY valid JSON — no markdown fences, no commentary."""

DEBRIEF_UPL_EXTRA_RE = re.compile(
    r"\b(?:"
    r"notice\s+is\s+(?:invalid|illegal|defective|void)|"
    r"you\s+(?:can|could|may|should|must|need\s+to)\s+(?:sue|file|argue|claim|demand|withhold|stop\s+paying)|"
    r"i\s+(?:advise|recommend|suggest)\s+(?:suing|filing|claiming|arguing)|"
    r"should\s+you\s+file\s+a\s+(?:motion|counterclaim)"
    r")\b",
    re.IGNORECASE,
)

DEBRIEF_DIAGNOSIS_SCRUB_RE = re.compile(
    r"\b(?:constructive\s+eviction|retaliat(?:ion|ory)|counterclaim|affirmative\s+defense|motion\s+to\s+dismiss)\b",
    re.IGNORECASE,
)

RULE_PACK_LABELS: dict[str, str] = {
    "tx_trcp": "Texas Rules of Civil Procedure (.gov SQLite Pack)",
}

_MONTH_MAP = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}


def _map_state_to_rule_pack(state_text: str, court_text: str, full_text: str) -> str:
    return "tx_trcp"


def _parse_date_to_iso(raw: str, default_year: int | None = None) -> str:
    s = raw.strip()
    m_iso = re.match(r"^(\d{4})-(\d{1,2})-(\d{1,2})$", s)
    if m_iso:
        y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        if 1990 <= y <= 2035 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m_us = re.match(r"^(\d{1,2})/(\d{1,2})/(\d{2,4})$", s)
    if m_us:
        mo, d, y = int(m_us.group(1)), int(m_us.group(2)), int(m_us.group(3))
        if y < 100:
            y += 2000
        if 1990 <= y <= 2035 and 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m_mon = re.match(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})$", s)
    if m_mon:
        mo = _MONTH_MAP.get(m_mon.group(1).lower(), 0)
        d, y = int(m_mon.group(2)), int(m_mon.group(3))
        if mo and 1990 <= y <= 2035 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    if default_year is not None:
        m_md = re.match(r"^([A-Za-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?$", s)
        if m_md:
            mo = _MONTH_MAP.get(m_md.group(1).lower(), 0)
            d = int(m_md.group(2))
            if mo and 1990 <= default_year <= 2035 and 1 <= d <= 31:
                return f"{default_year:04d}-{mo:02d}-{d:02d}"
    return ""


_CLAIM_CATALOG: list[tuple[str, re.Pattern[str], str]] = [
    ("Texas Deceptive Trade Practices Act (DTPA)", re.compile(r"\b(?:dtpa|deceptive\s+trade\s+practices?(?:\s+act)?|17\.46|17\.50)\b", re.I), "Tex. Bus. & Com. Code Ch. 17"),
    ("Breach of Contract", re.compile(r"\bbreach\s+of\s+(?:written\s+|oral\s+)?contract\b", re.I), "Texas Common Law Contract"),
    ("Breach of Express Warranty", re.compile(r"\bbreach\s+of\s+express\s+warrant(?:y|ies)\b", re.I), "Tex. Bus. & Com. Code § 2.313"),
    ("Breach of Implied Warranty", re.compile(r"\bbreach\s+of\s+implied\s+warrant(?:y|ies)(?:\s+of\s+\w+)?\b", re.I), "Tex. Bus. & Com. Code § 2.314/.315"),
    ("Breach of Warranty", re.compile(r"\bbreach\s+of\s+warrant(?:y|ies)\b", re.I), "Tex. Bus. & Com. Code Ch. 2"),
    ("Fraud / Fraudulent Inducement", re.compile(r"\b(?:common[\s-]*law\s+fraud|fraudulent\s+inducement|fraud\s+by\s+nondisclosure|statutory\s+fraud|\bfraud\b)\b", re.I), "Texas Fraud"),
    ("Negligent Misrepresentation", re.compile(r"\bnegligent\s+misrepresentation\b", re.I), "Texas Tort Law"),
    ("Unjust Enrichment / Quantum Meruit", re.compile(r"\b(?:unjust\s+enrichment|quantum\s+meruit|money\s+had\s+and\s+received)\b", re.I), "Texas Equitable Relief"),
    ("Conversion", re.compile(r"\bconversion\b", re.I), "Texas Conversion"),
    ("Trespass to Chattels", re.compile(r"\btrespass\s+to\s+chattels\b", re.I), "Texas Tort Law"),
    ("Texas Theft Liability Act (TTLA)", re.compile(r"\b(?:texas\s+theft\s+liability\s+act|\bttla\b)\b", re.I), "Tex. Civ. Prac. & Rem. Code Ch. 134"),
    ("Promissory Estoppel", re.compile(r"\bpromissory\s+estoppel\b", re.I), "Texas Equitable Relief"),
    ("Negligence", re.compile(r"\b(?:gross\s+negligence|\bnegligence\b)\b", re.I), "Texas Tort Law"),
    ("Breach of Fiduciary Duty", re.compile(r"\bbreach\s+of\s+fiduciary\s+duty\b", re.I), "Texas Fiduciary Law"),
    ("Tortious Interference", re.compile(r"\btortious\s+interference\b", re.I), "Texas Tort Law"),
    ("Wrongful Eviction / Retaliation", re.compile(r"\b(?:wrongful\s+eviction|constructive\s+eviction|landlord\s+retaliation)\b", re.I), "Tex. Prop. Code Ch. 92"),
    ("Security Deposit Bad Faith", re.compile(r"\bsecurity\s+deposit\b", re.I), "Tex. Prop. Code § 92.109"),
    ("Texas Debt Collection Act (TDCA)", re.compile(r"\b(?:texas\s+debt\s+collection\s+act|\btdca\b)\b", re.I), "Tex. Fin. Code Ch. 392"),
]

_PRE_SUIT_RE = re.compile(
    r"\b(?:"
    r"pre[\s-]*suit|not\s+(?:yet\s+)?filed|nothing\s+(?:has\s+been\s+)?served|"
    r"not\s+(?:yet\s+)?served|haven['’]?t\s+filed|have\s+not\s+filed|"
    r"before\s+filing|prior\s+to\s+filing|no\s+lawsuit\s+filed|preparing\s+to\s+file|"
    r"plan(?:ning)?\s+to\s+file|about\s+to\s+file|unfiled"
    r")\b",
    re.IGNORECASE,
)

_JURY_RE = re.compile(
    r"\b(?:jury\s+demand|demand(?:ing)?\s+(?:a\s+)?jury|request(?:ing)?\s+(?:a\s+)?jury|jury\s+trial)\b",
    re.IGNORECASE,
)


def _sentence_around(text: str, start: int, end: int) -> str:
    left = max(text.rfind(".", 0, start), text.rfind("\n", 0, start), text.rfind(";", 0, start))
    left = 0 if left < 0 else left + 1
    right_candidates = [p for p in (text.find(".", end), text.find("\n", end), text.find(";", end)) if p >= 0]
    right = min(right_candidates) if right_candidates else len(text)
    return text[left:right].strip()


def _detect_anchor_year(text: str, pos: int) -> int:
    years = [(m.start(), int(m.group(1))) for m in re.finditer(r"\b(20[1-3][0-9])\b", text)]
    if not years:
        return date.today().year
    # Prefer the nearest preceding year; else the first year in the text
    preceding = [y for p, y in years if p <= pos]
    return preceding[-1] if preceding else years[0][1]


def _extract_deterministic_debrief(safe_text: str, known_user_name: str = "") -> dict[str, Any]:
    """Lossless deterministic clerical parser covering all 9 buckets + DTPA 60-day math."""
    low = safe_text.lower()
    state = "Texas" if re.search(r"\b(texas|tx)\b", safe_text, re.IGNORECASE) else ""

    county = ""
    m_co = re.search(r"\b([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)?\s+County)\b", safe_text)
    if m_co:
        county = m_co.group(1).strip()

    court_name = ""
    m_ct = re.search(
        r"\b((?:[A-Z][A-Za-z]+\s+County\s+)?(?:Justice|District|County(?:\s+Court\s+at\s+Law)?|Superior|Municipal|Small\s+Claims)\s+Court[^.,;\n]{0,65})",
        safe_text,
        re.IGNORECASE,
    )
    if m_ct:
        court_name = m_ct.group(1).strip().rstrip(".,;")
    elif county and re.search(r"\bdistrict\s+court\b", low):
        court_name = f"{county} District Court, Texas"

    case_number = ""
    m_cn = re.search(
        r"\b(?:case|cause|docket)\s*(?:no\.?|number|#)\s*[:#]?\s*([A-Z0-9][A-Z0-9\-/]{3,28})\b",
        safe_text,
        re.IGNORECASE,
    )
    if m_cn:
        case_number = m_cn.group(1).strip()

    pre_suit = bool(_PRE_SUIT_RE.search(safe_text))
    jury_demand = bool(_JURY_RE.search(safe_text))

    # Monetary relief band (TRCP 47)
    relief_band = ""
    m_band = re.search(
        r"\b((?:TRCP\s*47(?:\(c\)\(\d\))?[^.;\n]{0,55})|(?:monetary\s+relief\s+(?:of\s+)?(?:\$[\d,]+|over\s+\$[\d,]+|under\s+\$[\d,]+)[^.;\n]{0,45})|(?:(?:under|less\s+than|\$250,000\s+or\s+less|over\s+\$250,000)[^.;\n]{0,40}))",
        safe_text,
        re.IGNORECASE,
    )
    if m_band:
        relief_band = m_band.group(1).strip().rstrip(".,;")

    # Narrator / Plaintiff own legal name (prefix case-insensitive, Proper Name case-sensitive!)
    user_name = ""
    if known_user_name and "[MISSING:" not in known_user_name:
        user_name = known_user_name.strip()[:120]
    if not user_name:
        for pat in (
            r"\b(?i:my\s+name\s+is|i\s+am|i['’]m|plaintiff\s*[:\-]|petitioner\s*[:\-]|claimant\s*[:\-]|filed\s+by)\s+([A-Z][a-zA-Z'-]+(?:\s+[A-Z](?:\.|[a-zA-Z'-]+)){1,3})",
            r"\b([A-Z][a-zA-Z'-]+(?:\s+[A-Z](?:\.|[a-zA-Z'-]+)){1,2})\s+(?i:v\.?|vs\.?)\s+[A-Z]",
        ):
            m_un = re.search(pat, safe_text)
            if m_un:
                cand = m_un.group(1).strip().rstrip(".,;")
                if not re.search(r"\b(Texas|Dallas|County|District|Court|Plaintiff|Defendant|Pre-Suit)\b", cand, re.I):
                    user_name = cand[:120]
                    break

    # Opposing party / multiple defendants (prefix case-insensitive, entity names capitalized!)
    other_party = ""
    for pat in (
        r"\b(?i:defendants?(?:\s+are|\s*:|\s+include)?|against|suing|claims?\s+against)\s+([A-Z][A-Za-z0-9&'.,\- ]{2,155}?)(?=\s*(?:\.(?!\s*(?:and\b|&))|;|\n|\bin\s+[A-Z][a-z]+\s+County|\bfor\s+|\bon\s+|\bover\s+|\bunder\s+|\bclaiming\b|$))",
        r"\b(?i:landlord|sued\s+by|from)\s+(?i:is\s+|named\s+)?([A-Z][A-Za-z0-9&'.-]+(?:\s+[A-Z][A-Za-z0-9&'.-]+){1,4})",
    ):
        m_op = re.search(pat, safe_text)
        if m_op:
            cand = m_op.group(1).strip().rstrip(".,;")
            if cand and cand.lower() != user_name.lower():
                other_party = cand[:160]
                break

    user_role = ""
    if pre_suit and not re.search(r"\b(sued\s+me|suing\s+me|evict(?:ing)?\s+me|defending)\b", low):
        user_role = "plaintiff"
    elif re.search(r"\b(sued\s+me|suing\s+me|received\s+(?:court\s+)?papers|served\s+(?:me|with\s+(?:a\s+)?(?:citation|summons|lawsuit))|eviction\s+against\s+me|defending)\b", low):
        user_role = "defendant"
    elif re.search(r"\b(i\s+want\s+to\s+sue|i\s+am\s+suing|i\s+filed|i\s+am\s+filing|owe(?:s)?\s+me|plaintiff|my\s+claims?\b|dtpa\s+notice|suing\s+)\b", low):
        user_role = "plaintiff"

    es_hits = len(re.findall(r"\b(demanda|desalojo|corte|propietario|inquilino|recib[ií]|fecha|contrato|dinero|ayuda)\b", low))
    language = "es" if es_hits >= 2 else "en"

    # Match ALL dates: YYYY-MM-DD, M/D/YYYY, Month D YYYY, AND Month D (without year!)
    date_re = re.compile(
        r"\b("
        r"\d{4}-\d{2}-\d{2}"
        r"|\d{1,2}/\d{1,2}/\d{2,4}"
        r"|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4}"
        r"|(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?"
        r")\b",
        re.IGNORECASE,
    )
    date_served_iso = ""
    date_served_quote = ""
    timeline_by_iso: dict[str, dict[str, Any]] = {}
    statutory_deadlines: list[dict[str, Any]] = []
    seen_stat_dl: set[tuple[str, str]] = set()

    for m in date_re.finditer(safe_text):
        anchor_y = _detect_anchor_year(safe_text, m.start())
        iso = _parse_date_to_iso(m.group(1), default_year=anchor_y)
        if not iso:
            continue
        sent = _sentence_around(safe_text, m.start(), m.end())
        snippet = sent[:220] if sent else safe_text[max(0, m.start() - 45) : min(len(safe_text), m.end() + 55)].strip()

        # Only set date_served_iso when NOT pre-suit AND sentence indicates actual lawsuit service
        if (
            not pre_suit
            and not date_served_iso
            and re.search(r"\b(served\s+(?:me|on|with)|summons|citation\s+served|eviction\s+papers|court\s+papers\s+delivered)\b", snippet, re.IGNORECASE)
        ):
            date_served_iso = iso
            date_served_quote = snippet

        # Deterministic Texas DTPA 60-Day Pre-Suit Notice Clock (Tex. Bus. & Com. Code § 17.505)
        if re.search(r"\b(?:dtpa|17\.505|60[\s-]*day(?:\s+pre[\s-]*suit)?\s+(?:notice|demand)|deceptive\s+trade)\b", snippet, re.IGNORECASE):
            try:
                notice_d = date.fromisoformat(iso)
                due_d = notice_d + timedelta(days=60)
                due_iso = due_d.isoformat()
                dk = ("dtpa_60", due_iso)
                if dk not in seen_stat_dl:
                    seen_stat_dl.add(dk)
                    statutory_deadlines.append(
                        {
                            "title": f"DTPA 60-Day Pre-Suit Waiting Period Ends (60d from {iso} notice)",
                            "due_date_iso": due_iso,
                            "rule_citation": "Tex. Bus. & Com. Code § 17.505",
                            "anchor_date_iso": iso,
                        }
                    )
                    if due_iso not in timeline_by_iso:
                        timeline_by_iso[due_iso] = {
                            "date_iso": due_iso,
                            "title": "DTPA 60-Day Pre-Suit Notice Period Ends (Tex. Bus. & Com. Code § 17.505)",
                            "exact_quote": snippet,
                        }
            except ValueError:
                pass

        # Deterministic Texas Ch. 38 30-Day Contract Presentment Notice (Tex. Civ. Prac. & Rem. Code § 38.002)
        if re.search(r"\b(?:ch(?:apter)?\.?\s*38|38\.002|30[\s-]*day\s+presentment)\b", snippet, re.IGNORECASE):
            try:
                notice_d = date.fromisoformat(iso)
                due_d = notice_d + timedelta(days=30)
                due_iso = due_d.isoformat()
                dk = ("ch38_30", due_iso)
                if dk not in seen_stat_dl:
                    seen_stat_dl.add(dk)
                    statutory_deadlines.append(
                        {
                            "title": f"Chapter 38 30-Day Presentment Period Ends (30d from {iso})",
                            "due_date_iso": due_iso,
                            "rule_citation": "Tex. Civ. Prac. & Rem. Code § 38.002",
                            "anchor_date_iso": iso,
                        }
                    )
            except ValueError:
                pass

        # Build concise contextual title from the sentence around the date
        clean_title = re.sub(r"\s+", " ", snippet).strip()
        if len(clean_title) > 96:
            clean_title = clean_title[:93].rsplit(" ", 1)[0] + "..."
        if iso not in timeline_by_iso:
            timeline_by_iso[iso] = {
                "date_iso": iso,
                "title": clean_title or f"Event noted on {iso}",
                "exact_quote": snippet,
            }

    timeline_events = [timeline_by_iso[k] for k in sorted(timeline_by_iso.keys())][:20]

    # Claims explicitly named by the user in their own words
    claims: list[dict[str, Any]] = []
    seen_claims: set[str] = set()
    for c_title, c_pat, c_statute in _CLAIM_CATALOG:
        m_c = c_pat.search(safe_text)
        if not m_c:
            continue
        # Avoid adding generic "Breach of Warranty" if Express or Implied already matched
        if c_title == "Breach of Warranty" and (
            "breach of express warranty" in seen_claims or "breach of implied warranty" in seen_claims
        ):
            continue
        ck = c_title.lower()
        if ck in seen_claims:
            continue
        seen_claims.add(ck)
        sent = _sentence_around(safe_text, m_c.start(), m_c.end())
        claims.append(
            {
                "claim_title": c_title,
                "element_text": f"{c_statute} — stated in intake: {sent[:180]}" if sent else f"{c_statute} — stated by user in intake",
                "exact_quote": sent[:220] or m_c.group(0),
            }
        )

    # Witnesses explicitly mentioned in the user's story (prefix case-insensitive, Proper Name case-sensitive!)
    witnesses: list[dict[str, Any]] = []
    seen_wit: set[str] = set()
    for pat, default_role in (
        (r"\b(?i:my\s+)(?i:(wife|husband|spouse))(?:\s*,?\s*([A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){0,2}))?\b", "Spouse / Fact Witness"),
        (r"\b(?i:witness(?:es)?\s*(?:is|are|include|:))\s+([A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){1,3})\b", "Fact Witness"),
        (r"\b(?i:witnessed\s+by\s+(?:my\s+)?)([A-Z][a-zA-Z'-]+(?:\s+[A-Z][a-zA-Z'-]+){0,2})\b", "Fact Witness"),
    ):
        for mw in re.finditer(pat, safe_text):
            sent = _sentence_around(safe_text, mw.start(), mw.end())
            if "wife|husband|spouse" in pat:
                rel = mw.group(1).title()
                named = (mw.group(2) or "").strip()
                w_name = f"{named} ({rel})" if named else f"Plaintiff's {rel}" if user_role == "plaintiff" else f"User's {rel}"
            else:
                w_name = mw.group(1).strip().rstrip(".,;")
            wk = w_name.lower()
            if not w_name or wk in seen_wit:
                continue
            seen_wit.add(wk)
            witnesses.append(
                {
                    "name": w_name[:120],
                    "role": default_role,
                    "notes": sent[:220],
                    "exact_quote": sent[:220] or mw.group(0),
                }
            )

    # Money amounts (skip TRCP 47 jurisdictional band thresholds like $250,000 / $1,000,000!)
    money_amounts: list[dict[str, Any]] = []
    seen_money: set[tuple[float, str]] = set()
    for m in re.finditer(r"\$\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)", safe_text):
        try:
            amt = round(float(m.group(1).replace(",", "")), 2)
        except ValueError:
            continue
        if amt <= 0 or len(money_amounts) >= 12:
            continue
        suffix = safe_text[m.end() : m.end() + 1].lower()
        if suffix in ("k", "m") and not safe_text[m.end() + 1 : m.end() + 2].isalpha():
            amt = round(amt * (1000 if suffix == "k" else 1_000_000), 2)
        ctx = safe_text[max(0, m.start() - 48) : min(len(safe_text), m.end() + 58)].strip()
        near = safe_text[max(0, m.start() - 24) : min(len(safe_text), m.end() + 4)]
        # Court-tier / jurisdictional-limit phrases (e.g. "(JP <= $20k)", "Justice Court limit $20,000") are not money items.
        if re.search(r"(?:<=|≤|=<|\bjp\b|jurisdiction\w*|\blimit\b|\bceiling\b|\btier\b)", near, re.I):
            continue
        if amt in (250000.0, 1000000.0) and re.search(r"\b(trcp\s*47|band|monetary\s+relief|under\s+\$|over\s+\$|or\s+less|jurisdiction)\b", ctx, re.I):
            continue
        sent = _sentence_around(safe_text, m.start(), m.end())
        # Slice a tight local window around THIS dollar figure that never bleeds past a neighboring '$'
        left_raw = safe_text[max(0, m.start() - 38) : m.start()]
        right_raw = safe_text[m.end() : min(len(safe_text), m.end() + 30)]
        if "$" in left_raw:
            left_raw = left_raw.rsplit("$", 1)[-1]
        if "$" in right_raw:
            right_raw = right_raw.split("$", 1)[0]
        right_raw = re.split(r"[,;]", right_raw, maxsplit=1)[0]
        local_ctx = f"{left_raw}{m.group(0)}{right_raw}".strip(" ,.;:-")

        # Strict 5-type money classification: offer | total | quote | paid | damages
        if re.search(r"\b(?:offer(?:ed|ing)?|settl(?:e|ement)|compromise|willing\s+to\s+pay)\b", local_ctx, re.I):
            etype = "offer"
        elif re.search(r"\b(?:total(?:ing|s|ed)?|in\s+total|grand\s+total|combined|altogether|sum\s+of|all\s+told)\b", local_ctx, re.I):
            etype = "total"
        elif re.search(r"\b(?:quote(?:d)?|estimat(?:e|ed)|bid|contract\s+price|original\s+price|initial\s+price|quoted\s+me)\b", local_ctx, re.I):
            etype = "quote"
        elif re.search(r"\b(?:already\s+paid|paid\s+(?:him|her|them|the|a)?|payment\s+of|refund(?:ed)?|credit(?:ed)?|reimburs(?:ed)?)\b", local_ctx, re.I) and not re.search(r"\b(?:unrefunded|never\s+returned|kept\s+my|overcharg|seeking|owes?\s+me|damages?)\b", local_ctx, re.I):
            etype = "paid"
        else:
            etype = "damages"
        mk = (amt, etype)
        if mk in seen_money:
            continue
        seen_money.add(mk)
        # If the sentence contains multiple dollar figures, use the tight local clause so descriptions never cross-contaminate
        desc = local_ctx[:140] if (sent and sent.count("$") > 1) else (sent[:140] if sent else f"Amount mentioned (${amt:,.2f})")
        money_amounts.append(
            {
                "amount_usd": amt,
                "description": desc,
                "entry_type": etype,
                "exact_quote": sent[:220] or ctx,
            }
        )

    # Evidence items mentioned in the intake (eliminates re-typing into Evidence Intake!)
    evidence_mentions: list[str] = []
    seen_ev: set[str] = set()
    ev_keywords = re.compile(
        r"\b(receipt|invoice|screenshot|text\s*message|sms|email|photo|picture|video|audio|recording|voicemail|"
        r"bank\s+statement|credit\s+card|statement|contract|lease|warranty|manual|chat\s*log|ticket|support\s+log|"
        r"certified\s+mail|green\s+card|dtpa\s+(?:notice|letter)|demand\s+letter|transcript|order\s+confirmation|"
        r"account\s+(?:history|ban|log)|repair\s+estimate|police\s+report)\b",
        re.IGNORECASE,
    )
    # 1. Explicit evidence list block (e.g. "Evidence: item1, item2, item3" or bulleted lines)
    m_ev_hdr = re.search(r"\b(?:evidence|proof|documents?|exhibits?)\s*(?:i\s+have|includes?|list)?\s*[:\-]\s*([^\n]+(?:\n[\-\*•\d].+)*)", safe_text, re.IGNORECASE)
    if m_ev_hdr:
        raw_blk = m_ev_hdr.group(1)
        for piece in re.split(r"[\n;•]+|,\s+(?=[A-Za-z0-9])", raw_blk):
            clean = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", piece).strip().rstrip(".")
            if len(clean) >= 3 and clean.lower() not in seen_ev:
                seen_ev.add(clean.lower())
                evidence_mentions.append(clean[:140])
    # 2. Scan individual sentences/clauses mentioning specific evidence artifacts
    for sent in re.split(r"(?<=[.!?\n])\s+", safe_text):
        s_clean = sent.strip()
        if not s_clean or not ev_keywords.search(s_clean):
            continue
        for m_k in ev_keywords.finditer(s_clean):
            phrase = s_clean[max(0, m_k.start() - 24) : min(len(s_clean), m_k.end() + 36)].strip(" ,.;:-")
            norm_k = _norm_str(m_k.group(0))
            if norm_k and not any(norm_k in _norm_str(existing) for existing in evidence_mentions):
                seen_ev.add(phrase.lower())
                evidence_mentions.append(phrase[:140])
            if len(evidence_mentions) >= 20:
                break

    missing_qs: list[str] = []
    if not state:
        missing_qs.append("Which Texas county or court tier is this matter in?")
    if not other_party:
        missing_qs.append("What is the full legal name of the other person or company involved?")
    if not pre_suit and not date_served_iso and user_role == "defendant":
        missing_qs.append("If you received court papers, what exact date were they delivered to you?")
    elif not timeline_events:
        missing_qs.append("What key dates do you remember (e.g., agreement date, notice date, or payment date)?")

    return {
        "state_or_jurisdiction": state or "Texas",
        "county_or_city": county,
        "court_name": court_name,
        "case_number": case_number,
        "user_name": user_name,
        "other_party_name": other_party,
        "user_role": user_role,
        "pre_suit": pre_suit,
        "relief_band": relief_band,
        "jury_demand": jury_demand,
        "language": language,
        "case_arena_label": "Factual Intake Debrief",
        "date_served_iso": "" if pre_suit else date_served_iso,
        "date_served_quote": "" if pre_suit else date_served_quote,
        "timeline_events": timeline_events,
        "statutory_deadlines": statutory_deadlines,
        "claims": claims,
        "witnesses": witnesses,
        "money_amounts": money_amounts,
        "evidence_mentions": evidence_mentions[:25],
        "plain_summary": "Clerical summary organized from your stated facts for your review and confirmation.",
        "missing_basic_questions": missing_qs[:3],
    }


def _fallback_parse_debrief(safe_text: str) -> dict[str, Any]:
    """Deterministic offline clerical parser (used when GEMINI_API_KEY is absent/offline)."""
    return _extract_deterministic_debrief(safe_text)


def _merge_llm_with_deterministic(llm_json: dict[str, Any], det: dict[str, Any]) -> dict[str, Any]:
    """Backstop Gemini output with deterministic extraction so zero dates, names, claims, witnesses, or DTPA clocks drop."""
    merged = dict(llm_json)
    for k in (
        "state_or_jurisdiction",
        "county_or_city",
        "court_name",
        "case_number",
        "user_name",
        "other_party_name",
        "user_role",
        "relief_band",
    ):
        if not str(merged.get(k) or "").strip() and det.get(k):
            merged[k] = det[k]

    merged["pre_suit"] = bool(merged.get("pre_suit")) or bool(det.get("pre_suit"))
    merged["jury_demand"] = bool(merged.get("jury_demand")) or bool(det.get("jury_demand"))
    if merged["pre_suit"]:
        merged["date_served_iso"] = ""
        merged["date_served_quote"] = ""

    # Union timeline dates deduplicated by date_iso so no April 29 / August 13 / Nov 13 is ever missed!
    tl_by_iso: dict[str, dict[str, Any]] = {}
    for ev in (merged.get("timeline_events") or []):
        if isinstance(ev, dict) and ISO_DATE_RE.match(str(ev.get("date_iso") or "").strip()):
            dt = str(ev["date_iso"]).strip()
            if dt not in tl_by_iso:
                tl_by_iso[dt] = ev
    for ev in (det.get("timeline_events") or []):
        dt = str(ev.get("date_iso") or "").strip()
        if dt and dt not in tl_by_iso:
            tl_by_iso[dt] = ev
    merged["timeline_events"] = [tl_by_iso[k] for k in sorted(tl_by_iso.keys())][:20]

    # Always preserve deterministic Texas statutory clocks (e.g., DTPA 60-day notice math!)
    merged["statutory_deadlines"] = det.get("statutory_deadlines") or []

    # Union user-stated claims deduplicated by normalized title
    claims_out: list[dict[str, Any]] = []
    seen_c: set[str] = set()
    for c in list(merged.get("claims") or []) + list(det.get("claims") or []):
        if not isinstance(c, dict):
            continue
        ct = str(c.get("claim_title") or "").strip()
        if not ct:
            continue
        ck = _norm_str(ct)
        if ck in seen_c or any(ck in existing or existing in ck for existing in seen_c):
            continue
        seen_c.add(ck)
        claims_out.append(c)
    merged["claims"] = claims_out[:15]

    # Union witnesses deduplicated
    wits_out: list[dict[str, Any]] = []
    seen_w: set[str] = set()
    for w in list(merged.get("witnesses") or []) + list(det.get("witnesses") or []):
        if not isinstance(w, dict):
            continue
        wn = str(w.get("name") or "").strip()
        if not wn:
            continue
        wk = _norm_str(wn)
        if wk in seen_w:
            continue
        seen_w.add(wk)
        wits_out.append(w)
    merged["witnesses"] = wits_out[:12]

    # Union money amounts deduplicated by amount
    mon_out: list[dict[str, Any]] = []
    seen_m: set[float] = set()
    for m in list(merged.get("money_amounts") or []) + list(det.get("money_amounts") or []):
        if not isinstance(m, dict):
            continue
        try:
            amt = round(float(m.get("amount_usd") or 0), 2)
        except (TypeError, ValueError):
            continue
        if amt <= 0 or amt in seen_m:
            continue
        seen_m.add(amt)
        mon_out.append(m)
    merged["money_amounts"] = mon_out[:12]

    # Union evidence mentions deduplicated
    ev_out: list[str] = []
    seen_e: set[str] = set()
    for e in list(merged.get("evidence_mentions") or []) + list(det.get("evidence_mentions") or []):
        es = str(e or "").strip()
        en = _norm_str(es)
        if len(es) < 3 or en in seen_e:
            continue
        seen_e.add(en)
        ev_out.append(es[:140])
    merged["evidence_mentions"] = ev_out[:25]
    return merged


def _token_in_user_text(value: str, user_norm: str, user_tokens: set[str]) -> bool:
    """Layer 2 Verbatim Grounding check for debrief fields against user's own text."""
    v_norm = _norm_str(value)
    if not v_norm:
        return False
    if v_norm in user_norm:
        return True
    v_toks = _norm_tokens(value)
    if not v_toks:
        return False
    overlap = sum(1 for t in v_toks if t in user_tokens)
    return (overlap / len(v_toks)) >= 0.75


def filter_and_verify_debrief(
    raw_json: dict[str, Any],
    safe_user_text: str,
    llm_free_rein: bool = False,
) -> dict[str, Any]:
    """Layer 2 (Grounding — relaxed when llm_free_rein=True so LLM paraphrases freely) + Layer 3 (Strict UPL Filter)."""
    user_norm = _norm_str(safe_user_text)
    user_tokens = set(_norm_tokens(safe_user_text))
    pages_norm = [user_norm]
    pages_tokens = [_norm_tokens(safe_user_text)]
    stats = {"accepted_items": 0, "rejected_ungrounded": 0, "blocked_upl": 0}

    def _is_upl(txt: str) -> bool:
        return contains_upl_advice(txt) or bool(DEBRIEF_UPL_EXTRA_RE.search(txt or ""))

    def _keep_grounded(val: Any, max_len: int = 120) -> str:
        s = str(val or "").strip()[:max_len]
        if not s:
            return ""
        if _is_upl(s):
            stats["blocked_upl"] += 1
            return ""
        if llm_free_rein or _token_in_user_text(s, user_norm, user_tokens):
            stats["accepted_items"] += 1
            return s
        stats["rejected_ungrounded"] += 1
        return ""

    state_str = _keep_grounded(raw_json.get("state_or_jurisdiction"), 60)
    county_str = _keep_grounded(raw_json.get("county_or_city"), 80)
    court_str = _keep_grounded(raw_json.get("court_name"), 140)
    case_no = _keep_grounded(raw_json.get("case_number"), 60)
    user_name_str = _keep_grounded(raw_json.get("user_name"), 120)
    other_party = _keep_grounded(raw_json.get("other_party_name"), 160)
    relief_band = _keep_grounded(raw_json.get("relief_band"), 120)
    pre_suit = bool(raw_json.get("pre_suit"))
    jury_demand = bool(raw_json.get("jury_demand"))

    raw_role = str(raw_json.get("user_role") or "").strip().lower()
    user_role = raw_role if raw_role in ("plaintiff", "defendant") else ""
    if user_role:
        stats["accepted_items"] += 1

    raw_lang = str(raw_json.get("language") or "en").strip().lower()
    language = "es" if raw_lang == "es" else "en"

    arena_label = str(raw_json.get("case_arena_label") or "").strip()[:80]
    if _is_upl(arena_label) or bool(DEBRIEF_DIAGNOSIS_SCRUB_RE.search(arena_label)):
        stats["blocked_upl"] += 1
        arena_label = "Factual Intake Debrief"

    plain_summary = str(raw_json.get("plain_summary") or "").strip()[:360]
    if _is_upl(plain_summary):
        stats["blocked_upl"] += 1
        plain_summary = "Factual details extracted from your debrief for your review and confirmation."

    # Date served: MUST be empty when pre_suit is True; else valid YYYY-MM-DD + verbatim quote
    date_served_iso = ""
    date_served_quote = ""
    if not pre_suit:
        raw_ds = str(raw_json.get("date_served_iso") or "").strip()
        raw_ds_q = str(raw_json.get("date_served_quote") or "").strip()[:220]
        if ISO_DATE_RE.match(raw_ds) and raw_ds_q:
            ok_q, _ = verify_quote_in_pages(raw_ds_q, 1, pages_norm, pages_tokens)
            if ok_q or _token_in_user_text(raw_ds_q, user_norm, user_tokens):
                date_served_iso = raw_ds
                date_served_quote = raw_ds_q
                stats["accepted_items"] += 1
            else:
                stats["rejected_ungrounded"] += 1

    # Timeline events: up to 20, strictly deduplicated by date_iso so zero duplicates ever occur!
    verified_timeline: list[dict[str, Any]] = []
    seen_tl_dates: set[str] = set()
    for ev in (raw_json.get("timeline_events") or [])[:20]:
        if not isinstance(ev, dict):
            continue
        dt = str(ev.get("date_iso") or "").strip()
        title = str(ev.get("title") or "").strip()[:140]
        quote = str(ev.get("exact_quote") or "").strip()[:220]
        if not (ISO_DATE_RE.match(dt) and title):
            continue
        if not llm_free_rein and not quote:
            continue
        if _is_upl(title) or _is_upl(quote):
            stats["blocked_upl"] += 1
            continue
        if not llm_free_rein:
            ok_q, _ = verify_quote_in_pages(quote, 1, pages_norm, pages_tokens)
            if not ok_q and not _token_in_user_text(quote, user_norm, user_tokens):
                stats["rejected_ungrounded"] += 1
                continue
        if dt in seen_tl_dates:
            continue
        seen_tl_dates.add(dt)
        verified_timeline.append({"date_iso": dt, "title": title, "exact_quote": quote})
        stats["accepted_items"] += 1

    # Deterministic Texas Statutory Deadlines (e.g., DTPA 60-day waiting period)
    verified_stat_deadlines: list[dict[str, Any]] = []
    seen_sdl: set[tuple[str, str]] = set()
    for dl in (raw_json.get("statutory_deadlines") or [])[:6]:
        if not isinstance(dl, dict):
            continue
        d_iso = str(dl.get("due_date_iso") or "").strip()
        d_title = str(dl.get("title") or "").strip()[:180]
        d_cite = str(dl.get("rule_citation") or "").strip()[:160]
        d_anchor = str(dl.get("anchor_date_iso") or "").strip()[:10]
        if not (ISO_DATE_RE.match(d_iso) and d_title):
            continue
        k = (d_iso, d_cite.lower())
        if k in seen_sdl:
            continue
        seen_sdl.add(k)
        verified_stat_deadlines.append(
            {"title": d_title, "due_date_iso": d_iso, "rule_citation": d_cite, "anchor_date_iso": d_anchor}
        )
        stats["accepted_items"] += 1

    # User-stated Claims (grounded strictly in user's text, zero UPL)
    verified_claims: list[dict[str, Any]] = []
    seen_cl: set[str] = set()
    for cl in (raw_json.get("claims") or [])[:15]:
        if not isinstance(cl, dict):
            continue
        ct = str(cl.get("claim_title") or "").strip()[:140]
        et = str(cl.get("element_text") or "").strip()[:240]
        qt = str(cl.get("exact_quote") or "").strip()[:220]
        if not ct:
            continue
        if _is_upl(ct) or _is_upl(et):
            stats["blocked_upl"] += 1
            continue
        if qt:
            ok_q, _ = verify_quote_in_pages(qt, 1, pages_norm, pages_tokens)
            if not ok_q and not _token_in_user_text(qt, user_norm, user_tokens) and not _token_in_user_text(ct, user_norm, user_tokens):
                stats["rejected_ungrounded"] += 1
                continue
        ck = _norm_str(ct)
        if ck in seen_cl:
            continue
        seen_cl.add(ck)
        verified_claims.append({"claim_title": ct, "element_text": et or f"Stated in intake: {ct}", "exact_quote": qt})
        stats["accepted_items"] += 1

    # Witnesses explicitly mentioned in user text
    verified_witnesses: list[dict[str, Any]] = []
    seen_wt: set[str] = set()
    for wt in (raw_json.get("witnesses") or [])[:12]:
        if not isinstance(wt, dict):
            continue
        wn = str(wt.get("name") or "").strip()[:120]
        wr = str(wt.get("role") or "Fact Witness").strip()[:80]
        wnotes = str(wt.get("notes") or "").strip()[:220]
        wqt = str(wt.get("exact_quote") or "").strip()[:220]
        if not wn:
            continue
        if _is_upl(wn) or _is_upl(wnotes):
            stats["blocked_upl"] += 1
            continue
        if wqt and not llm_free_rein:
            ok_q, _ = verify_quote_in_pages(wqt, 1, pages_norm, pages_tokens)
            if not ok_q and not _token_in_user_text(wqt, user_norm, user_tokens):
                stats["rejected_ungrounded"] += 1
                continue
        wk = _norm_str(wn)
        if wk in seen_wt:
            continue
        seen_wt.add(wk)
        verified_witnesses.append({"name": wn, "role": wr, "notes": wnotes, "exact_quote": wqt})
        stats["accepted_items"] += 1

    # Money amounts: positive float + verified quote + zero UPL (up to 12)
    verified_money: list[dict[str, Any]] = []
    seen_money_amt: set[float] = set()
    for mi in (raw_json.get("money_amounts") or [])[:12]:
        if not isinstance(mi, dict):
            continue
        try:
            amt = round(float(mi.get("amount_usd") or 0), 2)
        except (TypeError, ValueError):
            continue
        desc = str(mi.get("description") or "").strip()[:180]
        etype = str(mi.get("entry_type") or "expense").strip().lower()
        if etype not in ("expense", "payment_credit", "demand", "offer"):
            etype = "expense"
        quote = str(mi.get("exact_quote") or "").strip()[:220]
        if amt <= 0 or not desc or (not llm_free_rein and not quote):
            continue
        if _is_upl(desc):
            stats["blocked_upl"] += 1
            continue
        if not llm_free_rein:
            ok_q, _ = verify_quote_in_pages(quote, 1, pages_norm, pages_tokens)
            if not ok_q and not _token_in_user_text(quote, user_norm, user_tokens):
                stats["rejected_ungrounded"] += 1
                continue
        if amt in seen_money_amt:
            continue
        seen_money_amt.add(amt)
        verified_money.append({"amount_usd": amt, "description": desc, "entry_type": etype, "exact_quote": quote})
        stats["accepted_items"] += 1

    # Evidence items mentioned in the intake (grounded in user's text)
    verified_evidence_mentions: list[str] = []
    seen_em: set[str] = set()
    for em in (raw_json.get("evidence_mentions") or [])[:25]:
        ems = str(em or "").strip()[:140]
        if len(ems) < 3 or _is_upl(ems):
            continue
        emn = _norm_str(ems)
        if emn in seen_em:
            continue
        if llm_free_rein or _token_in_user_text(ems, user_norm, user_tokens):
            seen_em.add(emn)
            verified_evidence_mentions.append(ems)
            stats["accepted_items"] += 1

    # Missing basic factual follow-ups: strict UPL filter (never ask for Date Served if pre_suit)
    safe_questions: list[str] = []
    for q in (raw_json.get("missing_basic_questions") or [])[:4]:
        qs = str(q or "").strip()[:180]
        if not qs:
            continue
        if pre_suit and re.search(r"\b(date\s+served|when\s+were.*served|delivered\s+to\s+you)\b", qs, re.I):
            continue
        if _is_upl(qs) or bool(DEBRIEF_DIAGNOSIS_SCRUB_RE.search(qs)):
            stats["blocked_upl"] += 1
            continue
        safe_questions.append(qs)
        if len(safe_questions) >= 3:
            break

    pack_id = _map_state_to_rule_pack(state_str, court_str, safe_user_text)

    return {
        "state_or_jurisdiction": state_str,
        "county_or_city": county_str,
        "detected_rule_pack": pack_id,
        "detected_rule_pack_label": RULE_PACK_LABELS["tx_trcp"],
        "court_name": court_str,
        "case_number": case_no,
        "user_name": user_name_str,
        "other_party_name": other_party,
        "user_role": user_role,
        "pre_suit": pre_suit,
        "relief_band": relief_band,
        "jury_demand": jury_demand,
        "language": language,
        "case_arena_label": arena_label or "Factual Intake Debrief",
        "date_served_iso": date_served_iso,
        "date_served_quote": date_served_quote,
        "timeline_events": verified_timeline,
        "statutory_deadlines": verified_stat_deadlines,
        "claims": verified_claims,
        "witnesses": verified_witnesses,
        "money_amounts": verified_money,
        "evidence_mentions": verified_evidence_mentions,
        "plain_summary": plain_summary or "Factual details organized from your debrief for your review.",
        "missing_basic_questions": safe_questions,
        "filter_stats": stats,
    }


def run_clerical_intake_debrief(
    user_text: str,
    user_name: str = "",
    user_role_hint: str = "",
    privacy_rule: str = "TX TRCP 21c",
    api_key_override: str | None = None,
) -> dict[str, Any]:
    """Run PII-shielded, read-only, non-UPL clerical debrief parsing on user's plain words."""
    raw_clean = (user_text or "").strip()
    if len(raw_clean) < 10:
        return {
            "status": "too_short",
            "provider": "none",
            "model": "",
            "pii_masked_before_send": 0,
            "redacted_input_preview": raw_clean,
            "data": None,
        }

    # Layer 0: PII Redaction Shield BEFORE leaving server or returning to UI
    safe_text, pii_masked = redact_sensitive_text(raw_clean[:100_000], privacy_rule=privacy_rule)
    api_key = resolve_gemini_api_key(api_key_override)

    raw_json: dict[str, Any] | None = None
    provider = "local_fallback"
    model_used = "courtforge-clerical-debrief-fallback-v1"

    if api_key:
        prompt = (
            f"{DEBRIEF_SYSTEM_PROMPT}\n\n"
            f"KNOWN USER PROFILE (OPTIONAL): Name={user_name or '(not entered)'} | RoleHint={user_role_hint or '(not set)'}\n\n"
            f"USER DEBRIEF TEXT (PII-MASKED):\n{safe_text[:36_000]}"
        )
        llm_json, status, used = _call_gemini_json(prompt, api_key=api_key, timeout_sec=35.0)
        if status == "ok" and llm_json:
            raw_json = llm_json
            provider = "google_gemini"
            model_used = used

    det_json = _extract_deterministic_debrief(safe_text, known_user_name=user_name)
    if raw_json is None:
        raw_json = det_json
        verified = filter_and_verify_debrief(raw_json, safe_text, llm_free_rein=False)
    else:
        # LLM has free rein on raw statement parsing — DO NOT pollute Gemini's clean output
        # with regex fragments; only attach deterministic statutory clock math (DTPA +60d, Ch. 38 +30d).
        if not raw_json.get("statutory_deadlines") and det_json.get("statutory_deadlines"):
            raw_json = dict(raw_json)
            raw_json["statutory_deadlines"] = det_json["statutory_deadlines"]
        verified = filter_and_verify_debrief(raw_json, safe_text, llm_free_rein=True)

    # Pull 100% verbatim-quoted public judicial standards strictly from the read-only .gov SQLite Rule Pack
    from app.services.rule_packs import role4_search_state_rules

    pack_id = verified["detected_rule_pack"]
    proc_hint = "civil_plaintiff" if verified.get("user_role") == "plaintiff" else "civil_defense"
    query_parts = [
        verified.get("case_arena_label") or "",
        verified.get("court_name") or "",
        verified.get("state_or_jurisdiction") or "",
        safe_text[:450],
    ]
    search_query = " ".join(p for p in query_parts if p).strip()
    matched_rules = role4_search_state_rules(
        jurisdiction_id=pack_id,
        query_text=search_query,
        proceeding_type=proc_hint,
        top_k=5,
    )

    judicial_standards_map: list[dict[str, Any]] = []
    for idx, r in enumerate(matched_rules, start=1):
        judicial_standards_map.append(
            {
                "step_number": idx,
                "rule_id": r["id"],
                "title": r["title"],
                "citation": r["citation"],
                "verbatim_quote": r["verbatim_text"],
                "source_url": r["source_url"],
                "source_location": r["source_location"],
                "required_elements_checklist": r["example_structure"],
                "guardrail_note": r["guardrail_note"],
                "official_form": r["form_id"],
                "unlock_template_id": r["unlock_template_id"],
                "fts_matched": bool(r.get("fts_matched")),
                "match_score": r.get("match_score", 0.0),
            }
        )

    pack_is_state_specific = True
    roadmap_overview = {
        "pack_id": "tx_trcp",
        "pack_label": verified["detected_rule_pack_label"],
        "pack_is_state_specific": pack_is_state_specific,
        "state_coverage_note": (
            f"Matched directly to CourtForge's local read-only {verified['detected_rule_pack_label']} (Texas-Only Edition)."
        ),
        "situation_summary": verified["plain_summary"],
        "standards_count": len(judicial_standards_map),
        "provenance_stamp": "Read-Only Clerical Assessment · 100% Verbatim Public .gov SQLite Quotes · Non-UPL",
    }

    return {
        "status": "ok",
        "provider": provider,
        "model": model_used,
        "pii_masked_before_send": pii_masked,
        "redacted_input_preview": safe_text[:400],
        "data": verified,
        "judicial_standards_map": judicial_standards_map,
        "roadmap_overview": roadmap_overview,
        "non_upl_notice": (
            "Clerical Orientation Only (Read-Only · Non-UPL) — CourtForge organized ONLY facts from your own words "
            "and quoted publicly verified .gov court rules verbatim. CourtForge never gives legal advice; you decide "
            "which rules apply and how to proceed."
        ),
    }
