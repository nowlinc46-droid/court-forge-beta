"""Contract, transition-authority, replay, and deletion tests for the v2 civil spine."""
from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'spine.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for module in [name for name in list(sys.modules) if name == "cf2" or name.startswith("cf2.")]:
        del sys.modules[module]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as test_client:
        yield test_client


def _new_case(client, *, role: str = "plaintiff") -> str:
    case_id = client.post("/api/v2/cases").json()["id"]
    saved = client.put(
        f"/api/v2/cases/{case_id}/stations/S01",
        json={"role": role, "court_tier": "jp", "county": "Travis", "posture": "pre_suit"},
    )
    assert saved.status_code == 200
    return case_id


def test_spine_snapshot_exposes_contract_and_pending_facts(client):
    case_id = _new_case(client)
    from cf2.db import SessionLocal
    from cf2.models import Fact

    with SessionLocal() as db:
        db.add(
            Fact(
                case_id=case_id,
                kind="event",
                text="A written agreement required delivery of a parcel.",
                source="manual",
                confirmed=False,
            )
        )
        db.commit()

    snapshot = client.get(f"/api/v2/cases/{case_id}/spine")
    assert snapshot.status_code == 200
    body = snapshot.json()
    assert body["blueprint_id"] == "tx_civil_plaintiff"
    assert body["station_id"] == "S01"
    assert body["stage"] == "Role, Court Tier & Posture"
    assert body["facts"] == [
        {
            "id": body["facts"][0]["id"],
            "kind": "event",
            "text": "A written agreement required delivery of a parcel.",
            "occurred_on": None,
            "amount": None,
            "confirmed": False,
            "source": "manual",
        }
    ]
    assert body["gates"][0]["passed"] is False
    assert body["blocking_reasons"]
    assert body["available_transitions"] == [
        {"event": "ADVANCE", "label": "Continue", "target": "S02"}
    ]


def test_transition_is_authoritative_and_replays_without_legacy_duplicate(client):
    case_id = _new_case(client)
    blocked = client.post(f"/api/v2/cases/{case_id}/advance", json={})
    assert blocked.status_code == 422

    assert client.post(f"/api/v2/cases/{case_id}/edu/S01").status_code == 200
    advanced = client.post(f"/api/v2/cases/{case_id}/advance", json={})
    assert advanced.status_code == 200
    assert advanced.json()["blueprint_id"] == "tx_civil_plaintiff"
    assert advanced.json()["current_station"] == "S02"

    from cf2.db import SessionLocal
    from cf2.models import Case, SpineEvent
    from cf2.spine.events import replay_station

    with SessionLocal() as db:
        events = db.query(SpineEvent).filter(SpineEvent.case_id == case_id).order_by(SpineEvent.sequence).all()
        assert len(events) == 1
        assert events[0].event_type == "ADVANCE"
        assert events[0].from_station == "S01"
        assert events[0].to_station == "S02"
        assert replay_station(events) == db.get(Case, case_id).current_station


def test_branch_options_come_from_spine_contract(client):
    case_id = _new_case(client)
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        case = db.get(Case, case_id)
        case.current_station = "S09"
        db.commit()

    snapshot = client.get(f"/api/v2/cases/{case_id}/spine").json()
    assert [item["event"] for item in snapshot["available_transitions"]] == [
        "ANSWER_MISSED",
        "ANSWER_FILED",
    ]


def test_petition_filed_event_links_to_filing_source(client):
    case_id = _new_case(client)
    from cf2.db import SessionLocal
    from cf2.models import Case, EduProgress, Filing

    with SessionLocal() as db:
        case = db.get(Case, case_id)
        case.current_station = "S08"
        filing = Filing(
            case_id=case_id,
            station_id="S06",
            doc_type="original_petition",
            status="filed",
            receipt_key=f"{case_id}/receipt.pdf",
        )
        db.add(EduProgress(case_id=case_id, station_id="S08"))
        db.add(filing)
        db.commit()
        filing_id = filing.id

    advanced = client.post(f"/api/v2/cases/{case_id}/advance", json={})
    assert advanced.status_code == 200
    assert advanced.json()["current_station"] == "S09"

    from cf2.models import SpineEvent

    with SessionLocal() as db:
        event = db.query(SpineEvent).filter(SpineEvent.case_id == case_id).one()
        assert event.event_type == "PETITION_FILED"
        assert event.source_type == "filing"
        assert event.source_id == filing_id


def test_case_delete_purges_spine_events(client):
    case_id = _new_case(client)
    client.post(f"/api/v2/cases/{case_id}/edu/S01")
    assert client.post(f"/api/v2/cases/{case_id}/advance", json={}).status_code == 200

    from cf2.db import SessionLocal
    from cf2.models import SpineEvent

    deleted = client.delete(f"/api/v2/cases/{case_id}")
    assert deleted.status_code == 200
    with SessionLocal() as db:
        assert db.query(SpineEvent).filter(SpineEvent.case_id == case_id).count() == 0


def test_spine_snapshot_respects_case_auth(client, monkeypatch):
    case_id = _new_case(client)
    monkeypatch.setenv("CF2_AUTH_REQUIRED", "on")
    response = client.get(f"/api/v2/cases/{case_id}/spine")
    assert response.status_code == 401
