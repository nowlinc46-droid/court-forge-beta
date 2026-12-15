"""Tests for Phase 1 (Element-Grounded Claim Optimizer) and Phase 2 (S04 Missed-Link Auditor)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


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


def _unlock(cid: str, stations: list[str]):
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.unlocked = stations
        case.current_station = stations[-1]
        db.commit()


def test_tx_claim_catalog_has_primary_source_elements_and_statutes(client):
    from cf2 import clocks

    expected_years = {
        "defamation_tx": 1,
        "unjust_enrichment": 2,
        "negligence": 2,
        "quantum_meruit": 4,
        "fiduciary_duty": 4,
        "promissory_estoppel": 4,
    }
    for cid, yrs in expected_years.items():
        assert cid in clocks.CLAIM_FAMILIES
        assert clocks.CLAIM_FAMILIES[cid]["years"] == yrs

    for cid, spec in clocks.CLAIM_FAMILIES.items():
        assert spec.get("elements_cite"), f"{cid} missing primary-source elements_cite"
        assert isinstance(spec.get("elements"), list) and len(spec["elements"]) >= 3, f"{cid} missing elements"

    # Verify 1-year TX defamation limitations clock math
    def_clock = clocks.limitations_deadline("defamation_tx", date(2026, 3, 10))
    assert def_clock.due_date == date(2027, 3, 10)
    assert "16.002" in def_clock.rule_cite

    # Verify BC cartridge parity: all 7 BC claim families have primary-source elements_cite, elements, and domain
    from cf2.cartridges.bc import BC_CLAIM_FAMILIES, BC_DOMAIN_BUCKETS
    assert len(BC_CLAIM_FAMILIES) == 7
    assert len(BC_DOMAIN_BUCKETS) == 5
    for cid, spec in BC_CLAIM_FAMILIES.items():
        assert spec.get("domain") in BC_DOMAIN_BUCKETS, f"BC {cid} missing valid domain"
        assert spec.get("elements_cite"), f"BC {cid} missing primary-source elements_cite"
        assert isinstance(spec.get("elements"), list) and len(spec["elements"]) >= 3, f"BC {cid} missing elements"


def test_raw_intake_log_redacted_and_wiped_on_delete_case(client, tmp_path):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock(cid, ["S01", "S02", "S03", "S04"])

    # Ingest a story containing an SSN — must be redacted in raw_intake_log
    resp = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "On 2026-04-01 I signed a written brokerage contract with Derek Vance. "
                "He owes me $15,000 unpaid commission. My SSN is 123-45-6789."
            )
        },
    )
    assert resp.status_code == 200

    # Also upload a vault file to ensure delete-my-data wipes disk too
    up = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("shot.png", PNG_1X1, "image/png")},
    )
    assert up.status_code == 201

    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        case = db.get(Case, cid)
        raw_log = (case.m6_state or {}).get("raw_intake_log") or ""
        assert "written brokerage contract" in raw_log
        assert "123-45-6789" not in raw_log

    # Delete case (delete-my-data) — must wipe Case row (including raw_intake_log) and vault dir
    del_resp = client.delete(f"/api/v2/cases/{cid}")
    assert del_resp.status_code == 200
    with SessionLocal() as db:
        assert db.get(Case, cid) is None
    assert not (tmp_path / "vault" / cid).exists()


def test_claim_optimizer_element_grounding_preserves_decisions_and_avoids_offline_noise(client, monkeypatch):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock(cid, ["S01", "S02", "S03"])

    # Seed a plain unpaid-invoice story (no property damage, no conversion)
    from cf2.db import SessionLocal
    from cf2.models import Case, Fact

    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.m6_state = {
            "raw_intake_log": (
                "[VOICE] I signed a written agreement on 2026-02-10 to paint the office wall. "
                "I finished all work and sent an unpaid invoice for $3,500. They paid $500 and still owe $3,000."
            )
        }
        db.add(
            Fact(
                case_id=cid,
                kind="event",
                text="Signed written agreement and sent unpaid invoice for $3,500; paid $500, balance owed $3,000.",
                occurred_on=date(2026, 2, 10),
                confirmed=True,
            )
        )
        db.commit()

    # 1. Offline mode: should surface debt_contract, NOT noisy property_damage or conversion
    s03_off = client.post(f"/api/v2/cases/{cid}/stations/S03/analyze").json()
    off_ids = [c["id"] for c in s03_off["claim_options"]]
    assert "debt_contract" in off_ids
    assert "property_damage" not in off_ids
    assert "conversion" not in off_ids

    # User explicitly marks debt_contract as "applies"
    client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2026-02-10"}},
    )

    # 2. Mocked 2-stage Gemini pass: Pass 1 triages to contract_money; Pass 2 sees ONLY contract_money claims
    seen_prompts: list[str] = []

    def _fake_generate_json(sys_p, usr_p, **kw):
        seen_prompts.append(usr_p)
        if "ALLOWED DOMAIN IDs:" in usr_p:
            return ({"domains": ["contract_money"]}, "gemini-2.5-flash")
        return (
            {
                "claim_options": [
                    {
                        "id": "quantum_meruit",
                        "reason": "Your intake mentions completed work and an unpaid balance.",
                        "matched_quotes": ["finished all work"],
                        "elements": [
                            {"name": "Valuable services were rendered or materials furnished", "status": "mentioned", "evidence": "finished all work"},
                            {"name": "For the person sought to be charged", "status": "not_yet_in_facts", "evidence": ""},
                        ],
                        "suggested_date": "2026-02-10",
                    },
                    {
                        "id": "debt_contract",
                        "reason": "Your intake mentions a signed written agreement and an unpaid $3,000 balance.",
                        "matched_quotes": ["signed a written agreement on 2026-02-10", "still owe $3,000"],
                        "elements": [
                            {"name": "Valid contract or agreement", "status": "mentioned", "evidence": "signed a written agreement"},
                            {"name": "Plaintiff performed or tendered performance", "status": "mentioned", "evidence": "finished all work"},
                            {"name": "Defendant breached the agreement", "status": "mentioned", "evidence": "still owe $3,000"},
                            {"name": "Damages caused by the breach", "status": "mentioned", "evidence": "$3,000"},
                        ],
                        "suggested_date": "2026-02-10",
                    },
                ],
                "notice_options": [],
                "served_on_suggested": None,
            },
            "gemini-2.5-flash",
        )

    monkeypatch.setattr("cf2.ai_brain.api_key", lambda: "test-key")
    monkeypatch.setattr("cf2.ai_brain.generate_json", _fake_generate_json)

    s03_llm = client.post(f"/api/v2/cases/{cid}/stations/S03/analyze").json()
    assert s03_llm["analyzer_provider"] == "google_gemini"
    assert s03_llm["triaged_domains"] == ["contract_money"]
    # Verify Pass 1 -> Pass 2 actually scoped the second prompt to contract_money only
    assert len(seen_prompts) == 2
    assert "debt_contract" in seen_prompts[1]
    assert "defamation_tx" not in seen_prompts[1]
    assert "property_damage" not in seen_prompts[1]

    by_id = {c["id"]: c for c in s03_llm["claim_options"]}
    dc = by_id["debt_contract"]
    assert dc["decision"] == "applies"  # preserved across re-check!
    assert dc["trigger_date"] == "2026-02-10"
    assert dc["elements_matched"] == 4
    assert dc["elements_total"] == 4
    assert "Pathfinder Oil & Gas" in dc["elements_cite"]
    assert "signed a written agreement on 2026-02-10" in dc["matched_quotes"]
    assert dc["preview_deadline"] is not None
    assert dc["preview_deadline"]["due_date"] == "2030-02-11" or dc["preview_deadline"]["due_date"] == "2030-02-10"

    qm = by_id["quantum_meruit"]
    assert qm["decision"] == "undecided"
    assert qm["elements_matched"] == 1
    assert qm["elements_total"] == 4
    assert qm["preview_deadline"] is not None  # pre-tap deadline shown BEFORE user taps Applies!
    assert any("For the person sought to be charged" in p for p in qm["missing_prompts"])

    # TRCP 48 alternative-pleading flag surfaces for debt_contract + quantum_meruit
    alt_pairs = [tuple(f["pair"]) for f in s03_llm["alternative_flags"]]
    assert ("debt_contract", "quantum_meruit") in alt_pairs
    assert len(s03_llm["domain_buckets"]) == 5


def test_s04_check_missed_links_flags_unlinked_and_never_auto_mutates(client):
    cid = client.post("/api/v2/cases").json()["id"]
    _unlock(cid, ["S01", "S02", "S03", "S04"])

    # Upload two screenshots: EX-01 (will have OCR text) and EX-02 (left untranscribed)
    ex1 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("sms_warranty.png", PNG_1X1, "image/png")},
    ).json()["exhibits"][0]["id"]
    client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("untranscribed_photo.png", PNG_1X1, "image/png")},
    )

    # Seed active claims (debt_contract + dtpa), a confirmed fact, and OCR text on EX-01
    # Manually link EX-01 ONLY to debt_contract (leaving dtpa and the fact unlinked)
    from cf2.db import SessionLocal
    from cf2.models import Case, Exhibit, Fact

    with SessionLocal() as db:
        case = db.get(Case, cid)
        case.m6_state = {
            "s03_options": {
                "claims": {
                    "debt_contract": {"id": "debt_contract", "decision": "applies"},
                    "dtpa": {"id": "dtpa", "decision": "applies"},
                }
            },
            "exhibit_claims": {ex1: ["debt_contract"]},
            "exhibit_ocr": {
                ex1: (
                    "SMS 2026-05-12: We guaranteed the roof warranty for 5 years and promised "
                    "to refund $4,250 if the deceptive repair leaked."
                )
            },
        }
        ex_row = db.get(Exhibit, ex1)
        ex_row.linked_claim_ids = ["debt_contract"]
        fact = Fact(
            case_id=cid,
            kind="money",
            text="Unpaid refund of $4,250 for roof repair",
            amount=4250.0,
            occurred_on=date(2026, 5, 12),
            confirmed=True,
        )
        db.add(fact)
        db.commit()
        fact_id = fact.id

    res = client.post(f"/api/v2/cases/{cid}/stations/S04/check-missed-links")
    assert res.status_code == 200
    body = res.json()
    assert body["untranscribed_images"] == 1
    sug = body["suggestions"]
    # Should suggest unlinked dtpa claim and unlinked $4,250 fact, and NOT already-linked debt_contract
    assert any(s["exhibit_id"] == ex1 and s["target_type"] == "claim" and s["target_id"] == "dtpa" for s in sug)
    assert any(s["exhibit_id"] == ex1 and s["target_type"] == "fact" and s["target_id"] == fact_id for s in sug)
    assert not any(s["target_type"] == "claim" and s["target_id"] == "debt_contract" for s in sug)

    # Strictly PENDING: exhibit links in DB must remain untouched until user taps Add Link
    s04 = client.get(f"/api/v2/cases/{cid}/stations/S04").json()
    ex1_out = next(e for e in s04["exhibits"] if e["id"] == ex1)
    assert ex1_out["linked_claim_ids"] == ["debt_contract"]
    assert ex1_out["linked_fact_ids"] == []
