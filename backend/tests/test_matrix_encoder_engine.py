"""End-to-end test for all 5 Phases of the Core Matrix Engine + 5-Role Local Encoder + State .gov SQLite Rule Packs."""
from __future__ import annotations

import io
from docx import Document
from fastapi.testclient import TestClient
import pymupdf

from app.main import app


def _make_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        pg = doc.new_page()
        y = 72.0
        for line in text.splitlines():
            pg.insert_text((56, y), line[:100], fontsize=10.5)
            y += 15.0
    out = doc.tobytes()
    doc.close()
    return out


def test_five_phase_matrix_and_encoder_engine_end_to_end():
    client = TestClient(app)
    cid = client.get("/api/cases/default").json()["id"]
    client.post(f"/api/cases/{cid}/reset-blank")
    client.patch(f"/api/cases/{cid}", json={"jurisdiction_id": "tx_trcp", "party_role": "defendant"})

    # Phase 1 & 2: Drop realistic Exhibits D-1 (Lease + synthetic SSN), D-2 (Zelle $1,650 PAID + Acct#),
    # D-3 (Emails with leak+notice+repair), and P-1 (Opposing Petition claiming $1,650 unpaid & never received notice)
    d1_pdf = _make_pdf_bytes([
        "RESIDENTIAL LEASE AGREEMENT\nDate: 2025-06-01\nMonthly Rent: $1,650.00\nSecurity Deposit: $1,650.00",
        "Landlord shall complete roof and ceiling repair after written notice under Texas Property Code 92.056.",
        "TENANT SSN (TEST): 123-45-6789\nSigned 2025-06-01",
    ])
    d2_pdf = _make_pdf_bytes([
        "BANK ZELLE PAYMENT CONFIRMATION\nDate: 2026-03-01\nStatus: PAID / SETTLED\n"
        "Account: 4400112233444819\nAmount: $1,650.00\nMarch 2026 rent paid in full to Oakridge Rentals LLC."
    ])
    d3_eml = (
        "From: jordan@example.com\nTo: management@oakridge.example\nDate: Tue, 10 Mar 2026 16:45:00 -0600\n"
        "Subject: Ceiling Leak Notice\n\n"
        "=== EMAIL 1 (2026-02-14) ===\n"
        "This email is formal written notice of a roof and ceiling leak in Apt 2B. Please schedule urgent repair.\n\n"
        "=== EMAIL 2 (2026-03-02) ===\n"
        "Second written notice: the ceiling leak is still dripping water onto the sofa and needs repair.\n"
    ).encode("utf-8")
    p1_pdf = _make_pdf_bytes([
        "PLAINTIFF'S ORIGINAL PETITION FOR EVICTION AND DAMAGES\nDate Filed: 2026-03-20\n"
        "Defendant failed to pay March 2026 rent leaving $1,650.00 unpaid.\n"
        "Plaintiff states that Plaintiff never received notice of any ceiling water leak problem.",
        "RENT LEDGER\n2026-03-01 March Rent: $1,650.00 UNPAID\n2026-03-18 Alleged Damage: $400.00 UNPAID",
    ])

    r1 = client.post(f"/api/cases/{cid}/evidence/intake", files={"file": ("D-1_Signed_Lease_2025.pdf", d1_pdf, "application/pdf")})
    assert r1.status_code == 201, r1.text
    r2 = client.post(f"/api/cases/{cid}/evidence/intake", files={"file": ("D-2_Bank_Zelle_Receipt_Mar2026.pdf", d2_pdf, "application/pdf")})
    assert r2.status_code == 201, r2.text
    r3 = client.post(f"/api/cases/{cid}/evidence/intake", files={"file": ("D-3_Emails_Leak_Notices.eml", d3_eml, "message/rfc822")})
    assert r3.status_code == 201, r3.text
    r4 = client.post(f"/api/cases/{cid}/evidence/intake", files={"file": ("P-1_Landlord_Petition_Ledger.pdf", p1_pdf, "application/pdf")})
    assert r4.status_code == 201, r4.text

    case_data = r4.json()["case"]
    evs = {e["trial_exhibit_label"]: e for e in case_data["evidence_items"]}
    assert "D-1" in evs and evs["D-1"]["page_count"] == 3 and evs["D-1"]["pii_flag_count"] >= 1
    assert "D-2" in evs and evs["D-2"]["pii_flag_count"] >= 1
    assert "P-1" in evs and evs["P-1"]["source_origin"] == "opposing_side"

    ms = case_data["matrix_summary"]
    # Role 1: Backend Auto-Track Detector
    assert ms["auto_track"]["detected_arena"] == "eviction_housing"
    # Role 2: KeyBERT Verbatim Keyphrases extracted per exhibit
    assert len(ms["keyphrases_by_bates"].get(evs["D-3"]["bates_number"], [])) >= 2
    # Role 3: Auto-Detected Impeachment Clashes (BOTH Dollar Payment Clash & Semantic Denial Clash!)
    clash_types = {c["clash_type"] for c in ms["detected_clashes"]}
    assert "dollar_payment" in clash_types, ms["detected_clashes"]
    assert "semantic_denial" in clash_types, ms["detected_clashes"]

    # Phase 3: M11 Word-Group & Whole-Case Count FTS5 Query + State .gov Rule Cross-Ref
    r_wg = client.post(
        f"/api/cases/{cid}/matrix/word-groups/query",
        json={"terms": ["leak", "notice", "repair"], "match_mode": "any"},
    )
    assert r_wg.status_code == 200, r_wg.text
    wg = r_wg.json()
    assert wg["total_hits"] >= 6
    assert wg["exhibit_spread"] >= 2
    assert any("92.056" in r["citation"] for r in wg["matched_gov_rules"])

    # Phase 3: 1-Click Confirm Extracted Date -> M2 Timeline & Dollar -> M3 Ledger
    assert len(ms["proposed_dates"]) >= 1
    assert len(ms["proposed_amounts"]) >= 1
    r_conf_d = client.post(f"/api/cases/{cid}/matrix/facts/{ms['proposed_dates'][0]['id']}/confirm")
    assert r_conf_d.status_code == 200 and len(r_conf_d.json()["timeline_events"]) >= 1
    r_conf_a = client.post(f"/api/cases/{cid}/matrix/facts/{ms['proposed_amounts'][0]['id']}/confirm")
    assert r_conf_a.status_code == 200 and len(r_conf_a.json()["ledger_entries"]) >= 1

    # Phase 4: Role 4 State .gov SQLite Rule Pack Hybrid Search + Explicit Law Library Unlock into Clerk
    r_rules = client.get(f"/api/cases/{cid}/matrix/rules/search?q=ceiling+leak+repair+notice")
    assert r_rules.status_code == 200
    rules = r_rules.json()["rules"]
    assert len(rules) >= 1 and "92.056" in rules[0]["citation"]
    assert rules[0]["source_url"].startswith("https://") and rules[0]["source_location"]

    r_unl = client.post(
        f"/api/cases/{cid}/matrix/templates/unlock",
        json={
            "template_id": "original_answer",
            "title": "TX Written Answer & Habitability Counterclaim",
            "rule_citation": "Tex. Prop. Code § 92.056",
            "source_url": rules[0]["source_url"],
        },
    )
    assert r_unl.status_code == 201
    assert any(u["template_id"] == "original_answer" for u in r_unl.json()["matrix_summary"]["unlocked_templates"])

    # Phase 5: Official AO 187 / LACIV 137 Exhibit Matrix .docx Export + Foundation Bench Card
    r_docx = client.post(f"/api/cases/{cid}/drafts/docx", json={"template_id": "exhibit_list"})
    assert r_docx.status_code == 200
    doc = Document(io.BytesIO(r_docx.content))
    full_docx = "\n".join(p.text for p in doc.paragraphs)
    assert "TEXAS COURTROOM EXHIBIT LIST" in full_docx
    assert "Foundation Bench Card" in full_docx
    # Check 9-column official courtroom table (Ex#, Date, Description, Pp, Foundation, ID, Off., Ruling, Adm.)
    ex_tables = [t for t in doc.tables if len(t.columns) == 9]
    assert len(ex_tables) == 1
    assert ex_tables[0].rows[0].cells[0].text == "Ex. #"
    assert ex_tables[0].rows[0].cells[8].text == "Adm."

    client.post(f"/api/cases/{cid}/reset-blank")


def test_gemini_three_layer_filter_cage_blocks_hallucinations_upl_and_pii():
    from app.services.llm_extractor import _pack_masked_pages, filter_and_verify_extraction

    pages = [
        "Page one opening record signed on November 3, 2025. SSN: 123-45-6789.",
        "Witness Jane Doe stated under oath that the Mortgage Brokers Act governed her licensing on May 23, 2025.",
    ]

    # Layer 0: PII Shield masks SSN BEFORE text leaves for Gemini
    masked, red_cnt = _pack_masked_pages(pages)
    assert "123-45-6789" not in masked
    assert red_cnt >= 1
    assert "=== PAGE 1 ===" in masked and "=== PAGE 2 ===" in masked

    # Layer 2 (Verbatim Grounding) + Layer 3 (UPL Output Filter)
    simulated_llm_json = {
        "document_type": "Examination Transcript",
        "case_arena_label": "Mortgage Licensing Dispute",
        "neutral_summary": "You should file a motion to dismiss because you are likely to win in court.",
        "key_points": ["Mortgage Brokers Act", "totally invented phrase"],
        "people_and_entities": [
            {"name": "Jane Doe", "role": "Witness", "page_number": 1, "exact_quote": "Witness Jane Doe stated under oath"},
            {"name": "Ghost Lawyer", "role": "Counsel", "page_number": 2, "exact_quote": "Ghost Lawyer argued before the bench"},
        ],
        "timeline_dates": [
            {"date_iso": "2025-05-23", "title": "Licensing testimony", "page_number": 1, "exact_quote": "governed her licensing on May 23, 2025"},
            {"date_iso": "2024-01-01", "title": "Fake date", "page_number": 1, "exact_quote": "this quote does not exist anywhere"},
        ],
        "statutes_or_rules_cited": [
            {"citation": "Mortgage Brokers Act", "page_number": 2, "exact_quote": "the Mortgage Brokers Act governed her licensing"},
        ],
        "topic_clusters": [
            {"label": "Broker Licensing", "terms": ["Mortgage", "licensing", "fakewordxyz"]},
        ],
    }

    verified = filter_and_verify_extraction(simulated_llm_json, pages)
    # UPL advice scrubbed!
    assert verified["neutral_summary"] == ""
    assert verified["filter_stats"]["blocked_upl"] >= 1
    # Real quote accepted & page auto-corrected from 1 -> 2!
    assert len(verified["people_and_entities"]) == 1
    assert verified["people_and_entities"][0]["name"] == "Jane Doe"
    assert verified["people_and_entities"][0]["page_number"] == 2
    assert len(verified["timeline_dates"]) == 1
    assert verified["timeline_dates"][0]["date_iso"] == "2025-05-23"
    assert verified["timeline_dates"][0]["page_number"] == 2
    # Hallucinated items dropped!
    assert verified["key_points"] == ["Mortgage Brokers Act"]
    assert verified["filter_stats"]["rejected_ungrounded"] >= 3
    # Topic cluster stripped fake term, kept verified real terms
    assert verified["topic_clusters"][0]["terms"] == ["Mortgage", "licensing"]

