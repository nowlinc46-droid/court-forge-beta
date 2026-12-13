"""Station 6 Workshop Engine: Verified Texas Example, Personalized Build Map, and User PDF Readiness Comparator.

Strictly educational and objective (Tex. Gov't Code § 81.101(c)):
- Shows an annotated clerk-accepted Texas example
- Compiles a section-by-section Build Map from the user's own confirmed facts/parties/exhibits
- Inspects and compares the user's own uploaded PDF against objective eFileTexas & TRCP standards
"""
from __future__ import annotations

import re

from app.services.efile_preflight import scan_pii_text
from cf2.models import Case, ClaimDefense, Exhibit, Fact, Party


def verified_example_for(role: str, court_tier: str) -> dict:
    is_def = role == "defendant"
    is_jp = court_tier == "jp"
    if is_def:
        return {
            "title": "Verified Example — Texas Defendant's Original Answer",
            "rule_basis": "TRCP 92, 93, 94, 57 & 21a",
            "sections": [
                {
                    "heading": "1. Cause Number & Court Caption",
                    "sample": "CAUSE NO. 26-JC2-01877\nSAMPLE CREDITOR LLC, Plaintiff v. JORDAN DOE, Defendant\nIN THE JUSTICE COURT, PRECINCT 2, BEXAR COUNTY, TEXAS",
                    "why": "Must match the exact Cause Number, Court, and Party names printed on the Citation you were served.",
                },
                {
                    "heading": "2. General Denial (TRCP 92)",
                    "sample": "Pursuant to TRCP 92, Defendant generally denies each and every material allegation in Plaintiff's Original Petition and demands strict proof thereof.",
                    "why": "Stops a default judgment and requires the Plaintiff to prove every element of their claim with admissible evidence.",
                },
                {
                    "heading": "3. Affirmative Defenses & Verified Denials (TRCP 93 / 94)",
                    "sample": "Defendant pleads the affirmative defense of Statute of Limitations (Tex. Civ. Prac. & Rem. Code § 16.004) and specifically denies any sworn account under TRCP 185.",
                    "why": "Defenses like limitations, payment, or lack of standing can be waived if omitted from your Answer.",
                },
                {
                    "heading": "4. Prayer & TRCP 57 Signature Block",
                    "sample": "WHEREFORE, Defendant prays that Plaintiff take nothing.\n/s/ Jordan Doe (Pro Se)\n123 Main St, San Antonio, TX 78201 | (210) 555-0100 | jordan@example.com",
                    "why": "Clerks reject unsigned pleadings or filings missing your mailing address, phone, and email (TRCP 57).",
                },
                {
                    "heading": "5. Certificate of Service (TRCP 21a)",
                    "sample": "I certify that a true copy of this Answer was served on Plaintiff (or counsel) on Dec 10, 2026 via eFileTexas eService.",
                    "why": "Proves you sent a copy of your Answer to the other side as required by TRCP 21a.",
                },
            ],
        }
    return {
        "title": f"Verified Example — Texas Plaintiff's Original Petition ({'Justice Court' if is_jp else 'County / District Court'})",
        "rule_basis": "TRCP 502.2, 57 & 21c" if is_jp else "TRCP 47, 190, 57 & 21c",
        "sections": [
            {
                "heading": "1. Cause Number (Blank for New Case) & Court Caption",
                "sample": f"CAUSE NO. ______________\nJORDAN DOE, Plaintiff v. ACME SERVICES LLC, Defendant\n{'IN THE JUSTICE COURT, TRAVIS COUNTY, TEXAS' if is_jp else 'IN THE DISTRICT COURT, TRAVIS COUNTY, TEXAS'}",
                "why": "Leave Cause Number blank on a new lawsuit so the Clerk assigns it upon filing.",
            },
            {
                "heading": "2. Jurisdiction & Relief Requested",
                "sample": (
                    "This Justice Court has jurisdiction under Tex. Gov't Code § 27.031 because the amount claimed is $20,000.00 or less."
                    if is_jp
                    else "Plaintiff intends to conduct discovery under TRCP 190 Level 1/2 and seeks monetary relief within the jurisdictional limits of this Court under TRCP 47."
                ),
                "why": "Shows the court it has legal authority to hear your case.",
            },
            {
                "heading": "3. Concise Factual Background (Chronological)",
                "sample": "1. On May 10, 2026, Plaintiff paid Defendant $2,400.00 under a written repair agreement (EX-01).\n2. Defendant failed to perform the work and refused to refund the deposit.",
                "why": "Stick to provable facts (who, what, when, how much) and exclude settlement offers.",
            },
            {
                "heading": "4. Claims, Damages & Prayer",
                "sample": "Plaintiff asserts Breach of Contract and seeks actual damages of $2,400.00, court costs, and post-judgment interest.",
                "why": "States the legal basis and exact dollar relief requested.",
            },
            {
                "heading": "5. TRCP 57 Signature & Contact Block",
                "sample": "/s/ Jordan Doe, Plaintiff (Pro Se)\n123 Main St, Austin, TX 78701 | (512) 555-0100 | jordan@example.com",
                "why": "Required on every Texas pro se filing under TRCP 57.",
            },
        ],
    }


def compile_build_map(
    case: Case,
    parties: list[Party],
    facts: list[Fact],
    claims: list[ClaimDefense],
    exhibits: list[Exhibit],
) -> list[dict]:
    """Compile a personalized section-by-section Build Map from the user's own confirmed data."""
    p_names = " and ".join(p.name for p in parties if p.side == "plaintiff" and p.name) or "[Confirm Plaintiff Name]"
    d_names = " and ".join(p.name for p in parties if p.side == "defendant" and p.name) or "[Confirm Defendant Name]"
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    court_line = case.court_name or (
        "IN THE JUSTICE COURT" if case.court_tier == "jp"
        else "IN THE COUNTY COURT AT LAW" if case.court_tier == "county"
        else "IN THE DISTRICT COURT"
    )
    cause = case.cause_number or ("________________ (Clerk assigns)" if case.posture == "pre_suit" else "[Enter Cause Number]")
    events = [f for f in facts if f.confirmed and f.kind == "event"]
    claimed_money = [f for f in facts if f.confirmed and f.kind == "money" and f.amount is not None and (f.money_role or "") != "offer"]

    sections = [
        {
            "step": 1,
            "heading": "Caption & Court Header",
            "rule": "TRCP 79 / 502.2",
            "copy_text": f"CAUSE NO. {cause}\n{p_names.upper()}, Plaintiff v. {d_names.upper()}, Defendant\n{court_line.upper()}, {(case.county or 'TEXAS').upper()}",
            "ready": bool(p_names and d_names and not p_names.startswith("[") and not d_names.startswith("[")),
        },
        {
            "step": 2,
            "heading": "Selected Defenses (TRCP 92–94)" if case.role == "defendant" else "Selected Claims",
            "rule": "TRCP 92, 93, 94" if case.role == "defendant" else "TRCP 47 / 502.2",
            "copy_text": "\n".join(f"- {c.label} ({c.rule_cite})" for c in claims) or "[Tap at least one claim or defense above]",
            "ready": len(claims) > 0,
        },
        {
            "step": 3,
            "heading": "Your Confirmed Facts (Settlement Offers Excluded)",
            "rule": "TRCP 45",
            "copy_text": "\n".join(
                f"{i}. {(f'[{f.occurred_on.isoformat()}] ' if f.occurred_on else '')}{f.text}" for i, f in enumerate(events, start=1)
            ) or "[Confirm at least one event in Station 2 or add one by voice]",
            "ready": len(events) > 0 or (case.role == "defendant" and any(c.code == "general_denial" for c in claims)),
        },
    ]

    if case.role != "defendant":
        total = sum(float(m.amount or 0) for m in claimed_money)
        sections.append({
            "step": 4,
            "heading": "Damages & Relief Requested",
            "rule": "TRCP 47 / 502.2",
            "copy_text": (
                "\n".join(f"- ${float(m.amount or 0):,.2f} — {m.text}" for m in claimed_money)
                + f"\nTotal Claimed: ${total:,.2f}"
                if claimed_money
                else "Actual damages, court costs, and post-judgment interest as allowed by law."
            ),
            "ready": True,
        })

    m6 = case.m6_state or {}
    ex_claims_map = m6.get("exhibit_claims") or {}
    ex_notes_map = m6.get("exhibit_notes") or {}
    from cf2 import clocks

    ex_lines = []
    for e in exhibits:
        c_labels = [clocks.CLAIM_FAMILIES[c]["label"] for c in (ex_claims_map.get(e.id) or []) if c in clocks.CLAIM_FAMILIES]
        c_part = f" [Supports: {', '.join(c_labels)}]" if c_labels else ""
        note_txt = str(ex_notes_map.get(e.id) or "").strip()
        n_part = f" — Proves: {note_txt}" if note_txt else ""
        ex_lines.append(f"- EX-{e.locker_no:02d}: {e.label or e.filename}{c_part}{n_part}")

    sections.append({
        "step": len(sections) + 1,
        "heading": "Referenced Exhibits from Your Vault",
        "rule": "TRE 901 / 902(10)",
        "copy_text": "\n".join(ex_lines) or "(No exhibits attached yet — optional)",
        "ready": True,
    })

    sig_ok = bool(me and me.name.strip() and me.address.strip() and me.phone.strip() and me.email.strip())
    sections.append({
        "step": len(sections) + 1,
        "heading": "TRCP 57 Signature & Contact Block",
        "rule": "TRCP 57",
        "copy_text": (
            f"/s/ {me.name}\n{me.name}, {(case.role or 'Party').title()} (Pro Se)\n{me.address}\nPhone: {me.phone}\nEmail: {me.email}"
            if sig_ok
            else "[Complete your address, phone & email in Station 2 for TRCP 57]"
        ),
        "ready": sig_ok,
    })

    if case.role == "defendant":
        sections.append({
            "step": len(sections) + 1,
            "heading": "Certificate of Service",
            "rule": "TRCP 21a",
            "copy_text": f"I certify that a true copy of this Answer was served on {p_names} (or counsel) via eFileTexas eService, certified mail, or email.",
            "ready": True,
        })

    return sections


def compare_user_pdf(pdf_bytes: bytes, case: Case, parties: list[Party]) -> dict:
    """Compare a user-built PDF against objective Texas eFileTexas & TRCP readiness standards."""
    import fitz

    checks: list[dict] = []
    size_ok = 0 < len(pdf_bytes) <= 25 * 1024 * 1024
    checks.append({
        "id": "size",
        "label": "Valid PDF under 25 MB (eFileTexas limit)",
        "ok": size_ok,
        "detail": f"{max(1, len(pdf_bytes) // 1024)} KB" if size_ok else "File exceeds 25 MB limit.",
    })

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except Exception:
        return {
            "ready": False,
            "page_count": 0,
            "score": "0 / 8",
            "checks": [{"id": "valid_pdf", "label": "Readable PDF file", "ok": False, "detail": "File is not a valid PDF."}],
        }

    with doc:
        page_count = len(doc)
        letter_ok = page_count > 0 and all(abs(p.rect.width - 612) <= 15 and abs(p.rect.height - 792) <= 15 for p in doc)
        full_text = "\n".join(p.get_text() for p in doc).strip()

    searchable_ok = len(full_text) >= 60
    checks.append({
        "id": "searchable",
        "label": "Text-searchable PDF (TRCP 21(f) — not a flat image scan)",
        "ok": searchable_ok,
        "detail": f"{len(full_text)} characters detected" if searchable_ok else "Very little selectable text found — export as PDF directly from Word/Docs instead of scanning.",
    })
    checks.append({
        "id": "letter",
        "label": "Standard Letter size (8.5 × 11 inches)",
        "ok": letter_ok,
        "detail": f"{page_count} Letter page{'s' if page_count != 1 else ''}" if letter_ok else "One or more pages are not 8.5 × 11 inch Letter size.",
    })

    # TRCP 21c PII check (scan_pii_text returns dict of counts)
    pii_hits = scan_pii_text(full_text)
    pii_total = sum(int(v) for v in pii_hits.values())
    pii_ok = pii_total == 0
    checks.append({
        "id": "redaction",
        "label": "TRCP 21c Redaction Clean (no SSN, DL, or account #s)",
        "ok": pii_ok,
        "detail": "No sensitive numbers detected." if pii_ok else f"Found {pii_total} sensitive number(s) — redact before filing!",
    })

    lower = full_text.lower()
    # Caption & Parties check
    party_tokens = [p.name.split()[-1].lower() for p in parties if p.side in ("plaintiff", "defendant") and p.name.strip()]
    caption_ok = ("court" in lower or "cause" in lower) and (not party_tokens or all(tok in lower for tok in party_tokens))
    checks.append({
        "id": "caption",
        "label": "Texas Caption & Party Names match your Build Map",
        "ok": caption_ok,
        "detail": "Court header and party names found." if caption_ok else "Make sure the court name and both party names appear in your caption.",
    })

    # TRCP 57 Signature & Contact check
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    has_sig = "/s/" in lower or "respectfully submitted" in lower or (bool(me and me.name) and me.name.lower() in lower)
    has_contact = ("@" in full_text) or bool(re.search(r"\d{3}[\s\-\.\)]\s*\d{3}[\s\-\.]\d{4}", full_text))
    sig_ok = has_sig and has_contact
    checks.append({
        "id": "signature",
        "label": "TRCP 57 Signature & Contact Info present",
        "ok": sig_ok,
        "detail": "Signature and contact info detected." if sig_ok else "Add your /s/ signature plus mailing address, phone number, and email (TRCP 57).",
    })

    # Role-specific pleading elements check
    if case.role == "defendant":
        elem_ok = ("answer" in lower or "denial" in lower) and ("certificate of service" in lower or "21a" in lower)
        elem_label = "Original Answer + TRCP 21a Certificate of Service present"
        elem_hint = "Include your Answer/Denial and a signed TRCP 21a Certificate of Service."
    else:
        elem_ok = ("petition" in lower or "claim" in lower or "damages" in lower) and ("pray" in lower or "relief" in lower or "judgment" in lower)
        elem_label = "Original Petition + Prayer for Relief present"
        elem_hint = "Include your Petition heading, claims/facts, and a Prayer stating the relief requested."
    checks.append({
        "id": "elements",
        "label": elem_label,
        "ok": elem_ok,
        "detail": "Required structural elements found." if elem_ok else elem_hint,
    })

    # No stray template placeholders / hashes
    clean_ok = ("[missing" not in lower) and ("sha-256" not in lower) and ("sha256" not in lower)
    checks.append({
        "id": "clean",
        "label": "No unfilled placeholders or hash strings",
        "ok": clean_ok,
        "detail": "Document text is clean." if clean_ok else "Remove any [MISSING: ...] placeholders or hash strings before filing.",
    })

    passed = sum(1 for c in checks if c["ok"])
    return {
        "ready": passed == len(checks),
        "page_count": page_count,
        "score": f"{passed} / {len(checks)}",
        "checks": checks,
    }
