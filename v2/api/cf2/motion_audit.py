"""1-to-1 Top 10 Foundational Texas Motions — Side-by-Side Procedural Completeness Checker.

Strictly non-UPL (Tex. Gov't Code § 81.101(c)):
- Never drafts motions and never evaluates legal merits or strategy.
- Compares a user-drafted PDF against the objective Texas procedural checkpoints
  for the chosen motion + eFileTexas technical standards (TRCP 21, 21a, 21c, 21(f), 57).
"""
from __future__ import annotations

import json
import re
from typing import Any

import fitz
import httpx

from app.config import settings
from app.services.efile_preflight import redact_sensitive_text, scan_pii_text
from app.services.llm_extractor import resolve_gemini_api_key

TOP_10_MOTIONS: list[dict[str, Any]] = [
    {
        "num": 1,
        "id": "tx_23_substituted_service",
        "title": "Motion for Substituted Service",
        "rule": "TRCP 106(b) & TRCP 501.2(e)",
        "filing_code": "Motion — Substituted Service (Rule 106)",
        "what_is_it": "Asks the judge to allow an alternate way to deliver the lawsuit (like taping to the front door, leaving with someone over 16, or email) after personal delivery attempts failed.",
        "critical_points": [
            {"id": "caption", "label": "Court, County & Exact Cause Number", "rule": "TRCP 79", "keywords": ["cause", "county", "texas", "court"], "edu_tip": "Every motion must match the exact court, county, and cause number from your filed case."},
            {"id": "attempts", "label": "Specific Prior Service Attempts (Dates, Times & Location)", "rule": "TRCP 106(b)", "keywords": ["attempt", "date", "address", "deliver", "service", "location"], "edu_tip": "Texas judges require proof of multiple unsuccessful personal service attempts at a confirmed address."},
            {"id": "sworn_stmt", "label": "Sworn Statement / Affidavit Attached or Included", "rule": "TRCP 106(b); CPRC § 132.001", "keywords": ["sworn", "affidavit", "penalty of perjury", "declare", "verification"], "edu_tip": "Rule 106(b) strictly requires a sworn statement listing the specific facts of prior attempts and why the address is the defendant's usual place of abode/business."},
            {"id": "method", "label": "Specific Alternate Delivery Method Requested", "rule": "TRCP 106(b)(1)-(2)", "keywords": ["door", "over 16", "email", "electronic", "substituted", "alternative", "affix"], "edu_tip": "State the exact method you want the judge to approve (e.g., affixing to front door or leaving with anyone over 16)."},
            {"id": "signature", "label": "TRCP 57 Signature & Contact Info", "rule": "TRCP 21 / 57", "keywords": ["/s/", "signature", "respectfully", "@", "address"], "edu_tip": "Pro se filings must be signed and include your mailing address, phone number, and email."},
        ],
    },
    {
        "num": 2,
        "id": "tx_24_default_judgment",
        "title": "Motion for Default Judgment",
        "rule": "TRCP 239–243 & TRCP 503.1",
        "filing_code": "Motion — Default Judgment",
        "what_is_it": "Asks the court to enter judgment in your favor because the Defendant was properly served with Citation and failed to file an Answer by the statutory deadline.",
        "critical_points": [
            {"id": "caption", "label": "Court, County & Exact Cause Number", "rule": "TRCP 79", "keywords": ["cause", "county", "texas", "court"], "edu_tip": "Match the exact caption and cause number assigned by the clerk."},
            {"id": "service_proof", "label": "Proof of Service & Answer Deadline Passed", "rule": "TRCP 107 / 239", "keywords": ["served", "return", "citation", "answer", "deadline", "failed to answer"], "edu_tip": "State when Defendant was served, confirm the Return of Service is on file (10+ days in County/District), and note no Answer was filed."},
            {"id": "scra", "label": "SCRA Military Status Affidavit Referenced/Attached", "rule": "50 U.S.C. § 3931", "keywords": ["military", "scra", "servicemember", "dmdc", "active duty"], "edu_tip": "Federal law prohibits entering a default judgment against an individual without a Military Status Affidavit."},
            {"id": "last_addr", "label": "TRCP 239a Certificate of Last Known Address", "rule": "TRCP 239a", "keywords": ["last known", "239a", "mailing address"], "edu_tip": "Texas requires a Certificate of Last Known Mailing Address so the clerk can mail notice of the default judgment."},
            {"id": "damages", "label": "Specific Damages Calculation (Liquidated vs. Hearing)", "rule": "TRCP 241 / 243", "keywords": ["$", "damage", "amount", "liquidated", "hearing", "invoice", "contract"], "edu_tip": "Show the exact dollar amount supported by written instruments (TRCP 241) or request a damages hearing (TRCP 243)."},
            {"id": "signature", "label": "TRCP 57 Signature & Contact Info", "rule": "TRCP 21 / 57", "keywords": ["/s/", "signature", "respectfully", "@"], "edu_tip": "Include your signature, address, phone, and email."},
        ],
    },
    {
        "num": 3,
        "id": "tx_25_set_aside_craddock",
        "title": "Motion to Set Aside Default (Craddock)",
        "rule": "TRCP 329b & TRCP 505.3",
        "filing_code": "Motion — Set Aside Default Judgment / New Trial",
        "what_is_it": "Asks the judge to undo a default judgment and reopen the case under Texas's 3-part Craddock standard (within 14 days in JP Court or 30 days in County/District).",
        "critical_points": [
            {"id": "prong1", "label": "Prong 1: Failure to Answer Was Accident or Mistake", "rule": "Craddock Prong 1", "keywords": ["accident", "mistake", "unintentional", "conscious indifference", "never received"], "edu_tip": "Explain the concrete facts showing your missed answer was an accident or mistake — not intentional or conscious indifference."},
            {"id": "prong2", "label": "Prong 2: Meritorious Defense Stated with Facts", "rule": "Craddock Prong 2", "keywords": ["defense", "meritorious", "paid", "limitations", "not owe", "dispute", "fact"], "edu_tip": "Set out specific facts supporting a defense that, if proved, would change the outcome."},
            {"id": "prong3", "label": "Prong 3: No Undue Delay or Injury to Plaintiff", "rule": "Craddock Prong 3", "keywords": ["delay", "injury", "prejudice", "ready for trial", "reimburse"], "edu_tip": "State that granting a new trial will not cause undue delay or injury to the opposing party."},
            {"id": "verification", "label": "Sworn Declaration / Affidavit Supporting Facts", "rule": "CPRC § 132.001", "keywords": ["penalty of perjury", "declare", "affidavit", "sworn", "verification"], "edu_tip": "Craddock facts must be supported by a sworn affidavit or CPRC § 132.001 unsworn declaration."},
            {"id": "cos", "label": "Certificate of Service (TRCP 21a) & TRCP 57 Signature", "rule": "TRCP 21a / 57", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "Certify you sent a copy to the opposing party and sign with your contact info."},
        ],
    },
    {
        "num": 4,
        "id": "tx_19_special_exceptions",
        "title": "Special Exceptions",
        "rule": "TRCP 91",
        "filing_code": "Special Exceptions",
        "what_is_it": "Asks the judge to order the other side to fix vague, missing, or legally defective parts of their Petition or Answer so you have fair notice of what they are claiming.",
        "critical_points": [
            {"id": "caption", "label": "Court, County & Exact Cause Number", "rule": "TRCP 79", "keywords": ["cause", "county", "texas", "court"], "edu_tip": "Include the exact court, county, and cause number."},
            {"id": "point_out", "label": "Specific Paragraph / Allegation Identified", "rule": "TRCP 91", "keywords": ["paragraph", "section", "petition", "answer", "alleges", "count", "claim"], "edu_tip": "Rule 91 requires pointing out the exact paragraph or claim that is defective — general complaints are not enough."},
            {"id": "defect", "label": "Particularity: Why It Is Vague or Defective", "rule": "TRCP 91", "keywords": ["vague", "unclear", "fails to state", "missing", "specific", "fair notice", "defect"], "edu_tip": "State clearly what factual detail or legal element is missing so the court knows what to order fixed."},
            {"id": "relief", "label": "Request to Replead or Strike", "rule": "TRCP 91", "keywords": ["replead", "amend", "strike", "sustain", "order"], "edu_tip": "Ask the court to sustain the special exceptions and order the party to replead by a set deadline."},
            {"id": "cos", "label": "Certificate of Service (TRCP 21a) & Signature", "rule": "TRCP 21a / 57", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "Include TRCP 21a Certificate of Service and your TRCP 57 signature."},
        ],
    },
    {
        "num": 5,
        "id": "tx_22_transfer_venue",
        "title": "Motion to Transfer Venue",
        "rule": "TRCP 86–87 & TRCP 502.4",
        "filing_code": "Motion — Transfer Venue",
        "what_is_it": "Objects that the lawsuit was filed in the wrong Texas county or JP precinct and asks to move it to the proper one. Must be filed BEFORE or WITH your Original Answer!",
        "critical_points": [
            {"id": "due_order", "label": "Filed Before or Concurrently with Answer (Due Order)", "rule": "TRCP 86(1)", "keywords": ["venue", "transfer", "subject to", "prior to", "before", "86"], "edu_tip": "Under TRCP 86, a venue objection is waived unless filed before or at the exact same time as your Original Answer."},
            {"id": "denial", "label": "Specific Denial of Plaintiff's Venue Facts", "rule": "TRCP 86(3) / 87", "keywords": ["deny", "denies", "not reside", "did not occur", "improper", "wrong county"], "edu_tip": "Specifically deny the venue facts alleged in Plaintiff's Petition (a general denial does not contest venue)."},
            {"id": "proper_county", "label": "Proper Texas County / Precinct Identified", "rule": "CPRC Ch. 15; TRCP 502.4", "keywords": ["county", "precinct", "reside", "proper", "mandatory", "permissive"], "edu_tip": "Name the specific Texas county or precinct where venue is proper and state why."},
            {"id": "cos", "label": "Certificate of Service (TRCP 21a) & Signature", "rule": "TRCP 21a / 57", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "Serve on all parties under TRCP 21a and sign under TRCP 57."},
        ],
    },
    {
        "num": 6,
        "id": "tx_26_motion_to_compel",
        "title": "Motion to Compel Discovery",
        "rule": "TRCP 215.1 & TRCP 191.2",
        "filing_code": "Motion — Compel Discovery",
        "what_is_it": "Asks the judge to order the other side to answer overdue discovery requests (Initial Disclosures, Production, Interrogatories) or overrule improper objections.",
        "critical_points": [
            {"id": "requests", "label": "Specific Discovery Requests & Due Date Listed", "rule": "TRCP 215.1", "keywords": ["interrogator", "production", "disclosure", "admission", "served", "due", "overdue", "response"], "edu_tip": "Identify which discovery requests were served, when responses were due, and what is missing or evasive."},
            {"id": "conference", "label": "Certificate of Conference (TRCP 191.2) Included", "rule": "TRCP 191.2", "keywords": ["conference", "confer", "191.2", "reasonable effort", "contacted", "resolve"], "edu_tip": "REQUIRED on Texas discovery motions: certify that you made a reasonable effort to resolve the dispute with the other side before filing."},
            {"id": "order", "label": "Specific Relief / Deadline Requested", "rule": "TRCP 215.1", "keywords": ["compel", "order", "produce", "respond", "days"], "edu_tip": "State clearly what you want the court to order produced or answered."},
            {"id": "cos", "label": "Certificate of Service (TRCP 21a) & Signature", "rule": "TRCP 21a / 57", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "Include TRCP 21a Certificate of Service and TRCP 57 signature."},
        ],
    },
    {
        "num": 7,
        "id": "tx_34_continuance",
        "title": "Motion for Continuance",
        "rule": "TRCP 251–254 & TRCP 503.3",
        "filing_code": "Motion — Continuance",
        "what_is_it": "Asks the judge to postpone a scheduled hearing or trial date for good cause (such as medical emergency, unavailable witness, or unfinished discovery).",
        "critical_points": [
            {"id": "good_cause", "label": "Sufficient Cause / Specific Reason Stated", "rule": "TRCP 251", "keywords": ["continuance", "postpone", "reset", "good cause", "medical", "witness", "discovery", "trial", "hearing"], "edu_tip": "TRCP 251 requires showing sufficient cause — not just inconvenience."},
            {"id": "not_delay", "label": "Statement That Request Is Not for Delay Only", "rule": "TRCP 252", "keywords": ["not for delay", "justice", "solely for delay", "good faith"], "edu_tip": "Texas courts look for an explicit statement that the continuance is not sought for delay only, but so that justice may be done."},
            {"id": "verification", "label": "Sworn Affidavit / Unsworn Declaration Included", "rule": "TRCP 251; CPRC § 132.001", "keywords": ["penalty of perjury", "declare", "affidavit", "sworn", "verification"], "edu_tip": "CRITICAL: Under TRCP 251, an unverified Motion for Continuance (unless agreed by all parties) is routinely denied!"},
            {"id": "conference", "label": "Certificate of Conference & Certificate of Service", "rule": "TRCP 191.2 / 21a", "keywords": ["conference", "agreed", "opposed", "unopposed", "certificate of service", "21a"], "edu_tip": "State whether the opposing side agrees or opposes, and include your Certificate of Service and signature."},
        ],
    },
    {
        "num": 8,
        "id": "tx_29_traditional_msj",
        "title": "Motion for Summary Judgment (MSJ)",
        "rule": "TRCP 166a(c) & 166a(i)",
        "filing_code": "Motion — Summary Judgment",
        "what_is_it": "Asks the judge to decide part or all of the case without a trial because there is no genuine dispute of material fact (Traditional) or no evidence on an essential element (No-Evidence).",
        "critical_points": [
            {"id": "type", "label": "Traditional (166a(c)) or No-Evidence (166a(i)) Identified", "rule": "TRCP 166a", "keywords": ["166a", "traditional", "no-evidence", "no evidence", "summary judgment", "matter of law"], "edu_tip": "Specify whether you are moving under TRCP 166a(c) (Traditional), 166a(i) (No-Evidence), or both."},
            {"id": "grounds", "label": "Specific Elements / Grounds Explicitly Stated", "rule": "TRCP 166a(c) / (i)", "keywords": ["element", "undisputed", "genuine issue", "material fact", "ground", "claim", "defense"], "edu_tip": "A judge may only grant summary judgment on the exact grounds explicitly stated in the motion."},
            {"id": "evidence", "label": "Summary Judgment Evidence Referenced / Attached", "rule": "TRCP 166a(c), (f)", "keywords": ["exhibit", "affidavit", "declaration", "attached", "admission", "deposition", "evidence"], "edu_tip": "Traditional MSJs require authenticated summary-judgment evidence (affidavits, exhibits, admissions) attached and cited."},
            {"id": "cos", "label": "Certificate of Service (21-Day Notice Clock) & Signature", "rule": "TRCP 166a(c); 21a", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "The opposing party must receive at least 21 days' notice before the MSJ hearing (14 days in JP Court under TRCP 503.2)."},
        ],
    },
    {
        "num": 9,
        "id": "tx_32_motion_in_limine",
        "title": "Motion in Limine",
        "rule": "TRE 103, 403 & 408",
        "filing_code": "Motion — In Limine",
        "what_is_it": "Filed before a jury trial to ask the judge to order both sides not to mention prejudicial or inadmissible topics (like settlement offers under TRE 408) in front of the jury without first approaching the bench.",
        "critical_points": [
            {"id": "topics", "label": "Specific Prejudicial / Inadmissible Topics Listed", "rule": "TRE 403 / 408 / 411", "keywords": ["settlement", "408", "insurance", "411", "undisclosed", "prejudicial", "limine", "mention", "jury"], "edu_tip": "List each specific topic you want excluded before a bench ruling (e.g., settlement offers, liability insurance, undisclosed witnesses)."},
            {"id": "bench", "label": "Request to Approach Bench Before Mentioning", "rule": "TRE 103(d)", "keywords": ["approach", "bench", "outside the presence", "jury", "order", "instruct"], "edu_tip": "A Motion in Limine is a procedural gate — it asks the court to require approaching the bench outside the jury's hearing first."},
            {"id": "conference", "label": "Certificate of Conference & Certificate of Service", "rule": "TRCP 191.2 / 21a", "keywords": ["conference", "certificate of service", "21a", "signature", "/s/"], "edu_tip": "Confer with the opposing side on agreed items and include your Certificate of Service and signature."},
        ],
    },
    {
        "num": 10,
        "id": "tx_36_motion_new_trial",
        "title": "Motion for New Trial",
        "rule": "TRCP 320–329b & TRCP 505.3",
        "filing_code": "Motion — New Trial",
        "what_is_it": "Asks the trial judge to vacate the judgment and grant a new trial due to legal error, newly discovered evidence, or insufficient evidence (strict 14-day JP / 30-day County & District deadline).",
        "critical_points": [
            {"id": "judgment_date", "label": "Judgment Date & Timely Filing Noted", "rule": "TRCP 329b / 505.3", "keywords": ["judgment", "signed", "entered", "329b", "505.3", "days", "new trial"], "edu_tip": "State the exact date the judgment was signed to confirm your motion is within the 14-day (JP) or 30-day (County/District) window."},
            {"id": "grounds", "label": "Specific Grounds for New Trial Stated", "rule": "TRCP 320–324", "keywords": ["error", "evidence", "insufficient", "newly discovered", "interest of justice", "ground", "vacate"], "edu_tip": "Clearly specify each ground (e.g., legal/factual insufficiency, newly discovered evidence, or error during trial)."},
            {"id": "cos", "label": "Certificate of Service (TRCP 21a) & TRCP 57 Signature", "rule": "TRCP 21a / 57", "keywords": ["certificate of service", "served", "21a", "signature", "/s/"], "edu_tip": "Include your TRCP 21a Certificate of Service and TRCP 57 signature block."},
        ],
    },
]

AUDIT_SYSTEM = (
    "You are CourtForge's strictly procedural Texas eFile Completeness Auditor (Tex. Gov't Code § 81.101(c)). "
    "You ONLY check whether objective procedural elements appear in a user-drafted PDF motion. "
    "STRICT RULES: "
    "(1) NEVER give legal advice, NEVER evaluate legal merits, and NEVER tell the user what legal strategy to argue. "
    "(2) For each checkpoint ID provided, return whether the objective element is present (met: true/false) "
    "and a short neutral 1-sentence procedural observation (finding). "
    "(3) Return valid JSON only: {\"results\": [{\"id\": \"...\", \"met\": true, \"finding\": \"...\"}]}"
)


def get_motion_standard(motion_id: str) -> dict[str, Any] | None:
    return next((m for m in TOP_10_MOTIONS if m["id"] == motion_id), None)


def list_motion_standards() -> list[dict[str, Any]]:
    from cf2 import library_42
    return [
        {
            **m,
            "pdf_url": f"/api/v2/library42/{m['id']}/pdf",
            "companions": library_42.companions_for_motion(m["id"]),
            "bundle_zip_url": f"/api/v2/library42/{m['id']}/bundle.zip",
        }
        for m in TOP_10_MOTIONS
    ]


def _extract_pdf_text_and_metrics(pdf_bytes: bytes) -> dict[str, Any]:
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        page_count = len(doc)
        letter_ok = all(
            abs(p.rect.width - 612) <= 10 and abs(p.rect.height - 792) <= 10
            for p in doc
        ) if page_count else False
        chunks: list[str] = []
        for p in doc:
            chunks.append(p.get_text("text") or "")
            for w in (p.widgets() or []):
                val = str(w.field_value or "").strip()
                if val and val.lower() not in ("off", "false"):
                    chunks.append(val)
        full_text = "\n".join(c for c in chunks if c.strip())
    pii_hits = scan_pii_text(full_text)
    pii_count = sum(int(v) for v in pii_hits.values())
    return {
        "page_count": page_count,
        "letter_ok": letter_ok,
        "searchable_ok": len(full_text.strip()) >= 35,
        "pii_ok": pii_count == 0,
        "pii_count": pii_count,
        "text": full_text,
    }


def _call_gemini_audit(motion: dict[str, Any], safe_text: str, api_key: str) -> dict[str, dict[str, Any]] | None:
    model = (settings.gemini_model or "gemini-3.5-flash-lite").strip()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    cp_lines = "\n".join(
        f"- {cp['id']}: {cp['label']} ({cp['rule']})" for cp in motion["critical_points"]
    )
    prompt = (
        f"MOTION TYPE: {motion['title']} ({motion['rule']})\n\n"
        f"PROCEDURAL CHECKPOINTS TO VERIFY:\n{cp_lines}\n\n"
        f"USER-DRAFTED PDF TEXT (TRCP 21c REDACTED):\n{safe_text[:6500]}\n\n"
        'Return JSON: {"results": [{"id": "<checkpoint_id>", "met": true/false, "finding": "<1 short neutral sentence>"}]}'
    )
    payload = {
        "systemInstruction": {"parts": [{"text": AUDIT_SYSTEM}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "maxOutputTokens": 700,
            "responseMimeType": "application/json",
        },
    }
    try:
        r = httpx.post(url, params={"key": api_key}, json=payload, timeout=22.0)
        if r.status_code != 200:
            return None
        parts = r.json().get("candidates", [{}])[0].get("content", {}).get("parts", [])
        raw = "".join(p.get("text", "") for p in parts).strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S).strip()
        parsed = json.loads(raw)
        out: dict[str, dict[str, Any]] = {}
        for item in parsed.get("results") or []:
            if isinstance(item, dict) and item.get("id"):
                out[str(item["id"])] = {
                    "met": bool(item.get("met")),
                    "finding": str(item.get("finding") or "").strip()[:220],
                }
        return out or None
    except Exception:
        return None


def audit_user_motion_pdf(motion_id: str, pdf_bytes: bytes, filename: str) -> dict[str, Any]:
    """Compare a user-drafted PDF side-by-side against the motion's critical Texas procedural points."""
    motion = get_motion_standard(motion_id)
    if not motion:
        raise KeyError(f"Unknown foundational motion '{motion_id}'")

    metrics = _extract_pdf_text_and_metrics(pdf_bytes)
    safe_text, _ = redact_sensitive_text(metrics["text"])
    lower = safe_text.lower()

    api_key = resolve_gemini_api_key()
    llm_map = _call_gemini_audit(motion, safe_text, api_key) if (api_key and metrics["searchable_ok"]) else None
    provider = "google_gemini" if llm_map else "deterministic"

    points_out: list[dict[str, Any]] = []
    for cp in motion["critical_points"]:
        if llm_map and cp["id"] in llm_map:
            met = bool(llm_map[cp["id"]]["met"])
            finding = llm_map[cp["id"]]["finding"] or ("Present in your uploaded PDF." if met else "Not detected in your uploaded PDF.")
        else:
            hits = [kw for kw in cp["keywords"] if kw in lower]
            met = len(hits) >= 1 and metrics["searchable_ok"]
            finding = (
                f"Detected procedural markers ({', '.join(hits[:2])}) in your PDF."
                if met
                else "Not clearly found in your uploaded PDF — review and add before e-filing."
            )
        points_out.append({
            "id": cp["id"],
            "label": cp["label"],
            "rule": cp["rule"],
            "met": met,
            "finding": finding,
            "edu_tip": cp["edu_tip"],
        })

    efile_checks = [
        {"id": "letter", "label": '8.5" × 11" Letter Size (TRCP 21(f))', "met": metrics["letter_ok"]},
        {"id": "searchable", "label": "Text-Searchable PDF (Not Flat Scan)", "met": metrics["searchable_ok"]},
        {"id": "redacted", "label": "TRCP 21c Sensitive Data Redacted", "met": metrics["pii_ok"]},
    ]
    total = len(points_out) + len(efile_checks)
    passed = sum(1 for p in points_out if p["met"]) + sum(1 for e in efile_checks if e["met"])

    return {
        "motion_id": motion["id"],
        "motion_title": motion["title"],
        "rule": motion["rule"],
        "filename": filename,
        "page_count": metrics["page_count"],
        "provider": provider,
        "passed": passed,
        "total": total,
        "ready": passed == total,
        "efile_checks": efile_checks,
        "critical_points": points_out,
        "disclaimer": "Procedural completeness check only (Tex. Gov't Code § 81.101(c)) — not legal advice.",
    }
