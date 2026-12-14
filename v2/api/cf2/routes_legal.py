"""Legal, Non-UPL, Privacy, Terms, and Health routes for CourtForge TX Web Beta."""
from __future__ import annotations

import os

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()


def _support_email() -> str:
    return (os.getenv("CF2_SUPPORT_EMAIL") or "support@courtforgetx.com").strip()


def _page(title: str, body_html: str) -> HTMLResponse:
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{title} · CourtForge TX</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; background: #0e1520; color: #f4efe4; margin: 0; padding: 32px 18px; line-height: 1.6; }}
    .wrap {{ max-width: 780px; margin: 0 auto; background: #141a24; border: 1px solid rgba(212,168,67,0.45); border-radius: 14px; padding: 28px 30px; }}
    h1 {{ color: #f2c14e; margin-top: 0; font-size: 1.55rem; }}
    h2 {{ color: #e8c46b; font-size: 1.1rem; margin-top: 22px; }}
    a {{ color: #93c5fd; }}
    .nav {{ margin-top: 26px; padding-top: 14px; border-top: 1px solid rgba(255,255,255,0.12); font-size: 0.9rem; display: flex; gap: 16px; flex-wrap: wrap; }}
  </style>
</head>
<body>
  <div class="wrap">
    {body_html}
    <div class="nav">
      <a href="/">← Back to CourtForge TX</a>
      <a href="/privacy">Privacy Policy</a>
      <a href="/terms">Terms of Use</a>
      <a href="/disclaimer">Non-UPL &amp; AI Notice</a>
    </div>
  </div>
</body>
</html>"""
    return HTMLResponse(content=html)


@router.get("/healthz")
def healthz():
    return {"status": "ok", "product": "CourtForge TX", "version": "5.0.0-beta"}


@router.get("/privacy", response_class=HTMLResponse)
def privacy_policy():
    email = _support_email()
    return _page(
        "Privacy Policy",
        f"""
        <h1>CourtForge TX — Privacy Policy</h1>
        <p><strong>Effective Date:</strong> Texas Beta 2026</p>
        <h2>1. What You Enter &amp; Sensitive Data Protection (TRCP 21c)</h2>
        <p>CourtForge TX stores only the case facts, dates, documents, and exhibits you enter or upload so it can organize your Texas civil case record, compute statutory deadlines, and compile your Case Binder.</p>
        <p>Traffic is encrypted in transit via HTTPS when hosted, and case files are stored on the cloud host&apos;s encrypted storage volume (not zero-knowledge client-side encryption). Before any text is sent to our AI indexing service (Google Gemini), CourtForge automatically scrubs Social Security numbers, driver&apos;s license numbers, financial account numbers, and card numbers under <strong>Texas Rule of Civil Procedure 21c</strong>.</p>
        <h2>2. No Data Selling &amp; Zero Advertising</h2>
        <p>We never sell, rent, or share your case facts or uploaded documents with advertisers, data brokers, or third-party marketers.</p>
        <h2>3. 1-Tap Full Data Deletion</h2>
        <p>You may permanently delete your entire case record and all uploaded Vault files at any time using the <strong>Delete My Case Data</strong> button inside the app, or by emailing <a href="mailto:{email}">{email}</a>.</p>
        <h2>4. Payments</h2>
        <p>Preparation is free. When you choose to purchase a compiled artifact (such as the Interactive Case Binder PDF), payment is processed securely by Stripe; CourtForge never stores your credit card number.</p>
        """,
    )


@router.get("/terms", response_class=HTMLResponse)
def terms_of_use():
    email = _support_email()
    return _page(
        "Terms of Use",
        f"""
        <h1>CourtForge TX — Terms of Use</h1>
        <h2>1. Not a Law Firm — Strictly Non-UPL (Tex. Gov't Code § 81.101(c))</h2>
        <p>CourtForge TX is a self-help clerical document organizer and Texas procedural education tool. It is <strong>not a law firm</strong>, does <strong>not</strong> provide legal advice, does <strong>not</strong> represent you in court, and creates <strong>no attorney-client relationship</strong>.</p>
        <h2>2. You Author &amp; Verify Every Record</h2>
        <p>Every fact, party, date, and dollar amount extracted by AI remains <strong>PENDING</strong> until you review and explicitly tap <strong>Accept</strong> or <strong>Cut</strong>. You are solely responsible for verifying all court deadlines, local rules, and filings before submitting them to eFileTexas or any Texas court.</p>
        <h2>3. Transparent Pricing</h2>
        <p>Preparation tools (intake, statutory calendar, evidence vault, blank Texas forms, and Pre-Flight Scanner) are free. Optional paid artifacts display their exact price before checkout. Court filing fees and process server fees are paid separately to the court or server.</p>
        <h2>4. Contact</h2>
        <p>Questions or defect reports: <a href="mailto:{email}">{email}</a>.</p>
        """,
    )


@router.get("/disclaimer", response_class=HTMLResponse)
def non_upl_disclaimer():
    return _page(
        "Non-UPL & AI Disclosure",
        """
        <h1>Non-UPL &amp; AI-Generated Content Disclosure</h1>
        <p><strong>Texas Non-UPL Notice (Tex. Gov't Code § 81.101(c)):</strong> CourtForge TX provides neutral Texas civil procedure education, statutory deadline calculation, blank fillable court forms, and clerical record organization. Nothing in this application is legal advice, legal strategy, or a prediction of how a judge or jury will rule.</p>
        <p><strong>AI Disclosure:</strong> CourtForge TX uses AI strictly to draft clerical index suggestions (parties, dates, typed dollar figures, and verbatim quotes) from your own story or uploaded files. No AI suggestion is ever written as confirmed case truth without your explicit tap to <strong>Accept</strong>. You can flag any AI extraction error inside My Clerk Kiosk at any time.</p>
        <p><strong>Verify Local Court Rules:</strong> Texas county, district, and justice courts may have local standing orders or holiday closures (including Texas State Holidays under Tex. Gov't Code § 662.003). Always verify filing deadlines directly with the clerk of your court.</p>
        """,
    )
