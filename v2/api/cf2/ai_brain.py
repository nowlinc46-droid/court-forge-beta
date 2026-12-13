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
    temperature: float = 0.2,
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
