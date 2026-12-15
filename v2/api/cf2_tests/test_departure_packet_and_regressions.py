"""Acceptance & Regression Suite:
1. Departure Packet (.zip) + Printable Step Card PDF (TX & BC)
2. Tier Gate Enforcement — Baxter $63,500 TX Regression (JP locked > $20,000)
3. Multi-Defendant Extraction — Holland BC Regression (Dominion Lending Centres + Chris Stapley)
4. M10 BC Zero-Leak Sweep (S08, S09, Pipeline, Motions, Case Binder PDF, Departure Packet)
"""
from __future__ import annotations

import io
import zipfile
from unittest.mock import patch

import fitz
from fastapi.testclient import TestClient

from cf2 import intake
from cf2.db import SessionLocal
from cf2.main import app
from cf2.models import Case, Fact, Party


def _create_case(client: TestClient, jurisdiction: str = "TX", role: str = "plaintiff", tier: str = "county", county: str = "Travis") -> str:
    r = client.post("/api/v2/cases")
    assert r.status_code in (200, 201), r.text
    cid = r.json()["id"]
    r2 = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"jurisdiction": jurisdiction, "role": role, "posture": "pre_suit", "court_tier": tier, "county": county, "unlock_prep": True},
    )
    assert r2.status_code == 200, r2.text
    return cid


def test_baxter_63500_tx_tier_gate_and_departure_packet(monkeypatch):
    """Baxter $63,500 TX Regression:
    - Ledger > $20,000 MUST reject Justice Court ('jp') with 422 citing Tex. Gov't Code § 27.031.
    - County Court and District Court MUST succeed.
    - Departure Packet .zip MUST contain ordered PDFs + Step Card PDF with eFileTexas screens,
      filing code, fee/waiver, and receipt-return instructions.
    """
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    client = TestClient(app)
    cid = _create_case(client, jurisdiction="TX", role="plaintiff", tier="county", county="Dallas")

    # Seed Baxter's confirmed $63,500 damages ledger + parties
    with SessionLocal() as db:
        db.add(Party(case_id=cid, side="plaintiff", name="Baxter", is_user=True, confirmed=True))
        db.add(Party(case_id=cid, side="defendant", name="Apex Builders LLC", is_user=False, confirmed=True))
        db.add(
            Fact(
                case_id=cid,
                kind="money",
                fact_type="fact",
                money_role="damages",
                amount=63500.0,
                text="Unrepaired structural defects and breach damages ($63,500)",
                confirmed=True,
            )
        )
        db.commit()

    # 0. Departure packet MUST be blocked (422) if case is still on invalid 'jp' or blank tier with $63,500 ledger
    with SessionLocal() as db:
        c = db.get(Case, cid)
        assert c is not None
        c.court_tier = "jp"
        db.commit()
    r_zip_blocked_jp = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
    assert r_zip_blocked_jp.status_code == 422, f"Expected 422 blocking departure zip on JP/$63,500, got {r_zip_blocked_jp.status_code}"
    assert "20,000" in r_zip_blocked_jp.text

    with SessionLocal() as db:
        c = db.get(Case, cid)
        assert c is not None
        c.court_tier = ""
        db.commit()
    r_zip_blocked_blank = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
    assert r_zip_blocked_blank.status_code == 422, f"Expected 422 blocking departure zip on blank tier, got {r_zip_blocked_blank.status_code}"

    # 1. JP MUST be blocked at 422 because $63,500 > $20,000 cap
    r_jp = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"court_tier": "jp"})
    assert r_jp.status_code == 422, f"Expected 422 blocking JP on $63,500 ledger, got {r_jp.status_code}: {r_jp.text}"
    assert "20,000" in r_jp.text and "27.031" in r_jp.text

    # 2. County & District MUST succeed
    r_cty = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"court_tier": "county"})
    assert r_cty.status_code == 200, r_cty.text
    r_dist = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"court_tier": "district"})
    assert r_dist.status_code == 200, r_dist.text

    # 3. Download Departure Packet .zip (with TRCP 145 waiver selected)
    r_zip = client.get(
        f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip",
        params={"fee_mode": "fee_waiver", "service_method": "constable"},
    )
    assert r_zip.status_code == 200, r_zip.text
    assert r_zip.headers["content-type"] == "application/zip"

    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert names == [
            "00_STEP_CARD_TX_eFileTexas.pdf",
            "01_Original_Petition_LEAD.pdf",
            "02_Civil_Case_Information_Sheet_TRCP78a.pdf",
            "03_Request_for_Citation_TRCP99.pdf",
            "04_Statement_of_Inability_TRCP145.pdf",
        ], f"Unexpected TX departure packet order: {names}"

        # Verify every bundled file is a valid PDF
        for nm in names:
            raw = zf.read(nm)
            assert raw.startswith(b"%PDF"), f"{nm} is not a valid PDF"

        # Inspect Step Card PDF text for all 4 required operational blocks
        with fitz.open(stream=zf.read("00_STEP_CARD_TX_eFileTexas.pdf"), filetype="pdf") as pdf:
            card_txt = "\n".join(p.get_text() for p in pdf)
        assert "eFILETEXAS.GOV" in card_txt
        assert "$63,500.00" in card_txt
        assert "EXACT PORTAL SCREEN SEQUENCE" in card_txt
        assert "Original Petition" in card_txt
        assert "TRCP 145" in card_txt
        assert "WHAT RECEIPT TO BRING BACK TO COURTFORGE" in card_txt
        assert "Station 8" in card_txt

        # Verify user-accepted AcroForm pre-fill inside 01_Original_Petition_LEAD.pdf (editable, zero DOB/SSN prefill)
        with fitz.open(stream=zf.read("01_Original_Petition_LEAD.pdf"), filetype="pdf") as ppdf:
            widgets = {w.field_name: w.field_value for page in ppdf for w in (page.widgets() or [])}
        assert widgets.get("plaintiff_name") == "Baxter"
        assert widgets.get("defendant_name") == "Apex Builders LLC"
        assert widgets.get("county_name") == "Dallas"
        assert "63,500.00" in str(widgets.get("section_1") or "")
        assert not widgets.get("decl_dob")


def test_p0_discovery_fixes_tort_claims_salary_and_ulc_dedupe(monkeypatch):
    """P0 Discovery Regressions:
    - Bare 'Dallas County' / 'Bexar County' MUST NOT trigger Texas Tort Claims Act (ttca_180).
    - 'Service Corporation International (Canada) ULC' preserved without partial-prefix duplicate.
    - Annual salary ('$150,000 CAD per year') classified as 'quote' (context), not 'damages'.
    """
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    from cf2 import s03_analyzer
    # 1. Tort Claims Act false positive check
    assert "county" not in s03_analyzer._NOTICE_KEYWORDS["ttca_180"][1]

    # 2. ULC corporate dedupe + annual salary -> quote (not damages)
    client = TestClient(app)
    cid = _create_case(client, jurisdiction="BC", role="plaintiff", tier="supreme", county="Vancouver")
    bailey_text = (
        "My name is Donald Bailey. I am suing Service Corporation International (Canada) ULC "
        "in Vancouver for wrongful dismissal. I worked 17 years earning $150,000 CAD per year. "
        "I am claiming $23,077.00 CAD severance and $25,000.00 CAD aggravated damages."
    )
    fake_llm = {
        "status": "ok",
        "provider": "mock",
        "data": {
            "user_name": "Donald Bailey",
            "other_party_name": "Service Corporation International (Canada) ULC",
            "timeline_events": [],
            "money_amounts": [
                {"description": "Annual salary earning $150,000 CAD per year", "amount_usd": 150000, "entry_type": "damages", "exact_quote": "earning $150,000 CAD per year"},
                {"description": "Statutory severance damages", "amount_usd": 23077, "entry_type": "damages", "exact_quote": "$23,077.00 CAD severance"},
                {"description": "Aggravated damages", "amount_usd": 25000, "entry_type": "damages", "exact_quote": "$25,000.00 CAD aggravated damages"},
            ],
            "witnesses": [],
        },
    }
    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        with patch("cf2.intake.run_clerical_intake_debrief", return_value=fake_llm), \
             patch("cf2.ai_brain.extract_statements_and_conflicts", return_value={"statements": [], "conflicts": []}):
            intake.ingest_story(db, case, bailey_text, source="typed")
            db.commit()
        defs = [p.name for p in db.query(Party).filter(Party.case_id == cid, Party.side == "defendant").all()]
        assert len(defs) == 1, f"Expected 1 deduped ULC defendant, got {defs}"
        assert "ULC" in defs[0]
        money_facts = db.query(Fact).filter(Fact.case_id == cid, Fact.kind == "money").all()
        salary_row = next(f for f in money_facts if f.amount == 150000)
        assert salary_row.money_role == "quote", f"Salary must be quote/context, got {salary_row.money_role}"
        damages_sum = sum(f.amount for f in money_facts if f.money_role == "damages")
        assert damages_sum == 48077.0, f"Expected $48,077 damages (excluding $150k salary), got {damages_sum}"


def test_holland_bc_multi_defendant_extraction_and_zero_tx_leaks(monkeypatch):
    """Holland BC Regression:
    - Narrative mentioning Dominion Lending Centres AND Chris Stapley MUST extract BOTH
      as PENDING defendant party cards (even if LLM returns blank or only one).
    - Zero TX leaks ('TRCP', 'eFileTexas', 'Tex. Gov') across S08, S09, Pipeline,
      Binder PDF, and BC Departure Packet .zip.
    """
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")

    client = TestClient(app)
    cid = _create_case(client, jurisdiction="BC", role="plaintiff", tier="supreme", county="Vancouver")

    holland_narrative = (
        "I am suing Dominion Lending Centres and broker Chris Stapley in the Supreme Court of British Columbia "
        "in Vancouver for defamation and wrongful dismissal after they filed a false BCFSA complaint against me "
        "on November 7, 2023."
    )

    # Case A: LLM returns blank other_party_name -> deterministic multi-defendant extractor catches BOTH
    fake_llm_blank = {
        "status": "ok",
        "provider": "mock",
        "data": {
            "user_name": "Holland",
            "other_party_name": "",
            "timeline_events": [
                {"date_iso": "2023-11-07", "title": "False BCFSA complaint filed", "exact_quote": "filed a false BCFSA complaint on November 7, 2023"}
            ],
            "money_amounts": [],
            "witnesses": [],
        },
    }
    with SessionLocal() as db:
        case = db.get(Case, cid)
        assert case is not None
        with patch("cf2.intake.run_clerical_intake_debrief", return_value=fake_llm_blank), \
             patch("cf2.ai_brain.extract_statements_and_conflicts", return_value={"statements": [], "conflicts": []}):
            intake.ingest_story(db, case, holland_narrative, source="typed")
            db.commit()
        defs = [p for p in db.query(Party).filter(Party.case_id == cid, Party.side == "defendant").all()]
        def_names = [p.name for p in defs]
        assert any("dominion" in n.lower() for n in def_names), f"Missing Dominion defendant card: {def_names}"
        assert any("stapley" in n.lower() for n in def_names), f"Missing Stapley defendant card: {def_names}"
        assert all(not p.confirmed for p in defs), "Extracted defendants must start PENDING (confirmed=False)"

    # Verify S08, S09, and Pipeline have zero TX leaks
    r_s08 = client.get(f"/api/v2/cases/{cid}/stations/S08")
    assert r_s08.status_code == 200, r_s08.text
    s08_blob = r_s08.text
    for leak in ("TRCP", "eFileTexas", "Original Petition", "Justice Court"):
        assert leak not in s08_blob, f"TX leak '{leak}' found in BC S08 response"
    assert "Form 1" in s08_blob

    r_s09 = client.get(f"/api/v2/cases/{cid}/stations/S09")
    assert r_s09.status_code == 200, r_s09.text
    for leak in ("TRCP", "County Constable", "eFileTexas"):
        assert leak not in r_s09.text, f"TX leak '{leak}' found in BC S09 response"
    assert "Rule 4-3" in r_s09.text

    r_pipe = client.get(f"/api/v2/cases/{cid}/pipeline")
    assert r_pipe.status_code == 200, r_pipe.text
    for leak in ("TRCP", "eFileTexas"):
        assert leak not in r_pipe.text, f"TX leak '{leak}' found in BC pipeline"

    # Verify BC Binder PDF has BC non-UPL footer and zero Texas citations
    r_binder = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert r_binder.status_code == 200, r_binder.text
    with fitz.open(stream=r_binder.content, filetype="pdf") as bpdf:
        binder_txt = "\n".join(p.get_text() for p in bpdf)
    assert "BC LEGAL PROFESSION ACT" in binder_txt.upper()
    assert "TEX. GOV'T CODE" not in binder_txt.upper()

    # Verify BC Departure Packet .zip has BC Step Card + ordered BC Worksheets + zero TX footer leak
    r_zip = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
    assert r_zip.status_code == 200, r_zip.text
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        names = zf.namelist()
        assert names == [
            "00_STEP_CARD_BC_CSO.pdf",
            "01_Form_1_Notice_of_Civil_Claim_WORKSHEET.pdf",
            "02_Form_15_Affidavit_of_Personal_Service_WORKSHEET.pdf",
        ], f"Unexpected BC departure packet order: {names}"

        with fitz.open(stream=zf.read("00_STEP_CARD_BC_CSO.pdf"), filetype="pdf") as cpdf:
            card_txt = "\n".join(p.get_text() for p in cpdf)
        assert "BC COURT SERVICES ONLINE (CSO)" in card_txt
        assert "OFFICIAL PRESCRIBED BCSC FORMS REQUIRED" in card_txt
        assert "Unliquidated / General Damages" in card_txt
        assert "WHAT RECEIPT TO BRING BACK TO COURTFORGE" in card_txt
        assert "TRCP" not in card_txt

        # Verify BC worksheet PDF footer has no Texas Civil Form leak
        with fitz.open(stream=zf.read("01_Form_1_Notice_of_Civil_Claim_WORKSHEET.pdf"), filetype="pdf") as wpdf:
            ws_txt = "\n".join(p.get_text() for p in wpdf)
        assert "Texas Civil Form" not in ws_txt
        assert "BC Supreme Court Drafting Worksheet" in ws_txt
