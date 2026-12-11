"""M1 tests: Station 2 story/parties/contact and Station 3 deterministic clocks."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

STORY = (
    "I was served on December 2, 2026 with a lawsuit from Midland Crest Funding LLC in Bexar County "
    "Justice Court Precinct 2. They say I owe $3,412.60 on an old credit card from 2019. "
    "My name is Denise Okafor. I never got any letter from them before the lawsuit."
)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def _to_s02(c, role="defendant", tier="jp", posture="served"):
    cid = c.post("/api/v2/cases").json()["id"]
    c.put(f"/api/v2/cases/{cid}/stations/S01", json={"role": role, "court_tier": tier, "posture": posture})
    c.post(f"/api/v2/cases/{cid}/edu/S01")
    assert c.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S02"
    return cid


def _missing(c, cid, sid):
    return c.get(f"/api/v2/cases/{cid}/gate/{sid}").json()["missing"]


# ---------------- clocks (pure, deterministic)
def test_jp_answer_14_days_rolls_off_weekend():
    from cf2.clocks import answer_deadline

    r = answer_deadline("jp", date(2026, 12, 2))  # +14 = Wed Dec 16
    assert r.due_date == date(2026, 12, 16)
    r = answer_deadline("jp", date(2026, 12, 5))  # +14 = Sat Dec 19 -> Mon Dec 21
    assert r.due_date == date(2026, 12, 21) and "weekend" in r.roll_note


def test_county_answer_monday_next_after_20_days():
    from cf2.clocks import answer_deadline

    r = answer_deadline("county", date(2026, 12, 2))  # +20 = Tue Dec 22 -> Mon Dec 28
    assert r.due_date == date(2026, 12, 28)
    r = answer_deadline("district", date(2026, 3, 2))  # +20 = Sun Mar 22 -> Mon Mar 23
    assert r.due_date == date(2026, 3, 23)
    r = answer_deadline("county", date(2026, 3, 3))  # +20 = Mon Mar 23 -> strictly NEXT Monday Mar 30
    assert r.due_date == date(2026, 3, 30)


def test_answer_rolls_past_court_holiday():
    from cf2.clocks import answer_deadline

    r = answer_deadline("jp", date(2026, 12, 11))  # +14 = Fri Dec 25 (Christmas) -> Mon Dec 28
    assert r.due_date == date(2026, 12, 28)


def test_limitations_and_dtpa_notice():
    from cf2.clocks import dtpa_notice_clock, limitations_deadline

    assert limitations_deadline("debt_contract", date(2022, 6, 15)).due_date == date(2026, 6, 15)
    assert limitations_deadline("dtpa", date(2024, 2, 29)).due_date == date(2026, 3, 2)  # Feb 28 2026 is Sat
    assert dtpa_notice_clock(date(2026, 1, 5)).due_date == date(2026, 3, 6)


def test_spoken_contact_normalizers():
    from cf2.intake import normalize_address, normalize_email, normalize_phone

    assert normalize_phone("two one oh five five five one two three four") == "(210) 555-1234"
    assert normalize_phone("1 210 555 1234") == "(210) 555-1234"
    assert normalize_phone("five five five") == ""
    assert normalize_email("denise dot okafor at gmail dot com") == "denise.okafor@gmail.com"
    assert normalize_email("not an email") == ""
    assert normalize_address("1204 elm street san antonio texas 78201") == "1204 Elm Street San Antonio Texas 78201"
    assert normalize_address("elm street") == ""


# ---------------- Station 2 flow
def test_story_creates_unconfirmed_cards_and_gate_lists_them(client):
    cid = _to_s02(client)
    r = client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": STORY})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["run"]["provider"] == "offline"
    assert body["served_on_suggested"] == "2026-12-02"
    names = {p["side"]: p["name"] for p in body["parties"]}
    assert names.get("defendant") == "Denise Okafor"
    assert "Midland Crest Funding" in names.get("plaintiff", "")
    assert any(f["kind"] == "money" and f["amount"] == 3412.6 for f in body["facts"])
    assert all(not f["confirmed"] for f in body["facts"])
    missing = _missing(client, cid, "S02")
    assert any("remaining card" in m for m in missing)
    assert any("TRCP 57" in m for m in missing)


def test_s02_gate_passes_after_taps_and_spoken_contact(client):
    cid = _to_s02(client)
    body = client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": STORY}).json()
    for p in body["parties"]:
        client.patch(f"/api/v2/cases/{cid}/parties/{p['id']}", json={"confirmed": True})
    for f in body["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})
    bad = client.put(f"/api/v2/cases/{cid}/stations/S02/contact", json={"field": "phone", "spoken": "five five five"})
    assert bad.status_code == 422
    for field, spoken in (("address", "1204 elm street san antonio texas 78201"),
                          ("phone", "two one oh five five five one two three four"),
                          ("email", "denise dot okafor at gmail dot com")):
        assert client.put(f"/api/v2/cases/{cid}/stations/S02/contact", json={"field": field, "spoken": spoken}).status_code == 200
    client.post(f"/api/v2/cases/{cid}/edu/S02")
    assert _missing(client, cid, "S02") == []
    assert client.post(f"/api/v2/cases/{cid}/advance", json={}).json()["current_station"] == "S03"


def test_reject_card_and_spoken_missing_party(client):
    cid = _to_s02(client, role="plaintiff", posture="pre_suit")
    body = client.post(f"/api/v2/cases/{cid}/stations/S02/story",
                       json={"text": "On March 3, 2026 my landlord kept my $1,200 deposit and never sent an itemized list."}).json()
    first = body["facts"][0]
    after = client.delete(f"/api/v2/cases/{cid}/facts/{first['id']}").json()
    assert all(f["id"] != first["id"] for f in after["facts"])
    r = client.post(f"/api/v2/cases/{cid}/parties", json={"side": "defendant", "spoken": "Oak Ridge Apartments LLC"})
    assert any(p["side"] == "defendant" and p["name"] == "Oak Ridge Apartments LLC" for p in r.json()["parties"])


def test_served_papers_go_to_vault(client, tmp_path):
    import fitz

    cid = _to_s02(client)
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), STORY[:200])
    pdf = doc.tobytes()
    r = client.post(f"/api/v2/cases/{cid}/stations/S02/document", files={"file": ("citation.pdf", pdf, "application/pdf")})
    assert r.status_code == 200, r.text
    assert r.json()["run"]["vault_locker"] == 1
    assert any((tmp_path / "vault").rglob("*citation.pdf"))


def test_actions_blocked_on_locked_station(client):
    cid = client.post("/api/v2/cases").json()["id"]
    r = client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": STORY})
    assert r.status_code == 409


# ---------------- Station 3 flow
def test_s03_defendant_answer_clock(client):
    cid = _to_s02(client)
    r = client.put(f"/api/v2/cases/{cid}/stations/S03", json={"served_on": "2026-12-02"})
    assert r.status_code == 409  # S03 still locked
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:  # fast-forward unlock for this unit test
        c = db.get(Case, cid)
        c.unlocked = [*c.unlocked, "S03"]
        c.current_station = "S03"
        db.commit()
    assert any("served" in m for m in _missing(client, cid, "S03"))
    r = client.put(f"/api/v2/cases/{cid}/stations/S03", json={"served_on": "2026-12-02"}).json()
    ans = next(k for k in r["clocks"] if k["kind"] == "answer")
    assert ans["due_date"] == "2026-12-16" and "502.5" in ans["rule_cite"]
    client.post(f"/api/v2/cases/{cid}/edu/S03")
    assert _missing(client, cid, "S03") == []
    future = client.put(f"/api/v2/cases/{cid}/stations/S03", json={"served_on": "2999-01-01"})
    assert future.status_code == 422


def test_s03_plaintiff_dtpa_requires_notice_answer(client):
    cid = _to_s02(client, role="plaintiff", posture="pre_suit")
    from cf2.db import SessionLocal
    from cf2.models import Case

    with SessionLocal() as db:
        c = db.get(Case, cid)
        c.unlocked = [*c.unlocked, "S03"]
        c.current_station = "S03"
        db.commit()
    client.post(f"/api/v2/cases/{cid}/edu/S03")
    r = client.put(f"/api/v2/cases/{cid}/stations/S03", json={"claim_family": "dtpa", "incident_on": "2026-05-01"}).json()
    assert any(k["kind"] == "limitations" for k in r["clocks"])
    assert any("DTPA notice" in m for m in _missing(client, cid, "S03"))
    client.put(f"/api/v2/cases/{cid}/stations/S03", json={"dtpa_notice": "sent", "dtpa_notice_on": "2026-10-01"})
    assert _missing(client, cid, "S03") == []
