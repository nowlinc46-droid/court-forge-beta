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
from cf2 import ai_brain, s03_analyzer
from cf2.models import Case, CaseClaim, CaseConflict, CaseStatement, Fact, MoneyItem, Party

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


def _classify_fact_type(kind: str, text: str, money_role: str = "") -> str:
    low = (text or "").lower()
    if money_role == "offer" or any(k in low for k in ("settlement offer", "offered to settle", "compromise offer", "offered $")):
        return "offer"
    if any(k in low for k in ("pre-suit notice", "demand letter", "60-day notice", "dtpa notice", "30-day demand", "certified notice")):
        return "notice"
    if any(k in low for k in ("filed petition", "original petition", "original answer", "served with citation", "citation served")):
        return "filing"
    return "fact"


def ingest_story(db: Session, case: Case, text: str, source: str = "voice") -> dict:
    # Persist TRCP 21c-redacted raw intake narrative (capped at 12,000 chars) inside case.m6_state
    # so Station 3's claim optimizer sees full context and DELETE /cases/{id} wipes it automatically.
    clean_raw, _ = redact_sensitive_text(text or "")
    clean_raw = clean_raw.strip()
    if clean_raw:
        m6 = dict(case.m6_state or {})
        prev = str(m6.get("raw_intake_log") or "").strip()
        if clean_raw not in prev:
            combined = f"{prev}\n\n[{source.upper()}] {clean_raw}".strip() if prev else f"[{source.upper()}] {clean_raw}"
            m6["raw_intake_log"] = combined[-12000:]
            case.m6_state = m6

    result = run_clerical_intake_debrief(text, user_role_hint=case.role)
    if result.get("status") != "ok":
        return {"status": result.get("status", "error"), "provider": result.get("provider", "none"), "added": 0}
    d = result["data"] or {}

    # Re-running replaces only the unconfirmed suggestions from earlier runs.
    db.execute(delete(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(False)))
    db.execute(delete(MoneyItem).where(MoneyItem.case_id == case.id, MoneyItem.confirmed.is_(False)))
    db.execute(delete(Party).where(Party.case_id == case.id, Party.confirmed.is_(False), Party.side == "witness"))

    role = case.role or "plaintiff"
    people_added = 0
    if d.get("user_name"):
        _upsert_party(db, case, role, d.get("user_name", ""), True, source)
        people_added += 1
    if d.get("other_party_name"):
        _upsert_party(db, case, OPPOSITE[role], d.get("other_party_name", ""), False, source)
        people_added += 1
    for w in d.get("witnesses") or []:
        name = w.get("name") if isinstance(w, dict) else str(w)
        if name:
            _upsert_party(db, case, "witness", name, False, source)
            people_added += 1

    added = 0
    for ev in d.get("timeline_events") or []:
        txt = _clip(ev.get("title") or ev.get("exact_quote", ""))
        db.add(
            Fact(
                case_id=case.id,
                kind="event",
                fact_type=_classify_fact_type("event", txt),
                text=txt,
                quote=_clip(ev.get("exact_quote", ""), 500),
                occurred_on=_iso(ev.get("date_iso")),
                source=source,
            )
        )
        added += 1
    _SUMMARY_TOTAL_RE = re.compile(
        r"\b(?:total(?:ing|s|ed)?|in\s+total|grand\s+total|combined\s+total|combined|altogether|sum\s+of|all\s+told|overall\s+total)\b",
        re.I,
    )
    _QUOTE_RE = re.compile(
        r"\b(?:quote(?:d)?|estimat(?:e|ed)|bid|contract\s+price|original\s+price|initial\s+price|apprais(?:al|ed))\b",
        re.I,
    )
    _PAID_RE = re.compile(
        r"\b(?:already\s+paid|paid\s+(?:him|her|them|the|a)?|payment\s+made|partial\s+refund|refunded|credited|reimbursed)\b",
        re.I,
    )
    _RECOVERY_RE = re.compile(
        r"\b(?:unrefunded|never\s+returned|kept\s+my|overcharg|seeking|owes?\s+me|damages?|out[- ]of[- ]pocket|loss|cost\s+to\s+fix|repair\s+cost|replacement)\b",
        re.I,
    )
    _COUNTERCLAIM_RE = re.compile(
        r"\b(?:counterclaim|counter-claim|suing\s+(?:him|her|them)\s+back|seeking\s+in\s+my\s+counterclaim)\b",
        re.I,
    )
    for m in d.get("money_amounts") or []:
        raw_role = (m.get("entry_type", "") or "").strip().lower()
        desc = _clip(m.get("description", ""))
        quote = _clip(m.get("exact_quote", ""), 500)
        amt = m.get("amount_usd")
        ftype = _classify_fact_type("money", desc, raw_role)
        blob = f"{desc} {quote}"

        # Normalize strictly into canonical types (flipped for Defendant: plaintiff_claim = context, counterclaim_damages only if asserted)
        if ftype == "offer" or raw_role == "offer":
            m_role = "offer"
            ftype = "offer"
        elif raw_role in {"total", "summary_total", "grand_total", "subtotal", "derived_total"} or _SUMMARY_TOTAL_RE.search(desc):
            m_role = "total"
        elif raw_role == "quote" or (_QUOTE_RE.search(desc) and not _RECOVERY_RE.search(desc)):
            m_role = "quote"
        elif raw_role in {"paid", "payment_credit"} or (_PAID_RE.search(blob) and not _RECOVERY_RE.search(blob)):
            m_role = "paid"
        elif role == "defendant":
            if raw_role == "counterclaim_damages" or _COUNTERCLAIM_RE.search(blob):
                m_role = "counterclaim_damages"
            else:
                m_role = "plaintiff_claim"
        else:
            m_role = "damages"

        db.add(
            Fact(
                case_id=case.id,
                kind="money",
                fact_type=ftype,
                text=desc,
                quote=quote,
                amount=amt,
                money_role=m_role,
                source=source,
            )
        )
        if isinstance(amt, (int, float)) and amt > 0:
            db.add(
                MoneyItem(
                    case_id=case.id,
                    money_type=m_role,
                    amount=float(amt),
                    description=desc,
                    confirmed=False,
                )
            )
        added += 1
    for e in d.get("evidence_mentions") or []:
        label = e.get("label") if isinstance(e, dict) else str(e)
        if label:
            db.add(Fact(case_id=case.id, kind="evidence", fact_type="fact", text=_clip(label), source=source))
            added += 1

    if d.get("court_name") and not case.court_name:
        case.court_name = _clip(d["court_name"], 160)
    # Auto-detect explicit court tier & Precinct from court_name or raw text
    court_blob = f"{case.court_name or ''} {text or ''}".lower()
    if any(k in court_blob for k in ("justice court", "justice of the peace", "jp court", "small claims", "precinct")):
        case.court_tier = "jp"
    elif any(k in court_blob for k in ("district court", "judicial district")):
        case.court_tier = "district"
    elif any(k in court_blob for k in ("county court at law", "county civil court")):
        case.court_tier = "county"
    pm = re.search(r"\b(?:precinct|pct\.?)\s*(?:no\.?|#)?\s*(\d{1,2}(?:\s*,?\s*place\s*\d{1,2})?)\b", text or "", flags=re.I)
    if pm:
        pct_label = f"Precinct {pm.group(1).strip()}"
        if pct_label.lower() not in (case.court_name or "").lower():
            base_court = (case.court_name or "Justice Court").strip()
            case.court_name = _clip(f"{base_court}, {pct_label}", 160)

    # Capture Registered Agent / Service Agent directly into opposing Party.service_agent
    am = re.search(
        r"(?i:\b(?:registered\s+agent|service\s+agent|agent\s+for\s+service)\b)\s*(?i:is\b|:)?\s*([A-Z][A-Za-z0-9.,'&\-\s]{2,70}?)(?=[.;,\n]|\s+(?i:at|in|located|who|for)\b|$)",
        text or "",
    )
    if am:
        agent_name = _clip(am.group(1).strip(" ,.;:"), 160)
        if agent_name:
            db.flush()
            opp_side = OPPOSITE.get(case.role or "plaintiff", "defendant")
            opp = db.scalars(select(Party).where(Party.case_id == case.id, Party.side == opp_side)).first()
            if opp and not opp.service_agent:
                opp.service_agent = agent_name
    if d.get("county_or_city") and not case.county:
        case.county = _clip(d["county_or_city"], 64)
    if d.get("case_number") and not case.cause_number:
        case.cause_number = _clip(d["case_number"], 64)
    # Also scan raw text for a Cause Number pattern if extractor missed it
    if not case.cause_number:
        cm = re.search(r"(?:cause|case)\s*(?:no\.?|number|#)\s*[:.]?\s*([A-Z0-9]{1,6}[-/][A-Z0-9\-/]{3,24})", text, flags=re.I)
        if cm:
            case.cause_number = _clip(cm.group(1), 64)

    served = _iso(d.get("date_served_iso"))
    if served:
        case.served_on_suggested = served

    # Auto-detect Already-Filed / Served / Answered posture from dropped papers or raw story
    low_text = (text or "").lower()
    has_answer = any(k in low_text for k in ("defendant's original answer", "defendants original answer", "general denial", "affirmative defenses", "opposing answer", "filed an answer", "answer was filed"))
    has_filed = bool(case.cause_number) or any(k in low_text for k in ("already filed", "file-stamped", "file stamped", "petition was filed", "filed suit on", "cause no."))
    has_served = bool(served) or any(k in low_text for k in ("served with citation", "return of service", "was served on"))

    unlocked = list(case.unlocked or ["S01", "S02"])
    def _ensure_unlocked(ids: list[str]) -> None:
        for sid in ids:
            if sid not in unlocked:
                unlocked.append(sid)

    if has_answer:
        case.posture = "answered"
        _ensure_unlocked(["S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10", "S11"])
    elif has_served and (case.posture or "pre_suit") == "pre_suit":
        case.posture = "served"
        _ensure_unlocked(["S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09", "S10"])
    elif has_filed and (case.posture or "pre_suit") == "pre_suit":
        case.posture = "filed"
        _ensure_unlocked(["S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09"])
    case.unlocked = unlocked

    case.story_runs = (case.story_runs or 0) + 1
    db.flush()

    # Extract Bucket 3 (Verbatim Statements STMT-xx) & Bucket 4 (Neutral Side-by-Side Conflicts CONF-xx)
    existing_stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    existing_confs = list(db.scalars(select(CaseConflict).where(CaseConflict.case_id == case.id)).all())
    seen_quotes = {s.quote.strip().lower() for s in existing_stmts}
    seen_confs = {(c.record_a.strip().lower(), c.record_b.strip().lower()) for c in existing_confs}
    extracted_graph = ai_brain.extract_statements_and_conflicts(text)
    stmts_added = 0
    for item in extracted_graph.get("statements") or []:
        q = _clip(str(item.get("quote") or ""), 400)
        if not q or q.lower() in seen_quotes:
            continue
        seen_quotes.add(q.lower())
        stmts_added += 1
        db.add(
            CaseStatement(
                case_id=case.id,
                code=f"STMT-{len(existing_stmts) + stmts_added:02d}",
                speaker=_clip(str(item.get("speaker") or "Party"), 140),
                quote=q,
                occurred_on=_iso(item.get("occurred_on")),
                source_type=_clip(str(item.get("source_type") or "text"), 24),
                confirmed=False,
            )
        )
    confs_added = 0
    for item in extracted_graph.get("conflicts") or []:
        ra = _clip(str(item.get("record_a") or ""), 350)
        rb = _clip(str(item.get("record_b") or ""), 350)
        if not ra or not rb or (ra.lower(), rb.lower()) in seen_confs:
            continue
        seen_confs.add((ra.lower(), rb.lower()))
        confs_added += 1
        db.add(
            CaseConflict(
                case_id=case.id,
                code=f"CONF-{len(existing_confs) + confs_added:02d}",
                topic=_clip(str(item.get("topic") or "Factual Record Comparison"), 180),
                record_a=ra,
                record_b=rb,
                confirmed=False,
            )
        )
    db.flush()

    # Auto-map the S03 Texas Claims & Pre-Suit Notice Matrix (neutral 'undecided' options for user confirmation).
    analysis = s03_analyzer.analyze_s03_options(db, case)
    existing_claims = {c.family: c for c in db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all()}
    m6 = dict(case.m6_state or {})
    s03_state = dict(m6.get("s03_options") or {})
    claims_map = dict(s03_state.get("claims") or {})
    notices_map = dict(s03_state.get("notices") or {})
    for item in analysis.get("claim_options") or []:
        cid = item["id"]
        if cid not in claims_map:
            claims_map[cid] = {
                "id": cid,
                "reason": item.get("reason", ""),
                "suggested_date": item.get("suggested_date"),
                "decision": "undecided",
                "trigger_date": None,
                "source": item.get("source", analysis.get("provider", "offline")),
            }
        if cid not in existing_claims:
            db.add(
                CaseClaim(
                    case_id=case.id,
                    family=cid,
                    decision="undecided",
                    suggested_date=_iso(item.get("suggested_date")),
                    reason=_clip(item.get("reason", ""), 240),
                )
            )
    for item in analysis.get("notice_options") or []:
        nid = item["id"]
        if nid not in notices_map:
            notices_map[nid] = {
                "id": nid,
                "reason": item.get("reason", ""),
                "suggested_date": item.get("suggested_date"),
                "decision": "undecided",
                "status": "",
                "trigger_date": None,
                "source": item.get("source", analysis.get("provider", "offline")),
            }
    m6["s03_options"] = {
        "provider": analysis.get("provider", "offline"),
        "story_runs_analyzed": case.story_runs,
        "claims": claims_map,
        "notices": notices_map,
    }
    case.m6_state = m6

    return {
        "status": "ok",
        "provider": "gemini" if result.get("provider") == "google_gemini" else "offline",
        "pii_masked": result.get("pii_masked_before_send", 0),
        "added": people_added + added,
        "people_added": people_added,
        "facts_added": added,
        "claims_mapped": len(claims_map),
        "notices_mapped": len(notices_map),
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
