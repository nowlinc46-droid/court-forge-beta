"""Comprehensive 3-Case End-to-End Test:
1. Civil Plaintiff Case (JP <=$20k, DTPA, TRE 408 exclusion, Departure Packet .zip, Mediation PDF, Bates Case Binder .pdf)
2. Civil Defendant Case (County <=$250k, Answer Clock TRCP 99(b), Answer Departure Packet .zip, Bates Case Binder .pdf)
3. Municipal Ticket Case (Cedar Hill #2058785, PENDING Accept/Edit/Reject, Due Process, Step Card + Motion Kit .zip PDFs)
"""
from __future__ import annotations

import io
import json
import zipfile
import fitz
import httpx
import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def _assert_pdf_ok(raw: bytes, must_contain: list[str]) -> str:
    assert raw.startswith(b"%PDF-"), "Expected valid PDF bytes"
    doc = fitz.open(stream=raw, filetype="pdf")
    text = "\n".join(page.get_text("text") for page in doc)
    doc.close()
    for needle in must_contain:
        assert needle.lower() in text.lower(), f"Missing expected text '{needle}' in compiled PDF"
    for banned in ("strong claim", "guaranteed to win", "probability of winning"):
        assert banned not in text.lower(), f"Forbidden UPL phrase '{banned}' found in PDF"
    return text


def test_two_civil_cases_and_one_ticket_all_aspects_pdfs_and_binders(tmp_path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'three_cases.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", (tmp_path / "vault").as_posix())
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setenv("CF2_ENABLED_TRACKS", "civil,municipal")

    def _fake_post(url: str, **kwargs):
        class _Resp:
            status_code = 200

            def json(self):
                return {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            {
                                                "citation_number": "2058785",
                                                "court_name": "Cedar Hill Municipal Court",
                                                "court_city": "Cedar Hill, TX",
                                                "court_address": "285 Uptown Blvd #100, Cedar Hill, TX 75104",
                                                "court_phone": "469-272-2930",
                                                "court_website": "www.cedarhilltx.com",
                                                "violation_desc": "CITATION: DWLI - 3101",
                                                "warnings_desc": "WARNING: Failure to Display Two License Plates - 9127",
                                                "dl_state": "KS",
                                                "dl_class": "C",
                                                "citation_date": "2026-11-11",
                                                "appearance_date": "",
                                                "appearance_window_days": 30,
                                                "subtrack": "paperwork",
                                                "has_cdl": False,
                                                "over_25_or_95": False,
                                                "work_zone_workers": False,
                                                "school_zone": False,
                                            }
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                }

        return _Resp()

    monkeypatch.setattr(httpx, "post", _fake_post)

    # Fresh app reload against isolated tmp DB
    import sys
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    import cf2.ai_brain as ai_brain
    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-gemini-key")
    from cf2.main import app as iso_app

    with TestClient(iso_app) as client:
        # =====================================================================
        # CASE 1: CIVIL PLAINTIFF (Tamara Cole v. QuickMove Van Lines LLC, JP)
        # =====================================================================
        c1 = client.post("/api/v2/cases").json()["id"]
        assert client.put(
            f"/api/v2/cases/{c1}/stations/S01",
            json={"role": "plaintiff", "court_tier": "jp", "posture": "pre_suit", "unlock_prep": True},
        ).status_code == 200

        # S02 Story Intake + PII shield + PENDING confirm
        r_s1 = client.post(
            f"/api/v2/cases/{c1}/stations/S02/story",
            json={
                "text": (
                    "Tamara Cole hired QuickMove Van Lines LLC on December 1, 2026 in Austin TX. "
                    "Movers damaged $4,340.00 in furniture. QuickMove offered $800.00 to settle. "
                    "My SSN 123-45-6789 must be hidden."
                )
            },
        )
        assert r_s1.status_code == 200
        s02_1 = client.get(f"/api/v2/cases/{c1}/stations/S02").json()
        assert "123-45-6789" not in json.dumps(s02_1)
        for p in s02_1.get("parties", []):
            client.patch(f"/api/v2/cases/{c1}/parties/{p['id']}", json={"confirmed": True})
        for f in s02_1.get("facts", []):
            client.patch(f"/api/v2/cases/{c1}/facts/{f['id']}", json={"confirmed": True})

        # S04 Evidence Vault upload
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        r_ex1 = client.post(
            f"/api/v2/cases/{c1}/stations/S04/exhibits",
            files={"file": ("moving_receipt.png", png, "image/png")},
        )
        assert r_ex1.status_code in (200, 201)

        # S08 Departure Packet (.zip with PDFs)
        r_dep1 = client.get(f"/api/v2/cases/{c1}/stations/S08/departure-packet.zip")
        assert r_dep1.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_dep1.content)) as zf:
            names1 = zf.namelist()
            assert any(n.endswith(".pdf") for n in names1), names1
            step_cards = [n for n in names1 if "STEP_CARD" in n.upper()]
            assert step_cards, names1
            _assert_pdf_ok(zf.read(step_cards[0]), ["COURTFORGE"])

        # S12 Confidential Mediation Worksheet PDF
        r_med1 = client.get(f"/api/v2/cases/{c1}/mediation/worksheet.pdf")
        assert r_med1.status_code == 200
        _assert_pdf_ok(r_med1.content, ["CONFIDENTIAL MEDIATION WORKSHEET", "TRE 408", "TRCP 11"])

        # Compiled Case Binder PDF
        r_bin1 = client.get(f"/api/v2/cases/{c1}/binder.pdf")
        assert r_bin1.status_code == 200
        _assert_pdf_ok(r_bin1.content, ["COURTFORGE", "EXHIBIT", "TRE 408"])

        # =====================================================================
        # CASE 2: CIVIL DEFENDANT (Marcus Vance v. Crestview HOA, County Court)
        # =====================================================================
        c2 = client.post("/api/v2/cases").json()["id"]
        assert client.put(
            f"/api/v2/cases/{c2}/stations/S01",
            json={"role": "defendant", "court_tier": "county", "posture": "served", "unlock_prep": True},
        ).status_code == 200

        client.post(
            f"/api/v2/cases/{c2}/stations/S02/story",
            json={
                "text": (
                    "Crestview HOA sued Marcus Vance for $18,500.00 in County Court. "
                    "I was served on December 1, 2026 and already paid $5,000.00."
                )
            },
        )
        s02_2 = client.get(f"/api/v2/cases/{c2}/stations/S02").json()
        for p in s02_2.get("parties", []):
            client.patch(f"/api/v2/cases/{c2}/parties/{p['id']}", json={"confirmed": True})
        for f in s02_2.get("facts", []):
            client.patch(f"/api/v2/cases/{c2}/facts/{f['id']}", json={"confirmed": True})

        # S03 Deterministic Defendant Answer Clock (TRCP 99(b) Mon after 20 days)
        r_s3 = client.put(
            f"/api/v2/cases/{c2}/stations/S03",
            json={"served_on": "2026-12-01"},
        )
        assert r_s3.status_code == 200
        clocks_2 = r_s3.json().get("clocks", [])
        assert any("answer" in (ck.get("kind") or "").lower() for ck in clocks_2), clocks_2

        # Defendant Departure Packet (.zip) & Compiled Case Binder (.pdf)
        r_dep2 = client.get(f"/api/v2/cases/{c2}/stations/S08/departure-packet.zip")
        assert r_dep2.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_dep2.content)) as zf:
            names2 = zf.namelist()
            assert any(n.endswith(".pdf") for n in names2), names2

        r_bin2 = client.get(f"/api/v2/cases/{c2}/binder.pdf")
        assert r_bin2.status_code == 200
        _assert_pdf_ok(r_bin2.content, ["COURTFORGE", "Defendant"])

        # =====================================================================
        # CASE 3: MUNICIPAL TICKET (Cedar Hill #2058785, DWLI-3101)
        # =====================================================================
        c3 = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{c3}/stations/S01", json={"track": "municipal", "role": "defendant"})
        r_scan = client.post(
            f"/api/v2/cases/{c3}/municipal/scan-ticket",
            files={"file": ("cedar_hill_ticket.png", png, "image/png")},
        )
        assert r_scan.status_code == 200
        pf = r_scan.json()["summary"]["meta"]["pending_fields"]
        assert pf["citation_number"]["value"] == "2058785"
        assert pf["appearance_date"]["value"] == "2026-12-11"

        # Accept PENDING -> Due Process Done -> Compile $20 Kit (.zip of PDFs)
        acc = {k: {**v, "status": "accepted"} for k, v in pf.items()}
        client.put(
            f"/api/v2/cases/{c3}/municipal/meta",
            json={"pending_fields": acc, "ticket_confirmed": True, "due_process_done": True, "chosen_door": "deferred"},
        )
        r_kit = client.get(f"/api/v2/cases/{c3}/municipal/kit.zip?door=deferred")
        assert r_kit.status_code == 200
        with zipfile.ZipFile(io.BytesIO(r_kit.content)) as zf:
            kit_files = zf.namelist()
            assert "00_STEP_CARD_TX_Traffic_Ticket.pdf" in kit_files
            assert "01_tx_mun_01_deferred_disposition.pdf" in kit_files
            _assert_pdf_ok(zf.read("00_STEP_CARD_TX_Traffic_Ticket.pdf"), ["2058785", "45A.302"])
            _assert_pdf_ok(zf.read("01_tx_mun_01_deferred_disposition.pdf"), ["2058785", "45A.305"])
