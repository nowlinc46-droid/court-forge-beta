"""Regression tests for the Courthouse Guide live status & procedural assistant."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from cf2.main import app


def test_courthouse_guide_status_and_guided_questions(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX,BC")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]

        # 1. Fresh case recommends choosing role in Kiosk
        g1 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S01")
        assert g1.status_code == 200
        d1 = g1.json()
        assert d1["primary_action"]["station_id"] == "S01"
        assert len(d1["guided_questions"]) >= 3

        # 2. Set role & upload 2 photos -> S04 guide surfaces Vision Batch nudge
        client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "plaintiff", "court_tier": "county", "unlock_prep": True})
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("Photo_01.png", png, "image/png")})
        client.post(f"/api/v2/cases/{cid}/stations/S04/exhibits", files={"file": ("Photo_02.png", png, "image/png")})

        g4 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S04")
        assert g4.status_code == 200
        d4 = g4.json()
        assert d4["counts"]["unindexed_media"] == 2
        assert "Vision Batch" in d4["primary_action"]["label"]

        # 3. Guided question calls assistant cleanly (offline fallback works without API key)
        ans = client.post(f"/api/v2/cases/{cid}/assistant", json={"station_id": "S04", "question": d4["guided_questions"][0]})
        assert ans.status_code == 200
        assert len(ans.json()["answer"]) > 10

        # 4. S08 with tier selected reflects tier in greeting and Download action
        g8 = client.get(f"/api/v2/cases/{cid}/guide/status?station_id=S08")
        assert g8.status_code == 200
        assert "COUNTY" in g8.json()["greeting"]
        assert "Download Attorney Handoff / Brief" in g8.json()["primary_action"]["label"]

        # 5. Defendant with exhibits but no Answer clock -> prompts S03 Clocks & Defendant question
        cid_def = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid_def}/stations/S01", json={"role": "defendant", "court_tier": "jp", "unlock_prep": True})
        client.post(f"/api/v2/cases/{cid_def}/stations/S04/exhibits", files={"file": ("Served.png", png, "image/png")})
        g_def = client.get(f"/api/v2/cases/{cid_def}/guide/status?station_id=S03")
        assert g_def.status_code == 200
        d_def = g_def.json()
        assert d_def["primary_action"]["station_id"] == "S03"
        assert "Answer Deadline" in d_def["guided_questions"][1]

        # 6. BC case returns BC-native questions & CSO/Registry language (zero Texas leakage)
        cid_bc = client.post("/api/v2/cases").json()["id"]
        r_bc_s1 = client.put(
            f"/api/v2/cases/{cid_bc}/stations/S01",
            json={"jurisdiction": "BC", "role": "plaintiff", "court_tier": "district", "unlock_prep": True},
        )
        assert r_bc_s1.status_code == 200
        client.post(f"/api/v2/cases/{cid_bc}/stations/S04/exhibits", files={"file": ("Contract.png", png, "image/png")})
        g_bc = client.get(f"/api/v2/cases/{cid_bc}/guide/status?station_id=S08")
        assert g_bc.status_code == 200
        d_bc = g_bc.json()
        assert "BC SUPREME COURT" in d_bc["greeting"]
        assert "Court Services Online (CSO)" in d_bc["greeting"]
        assert "eFileTexas" not in d_bc["greeting"]
        assert any("CSO" in q for q in d_bc["guided_questions"])


def test_courthouse_guide_pro_model_tier_and_flash_fallback(monkeypatch: pytest.MonkeyPatch):
    import cf2.ai_brain as ai_brain

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-gemini-key")

    called_urls: list[str] = []

    class _FakeResp:
        def __init__(self, status_code: int, text_out: str = ""):
            self.status_code = status_code
            self._text_out = text_out

        def json(self):
            return {"candidates": [{"content": {"parts": [{"text": self._text_out}]}}]}

    def _fake_post(url: str, **kwargs):
        called_urls.append(url)
        if "-pro" in url:
            return _FakeResp(429, "")  # Simulate Pro quota exhausted -> auto-fallback to Flash
        return _FakeResp(200, "Neutral Texas procedural steps under TRCP.")

    monkeypatch.setenv("GEMINI_API_KEY", "test-ci-key")
    monkeypatch.setattr(ai_brain.httpx, "post", _fake_post)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        res = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S01", "question": "Walk me through my first steps.", "model_tier": "pro"},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["provider"] == "gemini"
        assert "flash" in data["model"]
        assert any("-pro" in u for u in called_urls)
        assert any("flash" in u for u in called_urls)


def test_courthouse_guide_voice_and_chat_nav_actions(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]

        # Explicit navigation command -> auto_navigate=True
        r_vault = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S01", "question": "Take me to my Evidence Vault"},
        )
        assert r_vault.status_code == 200
        nav1 = r_vault.json()["nav_action"]
        assert nav1 is not None
        assert nav1["kind"] == "station"
        assert nav1["station_id"] == "S04"
        assert nav1["auto_navigate"] is True

        # Calendar command -> S03
        r_cal = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S01", "question": "Open my deadlines calendar"},
        )
        nav2 = r_cal.json()["nav_action"]
        assert nav2["station_id"] == "S03"
        assert nav2["auto_navigate"] is True

        # Binder command -> kind='binder'
        r_bin = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S08", "question": "Compile my case binder"},
        )
        nav3 = r_bin.json()["nav_action"]
        assert nav3["kind"] == "binder"
        assert nav3["auto_navigate"] is True

        # Informational question about Vault -> auto_navigate=False (offers 1-tap button without hijacking screen)
        r_info = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S01", "question": "How does the Evidence Vault work under TRE 901?"},
        )
        nav4 = r_info.json()["nav_action"]
        assert nav4["station_id"] == "S04"
        assert nav4["auto_navigate"] is False

        # Mediation command -> navigates directly to Civil S12 Mediation & Settlement Round Table
        r_med = client.post(
            f"/api/v2/cases/{cid}/assistant",
            json={"station_id": "S01", "question": "Walk me to mediation and Rule 11 settlement"},
        )
        nav5 = r_med.json()["nav_action"]
        assert nav5 is not None
        assert nav5["station_id"] == "S12"
        assert nav5["auto_navigate"] is True


def test_civil_s12_confidential_mediation_worksheet_pdf_and_checklist(monkeypatch: pytest.MonkeyPatch):
    import fitz

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(
            f"/api/v2/cases/{cid}/stations/S01",
            json={"role": "plaintiff", "court_tier": "jp", "unlock_prep": True},
        )

        # Toggle 2 S12 mediation checklist items via M6 state
        r_chk = client.put(
            f"/api/v2/cases/{cid}/m6/state",
            json={"mediation_status": "scheduled", "mediation_checklist": ["authority_set", "rule11_terms"]},
        )
        assert r_chk.status_code == 200
        assert r_chk.json()["state"]["mediation_checklist"] == ["authority_set", "rule11_terms"]

        # Download Confidential TRE 408 / TRCP 11 Mediation Worksheet PDF
        r_pdf = client.get(f"/api/v2/cases/{cid}/mediation/worksheet.pdf")
        assert r_pdf.status_code == 200
        assert r_pdf.headers["content-type"].startswith("application/pdf")
        assert r_pdf.content.startswith(b"%PDF-")

        doc = fitz.open(stream=r_pdf.content, filetype="pdf")
        full_text = "\n".join(page.get_text("text") for page in doc)
        doc.close()

        assert "CONFIDENTIAL MEDIATION WORKSHEET" in full_text
        assert "TRE 408" in full_text
        assert "TRCP 11" in full_text
        low = full_text.lower()
        for banned in ("strong claim", "guaranteed to win", "you should settle for", "probability of winning"):
            assert banned not in low


def test_municipal_ticket_vision_scanner_json_mode_and_full_fields(monkeypatch: pytest.MonkeyPatch):
    import json as _json
    import httpx
    import cf2.ai_brain as ai_brain

    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-gemini-key")

    captured_gen_cfg: dict = {}

    class _FakeResp:
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": _json.dumps(
                                        {
                                            "citation_number": "TX-884120",
                                            "court_name": "Round Rock Municipal Court",
                                            "court_city": "Round Rock, TX",
                                            "court_address": "301 W Bagdad Ave",
                                            "court_phone": "(512) 218-5480",
                                            "violation_desc": "Speeding",
                                            "posted_speed": "40",
                                            "alleged_speed": "52",
                                            "fine_amount": "$215.00",
                                            "citation_date": "2026-12-01",
                                            "appearance_date": "2026-12-22",
                                            "subtrack": "moving",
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

    def _fake_post(url: str, **kwargs):
        captured_gen_cfg.update((kwargs.get("json") or {}).get("generationConfig") or {})
        return _FakeResp()

    monkeypatch.setattr(httpx, "post", _fake_post)

    with TestClient(app) as client:
        cid = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "municipal", "role": "defendant"})
        png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde"
        res = client.post(
            f"/api/v2/cases/{cid}/municipal/scan-ticket",
            files={"file": ("ticket.png", png, "image/png")},
        )
        assert res.status_code == 200, res.text
        data = res.json()
        assert data["fields_found"] >= 10
        assert captured_gen_cfg.get("responseMimeType") == "application/json"
        assert int(captured_gen_cfg.get("maxOutputTokens") or 0) >= 2048
        meta = data["summary"]["meta"]
        assert meta["citation_number"] == "TX-884120"
        assert meta["court_name"] == "Round Rock Municipal Court"
        assert meta["alleged_speed"] == "52"
        assert meta["posted_speed"] == "40"
        assert meta["fine_amount"] == "$215.00"
        assert data["summary"]["appearance_date"] == "2026-12-22"


def test_dev_email_bypasses_one_case_per_user_limit(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_MAX_CASES_PER_USER", "1")
    monkeypatch.setenv("CF2_DEV_EMAILS", "nowlinc46@gmail.com")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")

    with TestClient(app) as client:
        # 1. Dev user can create multiple work cases cleanly
        r_reg = client.post(
            "/api/v2/auth/register",
            json={"email": "nowlinc46@gmail.com", "password": "DevPassword123!"},
        )
        assert r_reg.status_code in (200, 409)
        if r_reg.status_code == 409:
            assert client.post(
                "/api/v2/auth/login",
                json={"email": "nowlinc46@gmail.com", "password": "DevPassword123!"},
            ).status_code == 200
        c1 = client.post("/api/v2/cases")
        c2 = client.post("/api/v2/cases")
        assert c1.status_code == 201
        assert c2.status_code == 201
        assert c1.json()["id"] != c2.json()["id"]

    with TestClient(app) as beta_client:
        # 2. Regular beta user stays capped at 1 case (402 on 2nd create)
        r_b = beta_client.post(
            "/api/v2/auth/register",
            json={"email": "regular.beta@example.com", "password": "BetaPassword123!"},
        )
        if r_b.status_code == 409:
            assert beta_client.post(
                "/api/v2/auth/login",
                json={"email": "regular.beta@example.com", "password": "BetaPassword123!"},
            ).status_code == 200
        r_extra = beta_client.post("/api/v2/cases")
        assert r_extra.status_code == 402


def test_courthouse_guide_municipal_4_stage_and_civil_s10_forks(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")

    with TestClient(app) as client:
        # 1. Municipal 4-stage fork progression
        cid_m = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid_m}/stations/S01", json={"track": "municipal", "role": "defendant"})
        g_m1 = client.get(f"/api/v2/cases/{cid_m}/guide/status?station_id=S01").json()
        assert g_m1["primary_action"]["station_id"] == "S01"

        client.put(
            f"/api/v2/cases/{cid_m}/municipal/meta",
            json={"pending_fields": {"citation_number": {"label": "Citation #", "value": "2058785", "status": "pending"}}, "ticket_confirmed": False},
        )
        g_m2 = client.get(f"/api/v2/cases/{cid_m}/guide/status?station_id=S02").json()
        assert g_m2["primary_action"]["station_id"] == "S02"

        client.put(f"/api/v2/cases/{cid_m}/municipal/meta", json={"ticket_confirmed": True, "due_process_done": False})
        g_m3 = client.get(f"/api/v2/cases/{cid_m}/guide/status?station_id=S05").json()
        assert g_m3["primary_action"]["station_id"] == "S05"

        client.put(f"/api/v2/cases/{cid_m}/municipal/meta", json={"due_process_done": True})
        g_m4 = client.get(f"/api/v2/cases/{cid_m}/guide/status?station_id=S08").json()
        assert g_m4["primary_action"]["station_id"] == "S08"

        # 2. Civil S10 fork after S08 receipt + S09 Return of Service (via real API endpoints)
        cid_c = client.post("/api/v2/cases").json()["id"]
        client.put(f"/api/v2/cases/{cid_c}/stations/S01", json={"role": "plaintiff", "court_tier": "jp", "unlock_prep": True})
        r_ext = client.post(
            f"/api/v2/cases/{cid_c}/stations/S02/story",
            json={"text": "On December 1, 2026, QuickMove Van Lines LLC damaged Tamara Cole's piano in Austin Texas causing $4,340.00 in damages."},
        )
        assert r_ext.status_code == 200
        s02 = client.get(f"/api/v2/cases/{cid_c}/stations/S02").json()
        for f in s02.get("facts", []):
            client.patch(f"/api/v2/cases/{cid_c}/facts/{f['id']}", json={"confirmed": True})
        for p in s02.get("parties", []):
            client.patch(f"/api/v2/cases/{cid_c}/parties/{p['id']}", json={"confirmed": True})
        r_rec = client.post(
            f"/api/v2/cases/{cid_c}/stations/S08/receipt",
            files={"file": ("receipt.txt", b"Accepted eFileTexas Envelope 123 Cause No. 2026-CV-001", "text/plain")},
        )
        assert r_rec.status_code == 200
        r_conf = client.post(f"/api/v2/cases/{cid_c}/stations/S08/confirm-filed", json={"cause_number": "2026-CV-001"})
        assert r_conf.status_code == 200
        r_ret = client.post(
            f"/api/v2/cases/{cid_c}/stations/S09/return",
            files={"file": ("return.txt", b"Served on 2026-12-05 by Constable Precinct 1", "text/plain")},
        )
        assert r_ret.status_code == 200

        g_c10 = client.get(f"/api/v2/cases/{cid_c}/guide/status?station_id=S09").json()
        assert g_c10["primary_action"]["station_id"] == "S10"

        # Voice navigation for Law Library Due Process Screen
        nav_dp = client.post(
            f"/api/v2/cases/{cid_c}/assistant",
            json={"station_id": "S01", "question": "Open the due process projection screen"},
        ).json()["nav_action"]
        assert nav_dp["station_id"] == "S05"
        assert nav_dp["auto_navigate"] is True

        # Single-origin landing route /welcome
        r_wel = client.get("/welcome")
        assert r_wel.status_code == 200
        assert "Choose your starting point" in r_wel.text
        assert "Traffic Tickets" in r_wel.text
        assert 'href="/?app=1&amp;track=municipal"' in r_wel.text
        assert 'href="/?app=1&amp;track=eviction"' in r_wel.text
        assert 'href="/?app=1&amp;track=civil"' in r_wel.text
        assert 'href="/?app=1&amp;track=family"' in r_wel.text
        assert "each has an optional one-time $49 kit unlock" in r_wel.text
        assert "CourtForge Mission" in r_wel.text



