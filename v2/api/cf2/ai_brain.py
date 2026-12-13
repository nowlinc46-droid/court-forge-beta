"""Unified CourtForge v2 AI Brain (Tex. Gov't Code § 81.101(c)).

Single Gemini client, single model configuration, single TRCP 21c PII redaction shield,
and single shared SQLite case-context builder powering all CourtForge hats:
- Raw Story & Gap Hydration (rear_assessor)
- Neutral Texas Calendar & Pre-Suit Rule Options (s03_analyzer)
- Ask My Clerk / Station Procedural Guide & Audio Transcription (assistant)
"""
from __future__ import annotations

import json
import re

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.services.efile_preflight import redact_sensitive_text
from app.services.llm_extractor import resolve_gemini_api_key
from cf2 import clocks, registry
from cf2.models import Case, CaseClaim, Clock, Exhibit, Fact, Party


def active_model() -> str:
    return (settings.gemini_model or "gemini-2.5-flash").strip()


def api_key() -> str:
    return (resolve_gemini_api_key() or "").strip()


def mask_pii(text: str) -> tuple[str, int]:
    return redact_sensitive_text(text or "")


def build_case_context(db: Session, case: Case, station_id: str | None = None, claimed_total: float | None = None) -> str:
    """Build one consistent, TRCP 21c-redacted case dossier from SQLite for every AI hat."""
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all()
    claims = db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()
    exhibits = db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all()
    clocks_rows = db.scalars(select(Clock).where(Clock.case_id == case.id)).all()

    if claimed_total is None:
        money_facts = [f for f in facts if f.kind == "money" and f.money_role != "offer" and f.fact_type != "offer"]
        claimed_total = round(sum(float(f.amount or 0) for f in money_facts), 2)

    lines: list[str] = []
    if station_id:
        st = registry.get_station(station_id) or {}
        lines.append(f"STATION: {st.get('id', station_id)} — {st.get('stage', '')} ({', '.join(st.get('rules') or [])})")
    lines.extend([
        f"TRACK: {case.role or 'plaintiff'} | COURT TIER: {case.court_tier or 'county'} ({case.court_name or 'unnamed'})",
        f"COUNTY: {case.county or 'not specified'} | CAUSE NO.: {case.cause_number or 'none yet'} | POSTURE: {case.posture or 'pre_suit'}",
        f"CLAIMED TOTAL (offers excluded under TRE 408): ${claimed_total:,.2f}",
    ])
    if parties:
        lines.append("PARTIES:")
        for p in parties:
            if p.name:
                extra = f" | addr/agent: {p.address or p.service_agent}" if (p.address or p.service_agent) else " | NO SERVICE ADDRESS"
                lines.append(f"  - {p.side}: {p.name}{extra}")
    if facts:
        lines.append("FACTS & TIMELINE:")
        for f in facts[:35]:
            dt = f.occurred_on.isoformat() if f.occurred_on else "NO DATE"
            amt = f" | ${f.amount:,.2f} ({f.money_role or f.fact_type})" if f.amount is not None else ""
            lines.append(f"  - [{f.kind}/{f.fact_type or 'fact'}] {dt}: {f.text}{amt}")
    if claims:
        lines.append("TEXAS CLAIM OPTIONS:")
        for c in claims:
            if c.decision != "not_applicable":
                lbl = clocks.CLAIM_FAMILIES.get(c.family, {}).get("label", c.family)
                lines.append(f"  - {lbl} ({c.decision}, accrual: {c.accrual_date or c.suggested_date or 'unknown'})")
    if exhibits:
        lines.append("EVIDENCE BINDER:")
        for ex in exhibits[:25]:
            lines.append(f"  - EX-{ex.locker_no:02d}: {ex.label or ex.filename} (claims={ex.linked_claim_ids or []}, note={ex.proof_note or ''})")
    if clocks_rows:
        lines.append("COMPUTED CLOCKS: " + "; ".join(f"{c.label}: {c.due_date}" for c in clocks_rows if c.due_date))

    safe, _ = mask_pii("\n".join(lines))
    return safe[:9500]


def generate_text(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 500,
    temperature: float = 0.25,
    timeout: float = 25.0,
) -> tuple[str, str]:
    """Call the unified Gemini model and return (text, model_name), or ('', '') on failure."""
    key = api_key()
    if not key:
        return "", ""
    model = active_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens},
    }
    try:
        r = httpx.post(url, params={"key": key}, json=payload, timeout=timeout)
        if r.status_code == 200:
            data = r.json()
            parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
            txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if txt:
                return txt, model
    except Exception:
        pass
    return "", ""


def generate_json(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 1200,
    temperature: float = 0.0,
    timeout: float = 24.0,
) -> tuple[dict | None, str]:
    """Call the unified Gemini model in JSON mode and return (parsed_dict, model_name)."""
    key = api_key()
    if not key:
        return None, ""
    model = active_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "topP": 1.0,
            "seed": 42,
            "maxOutputTokens": max_tokens,
            "responseMimeType": "application/json",
        },
    }
    try:
        r = httpx.post(url, params={"key": key}, json=payload, timeout=timeout)
        if r.status_code != 200:
            return None, ""
        data = r.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        raw = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        if not raw:
            return None, ""
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed, model
    except Exception:
        pass
    return None, ""


_SIX_BUCKET_SYSTEM = (
    "You are CourtForge's Texas factual extraction engine (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
    "From the user's TRCP 21c-redacted text, extract ONLY verifiable factual statements and neutral side-by-side record conflicts. "
    "RULES: "
    "(1) Never give legal advice, verdicts, or legal labels like 'perjury', 'fraud', 'malice', or 'liable'. "
    "(2) 'statements': direct quotes or specific written/spoken assertions attributed to a named speaker (speaker, quote, occurred_on YYYY-MM-DD or null, source_type: sms|email|letter|doc|verbal). "
    "(3) 'conflicts': purely factual side-by-side discrepancies where Record A says one thing and Record B says/shows another (topic, record_a, record_b). "
    "(4) Return valid JSON only: {\"statements\": [...], \"conflicts\": [...]}."
)


def extract_statements_and_conflicts(raw_text: str) -> dict:
    """Extract verbatim statements (STMT) and neutral side-by-side conflicts (CONF) via unified Gemini, with offline fallback."""
    safe, _ = mask_pii(raw_text or "")
    clean = safe.strip()
    if len(clean) < 12:
        return {"statements": [], "conflicts": [], "provider": "none"}

    if api_key():
        parsed, _m = generate_json(
            _SIX_BUCKET_SYSTEM,
            f"USER TEXT (TRCP 21c REDACTED):\n{clean[:6000]}\n\nReturn JSON with 'statements' (max 6) and 'conflicts' (max 5).",
            max_tokens=1100,
            temperature=0.0,
            timeout=22.0,
        )
        if isinstance(parsed, dict):
            stmts = [s for s in (parsed.get("statements") or []) if isinstance(s, dict) and str(s.get("quote") or "").strip()]
            confs = [
                c
                for c in (parsed.get("conflicts") or [])
                if isinstance(c, dict) and str(c.get("record_a") or "").strip() and str(c.get("record_b") or "").strip()
            ]
            return {"statements": stmts[:6], "conflicts": confs[:5], "provider": "google_gemini"}

    # Deterministic offline fallback: extract quoted text as STMT and contrasting 'but later / contradicted' clauses as CONF
    stmts_off: list[dict] = []
    for m in re.finditer(r'["“]([^"”]{8,220})["”]', clean):
        quote = m.group(1).strip()
        prefix = clean[max(0, m.start() - 60):m.start()]
        sp = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,2})\s+(?:said|wrote|stated|emailed|texted|claimed|admitted)\b", prefix)
        stmts_off.append({
            "speaker": sp.group(1) if sp else "Party / Witness",
            "quote": quote,
            "occurred_on": None,
            "source_type": "email" if "email" in prefix.lower() else ("sms" if "text" in prefix.lower() else "doc"),
        })
    confs_off: list[dict] = []
    cm = re.search(
        r"([^.\n]{12,180}?)\b(?:but later|however|yet later|contradicted by|then claimed)\b([^.\n]{12,180})",
        clean,
        flags=re.I,
    )
    if cm:
        confs_off.append({
            "topic": "Side-by-side factual discrepancy",
            "record_a": cm.group(1).strip(" ,;:"),
            "record_b": cm.group(2).strip(" ,;:"),
        })
    return {"statements": stmts_off[:6], "conflicts": confs_off[:5], "provider": "offline"}
