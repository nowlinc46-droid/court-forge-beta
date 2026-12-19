"""M0 tests for the v2 station map, gates, and transitions (isolated DB)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _hear(c, cid, sid):
    assert c.post(f"/api/v2/cases/{cid}/edu/{sid}").status_code == 200
    _satisfy(cid, sid)


def _satisfy(cid, sid):
    """Fill station data directly so walk-through tests exercise transitions, not station UIs."""
    from datetime import date

    from cf2.db import SessionLocal
    from cf2.models import Case, Clock, Fact, Filing, Party, ServiceEvent

    with SessionLocal() as db:
        case = db.get(Case, cid)
        if sid == "S02":
            other = "defendant" if case.role == "plaintiff" else "plaintiff"
            db.add(Party(case_id=cid, side=case.role, name="Pat User", is_user=True, confirmed=True,
                         address="1 Main St Austin TX 78701", phone="(512) 555-0100", email="pat@example.com"))
            db.add(Party(case_id=cid, side=other, name="Other Side LLC", confirmed=True))
            db.add(Fact(case_id=cid, kind="event", text="Something happened", confirmed=True))
        elif sid == "S03":
            case.served_on = case.incident_on = date(2026, 1, 5)
            case.claim_family = "debt_contract"
            db.add(Clock(case_id=cid, station_id="S03", kind="answer", due_date=date(2026, 1, 20)))
        elif sid == "S04":
            case.vault_deferred = True
        elif sid == "S05":
            case.reviewed_rules = ["trcp_21", "trcp_57"]
        elif sid == "S06":
            db.add(Filing(case_id=cid, station_id="S06", doc_type="petition", status="final"))
        elif sid == "S07":
            case.fee_path = "pay_fee"
        elif sid == "S08":
            f = db.query(Filing).filter_by(case_id=cid, station_id="S06").first()
            if f:
                f.status = "filed"
                f.receipt_key = f"{cid}/receipt_seed.pdf"
            else:
                db.add(Filing(case_id=cid, station_id="S06", doc_type="petition", status="filed", receipt_key=f"{cid}/receipt_seed.pdf"))
        elif sid == "S09":
            db.add(ServiceEvent(case_id=cid, method="constable", served_on=date(2026, 1, 6), return_key=f"{cid}/return_seed.pdf"))
        elif sid == "S10":
            case.default_packet = {"scra_checked": True, "last_known_address": True, "accident_mistake": True, "meritorious_defense": True, "no_delay": True}
        elif sid in ("S11", "S12", "S13", "S14"):
            case.m6_state = {"discovery_mode": "jp_none", "mediation_status": "no_settlement", "trial_mode": "bench", "rehearsed_steps": [1, 2]}
        db.commit()


def _new(c):
    return c.post("/api/v2/cases").json()["id"]


def _through_s01(c, cid, role="plaintiff", posture="pre_suit"):
    c.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": role, "court_tier": "jp", "posture": posture})
    _hear(c, cid, "S01")
    return c.post(f"/api/v2/cases/{cid}/advance", json={})


def test_map_is_one_to_one():
    from cf2 import registry

    m = registry.load_map()
    ids = [s["id"] for s in m["stations"]]
    assert ids == [f"S{n:02d}" for n in range(1, 16)]
    elements = [s["element"] for s in m["stations"]]
    assert len(set(elements)) == 15, "every stage must map to exactly one unique element"
    wings = {w["id"] for w in m["wings"]}
    assert len(wings) == 8 and all(s["wing"] in wings for s in m["stations"])
    for s in m["stations"]:
        assert all(s["edu"].get(k) for k in ("what", "why", "missed", "options")), s["id"]
        assert s["rules"], s["id"]
        assert s["inputs"], s["id"]
        assert "TextInput" not in s["inputs"], "minimal-typing standard"
    for sid, outs in m["transitions"].items():
        for t in outs:
            assert t in ids or t == "CLOSED"


def test_s01_gate_blocks_until_role_tier_posture_and_lesson(client):
    cid = _new(client)
    r = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert r.status_code == 422
    missing = r.json()["detail"]["missing"]
    assert len(missing) == 4
    r = _through_s01(client, cid)
    assert r.status_code == 200
    assert r.json()["current_station"] == "S02"


def test_role_switchable_from_kiosk(client):
    cid = _new(client)
    _through_s01(client, cid)
    r = client.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": "defendant"})
    assert r.status_code == 200
    assert r.json()["role"] == "defendant"


def test_cannot_skip_lesson_or_branch(client):
    cid = _new(client)
    _through_s01(client, cid)
    r = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert r.status_code == 422 and r.json()["detail"]["code"] == "GATE_INCOMPLETE"
    for sid in ["S02", "S03", "S04", "S05", "S06", "S07", "S08"]:
        _hear(client, cid, sid)
        assert client.post(f"/api/v2/cases/{cid}/advance", json={}).status_code == 200
    _hear(client, cid, "S09")
    r = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert r.json()["detail"]["code"] == "BRANCH_REQUIRED"
    r = client.post(f"/api/v2/cases/{cid}/advance", json={"event": "ANSWER_MISSED"})
    assert r.json()["current_station"] == "S10"


def test_full_walk_to_trial_and_judgment(client):
    cid = _new(client)
    _through_s01(client, cid, role="defendant", posture="served")
    for sid in ["S02", "S03", "S04", "S05", "S06", "S07", "S08"]:
        _hear(client, cid, sid)
        client.post(f"/api/v2/cases/{cid}/advance", json={})
    steps = [("S09", "ANSWER_FILED"), ("S11", None), ("S12", "FACT_ISSUES"), ("S13", None), ("S14", None)]
    for sid, ev in steps:
        _hear(client, cid, sid)
        r = client.post(f"/api/v2/cases/{cid}/advance", json={"event": ev})
        assert r.status_code == 200, r.json()
    body = r.json()
    assert body["current_station"] == "S15"
    assert "S10" not in body["unlocked"], "default desk stays dark when an answer was filed"


def test_posture_fast_forward_marks_review_stations(client):
    cid = _new(client)
    r = _through_s01(client, cid, role="defendant", posture="answered")
    body = r.json()
    assert body["current_station"] == "S11"
    assert body["review_stations"] == ["S02", "S03", "S04", "S05", "S06", "S07", "S08", "S09"]
    assert set(body["review_stations"]) <= set(body["unlocked"])


def test_settlement_closes_case(client):
    cid = _new(client)
    _through_s01(client, cid, posture="answered")
    _hear(client, cid, "S11")
    client.post(f"/api/v2/cases/{cid}/advance", json={})
    _hear(client, cid, "S12")
    r = client.post(f"/api/v2/cases/{cid}/advance", json={"event": "SETTLED"})
    assert r.json()["current_station"] == "CLOSED"
    r = client.post(f"/api/v2/cases/{cid}/advance", json={})
    assert r.json()["detail"]["code"] == "CASE_CLOSED"


def test_education_open_on_locked_station(client):
    cid = _new(client)
    r = client.post(f"/api/v2/cases/{cid}/edu/S14")
    assert r.status_code == 200 and "S14" in r.json()["edu_heard"]
    assert r.json()["current_station"] == "S01"
