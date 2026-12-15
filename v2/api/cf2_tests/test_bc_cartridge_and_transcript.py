"""Acceptance test: BC Jurisdiction Cartridge + Flag 2 Worksheet Scanner Gate + Real 91-Page Holland Transcript."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import fitz
import pytest
from fastapi.testclient import TestClient

from cf2 import binder_compiler, deadlines
from cf2.db import SessionLocal, init_db
from cf2.main import app
from cf2.models import Case, CaseClaim, Party


@pytest.fixture()
def client():
    init_db()
    with TestClient(app) as c:
        yield c

REAL_HOLLAND_PDF = Path(
    r"C:\Users\nowli\.gemini\antigravity\brain\35795095-3915-4d01-b36f-19453209a452\.user_uploaded\media_1797215022701_5f12a9a0.pdf"
)


def _fallback_transcript_pdf() -> bytes:
    pdf = fitz.open()
    p = pdf.new_page()
    p.insert_text((72, 72), "EXAMINATION FOR DISCOVERY OF PAUL MARTIN STAPLEY\nNovember 3, 2025\nCampbell River, BC\n")
    p.insert_text(
        (72, 130),
        "1  17  Q  How many sub-brokers have you sponsored?\n"
        "2      A  I don't know exactly.\n"
        "3         REQUEST 1: Advise how many sub-brokers Mr. Stapley has sponsored\n"
        "4  35  Q  How many have you terminated for cause?\n"
        "5  MR. MARRIE: I'm going to instruct the witness not to answer on the basis of relevance.\n"
        "6         REQUEST 2: Provide full text of the form of the complaint, document B1.1\n"
        "7  142 Q  Is there no box where you could say registration is inactive?\n"
        "8      A  No.\n"
        "9  155 Q  Are you aware dismissal reflects on financial services fitness?\n"
        "10     A  Yes.\n"
        "11 165 Q  I have resigned, transferred, maternity leave, inactive, with cause.\n"
        "12 MR. MARRIE: We would consent to such an order for document C11.\n",
    )
    return pdf.tobytes()


def test_render_env_gate_hides_bc_when_tx_only(client, monkeypatch):
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    r = client.get("/api/v2/jurisdictions")
    assert r.status_code == 200
    codes = [j["code"] for j in r.json()["enabled"]]
    assert codes == ["TX"]

    cid = client.post("/api/v2/cases").json()["id"]
    bad = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"jurisdiction": "BC"})
    assert bad.status_code == 422


def test_holland_bc_cartridge_forms_scanner_gate_and_real_transcript(client, monkeypatch):
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")

    # 1. Verify BC cartridge metadata & BCFSA regulator checklist
    jurs = client.get("/api/v2/jurisdictions").json()["enabled"]
    bc = next(j for j in jurs if j["code"] == "BC")
    assert "defamation" in bc["claim_families"]
    assert bc["claim_families"]["defamation"]["years"] == 2
    assert bc["claim_families"]["defamation"]["citation_status"] == "verified_primary"
    assert len(bc["regulator_checklists"]["bcfsa_defamation"]) == 5

    # 2. Create Holland v. Stapley BC Supreme Court defamation case (mid-discovery posture unlocks S11 directly!)
    cid = client.post("/api/v2/cases").json()["id"]
    s01 = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"jurisdiction": "BC", "role": "plaintiff", "court_tier": "supreme", "posture": "discovery", "county": "Campbell River"},
    )
    assert s01.status_code == 200
    assert s01.json()["jurisdiction"] == "BC"
    assert s01.json()["court_tier"] == "supreme"
    assert s01.json()["posture"] == "discovery"
    assert "S11" in s01.json()["unlocked"]
    assert "S08" in s01.json()["review_stations"]

    # Verify s03_analyzer surfaces BC defamation (NOT personal_injury, NOT TX dtpa_60)
    from cf2 import s03_analyzer
    from cf2.models import Fact
    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        db.add(Fact(
            case_id=cid,
            kind="event",
            text="Managing broker reported terminated with cause to BCFSA, hurting my reputation (defamation).",
            occurred_on=date(2023, 11, 9),
            confirmed=True,
        ))
        db.commit()
        db.refresh(case)
        analyzed = s03_analyzer.analyze_s03_options(db, case)
        c_ids = [c["id"] for c in analyzed["claim_options"]]
        assert "defamation" in c_ids
        assert "personal_injury" not in c_ids
        assert analyzed["notice_options"] == []

    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        case.incident_on = date(2023, 11, 9)
        case.served_on = date(2025, 5, 9)
        case.claim_family = "defamation"
        db.add_all([
            Party(case_id=cid, side="plaintiff", name="Taunya Holland", is_user=True, confirmed=True),
            Party(case_id=cid, side="defendant", name="Paul Martin Stapley & 0657255 B.C. Ltd.", confirmed=True),
            CaseClaim(case_id=cid, family="defamation", decision="applies", accrual_date=date(2023, 11, 9)),
        ])
        db.commit()
        db.refresh(case)
        dls = deadlines.compute_all_deadlines(db, case, as_of=date(2025, 5, 10))

    kinds = {d["kind"]: d for d in dls}
    assert "response_to_civil_claim" in kinds
    assert kinds["response_to_civil_claim"]["due_date"] == "2025-05-30"  # 21 days (Rule 3-3(3)(a))
    assert "bc_list_of_documents" in kinds
    assert kinds["bc_list_of_documents"]["due_date"] == "2025-07-04"  # 35 days (Rule 7-1(1))
    assert "limitations:defamation" in kinds
    assert kinds["limitations:defamation"]["due_date"] == "2025-11-10"  # Sun Nov 9 -> Mon Nov 10 (BC Interp. Act s.25)

    # 3. Verify BC Forms are labeled Drafting Worksheets & Scanner HALTS on worksheet upload (Flag 2)
    lib = client.get("/api/v2/library42?jurisdiction=BC").json()
    assert lib["total"] == 12
    form1 = next(t for g in lib["drawers"] for t in g["templates"] if t["id"] == "bc_01_notice_of_civil_claim")
    assert form1["is_official_prescribed"] is False
    assert "gov.bc.ca" in form1["official_form_url"]

    pdf_res = client.get("/api/v2/library42/bc_01_notice_of_civil_claim/pdf")
    assert pdf_res.status_code == 200
    with fitz.open(stream=pdf_res.content, filetype="pdf") as d:
        txt = d[0].get_text("text")
        assert "DRAFTING WORKSHEET" in txt
        assert "NOT AN OFFICIAL PRESCRIBED BCSC FORM" in txt

    scan = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("BC_01_DraftingWorksheet.pdf", pdf_res.content, "application/pdf")},
        data={"filing_code": "Notice of Civil Claim", "doc_id": "bc_01_notice_of_civil_claim"},
    )
    assert scan.status_code == 200
    scan_data = scan.json()
    bc_gate = next(c for c in scan_data["checks"] if c["id"] == "bc_prescribed_form")
    assert bc_gate["passed"] is False
    assert scan_data["ready"] is False

    # 4. Run Station 11 Transcript Processor on the REAL 91-page Holland v. Stapley transcript (or synthetic fallback if sandboxed)
    try:
        has_real_holland = REAL_HOLLAND_PDF.exists()
    except OSError:
        has_real_holland = False
    pdf_bytes = REAL_HOLLAND_PDF.read_bytes() if has_real_holland else _fallback_transcript_pdf()
    pr = client.post(
        f"/api/v2/cases/{cid}/m6/transcript/parse",
        files={"file": ("Examination_Paul_Stapley.pdf", pdf_bytes, "application/pdf")},
    )
    assert pr.status_code == 200
    pdata = pr.json()
    assert "Paul Martin Stapley" in pdata["witness"]
    assert len(pdata["open_requests"]) >= 2
    assert len(pdata["objections"]) >= 1
    assert len(pdata["admissions"]) >= 2
    assert len(pdata["conflicts"]) >= 1

    if has_real_holland:
        # Verify full 91-page real transcript fidelity
        assert len(pdata["concordance_pages_stripped"]) == 10  # pp. 82-91 stripped
        assert pdata["total_questions_parsed"] >= 150
        assert len(pdata["objections"]) >= 20
        req_titles = " ".join(r["title"] for r in pdata["open_requests"]).lower()
        assert "sub-brokers" in req_titles
        assert "b1.1" in req_titles
        assert "c11" in req_titles

    # 5. Commit accepted items and verify Case Binder compiles Section 9 Read-Ins & Objections
    cm = client.post(
        f"/api/v2/cases/{cid}/m6/transcript/commit",
        json={
            "order_id": pdata["order_id"],
            "accepted_admission_ids": [a["id"] for a in pdata["admissions"][:5]],
            "accepted_request_ids": [r["id"] for r in pdata["open_requests"]],
            "accepted_objection_ids": [o["id"] for o in pdata["objections"][:5]],
            "accepted_conflict_ids": [c["id"] for c in pdata["conflicts"]],
        },
    )
    assert cm.status_code == 200
    assert cm.json()["committed"]["open_requests"] >= 2

    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        binder_bytes, _ = binder_compiler.compile_case_binder_pdf(db, case)
    with fitz.open(stream=binder_bytes, filetype="pdf") as bpdf:
        full_binder = "\n".join(p.get_text("text") for p in bpdf)
        assert "discovery read-ins, open requests & objection log" in full_binder.lower()
        assert "paul martin stapley" in full_binder.lower()


def test_pending_jurisdiction_detection_never_auto_switches(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "posture": "pre_suit", "unlock_prep": True})

    # Story mentions British Columbia / BCFSA / Notice of Civil Claim while case is TX
    res = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "I filed a Notice of Civil Claim in the Supreme Court of British Columbia after a false BCFSA filing in Vancouver."},
    )
    assert res.status_code == 200
    pj = res.json().get("pending_jurisdiction")
    assert pj is not None
    assert pj["code"] == "BC"
    assert len(pj["signals"]) >= 1

    # Case jurisdiction MUST NOT have silently switched!
    c_before = client.get(f"/api/v2/cases/{cid}").json()
    assert c_before["jurisdiction"] == "TX"

    # Explicit 1-tap user confirmation switches to BC and clears pending_jurisdiction
    c_after = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"jurisdiction": "BC", "court_tier": "supreme"}).json()
    assert c_after["jurisdiction"] == "BC"
    s02_after = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    assert s02_after.get("pending_jurisdiction") is None


def test_bc_zero_tx_leak_in_pipeline_and_defendant_party_fallback(client):
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"jurisdiction": "BC", "role": "plaintiff", "court_tier": "supreme", "posture": "pre_suit", "unlock_prep": True},
    )

    # 1. BC story with corporate defendant -> fallback must extract Defendant party as PENDING
    s02 = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "I am suing Pacific Coast Realty Ltd. for defamation after a false BCFSA termination filing on 2023-11-07."},
    ).json()
    def_parties = [p for p in s02["parties"] if p["side"] == "defendant"]
    assert len(def_parties) >= 1
    assert "Pacific Coast Realty" in def_parties[0]["name"]
    assert def_parties[0]["confirmed"] is False

    # 2. BC /pipeline must have ZERO TX leaks ("TRCP", "eFileTexas") and real BCSC Applications
    pipe = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    blob = str(pipe)
    assert "TRCP" not in blob
    assert "eFileTexas" not in blob
    rules = " ".join(m["rule"] for m in pipe["motion_triggers"])
    assert "Rule 3-8" in rules
    assert "Rule 7-1(18)" in rules
    assert "Rule 8-1" in rules
