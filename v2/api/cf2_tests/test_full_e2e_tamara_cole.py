"""Full front-to-back E2E test suite: Tamara Cole v. QuickMove (Clifton / Bosque County, TX).

Walks a real Texas Justice Court Plaintiff case from account registration through all 7 pipeline stages
(0/7 -> 2/7 pre-suit DTPA milestone -> 7/7 compiled Case Binder PDF) and finishes with 1-tap Delete My Data.
"""
from __future__ import annotations

import io
import sys
from pathlib import Path

import fitz
import pytest
from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01"
    b"\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _make_pdf(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 72
    for ln in lines:
        page.insert_text((72, y), ln, fontsize=10, fontname="helv")
        y += 16
    blob = doc.tobytes()
    doc.close()
    return blob


def _docx_text(blob: bytes) -> str:
    doc = Document(io.BytesIO(blob))
    return "\n".join(
        [p.text for p in doc.paragraphs]
        + [c.text for t in doc.tables for r in t.rows for c in r.cells]
    )


@pytest.fixture()
def client(tmp_path, monkeypatch):
    vault_dir = tmp_path / "vault"
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'tamara_cole_e2e.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(vault_dir))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    monkeypatch.setenv("CF2_BETA_INVITE_CODE", "")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "beta_earned")
    monkeypatch.setenv("CF2_BINDER_PRICE_CENTS", "10000")
    monkeypatch.setenv("CF2_MAX_CASES_PER_USER", "1")
    monkeypatch.setenv("CF2_RATE_LIMIT_PER_MIN", "0")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        c._vault_dir = vault_dir  # type: ignore[attr-defined]
        yield c


def test_tamara_cole_v_quickmove_full_front_to_back_0_to_7(client):
    """Develop Tamara Cole v. QuickMove (Clifton, TX, JP, Dec 1 2026, $4,340, DTPA) from 0/7 to 7/7 + full wipe."""

    # ── 0. Open-Beta Email + Password Registration (0/7 ready) ───────────────
    me0 = client.get("/api/v2/auth/me").json()
    assert me0["authenticated"] is False
    assert me0["invite_required"] is False

    reg = client.post(
        "/api/v2/auth/register",
        json={"email": "tamara.cole@example.com", "password": "CliftonMove2026!"},
    )
    assert reg.status_code == 200, reg.text
    cid = reg.json()["active_case_id"]
    assert cid

    p0 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p0["completed_count"] == 0

    # ── 1. Stage 1: S01 Role/Tier + S02 Story, TRCP 21c Redaction, 5-Type Ledger
    s01 = client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={
            "role": "plaintiff",
            "court_tier": "jp",
            "county": "Bosque County",
            "posture": "pre_suit",
            "unlock_prep": True,
        },
    )
    assert s01.status_code == 200, s01.text
    client.post(f"/api/v2/cases/{cid}/edu/S01")

    story = client.post(
        f"/api/v2/cases/{cid}/stations/S02/story",
        json={
            "text": (
                "My name is Tamara Cole in Clifton, Texas. On 2026-12-01 QuickMove LLC damaged my "
                "furniture and piano during a residential move causing $4,340.00 in damages after "
                "falsely promising insured white-glove handling (SSN 123-45-6789)."
            )
        },
    )
    assert story.status_code == 200, story.text
    s02_data = story.json()

    # Non-UPL PENDING discipline: extracted facts start unconfirmed; SSN redacted under TRCP 21c
    assert len(s02_data["facts"]) >= 1
    assert all(not f["confirmed"] for f in s02_data["facts"])
    assert "123-45-6789" not in str(s02_data)

    # Confirm extracted facts & parties
    for f in s02_data["facts"]:
        r = client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})
        assert r.status_code == 200
    for p in s02_data["parties"]:
        r = client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
        assert r.status_code == 200

    # Ensure both sides exist with TRCP 57 contact info
    client.post(
        f"/api/v2/cases/{cid}/parties",
        json={
            "side": "plaintiff",
            "name": "Tamara Cole",
            "is_user": True,
            "confirmed": True,
            "address": "412 N Avenue G, Clifton, TX 76634",
            "phone": "(254) 555-0142",
            "email": "tamara.cole@example.com",
        },
    )
    client.post(
        f"/api/v2/cases/{cid}/parties",
        json={
            "side": "defendant",
            "name": "QuickMove LLC",
            "confirmed": True,
            "address": "800 W 5th St, Clifton, TX 76634",
            "phone": "(254) 555-0198",
            "email": "claims@quickmove-example.com",
        },
    )

    # 5-type money ledger: story already auto-extracted $4,340.00 damages (confirmed above);
    # add paid ($850) and TRE 408 offer ($600, excluded from claimed total)
    truth_pre = client.get(f"/api/v2/cases/{cid}/truth").json()
    has_damages = truth_pre["money"]["claimed_total"] == 4340.0
    extra_items = [
        {"money_type": "paid", "amount": 850.0, "description": "Moving invoice paid to QuickMove", "confirmed": True},
        {"money_type": "offer", "amount": 600.0, "description": "QuickMove TRE 408 offer", "confirmed": True},
    ]
    if not has_damages:
        extra_items.insert(0, {"money_type": "damages", "amount": 4340.0, "description": "Damaged furniture & upright piano", "confirmed": True})

    for payload in extra_items:
        rm = client.post(f"/api/v2/cases/{cid}/money", json=payload)
        assert rm.status_code in (200, 201), rm.text

    truth = client.get(f"/api/v2/cases/{cid}/truth").json()
    assert truth["money"]["claimed_total"] == 4340.0
    assert truth["money"]["offer_total_excluded"] == 600.0

    p1 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p1["completed_count"] == 1
    assert {s["id"]: s["status"] for s in p1["stages"]}["intake"] == "done"

    # ── 2. Stage 2: S03 DTPA Claim & Clocks -> EXACT 2/7 READY MILESTONE ─────
    s03 = client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={
            "claim_decision": {
                "id": "dtpa",
                "decision": "applies",
                "trigger_date": "2026-12-01",
            },
            "dtpa_notice_sent": True,
        },
    )
    assert s03.status_code == 200, s03.text
    assert len(s03.json()["clocks"]) >= 1

    p2 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p2["completed_count"] == 2, p2
    st2 = {s["id"]: s["status"] for s in p2["stages"]}
    assert st2["intake"] == "done"
    assert st2["clocks"] == "done"
    assert st2["evidence"] == "current"

    # ── 3. Stage 3: S04 Evidence Vault + S05 Law Library -> 3/7 READY ────────
    # Unlock S04-S08 through normal advance/unlock progression
    for sid in ("S02", "S03"):
        client.post(f"/api/v2/cases/{cid}/edu/{sid}")

    ex1 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={"file": ("clifton_piano_damage.png", PNG_1X1, "image/png")},
    )
    assert ex1.status_code == 201, ex1.text
    ex1_obj = ex1.json()["exhibits"][0]
    ex1_id = ex1_obj["id"]
    assert ex1_obj["is_image"] is True

    ex2 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/exhibits",
        files={
            "file": (
                "quickmove_contract.pdf",
                _make_pdf(["QuickMove LLC Moving Agreement", "Customer: Tamara Cole", "Clifton, TX - 2026-12-01"]),
                "application/pdf",
            )
        },
    )
    assert ex2.status_code == 201, ex2.text

    # Link exhibit to confirmed fact + stamp TRE 902(10) Business Records Affidavit + verify thumbnail
    fact_id = s02_data["facts"][0]["id"]
    lnk = client.patch(
        f"/api/v2/cases/{cid}/exhibits/{ex1_id}",
        json={"linked_fact_ids": [fact_id], "affidavit_type": "business_records"},
    )
    assert lnk.status_code == 200, lnk.text
    thumb = client.get(ex1_obj["file_url"])
    assert thumb.status_code == 200
    assert thumb.content.startswith(b"\x89PNG")

    p3 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p3["completed_count"] == 3, p3
    assert {s["id"]: s["status"] for s in p3["stages"]}["evidence"] == "done"

    # ── 4. Stage 4: S06 Pleading + S08 6/6 Pre-Flight Scanner + eFile Receipt -> 4/7 READY
    pet_pdf = _make_pdf([
        "IN THE JUSTICE COURT OF BOSQUE COUNTY, TEXAS",
        "Tamara Cole v. QuickMove LLC",
        "PLAINTIFF'S ORIGINAL PETITION (DTPA - $4,340.00)",
        "Incident Date: December 1, 2026 — Clifton, Texas",
        "/s/ Tamara Cole · tamara.cole@example.com · (254) 555-0142",
    ])
    scan = client.post(
        f"/api/v2/cases/{cid}/preflight/inspect",
        files={"file": ("tamara_cole_petition.pdf", pet_pdf, "application/pdf")},
        data={"filing_code": "Small Claims Petition (Justice Court)"},
    )
    assert scan.status_code == 200, scan.text
    assert scan.json()["ready"] is True, scan.json()

    receipt_txt = b"eFileTexas Accepted Envelope #77421\nCause No. 26-JC1-00434\nBosque County Justice Court, Clifton TX"
    rec = client.post(
        f"/api/v2/cases/{cid}/stations/S08/receipt",
        files={"file": ("efile_receipt.txt", receipt_txt, "text/plain")},
    )
    assert rec.status_code == 200, rec.text
    assert rec.json()["cause_number"] == "26-JC1-00434"
    assert rec.json()["filing_status"] == "filed"

    p4 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p4["completed_count"] == 4, p4
    assert {s["id"]: s["status"] for s in p4["stages"]}["efile"] == "done"

    # ── 5. Stage 5: S09 Return of Service Document Drop -> JP 14-Day Answer Clock -> 5/7 READY
    ret_pdf = _make_pdf([
        "OFFICER'S RETURN OF SERVICE — BOSQUE COUNTY CONSTABLE",
        "Cause No. 26-JC1-00434 — Tamara Cole v. QuickMove LLC",
        "Served on QuickMove LLC in Clifton, Texas on December 10, 2026",
    ])
    s09_ret = client.post(
        f"/api/v2/cases/{cid}/stations/S09/return",
        files={"file": ("constable_return_of_service.pdf", ret_pdf, "application/pdf")},
        data={"served_on": "2026-12-10", "method": "constable"},
    )
    assert s09_ret.status_code == 200, s09_ret.text
    s09 = client.put(
        f"/api/v2/cases/{cid}/stations/S09",
        json={"method": "constable", "served_on": "2026-12-10"},
    )
    assert s09.status_code == 200, s09.text
    assert s09.json()["answer_clock"]["due_date"] == "2026-12-24"  # 14d JP TRCP 502.5(d)

    p5 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p5["completed_count"] == 5, p5
    assert {s["id"]: s["status"] for s in p5["stages"]}["service"] == "done"

    # ── 6. Stage 6: S10 Post-Service Fork A (Answer Filed) -> 6/7 READY ──────
    ans_pdf = _make_pdf([
        "IN THE JUSTICE COURT OF BOSQUE COUNTY, TEXAS",
        "Cause No. 26-JC1-00434 — Tamara Cole v. QuickMove LLC",
        "DEFENDANT QUICKMOVE LLC'S ORIGINAL ANSWER",
    ])
    s10 = client.post(
        f"/api/v2/cases/{cid}/stations/S10/answer",
        files={"file": ("quickmove_answer.pdf", ans_pdf, "application/pdf")},
        data={"filed_on": "2026-12-14"},
    )
    assert s10.status_code == 200, s10.text
    assert s10.json()["fork_status"] == "answer_filed"

    p6 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p6["completed_count"] == 6, p6
    assert {s["id"]: s["status"] for s in p6["stages"]}["answer_or_default"] == "done"
    triggers = {m["id"]: m["status"] for m in p6["motion_triggers"]}
    assert triggers["summary_judgment"] == "triggered"
    assert triggers["default_judgment"] == "not_triggered"

    # ── 7. Stage 7: S13 Trial Setting + S15 Signed Judgment + Exit Doors + Binder -> 7/7 READY
    ts = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S13", "doc_type": "trial_setting", "doc_date": "2027-02-18"},
        files={"file": ("trial_setting.pdf", _make_pdf(["Notice of Trial Setting: Feb 18, 2027"]), "application/pdf")},
    )
    assert ts.status_code == 200, ts.text
    assert ts.json()["dates"]["trial_on"] == "2027-02-18"

    client.put(
        f"/api/v2/cases/{cid}/m6/state",
        json={"judgment_outcome": "plaintiff_won", "judgment_amount": 4340.0},
    )
    jg = client.post(
        f"/api/v2/cases/{cid}/m6/document",
        data={"station_id": "S15", "doc_type": "final_judgment", "doc_date": "2026-12-15"},
        files={
            "file": (
                "signed_judgment.pdf",
                _make_pdf(["FINAL JUDGMENT", "Plaintiff Tamara Cole recovers $4,340.00 from QuickMove LLC"]),
                "application/pdf",
            )
        },
    )
    assert jg.status_code == 200, jg.text

    p7 = client.get(f"/api/v2/cases/{cid}/pipeline").json()
    assert p7["completed_count"] == 7, p7
    assert all(s["status"] == "done" for s in p7["stages"])

    # Exit Doors (Door B Appeal + Door C Enforcement 30d TRCP 627 Writ) & .ics Calendar Export
    doors = client.get(f"/api/v2/cases/{cid}/services/exit-doors").json()
    assert doors["is_jp"] is True
    assert doors["door_c_enforcement"]["abstract_ready"] is True
    assert doors["door_c_enforcement"]["writ_eligible_on"] == "2027-01-14"

    ics = client.get(f"/api/v2/cases/{cid}/calendar.ics")
    assert ics.status_code == 200
    assert "BEGIN:VCALENDAR" in ics.text

    # Binder Preview -> Value Moment Unlock -> Real Compiled Multi-Page Case Binder PDF
    prev = client.get(f"/api/v2/cases/{cid}/binder/preview").json()
    assert prev["claimed_total"] == 4340.0

    unlock = client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "yes_anchor"})
    assert unlock.status_code == 200, unlock.text
    assert unlock.json()["unlocked"] is True

    binder = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert binder.status_code == 200
    assert binder.content.startswith(b"%PDF-")
    bdoc = fitz.open(stream=binder.content, filetype="pdf")
    assert bdoc.page_count >= 3
    full_text = "\n".join(page.get_text() for page in bdoc)
    bdoc.close()
    assert "Tamara Cole" in full_text
    assert "QuickMove" in full_text
    assert "4,340.00" in full_text

    # Clock parity: every screen deadline due date appears in Section 4 of the compiled Binder PDF
    truth_final = client.get(f"/api/v2/cases/{cid}/truth").json()
    screen_due_dates = {
        str(d.get("due_date"))
        for d in (truth_final.get("deadlines") or [])
        if d.get("due_date")
    }
    assert screen_due_dates, "Expected at least one computed screen deadline"
    for due in screen_due_dates:
        assert due in full_text, f"Screen deadline {due} missing from compiled Binder PDF!"

    # Zero BC leakage in TX-only deploy
    for forbidden in ("British Columbia", "BCSC", "Rule 7-1", "Form 22"):
        assert forbidden not in full_text, f"BC leak '{forbidden}' found in TX Binder PDF!"

    # ── 8. 1-Tap Delete My Data Guarantee ────────────────────────────────────
    assert (client._vault_dir / cid).exists()  # type: ignore[attr-defined]
    wipe = client.delete("/api/v2/auth/account")
    assert wipe.status_code == 200 and wipe.json()["deleted"] is True
    assert not (client._vault_dir / cid).exists()  # type: ignore[attr-defined]
    assert client.get("/api/v2/auth/me").json()["authenticated"] is False


def test_whop_binder_100_and_tx_only_bc_lockout(client, monkeypatch):
    """Regression guard: Whop $100 paywall cannot be bypassed via beta-unlock, and BC never leaks in TX-only mode."""
    monkeypatch.setenv("CF2_PAYWALL_MODE", "whop")
    monkeypatch.setenv("CF2_BINDER_PRICE_CENTS", "10000")
    monkeypatch.setenv("CF2_ENABLED_JURISDICTIONS", "TX")

    reg = client.post(
        "/api/v2/auth/register",
        json={"email": "clifton.guard@example.com", "password": "GuardPassword123!"},
    )
    assert reg.status_code == 200, reg.text
    cid = reg.json()["active_case_id"]

    # 1. Binder preview shows honest $100.00 Whop checkout URL, unlocked=False
    prev = client.get(f"/api/v2/cases/{cid}/binder/preview").json()
    assert prev["paywall_mode"] == "whop"
    assert prev["price_display"] == "$100.00"
    assert prev["unlocked"] is False
    assert "whop.com" in (prev.get("checkout_url") or "")

    # 2. Cannot bypass Whop paywall with free beta-unlock (402)
    bypass = client.post(f"/api/v2/cases/{cid}/billing/beta-unlock", json={"wtp_answer": "skip"})
    assert bypass.status_code == 402

    # 3. Checkout endpoint returns Whop URL (not 503 Stripe error)
    chk = client.post(f"/api/v2/cases/{cid}/billing/checkout")
    assert chk.status_code == 200, chk.text
    assert "whop.com" in chk.json()["checkout_url"]

    # 4. Even if legacy DB row had jurisdiction='BC' or pending_jurisdiction='BC', TX-only deploy clamps to TX
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.jurisdiction = "BC"
        c.m6_state = {**(c.m6_state or {}), "pending_jurisdiction": {"code": "BC", "name": "British Columbia"}}
        db.commit()

    case_out = client.get(f"/api/v2/cases/{cid}").json()
    assert case_out["jurisdiction"] == "TX"
    s02 = client.get(f"/api/v2/cases/{cid}/stations/S02").json()
    assert s02["pending_jurisdiction"] is None

