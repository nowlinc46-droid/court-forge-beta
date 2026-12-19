"""Regression tests for the 4 crawl-ready Texas SEO entry pages, robots.txt, and sitemap.xml."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from cf2.main import app


@pytest.mark.parametrize(
    "path,track,must_contain",
    [
        ("/tx/traffic-ticket", "municipal", ["45A.302", "45A.351", "20-Working-Day", "Tex. Gov't Code § 81.101(c)"]),
        ("/tx/eviction", "eviction", ["SB 38", "TRCP 510.10", "TRCP 510.19", "§ 24.005"]),
        ("/tx/civil-lawsuit", "civil", ["$20,000", "TRCP 107(h)", "March 1, 2026", "TRCP 166a"]),
        ("/tx/family-divorce", "family", ["$11,700", "§ 6.4035", "§ 6.702", "TRCP 21c"]),
    ],
)
def test_tx_seo_entry_pages_render_rich_html_and_funnel(path: str, track: str, must_contain: list[str]):
    with TestClient(app) as client:
        r = client.get(path)
        assert r.status_code == 200
        assert "text/html" in r.headers["content-type"]
        body = r.text
        assert f'href="/?track={track}"' in body
        assert '"@type": "FAQPage"' in body
        assert '"@type": "SoftwareApplication"' in body
        assert f'<link rel="canonical" href="https://courtforge.iconintelligenceent.com{path}" />' in body
        for token in must_contain:
            assert token in body, f"Missing {token!r} in {path}"


def test_robots_and_sitemap_include_all_4_tx_seo_pages():
    with TestClient(app) as client:
        r_rob = client.get("/robots.txt")
        assert r_rob.status_code == 200
        assert "Allow: /tx/" in r_rob.text
        assert "Disallow: /api/" in r_rob.text
        assert "Sitemap:" in r_rob.text

        r_map = client.get("/sitemap.xml")
        assert r_map.status_code == 200
        assert "application/xml" in r_map.headers["content-type"]
        for slug in ("traffic-ticket", "eviction", "civil-lawsuit", "family-divorce"):
            assert f"/tx/{slug}</loc>" in r_map.text
