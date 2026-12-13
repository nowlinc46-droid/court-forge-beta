"""LLM-assisted Station 3 option surfacer (strictly non-UPL, Tex. Gov't Code § 81.101(c)).

Reads the user's TRCP 21c-redacted Station 2 story facts & dates and returns a neutral
list of Texas limitations and pre-suit notice options that MAY relate to the user's facts.
The system NEVER chooses for the user: every option starts as "undecided", and the user
explicitly taps "Applies" or "Does not apply". Only options marked "Applies" feed into
the deterministic calendar math in cf2/clocks.py.
"""
from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, clocks
from cf2.models import Case, Fact, Party

ANALYZER_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure educational option surfacer (Tex. Gov't Code § 81.101(c)). "
    "Given a self-represented user's Texas civil case facts, return a JSON object listing ONLY the Texas "
    "limitations claim families and statutory pre-suit notice rules that MAY be relevant to their facts, "
    "so the user can review each option and decide for themselves whether it applies. "
    "RULES: "
    "(1) Never give legal advice or say a rule definitely applies — phrase every reason neutrally "
    "(e.g., 'Your facts mention an unpaid invoice, so this 4-year rule may be relevant.'). "
    "(2) Only use IDs from the provided allowed lists. "
    "(3) If a fact contains an exact date (YYYY-MM-DD) relevant to that option, include it as suggested_date; otherwise null. "
    "(4) Return valid JSON only with keys: claim_options, notice_options, served_on_suggested."
)

_CLAIM_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "debt_contract": (
        "Your facts mention an agreement, invoice, loan, or unpaid balance — the 4-year contract/debt rule may be relevant.",
        ["contract", "agreement", "invoice", "unpaid", "owed", "owe", "debt", "loan", "breach", "promissory", "rent", "lease", "pay", "paid", "bill"],
    ),
    "dtpa": (
        "Your facts mention a consumer transaction, warranty, or misleading representation — the 2-year DTPA rule may be relevant.",
        ["deceptive", "dtpa", "misled", "misleading", "false", "warranty", "consumer", "repair", "dealer", "contractor", "scam", "represented"],
    ),
    "property_damage": (
        "Your facts mention physical damage to property or a vehicle — the 2-year property damage rule may be relevant.",
        ["damage", "damaged", "wreck", "crash", "flood", "leak", "roof", "vehicle", "car", "fence", "wall", "broken"],
    ),
    "personal_injury": (
        "Your facts mention bodily injury or medical treatment — the 2-year personal injury rule may be relevant.",
        ["injury", "injured", "hurt", "hospital", "medical", "doctor", "pain", "slip", "fall", "collision", "accident"],
    ),
    "fraud": (
        "Your facts mention misrepresentation or concealment — the 4-year fraud rule may be relevant.",
        ["fraud", "fraudulent", "lied", "forged", "forgery", "concealed", "deceived"],
    ),
    "deposit": (
        "Your facts mention a landlord or security deposit — the 4-year deposit rule may be relevant.",
        ["deposit", "security deposit", "landlord", "tenant", "move out", "moved out", "forwarding address"],
    ),
    "tortious_interference": (
        "Your facts mention a third party disrupting a contract or business relationship — the 2-year interference rule may be relevant.",
        ["interference", "interfered", "third party", "blocked", "induced breach", "poached"],
    ),
    "conversion": (
        "Your facts mention someone wrongfully keeping or taking property — the 2-year conversion rule may be relevant.",
        ["took", "stolen", "kept my", "refused to return", "conversion", "withheld", "seized", "towed"],
    ),
}

_NOTICE_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "dtpa_60": (
        "If you decide a DTPA claim applies, Texas law generally requires a 60-day written notice letter before filing.",
        ["deceptive", "dtpa", "misled", "warranty", "consumer", "repair", "dealer", "contractor"],
    ),
    "ch38_30": (
        "If your dispute involves a contract, services, or unpaid account, a 30-day written demand (Ch. 38) may be relevant.",
        ["contract", "agreement", "invoice", "unpaid", "owed", "debt", "services", "labor", "demand"],
    ),
    "insurance_60": (
        "Your facts mention an insurer or policy claim — the 60-day Texas Insurance Code notice rule may be relevant.",
        ["insurance", "insurer", "policy", "claim denied", "adjuster", "hail", "storm", "underpaid"],
    ),
    "rcla_60": (
        "Your facts mention home construction or remodeling defects — the 60-day RCLA contractor notice rule may be relevant.",
        ["contractor", "builder", "remodel", "foundation", "roof", "construction", "home repair"],
    ),
    "healthcare_60": (
        "Your facts mention a doctor, clinic, or hospital claim — the 60-day Chapter 74 health care notice rule may be relevant.",
        ["hospital", "doctor", "clinic", "surgery", "malpractice", "nurse", "medical provider"],
    ),
    "ttca_180": (
        "Your facts mention a city, county, school district, or state agency — the 6-month Texas Tort Claims Act notice rule may be relevant.",
        ["city of", "county", "school district", "txdot", "police", "government", "municipal", "state agency"],
    ),
    "deposit_30": (
        "Your facts mention a residential security deposit — the 30-day landlord return window after forwarding address may be relevant.",
        ["deposit", "security deposit", "landlord", "tenant", "forwarding address", "moved out"],
    ),
}


def _valid_past_iso(raw: object, today: date) -> str | None:
    if not isinstance(raw, str) or not raw.strip():
        return None
    m = re.match(r"^(\d{4}-\d{2}-\d{2})", raw.strip())
    if not m:
        return None
    try:
        d = date.fromisoformat(m.group(1))
    except ValueError:
        return None
    return d.isoformat() if d <= today else None


def _build_case_summary(db: Session, case: Case) -> tuple[str, list[Fact]]:
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(
        select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))
    ).all()
    if not facts:
        facts = db.scalars(select(Fact).where(Fact.case_id == case.id)).all()

    lines = [
        f"ROLE: {case.role or 'unknown'} | COURT_TIER: {case.court_tier or 'unknown'} | POSTURE: {case.posture or 'unknown'}",
        f"TODAY: {clocks.today_tx().isoformat()}",
    ]
    if parties:
        lines.append("PARTIES: " + "; ".join(f"{p.side}: {p.name}" for p in parties if p.name))
    for f in facts[:20]:
        parts = [f"[{f.kind}] {f.text[:200]}"]
        if f.occurred_on:
            parts.append(f"(date: {f.occurred_on.isoformat()})")
        if f.amount is not None:
            parts.append(f"(${f.amount:,.2f})")
        lines.append(" ".join(parts))

    safe_text, _ = ai_brain.mask_pii("\n".join(lines))
    return safe_text, list(facts)


def _offline_candidates(facts: list[Fact], today: date) -> tuple[list[dict], list[dict], str | None]:
    blob = " ".join(f"{f.text} {f.quote}" for f in facts).lower()
    dated = sorted([f.occurred_on for f in facts if f.occurred_on and f.occurred_on <= today])
    earliest = dated[0].isoformat() if dated else None
    notice_date = None
    for f in facts:
        if f.occurred_on and f.occurred_on <= today and any(w in f.text.lower() for w in ("notice", "demand", "letter", "forwarding")):
            notice_date = f.occurred_on.isoformat()
            break

    claims: list[dict] = []
    for cid, (reason, kws) in _CLAIM_KEYWORDS.items():
        if any(kw in blob for kw in kws):
            claims.append({"id": cid, "reason": reason, "suggested_date": earliest, "source": "offline"})
    if not claims and facts:
        claims.append({
            "id": "debt_contract",
            "reason": "General 4-year contract/debt limitations rule — review whether this fits your dispute.",
            "suggested_date": earliest,
            "source": "offline",
        })

    notices: list[dict] = []
    for nid, (reason, kws) in _NOTICE_KEYWORDS.items():
        if any(kw in blob for kw in kws):
            sdate = earliest if clocks.PRE_SUIT_NOTICES[nid]["mode"] == "deadline_after_incident" else notice_date
            notices.append({"id": nid, "reason": reason, "suggested_date": sdate, "source": "offline"})
    return claims[:5], notices[:4], None


def _call_gemini_options(summary: str) -> dict | None:
    claim_list = "\n".join(
        f"- {k}: {v['label']} ({v['years']} yrs, {v['cite']})" for k, v in clocks.CLAIM_FAMILIES.items()
    )
    notice_list = "\n".join(
        f"- {k}: {v['label']} ({v['wait_days']} days, {v['cite']})" for k, v in clocks.PRE_SUIT_NOTICES.items()
    )
    prompt = (
        f"ALLOWED CLAIM_OPTIONS IDs:\n{claim_list}\n\n"
        f"ALLOWED NOTICE_OPTIONS IDs:\n{notice_list}\n\n"
        f"USER CASE FACTS (TRCP 21c REDACTED):\n{summary}\n\n"
        "Return JSON:\n"
        "{\n"
        '  "claim_options": [{"id": "<allowed_claim_id>", "reason": "<1 neutral sentence>", "suggested_date": "YYYY-MM-DD or null"}],\n'
        '  "notice_options": [{"id": "<allowed_notice_id>", "reason": "<1 neutral sentence>", "suggested_date": "YYYY-MM-DD or null"}],\n'
        '  "served_on_suggested": "YYYY-MM-DD or null"\n'
        "}\n"
        "Include only options that plausibly relate to the facts (1 to 4 claims, 0 to 4 notices)."
    )
    parsed, _model = ai_brain.generate_json(
        ANALYZER_SYSTEM,
        prompt,
        max_tokens=1400,
        temperature=0.15,
        timeout=24.0,
    )
    return parsed


def analyze_s03_options(db: Session, case: Case) -> dict:
    """Return candidate claim & pre-suit notice options for the user to decide on."""
    today = clocks.today_tx()
    summary, facts = _build_case_summary(db, case)
    if not facts:
        return {"provider": "none", "claim_options": [], "notice_options": [], "served_on_suggested": None}

    provider = "offline"
    parsed = _call_gemini_options(summary) if ai_brain.api_key() else None

    claim_out: list[dict] = []
    notice_out: list[dict] = []
    served_suggested: str | None = None

    if isinstance(parsed, dict):
        provider = "google_gemini"
        seen_c: set[str] = set()
        for item in parsed.get("claim_options") or []:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("id") or "").strip()
            if cid in clocks.CLAIM_FAMILIES and cid not in seen_c:
                seen_c.add(cid)
                claim_out.append({
                    "id": cid,
                    "reason": str(item.get("reason") or "").strip()[:240]
                    or f"This {clocks.CLAIM_FAMILIES[cid]['years']}-year Texas limitations rule may relate to your facts.",
                    "suggested_date": _valid_past_iso(item.get("suggested_date"), today),
                    "source": "llm",
                })
        seen_n: set[str] = set()
        for item in parsed.get("notice_options") or []:
            if not isinstance(item, dict):
                continue
            nid = str(item.get("id") or "").strip()
            if nid in clocks.PRE_SUIT_NOTICES and nid not in seen_n:
                seen_n.add(nid)
                notice_out.append({
                    "id": nid,
                    "reason": str(item.get("reason") or "").strip()[:240]
                    or clocks.PRE_SUIT_NOTICES[nid]["basis"],
                    "suggested_date": _valid_past_iso(item.get("suggested_date"), today),
                    "source": "llm",
                })
        served_suggested = _valid_past_iso(parsed.get("served_on_suggested"), today)

    if not claim_out and not notice_out:
        provider = "offline"
        claim_out, notice_out, served_suggested = _offline_candidates(facts, today)

    return {
        "provider": provider,
        "claim_options": claim_out,
        "notice_options": notice_out,
        "served_on_suggested": served_suggested,
    }
