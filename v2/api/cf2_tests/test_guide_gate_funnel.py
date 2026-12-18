"""End-to-end gate-led funnel verification from track entry through final .zip across all 4 active tracks."""
from __future__ import annotations

import io
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _accept_all_facts(client, cid: str):
    s02 = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    for p in s02.get("parties", []):
        if not p.get("confirmed") and (p.get("name") or "").strip():
            client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    for f in s02.get("facts", []):
        if not f.get("confirmed"):
            client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})


def test_municipal_ticket_full_gate_funnel_to_zip(client):
    cid = client.post("/api/v2/cases", json={"track": "municipal"}).json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "municipal", "role": "defendant"})

    g1 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S01").json()
    assert g1["current_gate"]["id"] == "mun_intake"
    assert g1["step_index"] == 1 and g1["step_total"] == 4

    # Gate 1 -> 2: save citation details
    client.put(
        f"/api/v2/cases/{cid}/municipal/meta",
        json={"citation_number": "ATX-2026-9911", "court_city": "Austin, TX", "appearance_date": "2027-02-01"},
    )
    g2 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S01").json()
    assert g2["current_gate"]["id"] == "mun_review"
    assert g2["step_index"] == 2

    # Viewing S08 ahead of S02 triggers read-only intercept
    ahead = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S08").json()
    assert ahead["viewed_ahead"] is True
    assert ahead["missing_for_gate"]

    # Gate 2 -> 3: confirm ticket
    client.put(f"/api/v2/cases/{cid}/municipal/meta", json={"ticket_confirmed": True})
    g3 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S02").json()
    assert g3["current_gate"]["id"] == "mun_due_process"
    assert g3["step_index"] == 3

    # Gate 3 -> 4: complete due process
    client.put(f"/api/v2/cases/{cid}/municipal/meta", json={"due_process_done": True})
    g4 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S05").json()
    assert g4["current_gate"]["id"] == "mun_resolution"
    assert g4["step_index"] == 4

    # Download kit .zip
    rz = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred")
    assert rz.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rz.content), "r") as zf:
        assert any("deferred_disposition" in n for n in zf.namelist())
        assert "06_Probation_Completion_Reminders.ics" in zf.namelist()


def test_eviction_landlord_and_lockout_gate_funnels(client):
    # Landlord Eviction funnel
    cid = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "eviction", "role": "plaintiff", "court_tier": "jp", "unlock_prep": True})
    client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": "landlord_eviction"})

    g1 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S02").json()
    assert g1["current_gate"]["id"] == "evict_ll_intake"
    assert "dtpa" not in " ".join(g1["guided_questions"]).lower()

    client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={"text": "Landlord Oakridge LLC served 3-Day Notice to Vacate on Jordan Patel on Dec 1, 2026 for $3,300 unpaid rent."},
    )
    _accept_all_facts(client, cid)
    g2 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S02").json()
    assert g2["current_gate"]["id"] == "evict_ll_clocks"
    assert g2["step_index"] == 2

    r_em = client.put(
        f"/api/v2/cases/{cid}/eviction/meta",
        json={"subtrack": "landlord_eviction", "notice_to_vacate_date": "2026-12-01", "petition_filed_date": "2026-12-06"},
    )
    assert r_em.status_code == 200
    client.get(f"/api/v2/cases/{cid}/stations/S03")
    g3 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S03").json()
    assert g3["current_gate"]["id"] == "evict_ll_filing"
    assert g3["step_index"] == 3

    rz = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
    assert rz.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rz.content), "r") as zf:
        names = zf.namelist()
    assert any("SCRA_Military_Status_Affidavit" in n for n in names)
    assert any("Proposed_Eviction_Judgment" in n for n in names)

    # Lockout Writ of Reentry funnel
    cid_l = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid_l}/stations/S01", json={"track": "eviction", "role": "plaintiff", "court_tier": "jp", "unlock_prep": True})
    client.put(f"/api/v2/cases/{cid_l}/eviction/meta", json={"subtrack": "lockout_deposit"})
    client.post(
        f"/api/v2/cases/{cid_l}/stations/S02/story",
        json={"text": "On Dec 10, 2026, Landlord changed the locks at 412 Barton Creek Dr without notice."},
    )
    _accept_all_facts(client, cid_l)
    gl = client.get(f"/api/v2/cases/{cid_l}/guide/status?station_id=S02").json()
    assert gl["current_gate"]["id"] == "evict_lockout_filing"
    rzl = client.get(f"/api/v2/cases/{cid_l}/stations/S08/departure-packet.zip")
    assert rzl.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rzl.content), "r") as zf:
        assert any("Writ_of_Reentry" in n for n in zf.namelist())


def test_family_divorce_and_civil_plaintiff_gate_funnels(client):
    # Family Divorce funnel
    cid_f = client.post("/api/v2/cases").json()["id"]
    client.put(
        f"/api/v2/cases/{cid_f}/stations/S01",
        json={"track": "family", "role": "plaintiff", "court_tier": "district", "family_subtrack": "divorce", "unlock_prep": True},
    )
    gf1 = client.get(f"/api/v2/cases/{cid_f}/guide/status?station_id=S02").json()
    assert gf1["current_gate"]["id"] == "fam_pet_intake"
    assert "civil intake" not in gf1["greeting"].lower()

    client.post(
        f"/api/v2/cases/{cid_f}/stations/S02/story",
        json={"text": "On March 14, 2020, Petitioner Elena Vega married Respondent Carlos Vega in Harris County, Texas."},
    )
    _accept_all_facts(client, cid_f)
    gf2 = client.get(f"/api/v2/cases/{cid_f}/guide/status?station_id=S02").json()
    assert gf2["current_gate"]["id"] == "fam_pet_clocks"

    client.post(f"/api/v2/cases/{cid_f}/stations/S02/complete")
    r_fm = client.put(f"/api/v2/cases/{cid_f}/family/meta", json={"petition_filed_on": "2026-12-01"})
    assert r_fm.status_code == 200
    r_s03 = client.put(f"/api/v2/cases/{cid_f}/stations/S03", json={"incident_on": "2026-12-01"})
    assert r_s03.status_code == 200
    client.get(f"/api/v2/cases/{cid_f}/stations/S03")
    gf3 = client.get(f"/api/v2/cases/{cid_f}/guide/status?station_id=S03").json()
    assert gf3["current_gate"]["id"] == "fam_pet_vault"

    client.post(f"/api/v2/cases/{cid_f}/stations/S03/complete")
    r_defer = client.put(f"/api/v2/cases/{cid_f}/stations/S04/defer", json={"deferred": True})
    assert r_defer.status_code == 200
    gf4 = client.get(f"/api/v2/cases/{cid_f}/guide/status?station_id=S04").json()
    assert gf4["current_gate"]["id"] == "fam_pet_filing"

    rzf = client.get(f"/api/v2/cases/{cid_f}/stations/S08/departure-packet.zip")
    assert rzf.status_code == 200
    with zipfile.ZipFile(io.BytesIO(rzf.content), "r") as zf:
        assert any("Original_Petition_Divorce" in n for n in zf.namelist())
        assert any("Proposed_Final_Decree" in n for n in zf.namelist())

    # Civil Plaintiff funnel
    cid_c = client.post("/api/v2/cases").json()["id"]
    client.put(f"/api/v2/cases/{cid_c}/stations/S01", json={"track": "civil", "role": "plaintiff", "court_tier": "jp", "unlock_prep": True})
    gc1 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S02").json()
    assert gc1["current_gate"]["id"] == "civ_plt_intake"

    client.post(
        f"/api/v2/cases/{cid_c}/stations/S02/story",
        json={"text": "Caleb Whitaker paid Acme Movers $4,200 on Oct 1, 2026 and they damaged his furniture."},
    )
    _accept_all_facts(client, cid_c)
    gc2 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S02").json()
    assert gc2["current_gate"]["id"] == "civ_plt_clocks"
