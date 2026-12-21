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
from cf2 import clocks, deadlines, registry
from cf2.models import Case, CaseClaim, CaseConflict, CaseStatement, Clock, Exhibit, Fact, Party


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
_RETIRED_MODEL_PREFIXES = ("gemini-1.5", "gemini-2.0", "gemini-2.5")


def active_model() -> str:
    m = (settings.gemini_model or DEFAULT_GEMINI_MODEL).strip()
    if not m or any(m.startswith(p) for p in _RETIRED_MODEL_PREFIXES):
        return DEFAULT_GEMINI_MODEL
    return m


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
    statements = db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all()
    conflicts = db.scalars(select(CaseConflict).where(CaseConflict.case_id == case.id)).all()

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
        ex_ocr_map = (case.m6_state or {}).get("exhibit_ocr") or {}
        lines.append("EVIDENCE BINDER:")
        for ex in exhibits[:25]:
            raw_ocr = getattr(ex, "ocr_text", "") or (ex_ocr_map.get(ex.id, "") if isinstance(ex_ocr_map, dict) else "")
            ocr_snip = str(raw_ocr or "").strip().replace("\n", " ")[:400]
            ocr_part = f" | ocr: {ocr_snip}" if ocr_snip else ""
            lines.append(
                f"  - EX-{ex.locker_no:02d}: {ex.label or ex.filename} "
                f"(claims={ex.linked_claim_ids or []}, note={ex.proof_note or ''}{ocr_part})"
            )
    if statements:
        lines.append("RECORD STATEMENTS:")
        for st_row in statements[:20]:
            status = "CONFIRMED" if getattr(st_row, "confirmed", False) else "PENDING"
            q_txt = getattr(st_row, "quote", "") or getattr(st_row, "text", "") or ""
            lines.append(f"  - [{status}] {getattr(st_row, 'speaker', '') or 'Unknown'}: {str(q_txt)[:300]}")
    if conflicts:
        lines.append("RECORD CONFLICTS:")
        for cf_row in conflicts[:15]:
            status = "CONFIRMED" if getattr(cf_row, "confirmed", False) else "PENDING"
            topic = getattr(cf_row, "topic", "") or getattr(cf_row, "field", "") or "Conflict"
            a_txt = getattr(cf_row, "side_a_text", "") or getattr(cf_row, "source_a", "") or ""
            b_txt = getattr(cf_row, "side_b_text", "") or getattr(cf_row, "source_b", "") or ""
            lines.append(f"  - [{status}] {topic}: {str(a_txt)[:160]} VS {str(b_txt)[:160]}")
    if (case.track or "civil").lower() == "municipal":
        mun = (case.m6_state or {}).get("municipal_meta") or {}
        if isinstance(mun, dict) and mun:
            lines.append(
                "MUNICIPAL TRAFFIC TICKET: "
                f"court={mun.get('court_name') or mun.get('court_city') or 'unset'}, "
                f"address={mun.get('court_address') or 'unset'}, "
                f"website={mun.get('court_website') or 'unset'}, "
                f"citation={mun.get('citation_number') or 'unset'}, "
                f"violation={mun.get('violation_desc') or 'unset'}, "
                f"warnings={mun.get('warnings_desc') or 'none'}, "
                f"subtrack={mun.get('subtrack') or 'moving'}, chosen_door={mun.get('chosen_door') or 'deferred'}, "
                f"appearance_date={mun.get('appearance_date') or 'unset'}"
            )
    if (case.track or "civil").lower() == "family":
        fmeta = dict(case.family_meta or {})
        lines.append(
            "TEXAS FAMILY & CUSTODY MATTER: "
            f"subtrack={case.family_subtrack or 'divorce'}, "
            f"agreed_mode={bool(fmeta.get('agreed_mode'))}, "
            f"has_children={bool(fmeta.get('has_children'))}, "
            f"minor_initials={fmeta.get('minor_initials') or []}, "
            f"residency_confirmed={bool(fmeta.get('residency_confirmed'))}, "
            f"family_violence_flag={bool(fmeta.get('family_violence_flag'))}, "
            f"qdro_or_real_estate={bool(fmeta.get('qdro_or_real_estate'))}, "
            f"missing_spouse={bool(fmeta.get('missing_spouse'))}, "
            f"net_monthly_resources={fmeta.get('net_monthly_resources') or 0}"
        )
    if (case.track or "civil").lower() == "criminal":
        crim = dict((case.m6_state or {}).get("criminal") or {})
        lines.append(
            "TEXAS CRIMINAL & RECORD-CLEARING MATTER (5th/6th Amend. Guardrails Active): "
            f"subtrack={crim.get('subtrack') or 'expunction'}, "
            f"offense_level={crim.get('offense_level') or 'class_a_b'}, "
            f"disposition={crim.get('disposition') or 'unset'}, "
            f"arrest_date={crim.get('arrest_date') or 'unset'}, "
            f"alr_notice_date={crim.get('alr_notice_date') or 'unset'}, "
            f"is_dwi={bool(crim.get('is_dwi'))}"
        )
    live_deadlines = deadlines.compute_all_deadlines(db, case)
    clock_strs: list[str] = []
    seen_c: set[str] = set()
    for d in live_deadlines:
        entry = f"{d.get('label') or d.get('kind')}: {d.get('due_date')} ({d.get('rule_cite') or 'TRCP'})"
        if entry not in seen_c:
            seen_c.add(entry)
            clock_strs.append(entry)
    for c in clocks_rows:
        if c.due_date:
            entry = f"{c.label}: {c.due_date} ({c.rule_cite or 'TRCP'})"
            if entry not in seen_c:
                seen_c.add(entry)
                clock_strs.append(entry)
    if clock_strs:
        lines.append("COMPUTED CLOCKS: " + "; ".join(clock_strs))

    safe, _ = mask_pii("\n".join(lines))
    return safe[:24000]


def generate_text(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 8192,
    temperature: float = 0.5,
    timeout: float = 45.0,
    history: list[dict[str, str]] | None = None,
    model_override: str | None = None,
    enable_search: bool = False,
) -> tuple[str, str]:
    """Call the unified Gemini model (with automatic fallback from Pro to Flash) and return (text, model_name)."""
    key = api_key()
    if not key:
        return "", ""
    default_m = active_model()
    requested_m = (model_override or "").strip() or default_m
    if any(requested_m.startswith(p) for p in _RETIRED_MODEL_PREFIXES):
        requested_m = default_m
    candidates: list[str] = []
    for cand in (requested_m, default_m, DEFAULT_GEMINI_MODEL):
        if cand and cand not in candidates:
            candidates.append(cand)

    contents: list[dict] = []
    for turn in (history or [])[-24:]:
        role = "model" if turn.get("role") == "model" else "user"
        txt = (turn.get("text") or "").strip()
        if txt:
            contents.append({"role": role, "parts": [{"text": txt[:4000]}]})
    contents.append({"role": "user", "parts": [{"text": user_prompt}]})

    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        gen_cfg: dict = {"temperature": temperature, "maxOutputTokens": max_tokens}
        if "2.5-pro" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 1024}
        elif "2.5" in model:
            gen_cfg["thinkingConfig"] = {"thinkingBudget": 512}
        base_payload: dict = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": gen_cfg,
            "safetySettings": [
                {"category": "HARM_CATEGORY_HARASSMENT", "threshold": "BLOCK_ONLY_HIGH"},
                {"category": "HARM_CATEGORY_HATE_SPEECH", "threshold": "BLOCK_ONLY_HIGH"},
                {"category": "HARM_CATEGORY_SEXUALLY_EXPLICIT", "threshold": "BLOCK_ONLY_HIGH"},
                {"category": "HARM_CATEGORY_DANGEROUS_CONTENT", "threshold": "BLOCK_ONLY_HIGH"},
            ],
        }
        attempts = [{**base_payload, "tools": [{"google_search": {}}]}, base_payload] if enable_search else [base_payload]
        for payload in attempts:
            try:
                r = httpx.post(url, params={"key": key}, json=payload, timeout=timeout)
                if r.status_code == 200:
                    data = r.json()
                    parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                    txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                    if txt:
                        return txt, model
            except Exception:
                continue
    return "", ""


def generate_json(
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 1200,
    temperature: float = 0.0,
    timeout: float = 24.0,
    response_schema: dict | None = None,
) -> tuple[dict | None, str]:
    """Call the unified Gemini model in strict JSON mode (optional native responseSchema) and return (parsed_dict, model_name)."""
    key = api_key()
    if not key:
        return None, ""
    default_m = active_model()
    candidates = [default_m] if default_m == DEFAULT_GEMINI_MODEL else [default_m, DEFAULT_GEMINI_MODEL]
    base_gen: dict = {
        "temperature": temperature,
        "topP": 1.0,
        "seed": 42,
        "maxOutputTokens": max_tokens,
        "responseMimeType": "application/json",
    }
    schema_gen = {**base_gen, "responseSchema": response_schema} if response_schema else base_gen
    gen_attempts = [schema_gen, base_gen] if response_schema else [base_gen]
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for gen_cfg in gen_attempts:
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": gen_cfg,
            }
            try:
                r = httpx.post(url, params={"key": key}, json=payload, timeout=timeout)
                if r.status_code != 200:
                    continue
                data = r.json()
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                raw = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                if not raw:
                    continue
                if raw.startswith("```"):
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, model
            except Exception:
                continue
    return None, ""


def generate_multimodal_json(
    system_prompt: str,
    user_prompt: str,
    media_parts: list[dict],
    *,
    max_tokens: int = 2048,
    temperature: float = 0.0,
    timeout: float = 35.0,
    response_schema: dict | None = None,
) -> tuple[dict | None, str]:
    """Call unified Gemini Flash multimodal (images/screenshots) in strict JSON mode with optional native responseSchema."""
    key = api_key()
    if not key or not media_parts:
        return None, ""
    default_m = active_model()
    candidates = [default_m] if default_m == DEFAULT_GEMINI_MODEL else [default_m, DEFAULT_GEMINI_MODEL]
    user_parts: list[dict] = [{"text": user_prompt}]
    for mp in media_parts[:10]:
        b64 = mp.get("data") or ""
        mime = mp.get("mimeType") or "image/png"
        if b64:
            user_parts.append({"inlineData": {"mimeType": mime, "data": b64}})
    base_gen: dict = {
        "temperature": temperature,
        "topP": 1.0,
        "seed": 42,
        "maxOutputTokens": max_tokens,
        "responseMimeType": "application/json",
    }
    schema_gen = {**base_gen, "responseSchema": response_schema} if response_schema else base_gen
    gen_attempts = [schema_gen, base_gen] if response_schema else [base_gen]
    for model in candidates:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        for gen_cfg in gen_attempts:
            payload = {
                "systemInstruction": {"parts": [{"text": system_prompt}]},
                "contents": [{"role": "user", "parts": user_parts}],
                "generationConfig": gen_cfg,
            }
            try:
                r = httpx.post(url, params={"key": key}, json=payload, timeout=timeout)
                if r.status_code != 200:
                    continue
                data = r.json()
                parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
                raw = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                if not raw:
                    continue
                if raw.startswith("```"):
                    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
                parsed = json.loads(raw)
                if isinstance(parsed, dict):
                    return parsed, model
            except Exception:
                continue
    return None, ""


_SIX_BUCKET_SCHEMA: dict = {
    "type": "OBJECT",
    "properties": {
        "statements": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "speaker": {"type": "STRING"},
                    "quote": {"type": "STRING"},
                    "occurred_on": {"type": "STRING"},
                    "source_type": {"type": "STRING"},
                },
                "required": ["speaker", "quote"],
            },
        },
        "conflicts": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "topic": {"type": "STRING"},
                    "record_a": {"type": "STRING"},
                    "record_b": {"type": "STRING"},
                },
                "required": ["topic", "record_a", "record_b"],
            },
        },
    },
    "required": ["statements", "conflicts"],
}


def next_clerical_intake_question(db: Session, case: Case) -> dict:
    """Deterministic Smart Gap-Filling Follow-Up ('Teach It You'): returns the single highest-priority missing clerical fact."""
    trk = (case.track or "civil").lower()
    role = (case.role or "plaintiff").lower()
    from cf2.models import MoneyItem
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id)).all())
    money_items = list(db.scalars(select(MoneyItem).where(MoneyItem.case_id == case.id)).all())
    has_opp = any(p.name and not p.is_user for p in parties)
    has_dated_fact = any(f.occurred_on is not None for f in facts)
    has_money = any(f.kind == "money" and (f.amount or 0) > 0 for f in facts) or any((m.amount or 0) > 0 for m in money_items)

    if trk == "eviction":
        ev = dict((case.m6_state or {}).get("eviction") or {})
        if not has_opp:
            who = "Tenant / Occupant" if role != "defendant" else "Landlord / Property Manager"
            return {
                "done": False,
                "field": "opposing_party",
                "question": f"Who is the {who} named on the lease or notice?",
                "hint": "Speak or type their full name (or company name) so CourtForge can stage a PENDING party card.",
                "rule": "TRCP 510.3",
                "quick_prompts": [f"The {who.lower()} is ", "We have a written lease at "],
            }
        if not ev.get("notice_date") and not has_dated_fact:
            return {
                "done": False,
                "field": "notice_date",
                "question": "What date was the Notice to Vacate (or Pay or Vacate) posted or delivered, and how was it delivered?",
                "hint": "Under Tex. Prop. Code § 24.005, the exact delivery date and method control when filing is legally allowed.",
                "rule": "Tex. Prop. Code § 24.005",
                "quick_prompts": ["Notice was taped inside the front door on ", "Notice was sent by certified mail on "],
            }
        if not has_money and role != "defendant":
            return {
                "done": False,
                "field": "unpaid_rent",
                "question": "What is the monthly rent and total unpaid rent balance (excluding late fees)?",
                "hint": "Under TRCP 510.3(a), Justice Court eviction petitions may join unpaid rent up to $20,000.",
                "rule": "TRCP 510.3(a)",
                "quick_prompts": ["Monthly rent is $", "Unpaid rent balance is $"],
            }
        return {"done": True, "field": "", "question": "", "hint": "Core Housing & Eviction intake fields are captured.", "rule": "TRCP 510", "quick_prompts": []}

    if trk == "family":
        fmeta = dict(case.family_meta or {})
        if not has_opp:
            return {
                "done": False,
                "field": "opposing_party",
                "question": "What is the other spouse's or co-parent's full legal name (and county of residence)?",
                "hint": "Never enter minor children's full names — use initials only (e.g., A.B.) under TRCP 21c.",
                "rule": "TRCP 21c · Tex. Fam. Code § 6.402",
                "quick_prompts": ["My spouse is ", "We live in Texas county: "],
            }
        if not has_dated_fact:
            return {
                "done": False,
                "field": "marriage_or_separation_date",
                "question": "When did the marriage (or separation) occur, and how long have you lived in Texas and this county?",
                "hint": "Texas divorce requires 6 months in Texas and 90 days in the filing county (Tex. Fam. Code § 6.301).",
                "rule": "Tex. Fam. Code § 6.301",
                "quick_prompts": ["We married on ", "I have lived in Texas over 6 months and in this county over 90 days."],
            }
        if fmeta.get("has_children") and not (fmeta.get("minor_initials") or []):
            return {
                "done": False,
                "field": "minor_initials",
                "question": "What are the minor children's initials only (e.g., W.S., J.S.) and ages?",
                "hint": "TRCP 21c prohibits full minor names or dates of birth in public court filings.",
                "rule": "TRCP 21c",
                "quick_prompts": ["Children initials: "],
            }
        return {"done": True, "field": "", "question": "", "hint": "Core Texas Family intake fields are captured.", "rule": "Tex. Fam. Code", "quick_prompts": []}

    # Civil & Small Claims (default)
    if not has_opp:
        who = "person or company you are suing" if role != "defendant" else "Plaintiff who sued you"
        return {
            "done": False,
            "field": "opposing_party",
            "question": f"Who is the {who} (full name or exact business / LLC name)?",
            "hint": "Speak or drop a contract, invoice, or served petition — everything lands as PENDING for your ✓ Accept.",
            "rule": "TRCP 79 / TRCP 502.2",
            "quick_prompts": ["I am suing ", "I was served by "],
        }
    if role == "defendant" and not case.served_on:
        return {
            "done": False,
            "field": "served_on",
            "question": "What exact date were you served with the lawsuit papers?",
            "hint": "Your Texas Answer deadline (14 days in JP · Monday at 10 AM after 20 days in County/District) runs from the exact service date.",
            "rule": "TRCP 99(b) / TRCP 502.5",
            "quick_prompts": ["I was served on "],
        }
    if not has_dated_fact:
        return {
            "done": False,
            "field": "incident_date",
            "question": "What date did the breach, damage, or main incident happen?",
            "hint": "This anchors your Texas statutory limitations clock (2 years for torts, 4 years for written contracts under CPRC Ch. 16).",
            "rule": "Tex. Civ. Prac. & Rem. Code Ch. 16",
            "quick_prompts": ["The breach happened on ", "The incident occurred on "],
        }
    if role != "defendant" and not has_money:
        return {
            "done": False,
            "field": "claimed_damages",
            "question": "What dollar amount of out-of-pocket loss or unpaid balance are you seeking?",
            "hint": "Determines your Texas court tier (≤$20,000 Justice Court · $20,001–$250,000 County Court · >$250,000 District Court).",
            "rule": "TRCP 47(c)",
            "quick_prompts": ["My out-of-pocket repair/loss is $", "They still owe me $"],
        }
    return {"done": True, "field": "", "question": "", "hint": "Core Civil & Small Claims intake fields are captured.", "rule": "TRCP 47", "quick_prompts": []}


_SIX_BUCKET_SYSTEM = (
    "You are CourtForge's Texas factual extraction engine (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
    "From the user's TRCP 21c-redacted text, extract ONLY verifiable factual statements and neutral side-by-side record conflicts. "
    "RULES: "
    "(1) Never give legal advice, verdicts, or legal labels like 'perjury', 'fraud', 'malice', or 'liable'. "
    "(2) 'statements': direct quotes or specific written/spoken assertions attributed to a named speaker (speaker, quote, occurred_on YYYY-MM-DD or null, source_type: sms|email|letter|doc|verbal). "
    "NEVER drop, invert, or reverse negations (e.g. 'denies', 'did not', 'never', 'no partnership was formed', 'conditions precedent were not met'). Preserve the exact denial or negation verb verbatim. "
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
            response_schema=_SIX_BUCKET_SCHEMA,
        )
        if isinstance(parsed, dict):
            clean_low = re.sub(r"\s+", " ", clean.lower())
            clean_words = set(re.findall(r"[a-z0-9]{3,}", clean_low))

            def _grounded_text(snippet: str) -> bool:
                s = re.sub(r"\s+", " ", (snippet or "").strip().lower())
                if not s:
                    return False
                if s in clean_low:
                    return True
                words = [w for w in re.findall(r"[a-z0-9]{4,}", s)]
                if not words:
                    return False
                hits = sum(1 for w in words if w in clean_words)
                return (hits / len(words)) >= 0.6

            def _grounded_speaker(speaker: str) -> bool:
                sp = (speaker or "").strip()
                if not sp or sp.lower() in ("user", "party / witness", "party", "witness", "plaintiff", "defendant", "unknown"):
                    return True
                toks = [w for w in re.findall(r"[a-z0-9]{3,}", sp.lower()) if w not in ("the", "and", "inc", "llc", "corp")]
                return not toks or any(t in clean_words for t in toks)

            stmts = [
                s
                for s in (parsed.get("statements") or [])
                if isinstance(s, dict)
                and _grounded_text(str(s.get("quote") or ""))
                and _grounded_speaker(str(s.get("speaker") or ""))
            ]
            confs = [
                c
                for c in (parsed.get("conflicts") or [])
                if isinstance(c, dict)
                and _grounded_text(str(c.get("record_a") or ""))
                and _grounded_text(str(c.get("record_b") or ""))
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
