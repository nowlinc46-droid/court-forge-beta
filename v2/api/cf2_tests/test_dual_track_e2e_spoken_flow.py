"""Dual-Track End-to-End Verification with Spoken EDU & Guide Script Audits.

Track 1 (Municipal / City Ticket): Cedar Hill Citation #2058785 (11/11/2026, DWLI-3101, 30-day appearance window)
Track 2 (Texas Civil): Tamara Cole v. QuickMove Van Lines LLC (TX JP, DTPA, $4,340 damages + $800 TRE 408 offer, S01 -> S15 + Binder)
"""
from __future__ import annotations

import json
from datetime import date
import httpx
import pytest
from fastapi.testclient import TestClient



def test_dual_track_e2e_ticket_and_civil_with_spoken_steps(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")

    # Import lazily: other test modules purge/reload `cf2`, so a collection-time `app` would not share
    # the same models/registry as the in-test `cf2.models` imports below.
    from cf2.main import app
    import cf2.ai_brain as ai_brain
    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-gemini-key")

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
                                                "warnings_desc": "WARNING: Failure to Display Two License Plates - 9127; WARNING: Expired Registration - 3656",
                                                "dl_state": "KS",
                                                "dl_class": "C",
                                                "posted_speed": "",
                                                "alleged_speed": "",
                                                "fine_amount": "",
                                                "officer_name": "C WALDEN 243",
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

    with TestClient(app) as client:
        # =====================================================================
        # TRACK 1: MUNICIPAL / CITY TICKET E2E (Cedar Hill Citation #2058785)
        # =====================================================================
        cid_t = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid_t}/stations/S01", json={"track": "municipal", "role": "defendant"})

        # Step 1 (Upload / Intake) Guide Spoken Greeting
        g_t1 = client.get(f"/api/v2/cases/{cid_t}/guide/status?station_id=S01").json()
        assert g_t1["primary_action"]["station_id"] == "S01"
        assert "Ticket Intake" in g_t1["greeting"]

        # Step 2 (Scan Citation -> PENDING cards, 30-day window derived)
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        r_scan = client.post(
            f"/api/v2/cases/{cid_t}/municipal/scan-ticket",
            files={"file": ("cedar_hill_2058785.png", png, "image/png")},
        )
        assert r_scan.status_code == 200
        scan_data = r_scan.json()
        assert scan_data["fields_found"] >= 10
        pending = scan_data["summary"]["meta"]["pending_fields"]
        assert pending["citation_number"]["status"] == "pending"
        assert pending["court_name"]["value"] == "Cedar Hill Municipal Court"
        assert pending["appearance_date"]["value"] == "2026-12-11"

        g_t2 = client.get(f"/api/v2/cases/{cid_t}/guide/status?station_id=S02").json()
        assert g_t2["primary_action"]["station_id"] == "S02"
        assert "extracted ticket card(s)" in g_t2["greeting"]

        # Accept all PENDING cards & confirm ticket -> transitions to Step 3 (Law Library Due Process)
        accepted_pf = {k: {**v, "status": "accepted"} for k, v in pending.items()}
        r_conf = client.put(
            f"/api/v2/cases/{cid_t}/municipal/meta",
            json={"pending_fields": accepted_pf, "ticket_confirmed": True},
        )
        assert r_conf.status_code == 200
        g_t3 = client.get(f"/api/v2/cases/{cid_t}/guide/status?station_id=S05").json()
        assert g_t3["primary_action"]["station_id"] == "S05"
        assert "Due Process Projection Screen" in g_t3["greeting"]

        # Step 3 Complete (Due Process briefing finished) -> transitions to Step 4 (Free Roadmap + $20 Kit)
        r_dp = client.put(
            f"/api/v2/cases/{cid_t}/municipal/meta",
            json={"due_process_done": True, "chosen_door": "deferred"},
        )
        assert r_dp.status_code == 200
        g_t4 = client.get(f"/api/v2/cases/{cid_t}/guide/status?station_id=S08").json()
        assert g_t4["primary_action"]["station_id"] == "S08"
        assert "completed your Texas Due Process briefing" in g_t4["greeting"]

        # Download $20 Ticket Resolution Kit (.zip)
        r_kit = client.get(f"/api/v2/cases/{cid_t}/municipal/kit.zip?door=deferred")
        assert r_kit.status_code == 200
        assert r_kit.headers["content-type"] == "application/zip"

        # =====================================================================
        # TRACK 2: TEXAS CIVIL E2E (Tamara Cole v. QuickMove Van Lines LLC)
        # =====================================================================
        from cf2 import registry
        m = registry.load_map()
        stations_by_id = {s["id"]: s for s in m["stations"]}

        cid_c = client.post("/api/v2/cases").json()["id"]
        g_c1 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S01").json()
        assert g_c1["primary_action"]["station_id"] == "S01"

        # Verify S01..S15 every station has full 4-part spoken EDU script + mark heard
        for sid in [f"S{n:02d}" for n in range(1, 16)]:
            st = stations_by_id[sid]
            edu = st["edu"]
            assert all(edu.get(k) for k in ("what", "why", "missed", "options")), f"{sid} missing edu"
            assert client.post(f"/api/v2/cases/{cid_c}/edu/{sid}").status_code == 200

        # S01 Role & Tier -> Civil Intake
        client.put(f"/api/v2/cases/{cid_c}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "posture": "pre_suit", "unlock_prep": True})
        g_c2 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S02").json()
        assert g_c2["primary_action"]["station_id"] == "S02"

        # S02 Story Intake + PENDING accept ($4,340 damages + $800 TRE 408 offer)
        from contextlib import contextmanager
        from cf2.db import get_db
        from cf2.models import Case, Clock, Fact, Filing, Party, ServiceEvent

        @contextmanager
        def _db_session():
            gen = app.dependency_overrides.get(get_db, get_db)()
            sess = next(gen)
            try:
                yield sess
            finally:
                gen.close()

        with _db_session() as db:
            db.add(Party(case_id=cid_c, side="plaintiff", name="Tamara Cole", is_user=True, confirmed=True,
                         address="412 Oak St Austin TX 78701", phone="(512) 555-0199", email="tamara@example.com"))
            db.add(Party(case_id=cid_c, side="defendant", name="QuickMove Van Lines LLC", confirmed=True))
            db.add(Fact(case_id=cid_c, kind="event", text="Movers damaged heirloom piano and dining table on delivery.",
                        occurred_on=date(2026, 12, 1), confirmed=True))
            db.add(Fact(case_id=cid_c, kind="money", fact_type="damage", money_role="damage",
                        text="Repair and replacement value for damaged furniture", amount=4340.0, confirmed=True))
            db.add(Fact(case_id=cid_c, kind="money", fact_type="offer", money_role="offer",
                        text="TRE 408 pre-suit settlement offer from QuickMove", amount=800.0, confirmed=True))
            case_obj = db.get(Case, cid_c)
            case_obj.incident_on = date(2026, 12, 1)
            case_obj.claim_family = "dtpa"
            case_obj.vault_deferred = True
            case_obj.reviewed_rules = ["trcp_21", "trcp_57"]
            case_obj.fee_path = "pay_fee"
            db.add(Clock(case_id=cid_c, station_id="S03", kind="limitations", due_date=date(2028, 12, 1)))
            db.commit()

        # S08 Guide check before filing -> Clerk Window Bay 1
        g_c8 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S08").json()
        assert g_c8["primary_action"]["station_id"] == "S08"

        # Record S08 filed receipt -> Guide advances to S09 Service
        with _db_session() as db:
            db.add(Filing(case_id=cid_c, station_id="S08", doc_type="petition", status="filed", receipt_key="rec_tc_1"))
            db.commit()
        g_c9 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S09").json()
        assert g_c9["primary_action"]["station_id"] == "S09"

        # Record S09 Return of Service -> Guide forks to S10 Answer vs Default
        with _db_session() as db:
            db.add(ServiceEvent(case_id=cid_c, method="constable", served_on=date(2026, 12, 18), return_key="ret_tc_1"))
            db.commit()
        g_c10 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S10").json()
        assert g_c10["primary_action"]["station_id"] == "S10"

        # Record S10 Answer on file -> Guide unlocks S11-S12 Courtroom & Civil Mediation
        with _db_session() as db:
            db.add(
                Filing(
                    case_id=cid_c,
                    station_id="S10",
                    doc_type="answer",
                    status="filed",
                    receipt_key="rec_tc_answer",
                )
            )
            db.commit()
        g_c11 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S11").json()
        assert g_c11["primary_action"]["station_id"] == "S11"

        # S12 Confidential Mediation Worksheet PDF + S15 Final Judgment Exit Fork
        r_med = client.get(f"/api/v2/cases/{cid_c}/mediation/worksheet.pdf")
        assert r_med.status_code == 200 and r_med.content.startswith(b"%PDF-")

        with _db_session() as db:
            db.add(
                Filing(
                    case_id=cid_c,
                    station_id="S15",
                    doc_type="final_judgment",
                    status="filed",
                    receipt_key="rec_tc_judgment",
                )
            )
            db.commit()
        g_c15 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S15").json()
        assert g_c15["primary_action"]["station_id"] == "S15"

        # Compile full Bates Case Binder PDF
        r_bin = client.get(f"/api/v2/cases/{cid_c}/binder.pdf")
        assert r_bin.status_code == 200
        assert r_bin.content.startswith(b"%PDF-")
