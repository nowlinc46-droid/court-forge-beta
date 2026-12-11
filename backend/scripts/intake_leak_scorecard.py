"""Intake Leak Scorecard — measures how much of a complete intake actually lands in the case record.

Runs the REAL app pipeline in-process (isolated temp DB, no live data touched):
  reset-blank case -> POST /debrief/parse -> POST /debrief/apply (payload mirrors main.ts exactly) -> GET case
and scores each area against the acceptance input in the 2026-12-09 correction prompt (section 6).

Usage (from backend/):
  .venv\\Scripts\\python.exe scripts\\intake_leak_scorecard.py [--out <dir>]

Extraction mode: deterministic only (GEMINI_API_KEY forced empty), per the correction prompt's
"extraction and gating stay deterministic" rule.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# ── Isolate BEFORE importing the app (settings are read at import time) ──
_TMP = Path(tempfile.mkdtemp(prefix="cf_leak_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'leak.db').as_posix()}"
os.environ["LOCAL_STORAGE_DIR"] = str(_TMP / "vault")
os.environ["GEMINI_API_KEY"] = ""

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

# ─────────────────────────────────────────────────────────────────────────────
# Expected record (correction prompt §6). Evidence item names are SYNTHETIC —
# §6 says "Evidence: 10 items" without naming them, so 10 neutral labels are used.
# ─────────────────────────────────────────────────────────────────────────────
EXPECTED_PLAINTIFF = "Clifton Mark Nowlin"
EXPECTED_DEFENDANTS = ["CMX Solutions", "Keith Chandler"]
EXPECTED_COURT_KEY = "dallas county district court"
EXPECTED_DATES = [
    "2026-03-09",
    "2026-03-18",
    "2026-04-02",
    "2026-04-14",
    "2026-04-15",
    "2026-04-16",
    "2026-04-29",
    "2026-08-12",
    "2026-08-13",
    "2026-09-14",
]
EXPECTED_DTPA_DUE = "2026-11-13"
EXPECTED_CLAIMS = {
    "conversion": r"conversion",
    "texas theft liability act": r"theft\s+liability|ttla",
    "fraud": r"\bfraud",
    "tortious interference": r"tortious\s+interference",
    "business disparagement / defamation of title": r"disparagement|defamation\s+of\s+title|slander\s+of\s+title",
    "dtpa": r"dtpa|deceptive\s+trade",
}
EVIDENCE_ITEMS = [
    "Consignment agreement",
    "Cease-and-desist letter",
    "Text messages with Keith Chandler",
    "Emails with CMX Solutions",
    "Photos of the property",
    "DTPA notice letter",
    "Certified mail receipt",
    "Invoice",
    "Bank statement",
    "Arbitration demand",
]

INPUTS: dict[str, str] = {
    # A) §6 verbatim inline format (evidence list substituted for "10 items")
    "A_inline_spec": (
        "Plaintiff: Clifton Mark Nowlin. Defendants: CMX Solutions, LLC; Keith Chandler. "
        "Court: Dallas County District Court. Posture: PRE_SUIT. Claims: conversion; Texas Theft "
        "Liability Act; fraud; tortious interference with contract; business disparagement / defamation "
        "of title; DTPA. Dates: 2026-03-09 recovery; 2026-03-18 consignment; 2026-04-02 first contact; "
        "2026-04-14 meeting and return; 2026-04-15 cease-and-desist; 2026-04-16 admission; 2026-04-29 "
        "second offer; 2026-08-12 withdrawal; 2026-08-13 arbitration invoked; 2026-09-14 DTPA notice sent. "
        "Evidence: " + "; ".join(EVIDENCE_ITEMS) + ". Witness: plaintiff's wife, 2026-04-14."
    ),
    # B) Labeled one-per-line template (the format §2 asks to be primary)
    "B_labeled_lines": "\n".join(
        [
            "Plaintiff: Clifton Mark Nowlin",
            "Defendants: CMX Solutions, LLC; Keith Chandler",
            "Court: Dallas County District Court",
            "Posture: PRE_SUIT",
            "Claims:",
            "conversion",
            "Texas Theft Liability Act",
            "fraud",
            "tortious interference with contract",
            "business disparagement / defamation of title",
            "DTPA",
            "Dates:",
            "2026-03-09 — recovery",
            "2026-03-18 — consignment",
            "2026-04-02 — first contact",
            "2026-04-14 — meeting and return",
            "2026-04-15 — cease-and-desist",
            "2026-04-16 — admission",
            "2026-04-29 — second offer",
            "2026-08-12 — withdrawal",
            "2026-08-13 — arbitration invoked",
            "2026-09-14 — DTPA notice sent",
            "Evidence:",
            *EVIDENCE_ITEMS,
            "Witnesses:",
            "Plaintiff's wife (present 2026-04-14)",
        ]
    ),
    # C) Free spoken narrative (how a pro se user actually talks into the mic)
    "C_spoken_narrative": (
        "My name is Clifton Mark Nowlin and I am the plaintiff. I want to sue CMX Solutions, LLC and "
        "Keith Chandler in Dallas County District Court in Texas. Nothing has been filed yet and nobody "
        "has been served. The recovery was on March 9, 2026. The consignment was on March 18, 2026. "
        "First contact was April 2, 2026. On April 14, 2026 we had the meeting and the return, and my "
        "wife was there with me. I sent the cease-and-desist on April 15, 2026. They admitted it on "
        "April 16, 2026. They made a second offer on April 29, 2026. They withdrew on August 12, 2026. "
        "They invoked arbitration on August 13, 2026. I sent my DTPA notice on September 14, 2026. "
        "My claims are conversion, the Texas Theft Liability Act, fraud, tortious interference with "
        "contract, business disparagement and defamation of title, and DTPA. For evidence I have the "
        "consignment agreement, the cease-and-desist letter, text messages with Keith Chandler, emails "
        "with CMX Solutions, photos of the property, the DTPA notice letter, the certified mail receipt, "
        "an invoice, a bank statement, and the arbitration demand."
    ),
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _mirror_frontend_apply_payload(d: dict, case: dict) -> dict:
    """Exact mirror of main.ts runDeskPcIntake() applyIntakeDebrief payload."""
    existing_self = case["defendant_name"] if case["party_role"] == "defendant" else case["plaintiff_name"]
    clean_existing = existing_self if existing_self and "[MISSING:" not in existing_self else ""
    resolved_user = (d.get("user_name") or "").strip() or clean_existing
    return {
        "apply_rule_pack": True,
        "detected_rule_pack": "tx_trcp",
        "apply_language": bool(d.get("language")),
        "language": "es" if d.get("language") == "es" else "en",
        "apply_role_and_parties": bool(resolved_user or d.get("other_party_name") or d.get("user_role")),
        "user_role": d.get("user_role") or case.get("party_role") or "plaintiff",
        "user_name": resolved_user,
        "other_party_name": d.get("other_party_name") or "",
        "apply_court_and_case": bool(d.get("court_name") or d.get("case_number")),
        "court_name": d.get("court_name") or "",
        "case_number": d.get("case_number") or "",
        "apply_pre_suit": bool(d.get("pre_suit")),
        "pre_suit": bool(d.get("pre_suit")),
        "relief_band": d.get("relief_band") or "",
        "apply_jury_demand": bool(d.get("jury_demand")),
        "jury_demand": bool(d.get("jury_demand")),
        "apply_served_date": (not d.get("pre_suit")) and bool(d.get("date_served_iso")),
        "date_served_iso": "" if d.get("pre_suit") else (d.get("date_served_iso") or ""),
        "timeline_events": d.get("timeline_events") or [],
        "statutory_deadlines": d.get("statutory_deadlines") or [],
        "claims": d.get("claims") or [],
        "witnesses": d.get("witnesses") or [],
        "money_amounts": d.get("money_amounts") or [],
    }


def score_variant(client: TestClient, label: str, text: str) -> dict:
    cid = client.get("/api/cases/default").json()["id"]
    blank = client.post(f"/api/cases/{cid}/reset-blank")
    assert blank.status_code == 200, blank.text
    case0 = blank.json()
    # Seat pick happens before intake in the real flow
    case0 = client.patch(f"/api/cases/{cid}", json={"party_role": "plaintiff"}).json()

    parsed = client.post(
        f"/api/cases/{cid}/debrief/parse",
        json={"debrief_text": text, "user_role_hint": case0.get("party_role", "plaintiff")},
    ).json()
    d = parsed.get("data") or {}

    applied = client.post(f"/api/cases/{cid}/debrief/apply", json=_mirror_frontend_apply_payload(d, case0))
    assert applied.status_code == 200, applied.text
    case = client.get(f"/api/cases/{cid}").json()

    areas: list[dict] = []

    def add(area: str, got: str, expected: str, ok: bool, where: str) -> None:
        areas.append({"area": area, "pass": ok, "got": got, "expected": expected, "where": where})

    # 1. Role
    add("Role", case["party_role"], "plaintiff", case["party_role"] == "plaintiff", "case.party_role")

    # 2. Plaintiff name
    pl = case["plaintiff_name"]
    add("Plaintiff name", pl, EXPECTED_PLAINTIFF, _norm(pl) == _norm(EXPECTED_PLAINTIFF), "case.plaintiff_name")

    # 3. Both defendants
    df = case["defendant_name"]
    df_hits = [x for x in EXPECTED_DEFENDANTS if _norm(x) in _norm(df)]
    add(
        "Defendants (both)",
        df,
        " + ".join(EXPECTED_DEFENDANTS),
        len(df_hits) == len(EXPECTED_DEFENDANTS),
        "case.defendant_name",
    )

    # 4. Court
    ct = case["court_name"]
    add("Court", ct, "Dallas County District Court", EXPECTED_COURT_KEY in _norm(ct), "case.court_name")

    # 5. Pre-suit posture
    add("Pre-suit posture", str(case.get("pre_suit")), "True", bool(case.get("pre_suit")), "case.pre_suit")

    # 6. Claims (6)
    claim_titles = [c.get("claim_title", "") for c in case.get("claim_elements", [])]
    joined_claims = " | ".join(claim_titles).lower()
    claim_hits = [k for k, pat in EXPECTED_CLAIMS.items() if re.search(pat, joined_claims)]
    claim_miss = [k for k in EXPECTED_CLAIMS if k not in claim_hits]
    add(
        "Claims (6)",
        f"{len(claim_hits)}/6 · missing: {', '.join(claim_miss) or 'none'} · stored: {claim_titles}",
        "6/6",
        len(claim_hits) == 6,
        "case.claim_elements",
    )

    # 7. Dates (10, exactly once)
    tl_dates = [(t.get("event_date") or "")[:10] for t in case.get("timeline_events", [])]
    found = [x for x in EXPECTED_DATES if x in tl_dates]
    missing = [x for x in EXPECTED_DATES if x not in tl_dates]
    dupes = sorted({x for x in tl_dates if tl_dates.count(x) > 1})
    extras = sorted({x for x in tl_dates if x not in EXPECTED_DATES and x != EXPECTED_DTPA_DUE})
    add(
        "Key dates (10, once each)",
        f"{len(found)}/10 · missing: {missing or 'none'} · dupes: {dupes or 'none'} · extras: {extras or 'none'}",
        "10/10, 0 dupes",
        len(found) == 10 and not dupes,
        "case.timeline_events",
    )

    # 8. DTPA 60-day clock
    dl_dates = [str(dl.get("due_date_iso") or "")[:10] for dl in case.get("deadlines", [])]
    dtpa_rows = [dl for dl in case.get("deadlines", []) if str(dl.get("due_date_iso") or "")[:10] == EXPECTED_DTPA_DUE]
    dtpa_status = f" · status: {dtpa_rows[0].get('status')} / {dtpa_rows[0].get('display_label')}" if dtpa_rows else ""
    add(
        "DTPA 60-day date computed",
        (", ".join(sorted({x for x in dl_dates if x})) or "(no dated deadlines)") + dtpa_status,
        EXPECTED_DTPA_DUE,
        EXPECTED_DTPA_DUE in dl_dates,
        "case.deadlines",
    )

    # 9. Witness
    wit_names = [w.get("name", "") for w in case.get("witnesses", [])]
    add(
        "Witness (wife)",
        ", ".join(wit_names) or "(none)",
        "Plaintiff's wife",
        any(re.search(r"wife|spouse", w, re.I) for w in wit_names),
        "case.witnesses",
    )

    # 10. Evidence — extracted vs. persisted to the server record
    ev_mentions = d.get("evidence_mentions") or []
    ev_joined = _norm(" | ".join(ev_mentions))
    ev_hits = [e for e in EVIDENCE_ITEMS if _norm(e) in ev_joined]
    server_ev = len(case.get("evidence_items", []))
    add(
        "Evidence (10) extracted",
        f"{len(ev_hits)}/10 matched · {len(ev_mentions)} raw mentions",
        "10/10",
        len(ev_hits) == 10,
        "parse.data.evidence_mentions",
    )
    add(
        "Evidence saved to case record",
        f"{server_ev} server-side · frontend writes mentions to browser localStorage only",
        "10 pending evidence entries on the case",
        server_ev >= 10,
        "case.evidence_items",
    )

    passed = sum(1 for a in areas if a["pass"])
    return {
        "variant": label,
        "provider": parsed.get("provider"),
        "passed": passed,
        "total": len(areas),
        "areas": areas,
        "raw_extraction": {
            "user_name": d.get("user_name"),
            "other_party_name": d.get("other_party_name"),
            "court_name": d.get("court_name"),
            "user_role": d.get("user_role"),
            "pre_suit": d.get("pre_suit"),
            "claims": [c.get("claim_title") for c in d.get("claims") or []],
            "timeline_dates": [t.get("date_iso") for t in d.get("timeline_events") or []],
            "statutory_deadlines": [s.get("due_date_iso") for s in d.get("statutory_deadlines") or []],
            "witnesses": [w.get("name") for w in d.get("witnesses") or []],
            "evidence_mentions": ev_mentions,
        },
    }


def render_markdown(results: list[dict]) -> str:
    lines = ["# Intake Leak Scorecard", "", "Mode: deterministic extraction (no LLM). Isolated temp DB.", ""]
    area_names = [a["area"] for a in results[0]["areas"]]
    hdr = "| Area | " + " | ".join(r["variant"] for r in results) + " |"
    lines += [hdr, "|" + "---|" * (len(results) + 1)]
    for i, name in enumerate(area_names):
        row = [name] + ["✅" if r["areas"][i]["pass"] else "❌" for r in results]
        lines.append("| " + " | ".join(row) + " |")
    lines.append("| **Total** | " + " | ".join(f"**{r['passed']}/{r['total']}**" for r in results) + " |")
    lines.append("")
    for r in results:
        lines += [f"## {r['variant']} — {r['passed']}/{r['total']}", ""]
        for a in r["areas"]:
            mark = "✅" if a["pass"] else "❌"
            lines.append(f"- {mark} **{a['area']}** — got: `{a['got']}` · expected: `{a['expected']}` · ({a['where']})")
        lines.append("")
    return "\n".join(lines)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(_TMP))
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    with TestClient(app) as client:
        results = [score_variant(client, k, v) for k, v in INPUTS.items()]

    (out_dir / "intake_leak_scorecard.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    md = render_markdown(results)
    (out_dir / "intake_leak_scorecard.md").write_text(md, encoding="utf-8")
    print(md)
    print(f"\n[written] {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
