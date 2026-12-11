"""Phase 1 Core Data Spine tests: canonical columns, timeline deduplication, and populated clean .docx filings."""
from __future__ import annotations

import io
from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def test_phase1_canonical_spine_and_populated_clean_petition_docx():
    with TestClient(app) as client:
        cid = client.get("/api/cases/default").json()["id"]
        client.post(f"/api/cases/{cid}/reset-blank")

        # 1. Seat pick + filer TRCP 57 contact details persist on server
        patched = client.patch(
            f"/api/cases/{cid}",
            json={
                "party_role": "plaintiff",
                "filer_address": "4412 Willow Bend Dr, Houston, TX 77035",
                "filer_phone": "(713) 555-0199",
                "filer_email": "maria.delgado@example.com",
            },
        )
        assert patched.status_code == 200
        c1 = patched.json()
        assert c1["pipeline_stage"] == "intake"
        assert c1["filer_address"] == "4412 Willow Bend Dr, Houston, TX 77035"
        assert c1["filer_phone"] == "(713) 555-0199"
        assert c1["filer_email"] == "maria.delgado@example.com"

        # 2. Apply intake debrief with county + small claims court + pre-suit + timeline + ledger + witness
        applied = client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_rule_pack": True,
                "detected_rule_pack": "tx_trcp",
                "apply_role_and_parties": True,
                "user_role": "plaintiff",
                "user_name": "Maria Delgado",
                "other_party_name": "Lone Star Roofing LLC and Brad Keller",
                "apply_court_and_case": True,
                "court_name": "small claims justice court",
                "county_name": "Harris County",
                "case_number": "",
                "apply_pre_suit": True,
                "pre_suit": True,
                "timeline_events": [
                    {
                        "date_iso": "2026-06-03",
                        "title": "Signed roof contract and paid $4,800 deposit",
                        "exact_quote": "On June 3, 2026 I signed a contract...",
                    },
                    {
                        "date_iso": "2026-08-05",
                        "title": "Requested $4,800 refund with no reply",
                        "exact_quote": "On August 5, 2026 I asked again...",
                    },
                ],
                "claims": [
                    {"claim_title": "Breach of Contract", "element_text": "Paid $4,800 deposit; crew never started work."}
                ],
                "witnesses": [{"name": "Tom Reyes", "role": "Neighbor / Fact Witness", "notes": "Saw no crew ever arrived."}],
                "money_amounts": [{"amount_usd": 4800.0, "description": "Unrefunded roof deposit", "entry_type": "expense"}],
            },
        )
        assert applied.status_code == 200
        c2 = applied.json()
        assert c2["county_name"] == "Harris County"
        assert "Harris County" in c2["court_name"]
        assert c2["court_tier"] == "jp_small_claims"
        assert c2["posture"] == "pre_suit"
        assert c2["pre_suit"] is True
        assert c2["pipeline_stage"] == "vault"

        # 3. Generate Original Petition .docx and verify populated facts, signature, honest caption, zero debug clutter
        docx_res = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={"template_id": "original_petition", "include_spanish_summary": False},
        )
        assert docx_res.status_code == 200
        doc = Document(io.BytesIO(docx_res.content))
        tbl_txt = "\n".join(cell.text for row in doc.tables[0].rows for cell in row.cells)
        body_txt = "\n".join(p.text for p in doc.paragraphs)

        assert "HARRIS COUNTY" in tbl_txt
        assert "To Be Assigned by Clerk" in tbl_txt
        assert "PRO-SE-001" not in tbl_txt

        assert "[MISSING: STATEMENT_OF_FACTS_AND_RELIEF]" not in body_txt
        assert "2026-06-03" in body_txt
        assert "Breach of Contract" in body_txt
        assert "$4,800.00" in body_txt
        assert "Tom Reyes" in body_txt
        assert "4412 Willow Bend Dr, Houston, TX 77035" in body_txt
        assert "(713) 555-0199" in body_txt
        assert "maria.delgado@example.com" in body_txt

        # Zero internal debug or hash clutter in court-facing filing
        assert "SHA-256" not in body_txt
        assert "Truth Check" not in body_txt
        assert "PROCEDURAL SOURCE NOTE" not in body_txt


def test_phase2_server_declared_evidence_auto_seals_on_vault_upload():
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(fitz.Point(60, 70), "LONE STAR ROOFING WORK CONTRACT — June 3, 2026 — $4,800 deposit")
    pdf_bytes = doc.tobytes()
    doc.close()

    with TestClient(app) as client:
        cid = client.get("/api/cases/default").json()["id"]
        client.post(f"/api/cases/{cid}/reset-blank")

        # 1. Gate A saves declared evidence items directly to the server database
        res = client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_role_and_parties": True,
                "user_role": "plaintiff",
                "user_name": "Maria Delgado",
                "other_party_name": "Lone Star Roofing LLC",
                "apply_court_and_case": True,
                "court_name": "Justice Court",
                "county_name": "Harris County",
                "court_tier": "jp_small_claims",
                "apply_pre_suit": True,
                "pre_suit": True,
                "evidence_mentions": ["Signed roofing contract", "Text messages with Brad Keller"],
            },
        )
        assert res.status_code == 200
        decl = res.json()["declared_evidence"]
        assert len(decl) == 2
        assert all(d["status"] == "pending" for d in decl)

        # 2. Uploading Roof_Contract.pdf to Vault auto-matches & seals "Signed roofing contract" -> EX-001!
        up = client.post(
            f"/api/cases/{cid}/evidence",
            files={"file": ("Roof_Contract.pdf", pdf_bytes, "application/pdf")},
        )
        assert up.status_code == 201
        after = client.get(f"/api/cases/{cid}").json()["declared_evidence"]
        by_lbl = {d["label"]: d for d in after}
        assert by_lbl["Signed roofing contract"]["status"] == "sealed"
        assert by_lbl["Signed roofing contract"]["matched_bates"] == "EX-001"
        assert by_lbl["Text messages with Brad Keller"]["status"] == "pending"


def test_phase3_unified_draft_filing_gate_b_and_final_docx():
    with TestClient(app) as client:
        cid = client.get("/api/cases/default").json()["id"]
        client.post(f"/api/cases/{cid}/reset-blank")
        client.patch(
            f"/api/cases/{cid}",
            json={
                "party_role": "plaintiff",
                "plaintiff_name": "Maria Delgado",
                "defendant_name": "Lone Star Roofing LLC",
                "court_name": "Harris County Justice Court",
                "county_name": "Harris County",
                "court_tier": "jp_small_claims",
                "pre_suit": True,
                "filer_address": "4412 Willow Bend Dr, Houston, TX 77035",
                "filer_email": "maria@example.com",
            },
        )

        # 1. Create a DraftFiling on the server
        cr = client.post(
            f"/api/cases/{cid}/draft-filings",
            json={
                "option_id": "tx_original_petition",
                "backend_template_id": "original_petition",
                "title": "Original Petition (Civil Claim)",
                "rule_citation": "TRCP 502.2",
                "fact_bullets": ["Paid $4,800 deposit on June 3, 2026; crew never showed up."],
                "include_unsworn_declaration": True,
            },
        )
        assert cr.status_code == 201
        case_after = cr.json()
        assert case_after["pipeline_stage"] == "library"
        assert len(case_after["draft_filings"]) == 1
        fid = case_after["draft_filings"][0]["id"]

        # 2. Server Gate B MUST block promotion until Separate-PDF rule is confirmed (422)
        blk = client.post(f"/api/cases/{cid}/draft-filings/{fid}/promote")
        assert blk.status_code == 422
        assert blk.json()["detail"]["code"] == "GATE_B_INCOMPLETE"

        # 3. Confirm Separate-PDF rule -> Gate B passes -> promotes to FINAL and advances pipeline_stage to clerk!
        up = client.patch(
            f"/api/cases/{cid}/draft-filings/{fid}",
            json={"confirmed_separate_pdf_rule": True},
        )
        assert up.status_code == 200
        prom = client.post(f"/api/cases/{cid}/draft-filings/{fid}/promote")
        assert prom.status_code == 200
        promoted_case = prom.json()
        assert promoted_case["draft_filings"][0]["status"] == "final"
        assert promoted_case["pipeline_stage"] == "clerk"

        # 4. Export .docx linked to that FINAL DraftFiling -> uses exact fact bullets, includes § 132.001, removes DRAFT watermark!
        docx_res = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={
                "template_id": "original_petition",
                "include_spanish_summary": False,
                "draft_filing_id": fid,
            },
        )
        assert docx_res.status_code == 200
        assert "FINAL_EFILE_READY" in docx_res.headers.get("content-disposition", "")
        doc = Document(io.BytesIO(docx_res.content))
        body = "\n".join(p.text for p in doc.paragraphs)
        assert "Paid $4,800 deposit on June 3, 2026; crew never showed up." in body
        assert "132.001" in body
        assert "(DRAFT — NOT FILED)" not in body


def test_llm_free_rein_preserves_clean_paraphrase_and_blocks_upl():
    """Gemini free-rein mode preserves clean paraphrased timeline/evidence/money while still blocking UPL."""
    from app.services.llm_extractor import filter_and_verify_debrief

    raw_story = (
        "My name is Marcus Vega in Harris County. On March 15 I signed a $9,600 roof contract with "
        "Apex Roofing LLC and paid a $4,800 deposit by Zelle. They never showed up. I have the contract, "
        "Zelle receipt, and text messages."
    )
    gemini_raw = {
        "user_name": "Marcus Vega",
        "other_party_name": "Apex Roofing LLC",
        "county_or_city": "Harris County",
        "court_name": "Justice Court, Harris County, Texas",
        "user_role": "plaintiff",
        "pre_suit": True,
        "timeline_events": [
            {
                "date_iso": "2026-03-15",
                "title": "Signed roof replacement contract and paid $4,800 Zelle deposit",
                "description": "Plaintiff entered into a $9,600 contract and paid a $4,800 deposit.",
                "exact_quote": "On March 15 I signed a $9,600 roof contract",
            },
            {
                "date_iso": "2026-03-16",
                "title": "You should sue them immediately for treble damages",
                "description": "I recommend filing for fraud.",
                "exact_quote": "",
            },
        ],
        "money_amounts": [
            {
                "amount_usd": 4800,
                "description": "Unreturned roofing deposit paid via Zelle",
                "entry_type": "demand",
                "exact_quote": "$4,800 deposit",
            },
            {
                "amount_usd": 9600,
                "description": "Total roof replacement contract price",
                "entry_type": "offer",
                "exact_quote": "$9,600 roof contract",
            },
        ],
        "evidence_mentions": [
            "Signed roofing contract",
            "Zelle deposit receipt ($4,800)",
            "Text message thread with contractor",
        ],
    }

    cleaned = filter_and_verify_debrief(gemini_raw, raw_story, llm_free_rein=True)
    # Clean paraphrased timeline preserved; UPL item blocked
    assert len(cleaned["timeline_events"]) == 1
    assert "Signed roof replacement contract" in cleaned["timeline_events"][0]["title"]
    assert cleaned["filter_stats"]["blocked_upl"] >= 1
    # Clean evidence labels preserved without chopping
    assert "Signed roofing contract" in cleaned["evidence_mentions"]
    assert "Zelle deposit receipt ($4,800)" in cleaned["evidence_mentions"]
    # Demand vs offer roles preserved
    types = {m["amount_usd"]: m["entry_type"] for m in cleaned["money_amounts"]}
    assert types[4800.0] == "demand"
    assert types[9600.0] == "offer"


def test_strict_1_to_1_vault_declared_evidence_matching():
    """Uploading Roof_Contract.pdf seals ONLY the contract row, never deposit receipt or text messages."""
    from app.services.matrix_orchestrator import score_declared_evidence_match

    # Even if a PDF body mentions deposit/texts, scoring only inspects filename + summary
    s_contract = score_declared_evidence_match("Signed roofing contract", "Roof_Contract.pdf", "Contract for roof work")
    s_receipt = score_declared_evidence_match("Zelle deposit receipt", "Roof_Contract.pdf", "Contract for roof work")
    s_texts = score_declared_evidence_match("Text messages with contractor", "Roof_Contract.pdf", "Contract for roof work")
    assert s_contract > 0
    assert s_receipt == 0
    assert s_texts == 0

    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        fitz.Point(60, 70),
        "ROOFING CONTRACT between Marcus Vega and Apex Roofing LLC. "
        "Deposit receipt $4,800 via Zelle. Text messages confirmed schedule.",
    )
    pdf_bytes = doc.tobytes()
    doc.close()

    with TestClient(app) as client:
        cid = client.get("/api/cases/default").json()["id"]
        client.post(f"/api/cases/{cid}/reset-blank")
        client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_role_and_parties": True,
                "user_role": "plaintiff",
                "user_name": "Marcus Vega",
                "other_party_name": "Apex Roofing LLC",
                "apply_court_and_case": True,
                "county_name": "Harris County",
                "court_tier": "jp_small_claims",
                "court_name": "Justice Court, Harris County, Texas",
                "evidence_mentions": [
                    "Signed roofing contract",
                    "Zelle deposit receipt",
                    "Text messages with contractor",
                ],
            },
        )

        # Upload a PDF whose body mentions deposit and text messages, but filename is Roof_Contract.pdf
        up = client.post(
            f"/api/cases/{cid}/evidence",
            files={"file": ("Roof_Contract.pdf", pdf_bytes, "application/pdf")},
            data={"summary": "Signed roofing contract", "source_origin": "my_proof"},
        )
        assert up.status_code == 201
        refreshed = client.get(f"/api/cases/{cid}").json()
        by_lbl = {de["label"]: de for de in refreshed["declared_evidence"]}
        assert by_lbl["Signed roofing contract"]["status"] == "sealed"
        assert by_lbl["Signed roofing contract"]["matched_bates"] == "EX-001"
        assert by_lbl["Zelle deposit receipt"]["status"] == "pending"
        assert by_lbl["Text messages with contractor"]["status"] == "pending"


def test_gate_c_receipt_enforcement_and_petition_damages_filter():
    """Gate C blocks receipt logging without FINAL draft (unless filed_outside_app), saves cause no., and filters offer from damages."""
    with TestClient(app) as client:
        cid = client.get("/api/cases/default").json()["id"]
        client.post(f"/api/cases/{cid}/reset-blank")

        # Apply Gate A with both a demand ($4,800) and an offer/contract total ($9,600)
        client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_role_and_parties": True,
                "user_role": "plaintiff",
                "user_name": "Marcus Vega",
                "other_party_name": "Apex Roofing LLC",
                "apply_court_and_case": True,
                "county_name": "Harris County",
                "court_tier": "jp_small_claims",
                "court_name": "Justice Court, Harris County, Texas",
                "apply_pre_suit": True,
                "pre_suit": True,
                "money_amounts": [
                    {"amount_usd": 4800, "description": "Unreturned deposit", "entry_type": "demand"},
                    {"amount_usd": 9600, "description": "Total contract price", "entry_type": "offer"},
                ],
            },
        )

        # 1. Gate C MUST reject receipt when no FINAL draft exists and filed_outside_app is False
        blk = client.post(
            f"/api/cases/{cid}/efile/receipts",
            json={
                "filing_title": "Original Petition",
                "portal_name": "eFileTexas.gov",
                "envelope_number": "ENV-111222",
            },
        )
        assert blk.status_code == 422

        # 2. Create & promote a DraftFiling through Gate B
        cr = client.post(
            f"/api/cases/{cid}/draft-filings",
            json={
                "option_id": "tx_original_petition",
                "backend_template_id": "original_petition",
                "title": "Original Petition",
                "rule_citation": "TRCP 502.2",
                "fact_bullets": ["Paid $4,800 deposit on March 15, 2026."],
            },
        )
        fid = cr.json()["draft_filings"][0]["id"]
        client.patch(f"/api/cases/{cid}/draft-filings/{fid}", json={"confirmed_separate_pdf_rule": True})
        assert client.post(f"/api/cases/{cid}/draft-filings/{fid}/promote").status_code == 200

        # 3. Verify .docx Damages section claims $4,800 demand and does NOT double-count $9,600 offer
        docx_res = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={"template_id": "original_petition", "include_spanish_summary": False, "draft_filing_id": fid},
        )
        assert docx_res.status_code == 200
        doc = Document(io.BytesIO(docx_res.content))
        body = "\n".join(p.text for p in doc.paragraphs)
        assert "$4,800.00" in body
        assert "$9,600.00" not in body

        # 4. Gate C succeeds now -> saves assigned_cause_number, marks draft filed, transitions posture & free_roam
        ok = client.post(
            f"/api/cases/{cid}/efile/receipts",
            json={
                "filing_title": "Original Petition",
                "portal_name": "eFileTexas.gov",
                "envelope_number": "ENV-884422",
                "assigned_cause_number": "26-JDC1-00419",
            },
        )
        assert ok.status_code == 201
        final_case = client.get(f"/api/cases/{cid}").json()
        assert final_case["case_number"] == "26-JDC1-00419"
        assert final_case["posture"] == "filed"
        assert final_case["pre_suit"] is False
        assert final_case["pipeline_stage"] == "free_roam"
        assert final_case["draft_filings"][0]["status"] == "filed"
