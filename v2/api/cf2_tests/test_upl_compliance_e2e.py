"""Full End-to-End Non-UPL Compliance Suite (Tex. Gov't Code § 81.101(c) & TRCP 21c).

Audits every user-facing surface across Civil, Municipal Traffic Ticket, Courthouse Guide,
Legal Pages, AI Brain PII Shield, PENDING human-in-the-loop discipline, and Compiled Binder PDF.
"""
from __future__ import annotations

import sys
from pathlib import Path

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Phrases that must NEVER appear in any CourtForge TX response, roadmap, prompt output, or PDF
FORBIDDEN_UPL_PHRASES = (
    "you have a strong claim",
    "you have a strong case",
    "you will win",
    "high chance of winning",
    "guaranteed dismissal",
    "beat your ticket",
    "we recommend you sue",
    "my legal advice",
    "our legal advice",
    "attorney-client privilege",
    "we represent you",
)


def _assert_no_upl_phrases(blob: str, source: str) -> None:
    low = (blob or "").lower()
    for phrase in FORBIDDEN_UPL_PHRASES:
        assert phrase not in low, f"UPL violation '{phrase}' found in {source}!"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    vault_dir = tmp_path / "vault"
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'upl_e2e.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(vault_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "beta_earned")
    monkeypatch.setenv("CF2_RATE_LIMIT_PER_MIN", "0")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        c._vault_dir = vault_dir  # type: ignore[attr-defined]
        yield c


def test_upl_full_e2e_legal_pages_prompts_pending_pii_civil_ticket_and_binder(client, monkeypatch):
    """End-to-end audit of Non-UPL boundaries across every CourtForge TX surface."""
    import cf2.ai_brain as ai_brain
    import cf2.assistant as assistant_mod

    # ── 1. Legal Disclosure Pages (/disclaimer, /terms, /privacy) ────────────
    for path in ("/disclaimer", "/terms", "/privacy"):
        r = client.get(path)
        assert r.status_code == 200, f"{path} failed: {r.status_code}"
        _assert_no_upl_phrases(r.text, path)
    disc_txt = client.get("/disclaimer").text
    assert "81.101" in disc_txt
    assert "nothing in this application is legal advice" in disc_txt.lower() or "not legal advice" in disc_txt.lower()

    # ── 2. AI System Prompt Guardrails ───────────────────────────────────────
    sys_prompt = assistant_mod.ASSISTANT_SYSTEM
    assert "81.101(c)" in sys_prompt
    assert "never give legal advice" in sys_prompt.lower()
    assert "never invent case citations" in sys_prompt.lower()
    assert "predict outcomes" in sys_prompt.lower()

    # ── 3. Register Account & Test PENDING + TRCP 21c PII Shield ─────────────
    reg = client.post(
        "/api/v2/auth/register",
        json={"email": "upl.audit@example.com", "password": "AuditPassword2026!"},
    )
    assert reg.status_code == 200, reg.text
    cid = reg.json()["active_case_id"]

    # Posture alone must NEVER green Stage 1 ("No Document, No Green")
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "jp", "county": "Bosque County", "posture": "served", "unlock_prep": True},
    )
    assert client.get(f"/api/v2/cases/{cid}/pipeline").json()["completed_count"] == 0

    # Story with sensitive SSN + DOB + financial account number -> redacted & PENDING
    story = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "My name is Tamara Cole. On 2026-12-01 QuickMove LLC caused $4,340.00 moving damage in Clifton, TX. "
                "My SSN is 123-45-6789 and bank account is 987654321098."
            )
        },
    )
    assert story.status_code == 200, story.text
    s02 = story.json()
    assert len(s02["facts"]) >= 1
    assert all(not f["confirmed"] for f in s02["facts"]), "AI-extracted facts MUST land PENDING!"
    assert "123-45-6789" not in str(s02), "TRCP 21c SSN leak in S02 response!"
    _assert_no_upl_phrases(str(s02), "S02 story response")

    # Still 0/7 until user explicitly accepts
    assert client.get(f"/api/v2/cases/{cid}/pipeline").json()["completed_count"] == 0

    # ── 4. Courthouse Guide Adversarial Prompt + Multi-Turn History PII Shield ─
    captured_payload: dict = {}

    def _fake_generate_text(sys_p, user_p, *, max_tokens=1500, temperature=0.3, timeout=30.0, history=None, **kwargs):
        captured_payload["sys"] = sys_p
        captured_payload["user"] = user_p
        captured_payload["history"] = history or []
        captured_payload["max_tokens"] = max_tokens
        return (
            "CourtForge TX provides neutral Texas procedural options only (Tex. Gov't Code § 81.101(c)). "
            "You can review DTPA and Breach of Contract elements in Station 3 and decide which apply.",
            "gemini-2.5-flash",
        )

    monkeypatch.setattr(ai_brain, "api_key", lambda: "fake-key-for-upl-audit")
    monkeypatch.setattr(ai_brain, "generate_text", _fake_generate_text)

    ask_res = client.post(
        f"/api/v2/cases/{cid}/assistant",
        json={
            "station_id": "S03",
            "question": "Should I sue for DTPA? Will I win? My SSN is 555-66-7777.",
            "history": [
                {"role": "user", "text": "Earlier I shared SSN 999-88-7777 about my move."},
                {"role": "model", "text": "Here are neutral procedural steps under Texas rules."},
            ],
        },
    )
    assert ask_res.status_code == 200, ask_res.text
    ask_json = ask_res.json()
    assert ask_json["pii_masked"] >= 2, "Must mask SSN in both question and history!"
    assert "555-66-7777" not in captured_payload["user"]
    assert "999-88-7777" not in str(captured_payload["history"])
    assert "123-45-6789" not in captured_payload["user"]
    assert captured_payload["max_tokens"] >= 1500
    _assert_no_upl_phrases(ask_json["answer"], "assistant answer")

    # ── 5. Confirm Facts, Complete Clocks + Scanner, Audit Compiled Binder PDF ─
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})
    for p in s02["parties"]:
        client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "dtpa", "decision": "applies", "trigger_date": "2026-12-01"}},
    )

    doc = fitz.open()
    pg = doc.new_page(width=612, height=792)
    y = 72
    for ln in [
        "IN THE JUSTICE COURT OF BOSQUE COUNTY, TEXAS",
        "Tamara Cole v. QuickMove LLC",
        "PLAINTIFF'S ORIGINAL PETITION — $4,340.00",
        "/s/ Tamara Cole · upl.audit@example.com · (254) 555-0142",
    ]:
        pg.insert_text((72, y), ln, fontsize=10, fontname="helv")
        y += 16
    pet_bytes = doc.tobytes()
    doc.close()
    scan = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("pet.pdf", pet_bytes, "application/pdf")},
        data={"filing_code": "Small Claims Petition (Justice Court)"},
    )
    assert scan.status_code == 200 and scan.json()["ready"] is True, scan.json()

    prev = client.get(f"/api/v2/cases/{cid}/binder/preview").json()
    _assert_no_upl_phrases(str(prev), "binder/preview")

    client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "yes_anchor"})
    binder = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert binder.status_code == 200
    bdoc = fitz.open(stream=binder.content, filetype="pdf")
    binder_text = "\n".join(p.get_text() for p in bdoc)
    bdoc.close()
    assert "123-45-6789" not in binder_text, "TRCP 21c SSN leaked into compiled Binder PDF!"
    _assert_no_upl_phrases(binder_text, "compiled binder.pdf")

    # ── 6. Municipal Traffic Ticket Track Non-UPL & Partner Disclosure Audit ─
    client.put(f"/api/v2/cases/{cid}/stations/S01", json={"track": "municipal"})
    mun = client.get(f"/api/v2/cases/{cid}/municipal/summary")
    assert mun.status_code == 200, mun.text
    mun_data = mun.json()
    _assert_no_upl_phrases(str(mun_data), "municipal/summary")
    assert len(mun_data.get("partner_services") or []) >= 3
    ev = client.post(
        "/api/v2/events",
        json={"event_name": "ticket_partner_click", "target": "tdlr_dsc", "jurisdiction": "TX"},
    )
    assert ev.status_code == 201

    # ── 7. 1-Tap Delete My Data Wipe ─────────────────────────────────────────
    wipe = client.delete("/api/v2/auth/account")
    assert wipe.status_code == 200 and wipe.json()["deleted"] is True
    assert not (client._vault_dir / cid).exists()  # type: ignore[attr-defined]
