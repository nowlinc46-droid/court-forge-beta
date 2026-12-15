"""Tests proving all 9 Acceptance Checks for Foundational Petition & Answer Packet Gate Documents."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _setup_case(client, *, role="plaintiff", jur="TX", tier="county"):
    cid = client.post("/api/v2/cases").json()["id"]
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.role = role
        c.jurisdiction = jur
        c.court_tier = tier
        c.unlocked = [f"S{n:02d}" for n in range(1, 16)]
        db.commit()
    return cid


def test_check1_petition_cannot_green_from_cis_fee_or_exhibits_alone(client):
    cid = _setup_case(client, role="plaintiff", jur="TX", tier="county")

    # Upload CIS, fee receipt, and petition exhibits — NONE of these may green Original Petition or Stage 4!
    for kind, fname in [
        ("civil_case_info_sheet", "cis.pdf"),
        ("fee_receipt", "fee_receipt.pdf"),
        ("petition_exhibits", "contract_exhibit_a.pdf"),
    ]:
        r = client.post(
            f"/api/v2/cases/{cid}/stations/S08/companion",
            data={"doc_kind": kind},
            files={"file": (fname, b"%PDF-1.4 companion", "application/pdf")},
        )
        assert r.status_code == 200

    gates = {g["id"]: g for g in client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]}
    assert gates["civil_case_info_sheet"]["satisfied"] is True
    assert gates["fee_or_inability"]["satisfied"] is True
    assert gates["petition_exhibits"]["satisfied"] is True
    # Original Petition MUST remain unsatisfied (UNTESTED) until petition receipt/stamp is on file
    assert gates["original_petition"]["satisfied"] is False
    assert gates["original_petition"]["status"] == "UNTESTED"

    pipe = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    st4 = next(s for s in pipe["stages"] if s["id"] == "efile")
    assert st4["status"] != "done"


def test_check2_and_check3_service_3_distinct_states_and_defendant_incoming_citation(client):
    # Check 2: Plaintiff 3-state service chain (citation_request -> issued_citation -> return_of_service)
    cid = _setup_case(client, role="plaintiff", jur="TX", tier="county")

    r_req = client.post(f"/api/v2/cases/{cid}/stations/S09/citation-request", json={"requested_on": "2026-09-01"})
    assert r_req.status_code == 200
    assert r_req.json()["answer_clock"] is None

    r_iss = client.post(
        f"/api/v2/cases/{cid}/stations/S09/issued-citation",
        files={"file": ("issued_citation.pdf", b"%PDF-1.4 Cause No. DC-26-09911", "application/pdf")},
    )
    assert r_iss.status_code == 200
    assert r_iss.json()["answer_clock"] is None

    # After Steps 1 & 2, Return of Service is STILL unsatisfied and Stage 5 (service) is NOT done
    gates = {g["id"]: g for g in client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]}
    assert gates["citation_request"]["satisfied"] is True
    assert gates["issued_citation"]["satisfied"] is True
    assert gates["return_of_service"]["satisfied"] is False
    pipe = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert next(s for s in pipe["stages"] if s["id"] == "service")["status"] != "done"

    # Step 3: Only Return of Service greens S09!
    r_ret = client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        files={"file": ("return_of_service.pdf", b"%PDF-1.4 signed return", "application/pdf")},
    )
    assert r_ret.status_code == 200
    gates2 = {g["id"]: g for g in client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]}
    assert gates2["return_of_service"]["satisfied"] is True
    pipe2 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert next(s for s in pipe2["stages"] if s["id"] == "service")["status"] == "done"

    # Check 3: Defendant incoming Citation + Petition starts PENDING and never pretends Defendant filed the Petition
    def_id = _setup_case(client, role="defendant", jur="TX", tier="county")
    r_def = client.post(
        f"/api/v2/cases/{def_id}/stations/S09/issued-citation",
        files={"file": ("served_citation.txt", b"Cause No. DC-26-04412 Plaintiff Original Petition", "text/plain")},
    )
    assert r_def.status_code == 200
    sc = r_def.json()["service_chain"]["issued_citation"]
    assert sc["direction"] == "incoming_served"
    assert sc["confirmed"] is False
    assert sc["parsed_cause_number"] == "DC-26-04412"
    # Before confirmation, Defendant's case.cause_number is NOT overwritten and Defendant did NOT file Petition
    def_gates = {g["id"]: g for g in client.get(f"/api/v2/cases/{def_id}/packet-gates").json()["gates"]}
    assert def_gates["original_petition"]["direction"] == "opposing_party"
    assert def_gates["original_petition"]["satisfied"] is False


def test_check4_check5_check6_check7_fork_a_pending_counterclaim_jury_and_disclosures(client):
    cid = _setup_case(client, role="plaintiff", jur="TX", tier="county")

    # Seed plaintiff damages fact ($10,000) + mention "jury" in S02 story (Check 6: mentioning jury never counts!)
    from cf2.db import SessionLocal
    from cf2.models import Fact, MoneyItem

    with SessionLocal() as db:
        db.add(Fact(case_id=cid, kind="event", text="I might want a jury trial later.", confirmed=True))
        db.add(MoneyItem(case_id=cid, description="Unpaid invoice", amount=10000.0, money_type="damages", confirmed=True))
        db.commit()

    g0 = {g["id"]: g for g in client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]}
    assert g0["jury_demand"]["satisfied"] is False  # mentioning "jury" in intake never marks filed!

    # Check 4: Parse opposing Answer -> stays PENDING, does NOT green Fork A yet
    p = client.post(
        f"/api/v2/cases/{cid}/stations/S10/answer/parse",
        files={"file": ("opposing_answer.txt", b"Defendant Original Answer and Counterclaim. Certificate of Service.", "text/plain")},
    )
    assert p.status_code == 200
    assert p.json()["fork_status"] == "open"
    assert p.json()["answer_packet"]["pending_answer"]["detected_counterclaim"] is True

    pipe_pending = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert next(s for s in pipe_pending["stages"] if s["id"] == "answer_or_default")["status"] != "done"

    # Confirm PENDING Answer with contained_in_answer Counterclaim ($5,000) & Certificate of Service
    c_res = client.post(
        f"/api/v2/cases/{cid}/stations/S10/answer/commit",
        json={
            "filed_on": "2026-09-15",
            "counterclaim_mode": "contained_in_answer",
            "counterclaim_amount": 5000.0,
            "jury_demand_mode": "none",
            "certificate_of_service_mode": "included_in_pleading",
        },
    )
    assert c_res.status_code == 200
    assert c_res.json()["fork_status"] == "answer_filed"

    # Check 4: Stage 6 now green
    pipe_done = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert next(s for s in pipe_done["stages"] if s["id"] == "answer_or_default")["status"] == "done"

    # Check 5: Counterclaim $5,000 MUST NOT merge into Plaintiff's $10,000 ledger!
    truth = client.get(f"/api/v2/cases/{cid}/truth").json()
    assert truth["money"]["claimed_total"] == 10000.0

    # Check 7: Initial disclosures spawned as S11 clock (not an Answer attachment)
    g1 = {g["id"]: g for g in client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]}
    assert g1["original_answer"]["satisfied"] is True
    assert g1["counterclaim"]["satisfied"] is True
    assert g1["certificate_of_service"]["satisfied"] is True
    assert g1["jury_demand"]["satisfied"] is False
    assert g1["initial_disclosures_clock"]["requiredness"] == "triggered"
    assert g1["initial_disclosures_clock"]["map_node"] == "S11"
    assert g1["initial_disclosures_clock"]["satisfied"] is True


def test_check8_and_check9_status_taxonomy_and_zero_tx_leak_into_bc(client):
    from cf2.packet_gates import VALID_GATE_STATUSES

    for jur in ("TX", "BC"):
        cid = _setup_case(client, role="plaintiff", jur=jur, tier="supreme" if jur == "BC" else "county")
        gates = client.get(f"/api/v2/cases/{cid}/packet-gates").json()["gates"]
        assert len(gates) >= 6
        for g in gates:
            assert g["requiredness"]
            assert g["direction"]
            assert g["user_action"]
            assert g["proof"]
            assert g["status"] in VALID_GATE_STATUSES

        if jur == "BC":
            blob = str(gates)
            assert "Civil Case Information Sheet" not in blob
            assert "TRCP" not in blob
            assert "eFileTexas" not in blob
            ids = {g["id"] for g in gates}
            assert "bc_notice_of_civil_claim" in ids
            assert "bc_response_to_civil_claim" in ids
            assert "bc_form22_disclosures_clock" in ids
