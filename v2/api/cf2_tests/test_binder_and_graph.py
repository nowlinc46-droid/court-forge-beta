"""Tests for Phase 3 (6-bucket STMT/CONF extraction & Accept/Cut) and Phase 4 (Interactive Bates-Stamped Binder PDF)."""
from __future__ import annotations

import sys
from pathlib import Path

import fitz
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("CF2_DATABASE_URL", f"sqlite:///{(tmp_path / 'cf2.db').as_posix()}")
    monkeypatch.setenv("CF2_VAULT_DIR", str(tmp_path / "vault"))
    monkeypatch.setenv("CF2_PAYWALL_MODE", "off")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def test_six_bucket_graph_accept_cut_and_interactive_binder_pdf(client):
    c = client.post("/api/v2/cases").json()
    cid = c["id"]
    client.put(
        f"/api/v2/cases/{cid}/stations/S01",
        json={"role": "plaintiff", "court_tier": "county", "county": "Travis", "posture": "pre_suit", "unlock_prep": True},
    )

    # Story containing a direct quote (STMT) and a contrasting statement (CONF)
    story = (
        'My name is Jordan Lee. On 2025-05-10 Apex Roofing emailed "We will refund your $14,500 deposit in full" '
        'but later refused to pay and claimed no deposit was received.'
    )
    s02 = client.post(f"/api/v2/cases/{cid}/stations/S02/story", json={"text": story}).json()
    for f in s02["facts"]:
        client.patch(f"/api/v2/cases/{cid}/facts/{f['id']}", json={"confirmed": True})

    # Verify STMT & CONF extracted as unconfirmed until user taps Accept
    g = client.get(f"/api/v2/cases/{cid}/graph").json()
    assert len(g["statements"]) >= 1
    assert len(g["conflicts"]) >= 1
    assert g["statements"][0]["confirmed"] is False
    assert g["conflicts"][0]["confirmed"] is False

    # User taps Accept on STMT-01 and CONF-01
    g_after = client.patch(f"/api/v2/cases/{cid}/statements/{g['statements'][0]['id']}").json()
    assert g_after["statements"][0]["confirmed"] is True
    g_after2 = client.patch(f"/api/v2/cases/{cid}/conflicts/{g['conflicts'][0]['id']}").json()
    assert g_after2["conflicts"][0]["confirmed"] is True

    # Compute a live clock and compile the Interactive Case Binder PDF
    client.put(
        f"/api/v2/cases/{cid}/stations/S03",
        json={"claim_decision": {"id": "debt_contract", "decision": "applies", "trigger_date": "2025-05-10"}},
    )
    res = client.get(f"/api/v2/cases/{cid}/binder.pdf")
    assert res.status_code == 200
    assert "application/pdf" in res.headers.get("content-type", "")
    assert res.content.startswith(b"%PDF")

    with fitz.open(stream=res.content, filetype="pdf") as pdf:
        assert len(pdf) >= 9
        # Verify Letter size (8.5 x 11 in = 612 x 792 pt)
        rect = pdf[0].rect
        assert abs(rect.width - 612) < 2 and abs(rect.height - 792) < 2
        # Verify clickable internal links on Cover (3 Jump Portals) and TOC (9 Section rows)
        assert len(pdf[0].get_links()) >= 3
        assert len(pdf[1].get_links()) >= 9
        full_text = "\n".join(p.get_text() for p in pdf)
        assert "CF-TB-0001" in full_text
        assert "CF-APP-001" in full_text
        assert "We will refund your" in full_text
        assert "Tex. Gov't Code" in full_text
        assert "CMX" not in full_text
