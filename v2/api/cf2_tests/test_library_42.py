"""Verify all 42 blank interactive Texas AcroForm PDFs (18 Foundation + 24 Motions)."""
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
    monkeypatch.setenv("GEMINI_API_KEY", "")
    for mod in [m for m in list(sys.modules) if m == "cf2" or m.startswith("cf2.")]:
        del sys.modules[mod]
    from fastapi.testclient import TestClient
    from cf2.main import app

    with TestClient(app) as c:
        yield c


def test_all_42_blank_fillable_pdfs_render_cleanly(client):
    r = client.get("/api/v2/library42")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 43

    all_templates = [t for g in body["drawers"] for t in g["templates"]]
    assert len(all_templates) == 43
    assert len(body["drawers"][0]["templates"]) == 18  # 18 Foundation Documents

    for tmpl in all_templates:
        pdf_resp = client.get(tmpl["pdf_url"])
        assert pdf_resp.status_code == 200, tmpl["id"]
        assert pdf_resp.content.startswith(b"%PDF"), tmpl["id"]
        with fitz.open(stream=pdf_resp.content, filetype="pdf") as doc:
            assert len(doc) >= 1, tmpl["id"]
            assert doc[0].rect.width == 612 and doc[0].rect.height == 792, tmpl["id"]
            widgets = sum(len(list(p.widgets() or [])) for p in doc)
            assert widgets >= 6, f"{tmpl['id']} had only {widgets} fillable fields"
            txt = "\n".join(p.get_text() for p in doc)
            assert "Tex. Gov't Code" in txt, tmpl["id"]
            assert "SHA-256" not in txt and "[MISSING" not in txt, tmpl["id"]


def test_library_42_filters_by_station_and_role(client):
    r = client.get("/api/v2/library42?station=S06&role=defendant")
    assert r.status_code == 200
    ids = {t["id"] for g in r.json()["drawers"] for t in g["templates"]}
    assert "tx_05_original_answer" in ids
    assert "tx_01_original_petition" not in ids  # Plaintiff-only excluded


def test_motion_bundle_zip_includes_required_texas_judicial_companions(client):
    import io
    import zipfile

    r = client.get("/api/v2/library42/tx_24_default_judgment/bundle.zip")
    assert r.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r.content), "r") as zf:
        names = zf.namelist()
    assert len(names) == 4
    assert any("default_judgment" in n for n in names)
    assert any("military_status_affidavit" in n for n in names)
    assert any("cert_last_known_address" in n for n in names)
    assert any("proposed_judgment" in n for n in names)

    r_tro = client.get("/api/v2/library42/tx_fam_07_tro_application_affidavit/bundle.zip")
    assert r_tro.status_code == 200
    with zipfile.ZipFile(io.BytesIO(r_tro.content), "r") as zf:
        tro_names = zf.namelist()
    assert any("proposed_tro_order" in n for n in tro_names)
    assert any("notice_of_hearing" in n for n in tro_names)
