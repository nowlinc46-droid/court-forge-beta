"""LLM-assisted Station 3 option surfacer (strictly non-UPL, Tex. Gov't Code § 81.101(c)).

Reads the user's TRCP 21c-redacted Station 2 raw story, all confirmed facts, CaseStatements,
and transcribed screenshot/PDF OCR text, then returns a neutral, element-grounded list of
limitations and pre-suit notice options that MAY relate to the user's facts.
The system NEVER chooses for the user or grades legal merit: every option starts as "undecided"
with strictly clerical counts ("X of Y elements mentioned in your facts"), and the user
explicitly taps "Applies" or "Does not apply". Only options marked "Applies" feed into
the deterministic calendar math in cf2/clocks.py.
"""
from __future__ import annotations

import re
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, clocks
from cf2.models import Case, CaseStatement, Fact, Party

ANALYZER_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure educational option surfacer (Tex. Gov't Code § 81.101(c)). "
    "Given a self-represented user's Texas civil case facts, raw narrative, and transcribed documents, "
    "return a JSON object listing ONLY the Texas limitations claim families and statutory pre-suit notice "
    "rules that MAY relate to their facts, grounded against each claim's cited Texas elements so the user "
    "can review each option and decide for themselves whether it applies. "
    "RULES: "
    "(1) Never give legal advice, never predict outcomes, and never say 'you have a strong claim' or that "
    "a rule definitely applies — use strictly clerical, factual wording "
    "(e.g., 'Your intake mentions a signed written agreement and an unpaid balance.'). "
    "(2) Only use IDs from the provided allowed lists. "
    "(3) For each surfaced claim, check ONLY the provided canonical element names and mark each element "
    "status as 'mentioned' (with a short verbatim quote from the record) or 'not_yet_in_facts'. "
    "(4) If a fact contains an exact date (YYYY-MM-DD) relevant to that option, include it as suggested_date; otherwise null. "
    "(5) Return valid JSON only with keys: claim_options, notice_options, served_on_suggested."
)

# Tightened offline keyword signals (multi-word or specific terms; avoids noisy single-word false positives).
# Each tuple: (neutral_reason, required_signal_list, min_hits_to_surface)
_CLAIM_KEYWORDS: dict[str, tuple[str, list[str], int]] = {
    "defamation": (
        "Your record mentions defamation, reputation harm, or a 'for cause' regulatory report — the 2-year BC Limitation Act defamation rule (BCSC) may be relevant.",
        ["defam", "libel", "slander", "reputation", "bcfsa", "terminated with cause", "for cause", "false statement", "deregister", "regulator"],
        1,
    ),
    "defamation_tx": (
        "Your record mentions a false published statement harming reputation (libel or slander) — the 1-year Texas defamation limitations rule may be relevant.",
        ["defamation", "defamatory", "libel", "slander", "false statement", "published false", "harmed reputation", "reputation harm", "false review"],
        1,
    ),
    "wrongful_dismissal": (
        "Your record mentions contract or employment termination — the 2-year BC Limitation Act rule may be relevant.",
        ["wrongful dismissal", "terminated", "termination", "dismissal", "sub-broker", "probationary"],
        1,
    ),
    "fraud_misrepresentation": (
        "Your record mentions misrepresentation or false statements — the 2-year BC Limitation Act rule (s. 6 & s. 8) may be relevant.",
        ["fraud", "fraudulent", "misrepresentation", "lied", "forged", "concealed", "deceived"],
        1,
    ),
    "debt_contract": (
        "Your record mentions an agreement, invoice, loan, or unpaid balance — the 4-year contract/debt limitations rule may be relevant.",
        ["contract", "written agreement", "verbal agreement", "agreement", "unpaid invoice", "invoice", "unpaid balance", "breach of contract", "breached", "promissory note", "loan", "commission", "owed", "lease"],
        1,
    ),
    "dtpa": (
        "Your record mentions a consumer transaction, warranty, or misleading representation — the 2-year DTPA rule may be relevant.",
        ["deceptive", "dtpa", "misled", "misleading", "warranty", "guaranteed", "consumer", "home repair", "auto dealer", "contractor", "scam", "misrepresented"],
        1,
    ),
    "property_damage": (
        "Your record mentions physical damage to property or a vehicle — the 2-year property damage rule may be relevant.",
        ["property damage", "damaged property", "vehicle damage", "car wreck", "car crash", "flood damage", "water damage", "roof leak", "structural damage", "damaged my"],
        1,
    ),
    "personal_injury": (
        "Your record mentions bodily injury or medical treatment — the 2-year personal injury rule may be relevant.",
        ["bodily injury", "personal injury", "physically injured", "emergency room", "hospital bill", "medical treatment", "slip and fall", "rear-ended", "surgery"],
        1,
    ),
    "fraud": (
        "Your record mentions knowing misrepresentation, forgery, or concealment — the 4-year fraud rule may be relevant.",
        ["fraud", "fraudulent", "forged", "forgery", "concealed", "deceived", "material misrepresentation", "knowingly false", "falsified"],
        1,
    ),
    "deposit": (
        "Your record mentions a residential landlord or security deposit — the 4-year deposit rule may be relevant.",
        ["security deposit", "forwarding address", "landlord refused", "move-out", "moved out", "itemized deduction"],
        1,
    ),
    "tortious_interference": (
        "Your record mentions a third party disrupting an existing contract or business relationship — the 2-year interference rule may be relevant.",
        ["tortious interference", "interfered with", "induced breach", "poached client", "blocked contract", "third party interfered"],
        1,
    ),
    "conversion": (
        "Your record mentions someone wrongfully taking or refusing to return personal property — the 2-year conversion rule may be relevant.",
        ["conversion", "refused to return", "wrongfully kept", "unlawfully seized", "stole my", "stolen property", "wrongfully towed"],
        1,
    ),
    "fiduciary_duty": (
        "Your record mentions a broker, trustee, partner, or agent acting against a fiduciary duty — the 4-year fiduciary duty rule may be relevant.",
        ["fiduciary", "breach of fiduciary", "self-dealing", "conflict of interest", "brokerage duty", "trustee", "escrow", "power of attorney", "partner diverted"],
        1,
    ),
    "quantum_meruit": (
        "Your record mentions valuable services or labor performed with expectation of payment — the 4-year quantum meruit rule may be relevant.",
        ["quantum meruit", "unpaid services", "reasonable value", "performed work", "rendered services", "labor performed", "unpaid work"],
        1,
    ),
    "unjust_enrichment": (
        "Your record mentions a benefit kept without payment through undue advantage — the 2-year unjust enrichment rule may be relevant.",
        ["unjust enrichment", "unjustly enriched", "retained benefit", "kept the money", "undue advantage"],
        1,
    ),
    "negligence": (
        "Your record mentions failure to use ordinary care causing harm — the 2-year negligence rule may be relevant.",
        ["negligence", "negligent", "failed to inspect", "careless", "duty of care", "ordinary care"],
        1,
    ),
    "promissory_estoppel": (
        "Your record mentions a clear promise relied on to your detriment — the 4-year promissory estoppel rule may be relevant.",
        ["promissory estoppel", "relied on the promise", "detrimental reliance", "promised in writing", "relied on his promise", "relied on her promise"],
        1,
    ),
}

_NOTICE_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "dtpa_60": (
        "If you decide a DTPA claim applies, Texas law generally requires a 60-day written notice letter before filing.",
        ["deceptive", "dtpa", "misled", "warranty", "consumer", "home repair", "auto dealer", "contractor"],
    ),
    "ch38_30": (
        "If your dispute involves a contract, services, or unpaid account, a 30-day written demand (Ch. 38) may be relevant.",
        ["contract", "agreement", "invoice", "unpaid", "owed", "debt", "services", "labor", "demand", "commission"],
    ),
    "insurance_60": (
        "Your record mentions an insurer or policy claim — the 60-day Texas Insurance Code notice rule may be relevant.",
        ["insurance", "insurer", "policy", "claim denied", "adjuster", "hail", "storm", "underpaid"],
    ),
    "rcla_60": (
        "Your record mentions home construction or remodeling defects — the 60-day RCLA contractor notice rule may be relevant.",
        ["contractor", "builder", "remodel", "foundation", "roof", "construction", "home repair"],
    ),
    "healthcare_60": (
        "Your record mentions a doctor, clinic, or hospital claim — the 60-day Chapter 74 health care notice rule may be relevant.",
        ["hospital", "doctor", "clinic", "surgery", "malpractice", "nurse", "medical provider"],
    ),
    "ttca_180": (
        "Your record mentions a governmental unit or agency — the 6-month Texas Tort Claims Act notice rule may be relevant.",
        ["city of", "school district", "txdot", "police department", "sheriff's office", "state agency", "municipal", "governmental unit", "suing the county", "county government"],
    ),
    "deposit_30": (
        "Your record mentions a residential security deposit — the 30-day landlord return window after forwarding address may be relevant.",
        ["security deposit", "forwarding address", "landlord", "tenant", "moved out"],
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


def _build_case_summary(db: Session, case: Case) -> tuple[str, list[Fact], str]:
    """Assemble TRCP 21c-redacted full record: raw intake log + all facts + statements + exhibit OCR."""
    parties = db.scalars(select(Party).where(Party.case_id == case.id)).all()
    facts = db.scalars(
        select(Fact).where(Fact.case_id == case.id, Fact.confirmed.is_(True))
    ).all()
    if not facts:
        facts = db.scalars(select(Fact).where(Fact.case_id == case.id)).all()
    statements = db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all()

    m6 = case.m6_state or {}
    raw_log = str(m6.get("raw_intake_log") or "").strip()
    exhibit_ocr = m6.get("exhibit_ocr") or {}

    lines = [
        f"ROLE: {case.role or 'unknown'} | COURT_TIER: {case.court_tier or 'unknown'} | POSTURE: {case.posture or 'unknown'}",
        f"TODAY: {clocks.today_tx().isoformat()}",
    ]
    if parties:
        lines.append("PARTIES: " + "; ".join(f"{p.side}: {p.name}" for p in parties if p.name))

    if raw_log:
        lines.append("RAW INTAKE NARRATIVE:")
        lines.append(raw_log[:6000])

    if facts:
        lines.append("CONFIRMED / EXTRACTED FACTS:")
        for f in facts:
            parts = [f"[{f.kind}] {f.text}"]
            if f.occurred_on:
                parts.append(f"(date: {f.occurred_on.isoformat()})")
            if f.amount is not None:
                parts.append(f"(${f.amount:,.2f}, role={f.money_role or f.fact_type})")
            lines.append(" ".join(parts))

    if statements:
        lines.append("RECORDED STATEMENTS:")
        for st in statements[:25]:
            lines.append(f"- {st.code or 'STMT'} ({st.speaker}): {st.quote[:320]}")

    if isinstance(exhibit_ocr, dict) and exhibit_ocr:
        lines.append("TRANSCRIBED SCREENSHOT / DOCUMENT OCR:")
        for ex_id, ocr_txt in list(exhibit_ocr.items())[:12]:
            snippet = str(ocr_txt or "").strip()[:1000]
            if snippet:
                lines.append(f"- [Exhibit {ex_id[:8]}]: {snippet}")

    full_raw = "\n".join(lines)
    safe_text, _ = ai_brain.mask_pii(full_raw)
    return safe_text, list(facts), safe_text.lower()


def _offline_quotes_for(keywords: list[str], facts: list[Fact], raw_text: str) -> list[str]:
    quotes: list[str] = []
    for f in facts:
        hay = f"{f.text} {f.quote}".lower()
        if any(kw in hay for kw in keywords):
            q = (f.quote or f.text or "").strip()[:160]
            if q and q not in quotes:
                quotes.append(q)
        if len(quotes) >= 2:
            break
    if not quotes and raw_text:
        for line in raw_text.splitlines():
            low = line.lower()
            if any(kw in low for kw in keywords) and not line.startswith(("ROLE:", "TODAY:", "PARTIES:")):
                q = line.strip()[:160]
                if q and q not in quotes:
                    quotes.append(q)
                break
    return quotes[:2]


def _normalize_elements(spec: dict, raw_elements: object) -> tuple[list[dict], int, int]:
    """Ensure every element name comes strictly from the cited primary-source spec list."""
    canonical: list[str] = list(spec.get("elements") or [])
    if not canonical:
        return [], 0, 0
    by_lower = {e.lower(): e for e in canonical}
    parsed_map: dict[str, dict] = {}
    if isinstance(raw_elements, list):
        for item in raw_elements:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name") or "").strip()
            canon = by_lower.get(name.lower())
            if not canon:
                # Try substring match against canonical elements
                for k_low, orig in by_lower.items():
                    if name.lower() and (name.lower() in k_low or k_low in name.lower()):
                        canon = orig
                        break
            if not canon or canon in parsed_map:
                continue
            st_raw = str(item.get("status") or "").strip().lower()
            status = "mentioned" if st_raw in ("mentioned", "supported", "present", "yes", "met") else "not_yet_in_facts"
            ev = str(item.get("evidence") or "").strip()[:180]
            parsed_map[canon] = {"name": canon, "status": status, "evidence": ev}

    out: list[dict] = []
    matched = 0
    for canon in canonical:
        row = parsed_map.get(canon) or {"name": canon, "status": "not_yet_in_facts", "evidence": ""}
        if row["status"] == "mentioned":
            matched += 1
        out.append(row)
    return out, matched, len(canonical)


_COMMERCIAL_LEASE_MARKERS = (
    "commercial lease",
    "commercial property",
    "commercial space",
    "commercial tenant",
    "commercial landlord",
    "office lease",
    "retail space",
    "retail lease",
    "warehouse lease",
    "nnn lease",
    "triple net",
)


def _offline_candidates(
    facts: list[Fact],
    today: date,
    allowed_claims: dict[str, dict],
    full_blob: str = "",
    raw_summary: str = "",
    is_bc: bool = False,
) -> tuple[list[dict], list[dict], str | None]:
    blob = full_blob or " ".join(f"{f.text} {f.quote}" for f in facts).lower()
    is_commercial_lease = any(m in blob for m in _COMMERCIAL_LEASE_MARKERS) and "residential" not in blob
    dated = sorted([f.occurred_on for f in facts if f.occurred_on and f.occurred_on <= today])
    earliest = dated[0].isoformat() if dated else None
    notice_date = None
    for f in facts:
        if f.occurred_on and f.occurred_on <= today and any(w in f.text.lower() for w in ("notice", "demand", "letter", "forwarding")):
            notice_date = f.occurred_on.isoformat()
            break

    claims: list[dict] = []
    for cid, (reason, kws, min_hits) in _CLAIM_KEYWORDS.items():
        if cid not in allowed_claims:
            continue
        if cid == "deposit" and is_commercial_lease:
            continue
        hits = [kw for kw in kws if kw in blob]
        if len(hits) >= min_hits:
            spec = allowed_claims[cid]
            quotes = _offline_quotes_for(hits, facts, raw_summary)
            canonical_elems = list(spec.get("elements") or [])
            # Offline heuristic: check simple word overlap per element for strictly clerical indication
            elem_rows: list[dict] = []
            matched = 0
            for el in canonical_elems:
                el_words = [w for w in re.findall(r"[a-z]{4,}", el.lower()) if w not in ("that", "with", "from", "into", "were", "plaintiff", "defendant")]
                is_hit = bool(el_words and any(w in blob for w in el_words))
                if is_hit:
                    matched += 1
                elem_rows.append({
                    "name": el,
                    "status": "mentioned" if is_hit else "not_yet_in_facts",
                    "evidence": quotes[0] if (is_hit and quotes) else "",
                })
            claims.append({
                "id": cid,
                "reason": reason,
                "suggested_date": earliest,
                "source": "offline",
                "domain": spec.get("domain", ""),
                "elements_cite": spec.get("elements_cite", ""),
                "elements": elem_rows,
                "elements_matched": matched,
                "elements_total": len(canonical_elems),
                "matched_quotes": quotes,
                "missing_facts": [e["name"] for e in elem_rows if e["status"] != "mentioned"],
                "missing_prompts": _build_missing_prompts(elem_rows, earliest),
                "_hit_count": len(hits),
            })

    claims.sort(
        key=lambda c: (
            (c["elements_matched"] / c["elements_total"]) if c["elements_total"] else 0.0,
            c.get("_hit_count", 0),
        ),
        reverse=True,
    )
    for c in claims:
        c.pop("_hit_count", None)

    if not claims and (facts or blob.strip()):
        fallback_id = "debt_contract" if "debt_contract" in allowed_claims else next(iter(allowed_claims))
        spec = allowed_claims[fallback_id]
        elem_rows, matched, total = _normalize_elements(spec, [])
        claims.append({
            "id": fallback_id,
            "reason": f"General {spec['years']}-year limitations rule ({spec['cite']}) — review whether this fits your dispute.",
            "suggested_date": earliest,
            "source": "offline",
            "elements_cite": spec.get("elements_cite", ""),
            "elements": elem_rows,
            "elements_matched": matched,
            "elements_total": total,
            "matched_quotes": [],
            "missing_facts": [e["name"] for e in elem_rows],
        })

    notices: list[dict] = []
    if not is_bc:
        for nid, (reason, kws) in _NOTICE_KEYWORDS.items():
            if any(kw in blob for kw in kws):
                sdate = earliest if clocks.PRE_SUIT_NOTICES[nid]["mode"] == "deadline_after_incident" else notice_date
                notices.append({"id": nid, "reason": reason, "suggested_date": sdate, "source": "offline"})
    return claims[:6], notices[:4], None


def _build_missing_prompts(elem_rows: list[dict], suggested_date: str | None) -> list[str]:
    """Turn unmentioned elements and missing dates into neutral intake guidance prompts."""
    prompts: list[str] = []
    if not suggested_date:
        prompts.append("No date for the alleged breach or incident in your facts yet.")
    for e in elem_rows:
        if e.get("status") != "mentioned" and e.get("name"):
            prompts.append(f"Not yet in your facts: {e['name']}.")
    return prompts[:4]


def _triage_domains(summary: str, allowed_claims: dict[str, dict], jur: str = "TX") -> list[str]:
    """Pass 1 of the 2-stage LLM router: narrow to 1-2 broad domain buckets before element checking."""
    if jur == "BC":
        from cf2.cartridges.bc import BC_DOMAIN_BUCKETS
        buckets = BC_DOMAIN_BUCKETS
        non_upl = "BC Legal Profession Act, s. 15"
    else:
        buckets = clocks.DOMAIN_BUCKETS
        non_upl = "Tex. Gov't Code § 81.101(c)"
    available = {v.get("domain") for v in allowed_claims.values() if v.get("domain") in buckets}
    if not available:
        return []
    bucket_lines = "\n".join(
        f"- {bid}: {buckets[bid]['label']} — {buckets[bid]['summary']}"
        for bid in buckets
        if bid in available
    )
    sys_prompt = (
        f"You are CourtForge's Pass 1 legal domain router ({non_upl}). "
        "Given a redacted civil case record, select ONLY the 1 to 2 broad legal domain IDs that "
        "plausibly match the facts. Do not give legal advice. Return valid JSON only: {\"domains\": [\"<id>\"]}."
    )
    prompt = (
        f"ALLOWED DOMAIN IDs:\n{bucket_lines}\n\n"
        f"USER CASE RECORD (REDACTED):\n{summary[:4500]}\n\n"
        "Return JSON with 1 to 2 matching domain IDs (at most 3 only if clearly distinct harms exist)."
    )
    parsed, _model = ai_brain.generate_json(
        sys_prompt,
        prompt,
        max_tokens=180,
        temperature=0.0,
        timeout=15.0,
    )
    if not isinstance(parsed, dict):
        return []
    raw_doms = parsed.get("domains") or []
    return [str(d).strip() for d in raw_doms if isinstance(d, str) and str(d).strip() in available][:3]


def _call_gemini_options(summary: str, allowed_claims: dict[str, dict], jur: str = "TX") -> dict | None:
    is_bc = jur == "BC"
    claim_lines = []
    for k, v in allowed_claims.items():
        elems = v.get("elements") or []
        elem_txt = f" | Elements ({v.get('elements_cite', '')}): " + "; ".join(elems) if elems else ""
        claim_lines.append(f"- {k}: {v['label']} ({v['years']} yrs, {v['cite']}){elem_txt}")
    claim_list = "\n".join(claim_lines)
    notice_list = (
        "(None — BC cartridge uses no Texas pre-suit notices; return notice_options: [])"
        if is_bc
        else "\n".join(f"- {k}: {v['label']} ({v['wait_days']} days, {v['cite']})" for k, v in clocks.PRE_SUIT_NOTICES.items())
    )
    sys_prompt = (
        ANALYZER_SYSTEM.replace("Texas Civil Procedure", "British Columbia Civil Procedure (BCSC)").replace("Texas civil", "British Columbia civil")
        if is_bc
        else ANALYZER_SYSTEM
    )
    prompt = (
        f"JURISDICTION: {jur}\n"
        f"ALLOWED CLAIM_OPTIONS IDs (with canonical elements):\n{claim_list}\n\n"
        f"ALLOWED NOTICE_OPTIONS IDs:\n{notice_list}\n\n"
        f"USER CASE RECORD (TRCP 21c REDACTED):\n{summary}\n\n"
        "Return JSON:\n"
        "{\n"
        '  "claim_options": [\n'
        "    {\n"
        '      "id": "<allowed_claim_id>",\n'
        '      "reason": "<1 strictly clerical, neutral sentence>",\n'
        '      "matched_quotes": ["<short verbatim quote from record>"],\n'
        '      "elements": [{"name": "<exact canonical element name>", "status": "mentioned|not_yet_in_facts", "evidence": "<short quote or empty>"}],\n'
        '      "suggested_date": "YYYY-MM-DD or null"\n'
        "    }\n"
        "  ],\n"
        '  "notice_options": [{"id": "<allowed_notice_id>", "reason": "<1 neutral sentence>", "suggested_date": "YYYY-MM-DD or null"}],\n'
        '  "served_on_suggested": "YYYY-MM-DD or null"\n'
        "}\n"
        "Include only options that plausibly relate to the record (1 to 5 claims, 0 to 4 notices)."
    )
    parsed, _model = ai_brain.generate_json(
        sys_prompt,
        prompt,
        max_tokens=2200,
        temperature=0.0,
        timeout=28.0,
    )
    return parsed


def analyze_s03_options(db: Session, case: Case) -> dict:
    """Return element-grounded candidate claim & pre-suit notice options for the user to decide on."""
    from cf2.cartridges import get_cartridge
    jur = (case.jurisdiction or "TX").upper()
    is_bc = jur == "BC"
    allowed_claims = get_cartridge(jur).claim_families

    today = clocks.today_tx()
    summary, facts, full_blob = _build_case_summary(db, case)
    m6 = case.m6_state or {}
    has_any_record = bool(facts or m6.get("raw_intake_log") or m6.get("exhibit_ocr"))
    if not has_any_record:
        return {"provider": "none", "claim_options": [], "notice_options": [], "served_on_suggested": None}

    provider = "offline"
    triaged_domains: list[str] = []
    parsed: dict | None = None
    if ai_brain.api_key():
        # Pass 1: Broad domain triage (5 TX buckets) -> Pass 2: Focused element check on only those domains
        triaged_domains = _triage_domains(summary, allowed_claims, jur=jur)
        scoped_claims = (
            {k: v for k, v in allowed_claims.items() if v.get("domain") in triaged_domains}
            if triaged_domains
            else allowed_claims
        )
        parsed = _call_gemini_options(summary, scoped_claims or allowed_claims, jur=jur)

    claim_out: list[dict] = []
    notice_out: list[dict] = []
    served_suggested: str | None = None

    if isinstance(parsed, dict):
        provider = "google_gemini"
        is_commercial_lease = any(m in full_blob.lower() for m in _COMMERCIAL_LEASE_MARKERS) and "residential" not in full_blob.lower()
        seen_c: set[str] = set()
        for item in parsed.get("claim_options") or []:
            if not isinstance(item, dict):
                continue
            cid = str(item.get("id") or "").strip()
            if cid == "deposit" and is_commercial_lease:
                continue
            if cid in allowed_claims and cid not in seen_c:
                seen_c.add(cid)
                spec = allowed_claims[cid]
                elem_rows, matched, total = _normalize_elements(spec, item.get("elements"))
                raw_quotes = item.get("matched_quotes") or []
                quotes = [str(q).strip()[:180] for q in raw_quotes if isinstance(q, str) and q.strip()][:3]
                sdate = _valid_past_iso(item.get("suggested_date"), today)
                claim_out.append({
                    "id": cid,
                    "reason": str(item.get("reason") or "").strip()[:240]
                    or f"This {spec['years']}-year limitations rule ({spec['cite']}) may relate to your facts.",
                    "suggested_date": sdate,
                    "source": "llm",
                    "domain": spec.get("domain", ""),
                    "elements_cite": spec.get("elements_cite", ""),
                    "elements": elem_rows,
                    "elements_matched": matched,
                    "elements_total": total,
                    "matched_quotes": quotes,
                    "missing_facts": [e["name"] for e in elem_rows if e["status"] != "mentioned"],
                    "missing_prompts": _build_missing_prompts(elem_rows, sdate),
                })
        claim_out.sort(
            key=lambda c: (
                (c["elements_matched"] / c["elements_total"]) if c["elements_total"] else 0.0,
                c["elements_matched"],
            ),
            reverse=True,
        )
        seen_n: set[str] = set()
        if not is_bc:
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
        claim_out, notice_out, served_suggested = _offline_candidates(
            facts, today, allowed_claims, full_blob=full_blob, raw_summary=summary, is_bc=is_bc
        )

    return {
        "provider": provider,
        "triaged_domains": triaged_domains,
        "claim_options": claim_out,
        "notice_options": notice_out,
        "served_on_suggested": served_suggested,
    }
