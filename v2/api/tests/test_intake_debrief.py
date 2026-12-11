"""Tests for the non-UPL Clerical Intake Debrief parser & explicit-confirmation apply flow."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app
from app.services.llm_extractor import filter_and_verify_debrief, run_clerical_intake_debrief


def test_debrief_pii_shield_and_offline_clerical_parse():
    user_text = (
        "I live in Travis County, Texas. My landlord Apex Residential LLC served me with "
        "eviction papers on 2026-06-05 in Justice Court, Precinct 5, Travis County, Texas. "
        "Case No. JP5-26-09112. My SSN is 123-45-6789 and they claim I owe $1,850.00. "
        "I sent a leak repair request on 2026-05-12."
    )
    res = run_clerical_intake_debrief(user_text, user_name="Jordan Vance", api_key_override="")
    assert res["status"] == "ok"
    assert res["pii_masked_before_send"] >= 1
    assert "123-45-6789" not in res["redacted_input_preview"]

    data = res["data"]
    assert data["detected_rule_pack"] == "tx_trcp"
    assert data["state_or_jurisdiction"].lower() == "texas"
    assert "travis county" in data["county_or_city"].lower()
    assert data["case_number"] == "JP5-26-09112"
    assert data["user_role"] == "defendant"
    assert data["date_served_iso"] == "2026-06-05"
    assert any(m["amount_usd"] == 1850.0 for m in data["money_amounts"])
    assert any(t["date_iso"] == "2026-05-12" for t in data["timeline_events"])

    # Verify 100% verbatim .gov judicial standards map is populated
    standards = res.get("judicial_standards_map") or []
    assert len(standards) >= 3
    for s in standards:
        assert len(s["verbatim_quote"]) >= 40
        assert s["source_url"].startswith("https://")
        assert s["citation"]
        assert s["required_elements_checklist"]
    assert res["roadmap_overview"]["pack_is_state_specific"] is True


def test_debrief_routes_to_texas_gov_sqlite_judicial_standards():
    res = run_clerical_intake_debrief(
        "I want to pursue a contract claim against Lone Star Builders LLC for $4,500 after a dispute on 2026-04-10.",
        user_name="Alex Rivera",
        api_key_override="",
    )
    assert res["status"] == "ok"
    assert res["data"]["detected_rule_pack"] == "tx_trcp"
    assert res["roadmap_overview"]["pack_is_state_specific"] is True
    standards = res["judicial_standards_map"]
    assert len(standards) >= 3
    assert all(s["source_url"].startswith("https://") for s in standards)
    assert any("Tex." in s["citation"] for s in standards)


def test_debrief_layer2_drops_hallucinations_and_layer3_blocks_upl():
    user_text = "I am in Austin, Texas and received a letter from Oakwood Rentals on 2026-07-01."
    fake_llm_json = {
        "state_or_jurisdiction": "Texas",
        "county_or_city": "Fictional County",  # Hallucinated — must be dropped!
        "court_name": "Supreme Court of Mars",  # Hallucinated — must be dropped!
        "case_number": "FAKE-9999",  # Hallucinated — must be dropped!
        "other_party_name": "Oakwood Rentals",  # Grounded — must survive!
        "user_role": "defendant",
        "language": "en",
        "case_arena_label": "Constructive Eviction & Retaliation",  # UPL diagnosis — must be scrubbed!
        "date_served_iso": "2026-07-01",
        "date_served_quote": "received a letter from Oakwood Rentals on 2026-07-01",
        "timeline_events": [
            {
                "date_iso": "2026-07-01",
                "title": "You should file a counterclaim immediately",  # UPL — must be blocked!
                "exact_quote": "received a letter from Oakwood Rentals on 2026-07-01",
            },
            {
                "date_iso": "2026-01-01",
                "title": "Signed lease",
                "exact_quote": "signed the lease on January 1, 2026",  # Ungrounded — must be dropped!
            },
        ],
        "money_amounts": [],
        "plain_summary": "You have a strong winning case and their notice is invalid.",  # UPL — must be replaced!
        "missing_basic_questions": [
            "Which county in Texas is this in?",  # Safe factual question — must survive!
            "Should you file a motion to dismiss or counterclaim?",  # UPL — must be blocked!
        ],
    }
    verified = filter_and_verify_debrief(fake_llm_json, user_text)
    assert verified["state_or_jurisdiction"] == "Texas"
    assert verified["other_party_name"] == "Oakwood Rentals"
    assert verified["county_or_city"] == ""
    assert verified["court_name"] == ""
    assert verified["case_number"] == ""
    assert verified["timeline_events"] == []
    assert "winning" not in verified["plain_summary"].lower()
    assert "invalid" not in verified["plain_summary"].lower()
    assert "retaliation" not in verified["case_arena_label"].lower()
    assert verified["missing_basic_questions"] == ["Which county in Texas is this in?"]
    assert verified["filter_stats"]["rejected_ungrounded"] >= 4
    assert verified["filter_stats"]["blocked_upl"] >= 4


def test_debrief_api_parse_is_readonly_and_apply_tags_unverified():
    with TestClient(app) as client:
        c = client.get("/api/cases/default").json()
        cid = c["id"]
        orig_case_no = c["case_number"]
        orig_tl_count = len(c["timeline_events"])

        # 1) Parse must be 100% read-only
        parse_resp = client.post(
            f"/api/cases/{cid}/debrief/parse",
            json={
                "debrief_text": (
                    "I am in Travis County, Texas. My landlord Summit Properties LLC served me "
                    "court papers on 2026-08-10 in Justice Court, Precinct 5, Travis County, Texas. "
                    "Case No. JP5-26-77881. I emailed them about a water leak on 2026-07-20."
                ),
                "user_name": "Jordan Vance",
            },
        )
        assert parse_resp.status_code == 200
        body = parse_resp.json()
        assert body["status"] == "ok"
        assert body["data"]["detected_rule_pack"] == "tx_trcp"

        # Confirm zero DB changes happened during /parse
        after_parse = client.get("/api/cases/default").json()
        assert after_parse["case_number"] == orig_case_no
        assert len(after_parse["timeline_events"]) == orig_tl_count

        # 2) Explicit Apply updates ONLY user-checked items and tags timeline entries as Unverified
        apply_resp = client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_rule_pack": True,
                "detected_rule_pack": "tx_trcp",
                "apply_language": True,
                "language": "en",
                "apply_role_and_parties": True,
                "user_role": "defendant",
                "user_name": "Jordan Vance",
                "other_party_name": "Summit Properties LLC",
                "apply_court_and_case": True,
                "court_name": "Justice Court, Precinct 5, Travis County, Texas",
                "case_number": "JP5-26-77881",
                "apply_served_date": True,
                "date_served_iso": "2026-08-10",
                "timeline_events": [
                    {
                        "date_iso": "2026-07-20",
                        "title": "Sent email regarding water leak",
                        "exact_quote": "I emailed them about a water leak on 2026-07-20",
                    }
                ],
            },
        )
        assert apply_resp.status_code == 200
        updated = apply_resp.json()
        assert updated["jurisdiction_id"] == "tx_trcp"
        assert updated["case_number"] == "JP5-26-77881"
        assert updated["plaintiff_name"] == "Summit Properties LLC"
        assert updated["defendant_name"] == "Jordan Vance"
        debrief_events = [t for t in updated["timeline_events"] if t["title"].startswith("[User Debrief — Unverified]")]
        assert len(debrief_events) == 1
        assert debrief_events[0]["linked_bates"] == ""


def test_lossless_9_bucket_presuit_tx_debrief_extracts_and_hydrates_all_rooms():
    """Reproduces every single gap from the real-world Texas pre-suit intake test and verifies zero drops."""
    intake_text = (
        "My name is Clifton Nowlin. This is a pre-suit matter in Dallas County District Court, Texas — "
        "not filed yet and nothing served. Defendants are Konami Digital Entertainment, Inc. and Konami Holdings Corp. "
        "I am requesting a jury demand and monetary relief under $250,000 (TRCP 47(c)(1)). "
        "My claims are DTPA, Breach of Contract, Breach of Express Warranty, Fraud, Negligent Misrepresentation, and Conversion. "
        "Key dates in 2026: On April 29 I purchased the licensed digital items and paid $1,000.00. "
        "On August 13 my account was locked without refund. "
        "On September 14 I sent a Texas DTPA 60-day pre-suit notice letter by certified mail. "
        "My wife Sarah Nowlin witnessed the account lockout and support calls. "
        "Evidence: purchase receipts, email support logs, account ban screenshots, and certified mail green card."
    )

    with TestClient(app) as client:
        c = client.get("/api/cases/default").json()
        cid = c["id"]

        # Reset workspace to blank first so we verify clean lossless hydration from scratch
        client.post(f"/api/cases/{cid}/reset-blank")

        parse_resp = client.post(
            f"/api/cases/{cid}/debrief/parse",
            json={"debrief_text": intake_text},
        )
        assert parse_resp.status_code == 200
        d = parse_resp.json()["data"]

        # 1. User's own name extracted (NOT [MISSING: PLAINTIFF_NAME])
        assert d["user_name"] == "Clifton Nowlin"
        # 2. Both defendants preserved
        assert "Konami Digital Entertainment" in d["other_party_name"]
        assert "Konami Holdings" in d["other_party_name"]
        # 3. Court, TRCP 47 band, jury demand, pre-suit posture
        assert "Dallas County District Court" in d["court_name"]
        assert d["pre_suit"] is True
        assert d["date_served_iso"] == ""
        assert d["jury_demand"] is True
        assert "250,000" in d["relief_band"]
        # 4. Every key date captured (April 29, August 13, September 14) + auto-computed Nov 13 (DTPA +60d) with ZERO duplicates!
        tl_dates = [t["date_iso"] for t in d["timeline_events"]]
        assert "2026-04-29" in tl_dates
        assert "2026-08-13" in tl_dates
        assert "2026-09-14" in tl_dates
        assert "2026-11-13" in tl_dates
        assert len(tl_dates) == len(set(tl_dates))  # Zero duplicate dates!
        # 5. Statutory DTPA 60-day deadline computed deterministically
        stat_dls = d["statutory_deadlines"]
        assert any(dl["due_date_iso"] == "2026-11-13" and "17.505" in dl["rule_citation"] for dl in stat_dls)
        # 6. All 6 user-stated claims captured
        assert len(d["claims"]) == 6
        # 7. Spouse witness captured
        assert any("Sarah Nowlin" in w["name"] for w in d["witnesses"])
        # 8. $1,000 ledger amount captured (and $250,000 TRCP 47 band cap excluded!)
        assert any(m["amount_usd"] == 1000.0 for m in d["money_amounts"])
        assert not any(m["amount_usd"] == 250000.0 for m in d["money_amounts"])
        # 9. Evidence list captured for direct sync to Admissibility Plan
        assert len(d["evidence_mentions"]) >= 4

        # Apply once -> verify ALL downstream rooms hydrate cleanly with ZERO manual re-typing!
        apply_resp = client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_rule_pack": True,
                "detected_rule_pack": "tx_trcp",
                "apply_language": True,
                "language": "en",
                "apply_role_and_parties": True,
                "user_role": d["user_role"] or "plaintiff",
                "user_name": d["user_name"],
                "other_party_name": d["other_party_name"],
                "apply_court_and_case": True,
                "court_name": d["court_name"],
                "case_number": d["case_number"],
                "apply_pre_suit": True,
                "pre_suit": d["pre_suit"],
                "relief_band": d["relief_band"],
                "apply_jury_demand": True,
                "jury_demand": d["jury_demand"],
                "apply_served_date": False,
                "date_served_iso": "",
                "timeline_events": d["timeline_events"],
                "statutory_deadlines": d["statutory_deadlines"],
                "claims": d["claims"],
                "witnesses": d["witnesses"],
                "money_amounts": d["money_amounts"],
            },
        )
        assert apply_resp.status_code == 200
        hydrated = apply_resp.json()

        assert hydrated["plaintiff_name"] == "Clifton Nowlin"
        assert "Konami Digital Entertainment" in hydrated["defendant_name"]
        assert hydrated["pre_suit"] is True
        assert hydrated["jury_demand_filed"] is True
        assert "250,000" in hydrated["relief_band"]
        assert len(hydrated["claim_elements"]) == 6
        assert any("Sarah Nowlin" in w["name"] for w in hydrated["witnesses"])
        assert any(l["amount_cents"] == 100000 for l in hydrated["ledger_entries"])
        assert any(dl["due_date_iso"] == "2026-11-13" for dl in hydrated["deadlines"])
        # Pre-suit posture must NOT demand Date Served in Case Truth or Missing Fields Audit!
        assert "Pre-Suit" in hydrated["truth"]["served_date_display"]
        audit = client.get(f"/api/cases/{cid}/ai/audit").json()
        assert not any("Date Served" in g["field"] for g in audit["gaps"])
        # Re-applying the exact same debrief must create ZERO duplicate timeline rows!
        tl_before = len(hydrated["timeline_events"])
        apply_again = client.post(
            f"/api/cases/{cid}/debrief/apply",
            json={
                "apply_role_and_parties": True,
                "user_role": "plaintiff",
                "user_name": d["user_name"],
                "other_party_name": d["other_party_name"],
                "timeline_events": d["timeline_events"],
                "statutory_deadlines": d["statutory_deadlines"],
                "claims": d["claims"],
                "witnesses": d["witnesses"],
                "money_amounts": d["money_amounts"],
            },
        ).json()
        assert len(apply_again["timeline_events"]) == tl_before
        assert len(apply_again["claim_elements"]) == 6
        assert len(apply_again["witnesses"]) == len(hydrated["witnesses"])
        assert len(apply_again["ledger_entries"]) == len(hydrated["ledger_entries"])
