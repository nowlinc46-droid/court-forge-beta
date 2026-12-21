"""Tests for the 4 AI Engine Upgrades:
1. Native Gemini responseSchema + generate_multimodal_json()
2. Smart Clerical Gap-Filling (GET /stations/S02/next-question)
3. Batch Text-Screenshot -> Chronological TRCP 21c Log (POST /stations/S04/screenshots-to-timeline)
4. Side-by-Side Opposing Record Diff (POST /stations/S04/opposing-diff)
"""
from __future__ import annotations

import importlib
import sys
from datetime import date

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{tmp_path / 'ai_upgrades.db'}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "off")
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        sys.modules.pop(mod, None)
    main = importlib.import_module("cf2.main")
    with TestClient(main.app) as c:
        yield c


def _prep_case(client: TestClient, track: str = "civil", role: str = "plaintiff") -> str:
    c = client.post(f"/api/v2/cases?track={track}").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": role, "court_tier": "jp", "posture": "pre_suit", "unlock_prep": True},
    )
    return cid


def test_smart_clerical_next_question_progresses_and_completes(client):
    cid = _prep_case(client, track="civil", role="plaintiff")

    # 1. Fresh case should ask for opposing party name first
    r1 = client.get(f"/api/v2/cases/{cid}/stations/S02/next-question")
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["done"] is False
    assert d1["field"] == "opposing_party"
    assert d1["rule"]
    assert len(d1["quick_prompts"]) >= 1

    # Add & confirm opposing party, dated fact, county, and money item -> done=True
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    with db_mod.SessionLocal() as db:
        case = db.get(models.Case, cid)
        case.county = "Travis"
        db.add(models.Party(case_id=cid, side="defendant", name="Acme Roofing LLC", confirmed=True))
        db.add(
            models.Fact(
                case_id=cid,
                kind="event",
                fact_type="fact",
                text="Signed roofing contract on Jan 15, 2026.",
                occurred_on=date(2026, 1, 15),
                confirmed=True,
            )
        )
        db.add(
            models.MoneyItem(
                case_id=cid,
                money_type="claimed",
                amount=4500.0,
                description="Unfinished roof repair deposit",
                confirmed=True,
            )
        )
        db.commit()

    r2 = client.get(f"/api/v2/cases/{cid}/stations/S02/next-question")
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["done"] is True
    assert d2["field"] == ""


def test_screenshots_to_timeline_redacts_pii_and_keeps_all_items_pending(client, monkeypatch):
    cid = _prep_case(client, track="civil", role="plaintiff")
    ai_brain = importlib.import_module("cf2.ai_brain")

    captured_schema = {}

    def _fake_multimodal(sys_prompt, user_prompt, media_parts, *, response_schema=None, **_kwargs):
        captured_schema["schema"] = response_schema
        captured_schema["parts"] = len(media_parts)
        return (
            {
                "messages": [
                    {
                        "sender": "Landlord Dan",
                        "date_iso": "2026-02-10",
                        "time_text": "2:14 PM",
                        "message_text": "I will refund your $1,200 deposit; send SSN 123-45-6789.",
                        "source_file": "text_1.png",
                    },
                    {
                        "sender": "Tenant Sam",
                        "date_iso": "2026-02-11",
                        "time_text": "9:00 AM",
                        "message_text": "Keys returned to dropbox today.",
                        "source_file": "text_2.png",
                    },
                ]
            },
            "gemini-2.5-flash",
        )

    monkeypatch.setattr(ai_brain, "generate_multimodal_json", _fake_multimodal)

    # 1x1 valid PNG bytes
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc``\x00\x00"
        b"\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    res = client.post(
        f"/api/v2/cases/{cid}/stations/S04/screenshots-to-timeline",
        files=[
            ("files", ("text_1.png", tiny_png, "image/png")),
            ("files", ("text_2.png", tiny_png, "image/png")),
        ],
    )
    assert res.status_code == 201
    body = res.json()
    assert body["exhibits_added"] == 2
    assert body["pending_facts_added"] == 2
    assert body["pending_statements_added"] == 2
    assert captured_schema["parts"] == 2
    assert captured_schema["schema"] is not None

    # Verify strict PENDING discipline & TRCP 21c SSN redaction in SQLite
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    with db_mod.SessionLocal() as db:
        facts = db.query(models.Fact).filter(models.Fact.case_id == cid).all()
        stmts = db.query(models.CaseStatement).filter(models.CaseStatement.case_id == cid).all()
        assert len(facts) == 2
        assert len(stmts) == 2
        assert all(f.confirmed is False for f in facts)
        assert all(s.confirmed is False for s in stmts)
        assert all("123-45-6789" not in f.text for f in facts)
        assert all("123-45-6789" not in s.quote for s in stmts)


def test_opposing_diff_grounding_and_offline_fallback_both_stage_pending(client, monkeypatch):
    cid = _prep_case(client, track="civil", role="plaintiff")
    db_mod = importlib.import_module("cf2.db")
    models = importlib.import_module("cf2.models")
    with db_mod.SessionLocal() as db:
        db.add(
            models.Fact(
                case_id=cid,
                kind="event",
                fact_type="fact",
                text="Plaintiff delivered the repaired generator on March 1, 2026.",
                occurred_on=date(2026, 3, 1),
                confirmed=True,
            )
        )
        db.commit()

    ai_brain = importlib.import_module("cf2.ai_brain")

    # Part A: Mocked Gemini returns 1 grounded conflict + 1 hallucinated conflict (hallucinated must be dropped)
    def _fake_json(sys_prompt, user_prompt, **kwargs):
        assert kwargs.get("response_schema") is not None
        return (
            {
                "conflicts": [
                    {
                        "topic": "Delivery of generator",
                        "user_fact": "Plaintiff delivered the repaired generator on March 1, 2026.",
                        "opposing_quote": "Defendant denies ever receiving the generator on March 1, 2026.",
                    },
                    {
                        "topic": "Hallucinated claim",
                        "user_fact": "Some fact",
                        "opposing_quote": "Totally invented Martian spaceship quote not in text.",
                    },
                ],
                "opposing_statements": [
                    {
                        "speaker": "Defendant",
                        "quote": "Defendant denies ever receiving the generator on March 1, 2026.",
                        "occurred_on": "2026-03-01",
                    },
                    {
                        "speaker": "Defendant",
                        "quote": "Another hallucinated statement never written in the document.",
                        "occurred_on": "",
                    },
                ],
            },
            "gemini-2.5-flash",
        )

    monkeypatch.setattr(ai_brain, "generate_json", _fake_json)
    opp_text = b"ORIGINAL ANSWER\nDefendant denies ever receiving the generator on March 1, 2026.\n"
    res = client.post(
        f"/api/v2/cases/{cid}/stations/S04/opposing-diff",
        files={"file": ("opposing_answer.txt", opp_text, "text/plain")},
    )
    assert res.status_code == 201
    b1 = res.json()
    assert b1["pending_conflicts_added"] == 1
    assert b1["pending_statements_added"] == 1

    with db_mod.SessionLocal() as db:
        confs = db.query(models.CaseConflict).filter(models.CaseConflict.case_id == cid).all()
        stmts = db.query(models.CaseStatement).filter(models.CaseStatement.case_id == cid).all()
        exs = db.query(models.Exhibit).filter(models.Exhibit.case_id == cid).all()
        assert len(confs) == 1
        assert confs[0].confirmed is False
        assert "denies ever receiving" in confs[0].record_b
        assert len(stmts) == 1
        assert stmts[0].confirmed is False
        assert exs[0].owner == "opposing"

    # Part B: Offline fallback (generate_json returns None) still extracts grounded denial as PENDING
    monkeypatch.setattr(ai_brain, "generate_json", lambda *a, **kw: (None, "offline"))
    opp_text_2 = b"DEFENDANT NOTICE\nLandlord refuses to return the security deposit and did not inspect the unit.\n"
    res2 = client.post(
        f"/api/v2/cases/{cid}/stations/S04/opposing-diff",
        files={"file": ("landlord_letter.txt", opp_text_2, "text/plain")},
    )
    assert res2.status_code == 201
    b2 = res2.json()
    assert b2["provider"] == "offline"
    assert b2["pending_conflicts_added"] >= 1
    assert b2["pending_statements_added"] >= 1
