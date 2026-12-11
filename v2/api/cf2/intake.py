"""Station 2: turn the user's spoken story (or served papers) into tap-to-confirm cards.

Parsing is delegated to the legacy Gemini free-rein parser, which redacts PII
(TRCP 21c) before anything leaves the server and filters legal-advice phrasing.
Nothing is trusted until the user taps confirm.
"""
from __future__ import annotations

import re
from datetime import date

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.services.efile_preflight import redact_sensitive_text
from app.services.llm_extractor import run_clerical_intake_debrief
from cf2.models import Case, Fact, Party

OPPOSITE = {"plaintiff": "defendant", "defendant": "plaintiff"}


def _iso(v: str | None) -> date | None:
    try:
        return date.fromisoformat((v or "")[:10])
    except ValueError:
        return None


def _clip(s: str, n: int = 240) -> str:
    s = re.sub(r"\s+", " ", s or "").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def _upsert_party(db: Session, case: Case, side: str, name: str, is_user: bool, source: str) -> None:
    name = _clip(name, 200)
    if not name:
        return
    existing = db.scalars(select(Party).where(Party.case_id == case.id, Party.side == side)).all()
    if side in ("plaintiff", "defendant"):
        row = next((p for p in existing if p.is_user == is_user), None)
        if row and row.confirmed:
            return  # never overwrite what the user already confirmed
        if row:
            row.name, row.source = name, source
            return
    elif any(p.name.lower() == name.lower() for p in existing):
        return
    db.add(Party(case_id=case.id, side=side, name=name, is_user=is_user, source=source))


def ingest_story(db: Session, case: Case, text: str, source: str = "voice") -> dict:
    result = run_clerical_intake_debrief(text, user_role_hint=case.role)
    if result.get("status") != "ok":
        return {"status": result.get("status", "error"), "provider": result.get("provider", "none"), "added": 0}
    d = result["data"] or {}

    # Re-running replaces only the unconfirmed suggestions from earlier runs.
    db.execute(delete(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(False)))
    db.execute(delete(Party).where(Party.case_id == case.id, Party.confirmed.is_(False), Party.side == "witness"))

    role = case.role or "plaintiff"
    _upsert_party(db, case, role, d.get("user_name", ""), True, source)
    _upsert_party(db, case, OPPOSITE[role], d.get("other_party_name", ""), False, source)
    for w in d.get("witnesses") or []:
        name = w.get("name") if isinstance(w, dict) else str(w)
        _upsert_party(db, case, "witness", name or "", False, source)

    added = 0
    for ev in d.get("timeline_events") or []:
        db.add(Fact(case_id=case.id, kind="event", text=_clip(ev.get("title") or ev.get("exact_quote", "")),
                    quote=_clip(ev.get("exact_quote", ""), 500), occurred_on=_iso(ev.get("date_iso")), source=source))
        added += 1
    for m in d.get("money_amounts") or []:
        db.add(Fact(case_id=case.id, kind="money", text=_clip(m.get("description", "")), quote=_clip(m.get("exact_quote", ""), 500),
                    amount=m.get("amount_usd"), money_role=m.get("entry_type", ""), source=source))
        added += 1
    for e in d.get("evidence_mentions") or []:
        label = e.get("label") if isinstance(e, dict) else str(e)
        if label:
            db.add(Fact(case_id=case.id, kind="evidence", text=_clip(label), source=source))
            added += 1

    if d.get("court_name") and not case.court_name:
        case.court_name = _clip(d["court_name"], 160)
    if d.get("county_or_city") and not case.county:
        case.county = _clip(d["county_or_city"], 64)
    if d.get("case_number") and not case.cause_number:
        case.cause_number = _clip(d["case_number"], 64)
    served = _iso(d.get("date_served_iso"))
    if served:
        case.served_on_suggested = served
    case.story_runs = (case.story_runs or 0) + 1

    return {
        "status": "ok",
        "provider": "gemini" if result.get("provider") == "google_gemini" else "offline",
        "pii_masked": result.get("pii_masked_before_send", 0),
        "added": added,
        "missing_questions": d.get("missing_basic_questions") or [],
    }


# ---------- spoken contact info normalizers (TRCP 57)
_DIGITS = {"zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
           "six": "6", "seven": "7", "eight": "8", "nine": "9"}


def normalize_phone(spoken: str) -> str:
    words = re.findall(r"[a-z]+|\d", (spoken or "").lower())
    digits = "".join(_DIGITS.get(w, w if w.isdigit() else "") for w in words)
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    if len(digits) != 10:
        return ""
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def normalize_email(spoken: str) -> str:
    s = (spoken or "").strip().lower()
    s = re.sub(r"\s+at\s+", "@", s)
    s = re.sub(r"\s+dot\s+", ".", s)
    s = re.sub(r"\s+(underscore)\s+", "_", s)
    s = re.sub(r"\s+(dash|hyphen)\s+", "-", s)
    s = s.replace(" ", "")
    return s if re.fullmatch(r"[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}", s) else ""


def normalize_address(spoken: str) -> str:
    s = re.sub(r"\s+", " ", (spoken or "")).strip(" .,")
    return s.title() if len(s) >= 8 and re.search(r"\d", s) else ""


def safe_name(spoken: str) -> str:
    cleaned, _ = redact_sensitive_text((spoken or "").strip())
    return _clip(re.sub(r"[^A-Za-z0-9 .,'&\-]", "", cleaned), 200)
