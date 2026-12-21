"""Verify CourtForge TX favicon routes and 20 Texas metro/county SEO pages."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from cf2 import main as cf2_main
from cf2 import routes_seo

client = TestClient(cf2_main.app)


def test_favicon_routes_return_valid_svg_and_png():
    r_svg = client.get("/favicon.svg")
    assert r_svg.status_code == 200
    assert "image/svg+xml" in r_svg.headers["content-type"]
    assert "<svg" in r_svg.text

    r_png = client.get("/favicon-96x96.png")
    assert r_png.status_code == 200
    assert "image/png" in r_png.headers["content-type"]
    assert r_png.content[:8] == b"\x89PNG\r\n\x1a\n"

    r_ico = client.get("/favicon.ico")
    assert r_ico.status_code == 200
    assert r_ico.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_all_20_texas_metro_seo_pages_and_sitemap():
    for metro_slug, metro in routes_seo.TX_METROS.items():
        for track_slug in routes_seo.SEO_PAGES:
            r = client.get(f"/tx/{metro_slug}/{track_slug}")
            assert r.status_code == 200, f"Failed /tx/{metro_slug}/{track_slug}"
            body = r.text
            assert metro["city"] in body
            assert metro["county"] in body
            assert 'rel="icon" href="/favicon.svg"' in body
            assert "81.101(c)" in body
            assert f"/tx/{metro_slug}/{track_slug}" in body

    assert client.get("/tx/nonexistent-city/traffic-ticket").status_code == 404
    assert client.get("/tx/houston/nonexistent-track").status_code == 404

    sm = client.get("/sitemap.xml")
    assert sm.status_code == 200
    assert "/tx/houston/traffic-ticket" in sm.text
    assert "/tx/dallas/eviction" in sm.text
    assert "/tx/austin/civil-lawsuit" in sm.text
    assert "/tx/san-antonio/family-divorce" in sm.text
    assert "/tx/fort-worth/traffic-ticket" in sm.text


def test_landing_and_web_index_include_favicon_links():
    root = Path(__file__).resolve().parents[3]
    landing = (root / "landing" / "index.html").read_text(encoding="utf-8")
    web_idx = (root / "v2" / "web" / "index.html").read_text(encoding="utf-8")
    for html_text in (landing, web_idx):
        assert 'href="/favicon.svg"' in html_text
        assert 'href="/favicon-96x96.png"' in html_text
