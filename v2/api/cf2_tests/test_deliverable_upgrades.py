"""Regression tests for Option 2 Deliverable Upgrades:
A. True Bates-Merged Exhibit Case Binder (.pdf) — PDF + Image exhibits physically merged behind Bates dividers
B. Family Track Bonus PDFs (.zip) — Uncontested Prove-Up Script + Guideline Support & ESPO Summary
C. Ticket Track Bonus Deliverables (.zip) — Safe-Harbor Warrant Recall Motion (45A.107) + .ics Probation Reminders
"""
from __future__ import annotations

import base64
import io
import zipfile

import fitz
import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def _make_sample_2page_pdf() -> bytes:
    d = fitz.open()
    p1 = d.new_page(width=612, height=792)
    p1.insert_text((72, 100), "EXHIBIT CONTRACT PAGE ONE — SIGNED LEASE AGREEMENT", fontsize=14)
    p2 = d.new_page(width=612, height=792)
    p2.insert_text((72, 100), "EXHIBIT CONTRACT PAGE TWO — PAYMENT SCHEDULE", fontsize=14)
    out = d.tobytes()
    d.close()
    return out


# Minimal valid 1x1 red PNG
_SAMPLE_PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_deliverable_a_bates_merged_exhibits_in_binder(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family,criminal")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"track": "civil", "role": "plaintiff", "county": "Travis", "court_tier": "county", "unlock_prep": True},
        )

        # Upload 1: 2-page PDF exhibit
        up1 = client.post(
            f"/api/v2/cases/{cid}/stations/S04/exhibits",
            files={"file": ("lease_agreement.pdf", _make_sample_2page_pdf(), "application/pdf")},
            data={"label": "Signed Lease Agreement", "proof_note": "Shows security deposit amount"},
        )
        assert up1.status_code == 201, up1.text

        # Upload 2: PNG photo exhibit
        up2 = client.post(
            f"/api/v2/cases/{cid}/stations/S04/exhibits",
            files={"file": ("moveout_photo.png", _SAMPLE_PNG_BYTES, "image/png")},
            data={"label": "Move-Out Condition Photo", "proof_note": "Clean apartment on move-out"},
        )
        assert up2.status_code == 201, up2.text

        res = client.get(f"/api/v2/cases/{cid}/binder.pdf")
        assert res.status_code == 200
        assert res.content.startswith(b"%PDF-")

        doc = fitz.open(stream=res.content, filetype="pdf")
        try:
            all_text = "\n".join(pg.get_text("text") for pg in doc)
            # Verify Bates divider sheets and per-page Bates stamps exist
            assert "CF-EX-001-DIV" in all_text
            assert "CF-EX-001-P01" in all_text
            assert "CF-EX-001-P02" in all_text
            assert "CF-EX-002-DIV" in all_text
            assert "CF-EX-002-P01" in all_text
            # Verify actual text from both pages of the uploaded PDF was physically merged
            assert "EXHIBIT CONTRACT PAGE ONE" in all_text
            assert "EXHIBIT CONTRACT PAGE TWO" in all_text
            # Verify at least one page contains the embedded PNG image
            total_images = sum(len(pg.get_images()) for pg in doc)
            assert total_images >= 1
        finally:
            doc.close()


def test_deliverable_b_family_proveup_and_support_summary_in_zip(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        s01 = client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={
                "track": "family",
                "family_subtrack": "divorce",
                "role": "plaintiff",
                "county": "Bexar",
                "family_meta": {
                    "has_children": True,
                    "minor_initials": ["A.B.", "C.B."],
                    "children_count": 2,
                    "obligor_net_monthly": 6000.0,
                    "residency_confirmed": True,
                },
                "unlock_prep": True,
            },
        )
        assert s01.status_code == 200, s01.text

        zres = client.get(f"/api/v2/cases/{cid}/stations/S08/departure-packet.zip")
        assert zres.status_code == 200, zres.text
        zf = zipfile.ZipFile(io.BytesIO(zres.content))
        names = set(zf.namelist())
        assert "06_Uncontested_ProveUp_Hearing_Script.pdf" in names
        assert "07_Guideline_Child_Support_and_ESPO_Summary.pdf" in names

        # Check Prove-Up Script PDF content
        proveup_bytes = zf.read("06_Uncontested_ProveUp_Hearing_Script.pdf")
        assert proveup_bytes.startswith(b"%PDF-")
        d1 = fitz.open(stream=proveup_bytes, filetype="pdf")
        txt1 = " ".join(p.get_text("text") for p in d1)
        w1 = " ".join(str(w.field_value or "") for p in d1 for w in (p.widgets() or []))
        d1.close()
        assert "PROVE-UP" in txt1.upper()
        assert "6.702" in (txt1 + " " + w1)
        assert "A.B., C.B." in w1

        # Check Support & ESPO Summary PDF content (25% of $6,000 = $1,500.00/mo)
        sup_bytes = zf.read("07_Guideline_Child_Support_and_ESPO_Summary.pdf")
        assert sup_bytes.startswith(b"%PDF-")
        d2 = fitz.open(stream=sup_bytes, filetype="pdf")
        txt2 = "\n".join(p.get_text("text") for p in d2)
        widgets_text = " ".join(str(w.field_value or "") for p in d2 for w in (p.widgets() or []))
        d2.close()
        combined = txt2 + "\n" + widgets_text
        assert "153.3171" in combined
        assert "$1,500.00" in combined


def test_deliverable_c_ticket_warrant_motion_and_ics_reminders(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"track": "municipal", "role": "defendant", "county": "Austin"},
        )
        m_put = client.put(
            f"/api/v2/cases/{cid}/municipal/meta",
            json={
                "citation_number": "TX-2026-88412",
                "court_city": "Austin Municipal Court",
                "violation_desc": "Speeding 45 in 35 mph zone",
                "citation_date": "2026-05-26",
                "appearance_date": "2026-06-15",
                "chosen_door": "deferred",
                "ticket_confirmed": True,
            },
        )
        assert m_put.status_code == 200, m_put.text

        kres = client.get(f"/api/v2/cases/{cid}/municipal/kit.zip?door=deferred")
        assert kres.status_code == 200, kres.text
        zf = zipfile.ZipFile(io.BytesIO(kres.content))
        names = set(zf.namelist())
        assert "05_Motion_to_Recall_Warrant_Safe_Harbor_45A104.pdf" in names
        assert "06_Probation_Completion_Reminders.ics" in names

        w_bytes = zf.read("05_Motion_to_Recall_Warrant_Safe_Harbor_45A104.pdf")
        assert w_bytes.startswith(b"%PDF-")
        dw = fitz.open(stream=w_bytes, filetype="pdf")
        w_txt = "\n".join(p.get_text("text") for p in dw)
        w_fields = " ".join(str(w.field_value or "") for p in dw for w in (p.widgets() or []))
        dw.close()
        assert "45A.104" in (w_txt + w_fields)
        assert "TX-2026-88412" in (w_txt + w_fields)

        ics_txt = zf.read("06_Probation_Completion_Reminders.ics").decode("utf-8")
        assert "BEGIN:VCALENDAR" in ics_txt
        assert "END:VCALENDAR" in ics_txt
        # Deferred option with confirmed appearance date emits Appearance Date + 7d/180d Deferred milestones (no DSC events)
        assert ics_txt.count("BEGIN:VEVENT") == 3
        assert "TX-2026-88412" in ics_txt
        assert "DTSTART;VALUE=DATE:20260615" in ics_txt
        assert "DTSTART;VALUE=DATE:20261212" in ics_txt
        assert "dsc-90d" not in ics_txt

        # Contest option with NO confirmed dates must NOT invent any .ics deadlines
        cid2 = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid2}/stations/S01", json={"track": "municipal", "role": "defendant"})
        kres_contest = client.get(f"/api/v2/cases/{cid2}/municipal/kit.zip?door=contest")
        assert kres_contest.status_code == 200, kres_contest.text
        zf2 = zipfile.ZipFile(io.BytesIO(kres_contest.content))
        assert "06_Probation_Completion_Reminders.ics" not in set(zf2.namelist())


def test_family_s03_has_zero_civil_dtpa_or_debt_bleed_and_civil_plaintiff_party_card(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal,family")

    with TestClient(app) as client:
        # 1. Family S03 must return ZERO civil debt_contract or DTPA notice options
        fam_id = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{fam_id}/stations/S01",
            json={"track": "family", "family_subtrack": "divorce", "role": "plaintiff", "county": "Travis", "unlock_prep": True},
        )
        s03 = client.get(f"/api/v2/cases/{fam_id}/stations/S03")
        assert s03.status_code == 200
        d03 = s03.json()
        assert d03["claim_options"] == []
        assert d03["notice_options"] == []
        assert d03["claim_families"] == []
        assert d03["all_notices"] == []

        # 2. Civil Plaintiff first-person story WITHOUT name must still produce BOTH Plaintiff & Defendant party cards
        civ_id = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{civ_id}/stations/S01",
            json={"track": "civil", "role": "plaintiff", "county": "Travis", "court_tier": "county", "unlock_prep": True},
        )
        s02 = client.post(
            f"/api/v2/cases/{civ_id}/stations/S02/story",
            json={"text": "On 2026-01-10 I paid Apex Roofing LLC $12,000 for a roof replacement and they abandoned the job."},
        )
        assert s02.status_code == 200, s02.text
        parties = s02.json().get("parties") or []
        sides = {p["side"] for p in parties}
        assert "plaintiff" in sides, f"Expected plaintiff party card, got: {parties}"
        assert "defendant" in sides, f"Expected defendant party card, got: {parties}"

