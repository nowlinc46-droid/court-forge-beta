"""End-to-end Family & Custody (F1-F4) Document Gate & Statutory Clock Tests."""
from __future__ import annotations

import importlib
import sys

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'family_gates.db'}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        sys.modules.pop(mod, None)
    main = importlib.import_module("cf2.main")
    with TestClient(main.app) as c:
        yield c


def test_family_f1_divorce_hard_gates_60d_wait_and_void_waiver_guard(client):
    c = client.post("/api/v2/cases?track=family").json()
    cid = c["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "district", "unlock_prep": True})

    # Step 3 has 3 explicit hard gates (Residency, Minor Children, Agreed/Contested/Safety)
    ks = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
    step3 = ks["steps"][2]
    assert step3["mode"] == "toggles_then_next"
    assert len(step3["groups"]) == 3
    assert ks["doc_chain"]["branch_code"] == "F1"
    assert ks["doc_chain"]["lead_doc"]["id"] == "tx_fam_01_original_petition_divorce"

    # Answer all 3 gates + log Petition filed date & earlier Waiver signed date -> § 6.4035 void waiver defect + § 6.702 60d wait
    res = client.put(
        f"/api/v2/cases/{cid}/family/meta",
        json={
            "family_subtrack": "divorce",
            "residency_confirmed": True,
            "has_children": False,
            "agreed_mode": True,
            "family_violence_flag": False,
            "petition_filed_date": "2026-06-10",
            "waiver_signed_date": "2026-06-09",  # BEFORE petition filing -> VOID under § 6.4035!
        },
    )
    assert res.status_code == 200
    clks = res.json()["clocks"]
    kinds = {ck["kind"] for ck in clks}
    assert "tx_family_60d_wait" in kinds
    assert "tx_family_waiver_defect" in kinds


def test_family_f2_sapcr_f3_tro_and_f4_respondent_doc_chains_and_gates(client):
    # F2: SAPCR
    c2 = client.post("/api/v2/cases?track=family").json()
    cid2 = c2["id"]
    client.put(f"/api/v2/cases/{cid2}/stations/S01", json={"role": "plaintiff", "court_tier": "district", "unlock_prep": True})
    client.put(
        f"/api/v2/cases/{cid2}/family/meta",
        json={"family_subtrack": "sapcr", "uccjea_home_state": True, "agreed_mode": False},
    )
    ks2 = client.get(f"/api/v2/cases/{cid2}/kit-spec").json()
    assert ks2["doc_chain"]["branch_code"] == "F2"
    assert ks2["doc_chain"]["lead_doc"]["id"] == "tx_fam_02_original_petition_sapcr"
    assert len(ks2["steps"][2]["groups"]) == 2
    assert all(any(ch["active"] for ch in g["choices"]) for g in ks2["steps"][2]["groups"])

    # F3: Emergency TRO
    c3 = client.post("/api/v2/cases?track=family").json()
    cid3 = c3["id"]
    client.put(f"/api/v2/cases/{cid3}/stations/S01", json={"role": "plaintiff", "court_tier": "district", "unlock_prep": True})
    client.put(
        f"/api/v2/cases/{cid3}/family/meta",
        json={"family_subtrack": "tro_po", "tro_kind": "tro", "has_children": True},
    )
    ks3 = client.get(f"/api/v2/cases/{cid3}/kit-spec").json()
    assert ks3["doc_chain"]["branch_code"] == "F3"
    assert ks3["doc_chain"]["lead_doc"]["id"] == "tx_fam_07_tro_application_affidavit"
    assert ks3["show_safety_hotline"] is True

    # F4: Respondent
    c4 = client.post("/api/v2/cases?track=family").json()
    cid4 = c4["id"]
    client.put(f"/api/v2/cases/{cid4}/stations/S01", json={"role": "defendant", "court_tier": "district", "posture": "served", "unlock_prep": True})
    client.put(f"/api/v2/cases/{cid4}/family/meta", json={"respondent_stage": "served"})
    ks4 = client.get(f"/api/v2/cases/{cid4}/kit-spec").json()
    assert ks4["doc_chain"]["branch_code"] == "F4"
    assert ks4["doc_chain"]["lead_doc"]["id"] == "tx_fam_04_respondents_original_answer_family"
    assert all(any(ch["active"] for ch in g["choices"]) for g in ks4["steps"][2]["groups"])
