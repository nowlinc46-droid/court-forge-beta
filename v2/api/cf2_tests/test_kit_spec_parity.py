"""Parity & Regression Tests for Cartridge-Owned KitSpec + Phase 0 Bug Fixes."""
from __future__ import annotations

import io
import zipfile

from fastapi.testclient import TestClient

from cf2 import departure_packet
from cf2.main import app


def test_eviction_kitspec_parity_and_phase0_fixes(monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases/open-track?track=eviction").json()["id"]

        # 1. Verify all 5 Housing sub-tracks match departure_packet.resolve_ordered_packet_specs
        for sub, role in [
            ("landlord_eviction", "plaintiff"),
            ("tenant_defense", "defendant"),
            ("squatter", "plaintiff"),
            ("repair_remedy", "plaintiff"),
            ("lockout_deposit", "plaintiff"),
        ]:
            client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": role, "court_tier": "jp"})
            client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": sub})
            spec = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
            assert spec["kit_id"] == f"tx_eviction_{sub}"
            assert len(spec["steps"]) == 3
            assert len(spec["calendar_actions"]) >= 2
            expected_docs = departure_packet.resolve_ordered_packet_specs(
                "TX", role, "jp", "pay_fee", track="eviction", family_subtrack=sub
            )
            assert [d["zip_name"] for d in spec["packet_docs"]] == [d["zip_name"] for d in expected_docs]

        # 2. Phase 0 Fix #2: Tenant "judgment" posture saves cleanly (HTTP 200)
        r_judg = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "defendant", "posture": "judgment"})
        assert r_judg.status_code == 200, r_judg.text
        assert r_judg.json()["posture"] == "judgment"

        # 3. Phase 0 Fix #3: Repair "Yes" vs "Not Yet" produce distinct prompts & pills
        client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": "repair_remedy", "repair_notice_sent": True})
        s_yes = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
        client.put(f"/api/v2/cases/{cid}/eviction/meta", json={"subtrack": "repair_remedy", "repair_notice_sent": False})
        s_no = client.get(f"/api/v2/cases/{cid}/kit-spec").json()
        assert s_yes["step4_prompt"] != s_no["step4_prompt"]
        assert "Pre-Notice Prep" in s_no["summary_pills"]
        assert "Pre-Notice Prep" not in s_yes["summary_pills"]

        # 4. Blank fillable .zip download works cleanly
        z_blank = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip?blank=1")
        assert z_blank.status_code == 200
        assert "_Blank_Fillable" in z_blank.headers.get("content-disposition", "")
        with zipfile.ZipFile(io.BytesIO(z_blank.content)) as zf:
            assert any(n.endswith(".pdf") for n in zf.namelist())


def test_family_and_civil_kitspec_and_tro_unique_numbering(monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")

    with TestClient(app) as client:
        # Family TRO kit: Phase 0 Fix #4 — zero duplicate 02_ prefixes
        fam_id = client.post("/api/v2/cases/open-track?track=family").json()["id"]
        client.put(f"/api/v2/cases/{fam_id}/stations/S01", json={"role": "plaintiff", "court_tier": "district", "family_subtrack": "tro_po"})
        fam_spec = client.get(f"/api/v2/cases/{fam_id}/kit-spec").json()
        assert fam_spec["kit_id"] == "tx_family_tro_po"
        assert len(fam_spec["steps"]) == 3
        assert fam_spec["show_safety_hotline"] is True
        prefixes = [d["zip_name"].split("_", 1)[0] for d in fam_spec["packet_docs"]]
        assert len(prefixes) == len(set(prefixes)), f"Duplicate zip prefixes in TRO kit: {prefixes}"
        assert prefixes == [f"{i:02d}" for i in range(1, len(prefixes) + 1)]

        # Civil JP & County KitSpec
        civ_id = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{civ_id}/stations/S01", json={"role": "plaintiff", "court_tier": "county", "posture": "pre_suit"})
        civ_spec = client.get(f"/api/v2/cases/{civ_id}/kit-spec").json()
        assert civ_spec["kit_id"] == "tx_civil_plaintiff_county_district"
        assert len(civ_spec["steps"]) == 3
        assert any("Civil_Case_Information_Sheet" in d["zip_name"] for d in civ_spec["packet_docs"])
