"""SB 38 (89th Leg.) + Rewritten TRCP 510 (eff. Jan 1, 2026) + CARES Act Eviction Tests."""
from __future__ import annotations

import io
import zipfile

import fitz
from fastapi.testclient import TestClient

from cf2 import library_42
from cf2.cartridges import tx_eviction
from cf2.main import app


client = TestClient(app)


def test_sec_24_0042_weekend_rollover_and_premature_filing_check():
    """Notice delivered Wed May 6, 2026 + 3 days = Sat May 9 -> rolls to Mon May 11 (§ 24.0042).
    Filing on Sun May 10 MUST trigger premature-filing defect; filing on Mon May 11 is valid."""
    clocks_early = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "notice_days": 3,
        "notice_to_vacate_date": "2026-05-06",
        "petition_filed_date": "2026-05-10",
    })
    kinds_early = {c["kind"]: c for c in clocks_early}
    assert kinds_early["tx_evict_notice_to_vacate"]["due_date"] == "2026-05-11"
    assert "tx_evict_premature_filing_defect" in kinds_early
    assert kinds_early["tx_evict_premature_filing_defect"]["due_date"] == "2026-05-11"

    clocks_ok = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "notice_days": 3,
        "notice_to_vacate_date": "2026-05-06",
        "petition_filed_date": "2026-05-11",
    })
    assert "tx_evict_premature_filing_defect" not in {c["kind"] for c in clocks_ok}


def test_cares_act_covered_property_enforces_30_day_notice():
    clocks_list = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "covered_property": True,
        "notice_days": 3,
        "notice_to_vacate_date": "2026-05-01",
        "petition_filed_date": "2026-05-15",
    })
    by_kind = {c["kind"]: c for c in clocks_list}
    assert "tx_evict_cares_30day_required" in by_kind
    assert by_kind["tx_evict_cares_30day_required"]["severity"] == "defect"
    assert "tx_evict_premature_filing_defect" in by_kind
    # May 1 + 30 days = May 31 (Sun) -> rolls to Mon June 1, 2026
    assert by_kind["tx_evict_notice_to_vacate"]["due_date"] == "2026-06-01"


def test_first_time_late_requires_pay_or_vacate_and_electronic_requires_lease_auth():
    clocks_bad = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "ground": "nonpayment",
        "prior_late": False,
        "notice_type": "notice_to_vacate",
        "delivery_method": "electronic",
        "lease_allows_electronic": False,
        "notice_to_vacate_date": "2026-05-01",
    })
    kinds = {c["kind"] for c in clocks_bad}
    assert "tx_evict_first_time_late_defect" in kinds
    assert "tx_evict_electronic_delivery_defect" in kinds

    clocks_good = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "ground": "nonpayment",
        "prior_late": False,
        "notice_type": "pay_or_vacate",
        "delivery_method": "electronic",
        "lease_allows_electronic": True,
        "notice_to_vacate_date": "2026-05-01",
    })
    kinds_good = {c["kind"] for c in clocks_good}
    assert "tx_evict_first_time_late_defect" not in kinds_good
    assert "tx_evict_electronic_delivery_defect" not in kinds_good


def test_citation_service_4_day_rule_and_universal_residential_rent_registry():
    # Served 3 days before trial -> defect; 4 days before trial -> OK
    bad = tx_eviction.compute_eviction_clocks({
        "subtrack": "tenant_defense",
        "citation_served_date": "2026-05-15",
        "trial_date": "2026-05-18",
        "judgment_date": "2026-05-18",
        "ground": "holdover",
        "monthly_rent": 1500.0,
    })
    by_kind = {c["kind"]: c for c in bad}
    assert "tx_evict_citation_service_defect" in by_kind
    assert "tx_evict_rent_registry_5day" in by_kind
    assert "ALL residential eviction appeals" in by_kind["tx_evict_rent_registry_5day"]["basis"]
    assert "good-faith meritorious defense" in by_kind["tx_evict_5day_appeal"]["basis"]

    ok = tx_eviction.compute_eviction_clocks({
        "subtrack": "tenant_defense",
        "citation_served_date": "2026-05-14",
        "trial_date": "2026-05-18",
    })
    ok_kinds = {c["kind"] for c in ok}
    assert "tx_evict_citation_service_defect" not in ok_kinds
    assert "tx_evict_citation_service_ok" in ok_kinds


def test_pre_2026_filing_notice_shown():
    clocks_old = tx_eviction.compute_eviction_clocks({
        "subtrack": "landlord_eviction",
        "petition_filed_date": "2025-12-15",
    })
    assert "tx_evict_pre_2026_notice" in {c["kind"] for c in clocks_old}


def test_squatter_subtrack_guard_clocks_and_departure_packet(monkeypatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,eviction")
    # Blocked when occupant had lease / lawful entry
    blocked = tx_eviction.compute_eviction_clocks({
        "subtrack": "squatter",
        "had_lawful_entry": True,
        "petition_filed_date": "2026-05-10",
    })
    assert "tx_evict_squatter_ineligible_defect" in {c["kind"] for c in blocked}
    assert "tx_evict_squatter_4day_response" not in {c["kind"] for c in blocked}

    # Eligible squatter -> 4-day response clock
    eligible = tx_eviction.compute_eviction_clocks({
        "subtrack": "squatter",
        "had_lawful_entry": False,
        "petition_filed_date": "2026-05-11",
    })
    by_kind = {c["kind"]: c for c in eligible}
    assert "tx_evict_squatter_4day_response" in by_kind
    assert by_kind["tx_evict_squatter_4day_response"]["due_date"] == "2026-05-15"

    # End-to-end API + Squatter Departure Packet .zip
    r = client.post("/api/v2/cases/open-track?track=eviction")
    assert r.status_code in (200, 201), r.text
    cid = r.json()["id"]
    m = client.put(
        f"/api/v2/cases/{cid}/eviction/meta",
        json={"subtrack": "squatter", "had_lawful_entry": False, "petition_filed_date": "2026-05-11"},
    )
    assert m.status_code == 200
    assert m.json()["subtrack"] == "squatter"
    assert m.json()["squatter_blocked"] is False

    # Download Squatter Departure Packet .zip
    z = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
    assert z.status_code == 200
    with zipfile.ZipFile(io.BytesIO(z.content)) as zf:
        names = set(zf.namelist())
    assert "01_Sworn_Eviction_Petition_Squatter_TRCP510_LEAD.pdf" in names
    assert "02_Sworn_Motion_Summary_Disposition_Squatter_SB38.pdf" in names
    assert "03_Proposed_Order_Summary_Disposition_Possession.pdf" in names
    assert "04_SCRA_Military_Status_Affidavit_50USC3931.pdf" in names


def test_all_eviction_pdfs_and_squatter_bundle_render_cleanly():
    evict_ids = [d["id"] for d in library_42.EVICTION_TX_LIBRARY]
    assert len(evict_ids) == 12
    assert "tx_evict_08_squatter_summary_disposition" in evict_ids
    assert "tx_evict_09_proposed_summary_disposition_order" in evict_ids

    for doc_id in evict_ids:
        pdf_bytes, fname = library_42.generate_library_42_pdf(doc_id)
        assert fname.endswith(".pdf")
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        assert len(doc) >= 1
        full_text = "\n".join(page.get_text("text") for page in doc)
        assert "CAUSE NO." in full_text or "NO." in full_text
        doc.close()

    # Companion bundle for tx_evict_08 includes tx_evict_09
    assert library_42.companions_for_motion("tx_evict_08_squatter_summary_disposition") == [
        "tx_evict_09_proposed_summary_disposition_order"
    ]
