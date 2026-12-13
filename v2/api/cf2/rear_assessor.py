"""Gemini-powered Rear-End Case Assessor (strictly non-UPL under Tex. Gov't Code § 81.101(c)).

Reads the user's TRCP 21c-redacted case record (role, court tier, parties, facts, money ledger,
claims, and exhibits) and uses Gemini's full reasoning power to:
1. Identify real case-specific gaps in the Timeline, Claim-to-Proof chain, Damages, and Service/Venue,
   and formulate sharp 1-at-a-time factual follow-up questions to hydrate the rear end.
2. Generate plain-English Texas court expectations and tailored TRCP/CPRC/TRE rules for this exact case.
Falls back cleanly to deterministic Texas rules only if Gemini is unavailable or offline.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from cf2 import ai_brain, clocks
from cf2.models import Case, CaseClaim, Exhibit, Fact, Party

REAR_SYSTEM = (
    "You are CourtForge's Texas Civil Procedure educational case-organization analyst "
    "(Tex. Gov't Code § 81.101(c) self-help legal software — not a substitute for an attorney). "
    "You are analyzing a self-represented Texan's actual case record to help them organize their facts, "
    "spot real gaps in their timeline and claim-to-proof chain, and understand what a Texas court and clerk "
    "will expect for this exact type of case. "
    "RULES: "
    "(1) Be deeply specific to the user's ACTUAL facts, names, dates, amounts, claims, and exhibits — never give generic fluff. "
    "(2) In 'gaps', ask 2 to 5 razor-sharp FACTUAL follow-up questions that fill real holes in their timeline, "
    "claim-to-proof elements, damages substantiation, pre-suit notice, or service/venue details. "
    "Each gap must have: id (short snake_case), category ('Timeline' | 'Claim-to-Proof' | 'Damages' | 'Service' | 'Notice' | 'Venue'), question (1 crisp plain-English question). "
    "(3) In 'court_expectations', give 4 to 5 concrete, plain-English bullets explaining what this specific Texas court "
    "and clerk will expect at filing, service, disclosures, and hearing/trial for these facts. "
    "(4) In 'tailored_rules', give 4 to 6 specific Texas rules (TRCP, CPRC, TRE, or Tex. Bus. & Com. Code) that directly govern "
    "these facts and claims, explaining each rule's required proof elements or pitfalls in plain English. "
    "Each item has: cite, summary. "
    "(5) Frame everything as educational Texas procedure ('Texas courts require...', 'Under TRCP...'), never as attorney representation. "
    "(6) Return valid JSON ONLY with keys: gaps, court_expectations, tailored_rules."
)


def run_rear_assessment(
    db: Session,
    case: Case,
    parties: list[Party],
    facts: list[Fact],
    exhibits: list[Exhibit],
    claims: list[CaseClaim],
    fallback: dict,
) -> dict:
    """Enhance fallback assessment with live unified Gemini brain (cached by case state signature)."""
    sig = f"{case.role}|{case.court_tier}|{case.county}|{case.story_runs}|{len(parties)}|{len(facts)}|{len(exhibits)}|{len(claims)}"
    m6 = dict(case.m6_state or {})
    cached = m6.get("rear_assessment_cache")
    if isinstance(cached, dict) and cached.get("sig") == sig and cached.get("result"):
        return cached["result"]

    has_substance = bool(facts or parties or exhibits)
    if not ai_brain.api_key() or not has_substance:
        return {**fallback, "provider": "offline"}

    brief = ai_brain.build_case_context(db, case, claimed_total=fallback["claimed_total"])
    parsed, model = ai_brain.generate_json(REAR_SYSTEM, brief, max_tokens=1200, temperature=0.25)
    if not isinstance(parsed, dict):
        return {**fallback, "provider": "offline"}

    gaps_out = []
    for idx, g in enumerate(parsed.get("gaps") or []):
        if isinstance(g, dict) and str(g.get("question") or "").strip():
            gaps_out.append({
                "id": str(g.get("id") or f"llm_gap_{idx}")[:48],
                "category": str(g.get("category") or "Case Gap")[:36],
                "question": str(g.get("question")).strip()[:260],
            })
    exp_out = [str(x).strip()[:280] for x in (parsed.get("court_expectations") or []) if str(x).strip()][:6]
    rules_out = []
    for r in parsed.get("tailored_rules") or []:
        if isinstance(r, dict) and str(r.get("summary") or "").strip():
            rules_out.append({
                "cite": str(r.get("cite") or "TRCP")[:48],
                "summary": str(r.get("summary")).strip()[:280],
            })

    result = {
        "court_label": fallback["court_label"],
        "track": fallback["track"],
        "claimed_total": fallback["claimed_total"],
        "provider": "google_gemini",
        "model": model,
        "gaps": gaps_out or fallback["gaps"],
        "court_expectations": exp_out or fallback["court_expectations"],
        "tailored_rules": rules_out or fallback["tailored_rules"],
    }
    m6["rear_assessment_cache"] = {"sig": sig, "result": result}
    case.m6_state = m6
    return result
