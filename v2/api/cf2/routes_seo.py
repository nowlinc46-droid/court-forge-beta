"""Server-rendered Texas SEO entry pages for Google Search organic discovery.

Each /tx/* page is fast, crawlable HTML (zero JS required for Googlebot) with:
- Canonical URL, OpenGraph, and FAQPage + SoftwareApplication JSON-LD rich snippets
- Verified 2025-2026 primary-source Texas statutory & TRCP citations
- Strictly Non-UPL clerical education (Tex. Gov't Code § 81.101(c))
- Direct 1-tap funnel into the matching CourtForge TX wing (/?track=...)
"""
from __future__ import annotations

import html
import json
import os
from functools import lru_cache
from typing import Any

import fitz
from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, Response

from cf2 import library_42

router = APIRouter(include_in_schema=False)

DEFAULT_ORIGIN = "https://courtforge.iconintelligenceent.com"


def _origin() -> str:
    return (os.getenv("CF2_PUBLIC_ORIGIN") or DEFAULT_ORIGIN).rstrip("/")


SEO_PAGES: dict[str, dict[str, Any]] = {
    "traffic-ticket": {
        "slug": "traffic-ticket",
        "track": "municipal",
        "badge": "TEXAS TRAFFIC TICKETS · CCP CH. 45A (EFF. 2025)",
        "title": "How to Keep a Texas Speeding or Traffic Ticket Off Your Record (CCP Ch. 45A) | CourtForge TX",
        "description": (
            "Free Texas traffic ticket resolution guide under Tex. Code Crim. Proc. Ch. 45A: "
            "Deferred Disposition (Art. 45A.302), Driving Safety Course (Art. 45A.351), "
            "20-Working-Day Compliance Dismissal, Ability-to-Pay, and Not Guilty / CDL discovery."
        ),
        "h1": "Keep Your Texas Traffic Ticket Off Your Record With Pre-Filled Court Docs ($0 Free)",
        "lead": (
            "Stop before paying a Texas moving violation online: paying online without requesting "
            "Deferred Disposition or a Driving Safety Course enters an automatic GUILTY conviction "
            "on your TX DPS driving record. Snap a photo of your ticket and CourtForge TX auto-pre-fills "
            "your exact Texas court motion & affidavit PDFs (court, citation #, charge & dates) so you skip blank forms — just review, sign, and submit for $0."
        ),
        "cta_label": "Get My Free Pre-Filled Ticket Docs ($0) →",
        "cta_sub": "100% Free E2E · Snap your ticket → Auto-pre-filled Texas Motion PDFs + Step Card (.zip) after free sign-in",
        "highlights": [
            ("Deferred Disposition (CCP Arts. 45A.301–45A.305)", "Request 90–180 days probation with No Contest plea before your Appearance Date. Complete cleanly and the ticket is dismissed off your DPS record and insurance (not available for CDL holders or work zones with workers present)."),
            ("Driving Safety Course / DSC (CCP Arts. 45A.351–45A.359)", "Statutory right for eligible moving violations (non-CDL, under 25 mph over / under 95 mph, no DSC in past 12 months). Complete a 6-hour TDLR course + TX DPS Type 3A record within 90 days for dismissal."),
            ("20-Working-Day Compliance Dismissal (Transp. Code §§ 502.407, 521.025, 521.026)", "For expired registration, expired driver's license, or failure to display DL: remedy within 20 working days and present proof + $10–$20 clerk fee for administrative dismissal."),
            ("Ability-to-Pay & Safe-Harbor (CCP Arts. 45A.251, 45A.254, 45A.257 & Art. 1.053)", "Texas judges must evaluate present ability to pay before issuing a warrant. Request monthly installments, community service credit, or indigency waiver."),
            ("Not Guilty Plea & Michael Morton Discovery (CCP Arts. 45A.151 & 39.14)", "Contest guilt or protect a Commercial Driver's License (CDL) with a timely written Not Guilty plea and Art. 39.14 request for dashcam, bodycam, and radar logs."),
        ],
        "faqs": [
            (
                "What happens if I just pay my Texas speeding ticket online?",
                "Paying a Texas moving violation online without first securing Deferred Disposition (CCP Art. 45A.302) or Driving Safety Course approval (CCP Art. 45A.352) enters an automatic Guilty/No Contest conviction on your TX DPS driving record.",
            ),
            (
                "Can CDL holders use Deferred Disposition or Defensive Driving in Texas?",
                "No. Under Tex. Code Crim. Proc. Arts. 45A.301 and 45A.351(c), commercial driver's license (CDL) holders are statutorily ineligible for Deferred Disposition and Driving Safety Course dismissals, even in a personal vehicle. CDL holders typically enter a written Not Guilty plea and request Art. 39.14 discovery.",
            ),
            (
                "What is the 20-working-day compliance dismissal in Texas?",
                "Under Texas Transportation Code §§ 502.407 and 521.026, citations for expired registration or expired driver's license may be dismissed administratively if you renew within 20 working days of the citation and show proof plus the statutory $10–$20 fee to the clerk.",
            ),
            (
                "What happens if I miss my Texas ticket Appearance Date?",
                "Missing your Appearance Date can trigger a Failure to Appear (FTA) warrant under CCP Art. 45A.104 and a Texas OmniBase driver's license renewal hold (Transp. Code Ch. 706). Request a safe-harbor walk-in docket or ability-to-pay hearing immediately.",
            ),
        ],
    },
    "eviction": {
        "slug": "eviction",
        "track": "eviction",
        "badge": "TEXAS HOUSING & EVICTIONS · SB 38 / TRCP 510 (EFF. JAN 1, 2026)",
        "title": "Texas Eviction Rules 2026 (SB 38 & TRCP 510): 3-Day Notice, Squatter Summary & 5-Day Appeal | CourtForge TX",
        "description": (
            "Updated for 2026 Texas SB 38 and standalone TRCP 510: 3-Day Notice to Pay or Vacate (§ 24.005), "
            "4-day Squatter Summary Disposition (TRCP 510.10), Tenant Eviction Answer & strict 5-Day Appeal (TRCP 510.19), "
            "Repair & Remedy (TRCP 509), and Lockout Writ of Reentry (§ 92.009)."
        ),
        "h1": "Texas Eviction & Housing Procedures (2026 SB 38 & TRCP 510)",
        "lead": (
            "Effective January 1, 2026, Senate Bill 38 and the rewritten standalone TRCP 510 overhauled Texas "
            "Justice Court evictions. Follow the exact statutory sequence for Landlords and Tenants — from "
            "3-day notices and 4-day squatter summary disposition to strict 5-day eviction appeals."
        ),
        "cta_label": "Open Texas Housing & Evictions Wing →",
        "cta_sub": "Landlord Eviction · Squatter Summary · Tenant Defense & 5-Day Appeal · Repair & Lockout",
        "highlights": [
            ("Pre-Suit Notice (Tex. Prop. Code § 24.005 & SB 38)", "First-time rent delinquency requires a Notice to Pay or Vacate giving an opportunity to cure; prior late month or non-rent breach uses a Notice to Vacate (min 3 days unless lease specifies otherwise; 30 days for CARES-covered properties)."),
            ("Standalone TRCP 510 Trial & Service Clock (Eff. Jan 1, 2026)", "Eviction trials are set 10–21 days after the sworn petition is filed. General JP rules (Rules 500–507) no longer apply to evictions, and JP counterclaims are barred in eviction suits."),
            ("Squatter / Unauthorized Occupant Summary Disposition (TRCP 510.10)", "For unauthorized occupants with no lease or lawful entry, landlords may file a Sworn Motion for Summary Disposition alongside the petition — giving the occupant 4 days to show a genuine factual dispute."),
            ("Tenant Defense & Strict 5-Day Appeal (TRCP 510.19)", "Tenants have strictly 5 calendar days after a JP eviction judgment to file an Appeal Bond, Cash Deposit, or Statement of Inability (TRCP 145) plus required residential rent registry payments."),
            ("Repair & Remedy (TRCP 509 / § 92.056) & Lockout Writ of Reentry (§ 92.009)", "Written repair notice triggers a 7-day reasonable repair presumption before filing a JP Repair & Remedy petition; unlawful lockouts allow an emergency ex parte Application for Writ of Reentry."),
        ],
        "faqs": [
            (
                "What changed in Texas eviction law on January 1, 2026 under SB 38?",
                "SB 38 and the Texas Supreme Court's rewritten TRCP 510 made Rule 510 the standalone rule for evictions, clarified first-time late Notice to Pay or Vacate requirements, permitted lease-agreed electronic notice delivery, created a 4-day Summary Disposition process for squatters (TRCP 510.10), and tightened appeal rent-registry rules under TRCP 510.19.",
            ),
            (
                "How many days does a tenant have to appeal a Texas eviction judgment?",
                "Strictly 5 calendar days after the Justice Court judgment is signed (TRCP 510.19), rolling to the next business day only if Day 5 falls on a weekend or legal holiday. Missing Day 5 allows a Writ of Possession on Day 6.",
            ),
            (
                "What if there is no written lease (verbal month-to-month tenancy) in Texas?",
                "Without a written lease, Texas Property Code § 24.005 enforces a minimum 3-day written Notice to Vacate for unpaid rent (no email delivery without written agreement). To end a verbal month-to-month tenancy with no default, Texas Property Code § 91.001 generally requires 1 month's written termination notice first.",
            ),
            (
                "Can a landlord evict a tenant without a court order or change the locks?",
                "No. Self-help lockouts and utility shutoffs are strictly regulated under Tex. Prop. Code § 92.0081. A locked-out tenant can file a sworn ex parte Application for Writ of Reentry in Justice Court under § 92.009.",
            ),
        ],
    },
    "civil-lawsuit": {
        "slug": "civil-lawsuit",
        "track": "civil",
        "badge": "TEXAS CIVIL LITIGATION · JP, COUNTY & DISTRICT (TRCP 2026)",
        "title": "How to File or Answer a Texas Civil Lawsuit (JP up to $20,000, County & District) | CourtForge TX",
        "description": (
            "Texas pro se civil litigation workflow: JP Small Claims (up to $20,000), County & District Courts, "
            "Answer deadlines (14d JP / Monday after 20d), TRCP 107(h) 10-day Return of Service default guard, "
            "TRCP 194.2 Initial Disclosures, and March 1, 2026 TRCP 166a 21-day Summary Judgment rule."
        ),
        "h1": "How to File or Answer a Civil Lawsuit in Texas (JP, County & District)",
        "lead": (
            "Whether you are filing an Original Petition or were just served with a Texas Citation, "
            "missing a single procedural clock — your Answer deadline, 10-day Return of Service check, "
            "30-day Initial Disclosures, or the March 2026 21-day Summary Judgment response rule — can decide your case."
        ),
        "cta_label": "Open Texas Civil Litigation Wing →",
        "cta_sub": "Plaintiff Petition & Default Guard · Defendant Answer · eFileTexas Pre-Flight & Trial Binder",
        "highlights": [
            ("Choosing the Right Texas Court Tier", "Justice Court (Small Claims / Debt Claim) handles civil disputes up to $20,000 (Tex. Gov't Code § 27.031, TRCP Part V). County Courts at Law and District Courts handle larger claims, Expedited Actions up to $250,000 (TRCP 169), and injunctions."),
            ("Strict Texas Answer Deadlines (Avoid Default Judgment)", "Justice Court Answers are due 14 calendar days after service (TRCP 502.5). County and District Court Answers are due at 10:00 AM on the Monday next after 20 days from service (TRCP 99(b))."),
            ("Default Judgment Statutory Gates (TRCP 107(h) & 50 U.S.C. § 3931)", "Before a County/District default judgment can be granted, the Answer deadline must have passed, the Return of Service must be on file for at least 10 days (TRCP 107(h)), plus an SCRA Military Status Affidavit and Certificate of Last Known Address (TRCP 239a)."),
            ("Discovery & 2026 Summary Judgment Clocks (TRCP 194.2 & 166a)", "Mandatory Initial Disclosures are due 30 days after the first Answer in County/District Court (TRCP 194.2). Under the March 1, 2026 TRCP 166a overhaul, Summary Judgment responses are due 21 days after the motion is filed (replies 7 days later)."),
        ],
        "faqs": [
            (
                "How many days do I have to answer a civil lawsuit in Texas?",
                "In Texas Justice Court (JP), your written Answer is due 14 days after you are served (TRCP 502.5). In Texas County or District Court, your Answer is due by 10:00 AM on the Monday next following the expiration of 20 days after service (TRCP 99(b)).",
            ),
            (
                "What is the dollar limit for Texas Small Claims (Justice Court)?",
                "Under Tex. Gov't Code § 27.031, Texas Justice Courts have civil jurisdiction for claims up to $20,000, excluding statutory interest and court costs.",
            ),
            (
                "When is a Summary Judgment response due in Texas in 2026?",
                "Effective March 1, 2026, the Texas Supreme Court overhauled TRCP 166a so Summary Judgment responses and opposing evidence are due 21 days after the motion is filed (no longer 7 days before the hearing), with the movant's reply due 7 days after the response.",
            ),
            (
                "Why do Texas clerks reject pro se eFileTexas submissions?",
                "Top rejections under TRCP 21, 21c, and 57 include: merging multiple filings into one PDF, missing signatures or contact info, unredacted SSNs/account numbers (TRCP 21c), missing Civil Case Information Sheet (TRCP 78a in County/District), or missing a filing fee / TRCP 145 fee waiver.",
            ),
        ],
    },
    "family-divorce": {
        "slug": "family-divorce",
        "track": "family",
        "badge": "TEXAS FAMILY & CUSTODY · TITLE 1 & TITLE 5 (2025–2026)",
        "title": "Texas Divorce, Custody (SAPCR) & 2025 $11,700 Child Support Cap Guide | CourtForge TX",
        "description": (
            "Texas Family Code procedural guide: 6-month/90-day residency (§ 6.301), 60-day divorce wait & "
            "family-violence exception (§ 6.702), void-waiver trap (§ 6.4035), Sept 2025 $11,700/mo child support cap (§ 154.125), "
            "Expanded SPO (§ 153.3171), and TRCP 21c minor-initials privacy."
        ),
        "h1": "Texas Divorce, Custody (SAPCR) & Child Support Procedures (2025–2026)",
        "lead": (
            "Organize a Texas Divorce, SAPCR Custody/Support case, or Emergency TRO / Protective Order with "
            "statutory residency checks, the mandatory 60-day waiting clock, automatic TRCP 21c minor-child initials "
            "redaction, and the updated September 2025 $11,700/month child support cap."
        ),
        "cta_label": "Open Texas Family & Custody Wing →",
        "cta_sub": "Agreed or Contested Divorce · SAPCR Custody · TRO / Protective Orders · Respondent Answer",
        "highlights": [
            ("Residency & UCCJEA Jurisdiction Gates (§ 6.301 & § 152.201)", "Texas Divorce requires 6 months domicile in Texas and 90 days in the filing county (§ 6.301). SAPCR custody cases generally require the child to have resided in Texas for at least 6 months as the UCCJEA home state (§ 152.201)."),
            ("Mandatory 60-Day Divorce Wait & Void-Waiver Guard (§ 6.702 & § 6.4035)", "A Texas divorce generally cannot be finalized until 60 days after the Original Petition is filed (§ 6.702), unless a statutory family-violence exception applies (§ 6.702(c)). A Waiver of Service signed BEFORE the Petition is filed is legally VOID (§ 6.4035)."),
            ("Updated Sept 1, 2025 $11,700/mo Child Support Cap (§ 154.125)", "Effective September 1, 2025, the Texas OAG increased the § 154.125(a-1) monthly net resources cap from $9,200 to $11,700/month (20% = $2,340 max for 1 child; 25% = $2,925 for 2 children; 30% = $3,510 for 3 children)."),
            ("Expanded SPO (≤ 50 Miles, § 153.3171) & TRCP 21c Minor Privacy", "Parents living 50 miles or less apart have statutory Expanded Standard Possession Order elections (§ 153.3171). All public filings must use minor children's initials only under TRCP 21c."),
        ],
        "faqs": [
            (
                "What is the Texas child support cap in 2025–2026?",
                "Effective September 1, 2025, under Tex. Fam. Code § 154.125(a-1), the Texas Attorney General adjusted the monthly net resources cap to $11,700/month (up from $9,200). Guideline percentages remain 20% for 1 child ($2,340 max), 25% for 2 ($2,925), 30% for 3 ($3,510), 35% for 4 ($4,095), and 40% for 5 ($4,680).",
            ),
            (
                "Why is a Texas Divorce Waiver of Service void if signed too early?",
                "Under Tex. Fam. Code § 6.4035, a Respondent's Waiver of Service must be executed AFTER the Original Petition for Divorce is filed with the District Clerk and must be notarized (not an unsworn declaration). Signing it before filing makes it legally void.",
            ),
            (
                "Can the 60-day Texas divorce waiting period be waived?",
                "Under Tex. Fam. Code § 6.702(c), the 60-day waiting period may be waived only if the respondent has been finally convicted of or received deferred adjudication for a family-violence offense against the petitioner or a household member, or if the petitioner holds an active Protective Order or Magistrate's Order for Emergency Protection.",
            ),
            (
                "Are minor children's full names allowed in Texas family court filings?",
                "No. Texas Rule of Civil Procedure 21c classifies the name and birth date of any minor child as sensitive data that must be redacted (using initials only) in public court filings unless otherwise required by statute or court order.",
            ),
        ],
    },
}


def _render_seo_page(spec: dict[str, Any]) -> str:
    origin = _origin()
    canonical = f"{origin}/tx/{spec['slug']}"
    app_url = f"/?track={spec['track']}"

    faq_ld = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": q,
                "acceptedAnswer": {"@type": "Answer", "text": a},
            }
            for q, a in spec["faqs"]
        ],
    }
    app_ld = {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "name": "CourtForge TX",
        "applicationCategory": "LegalProceduralPrep",
        "operatingSystem": "Web",
        "url": canonical,
        "description": spec["description"],
    }

    cards_html = "".join(
        f"""
        <article class="card">
          <h2>{html.escape(title)}</h2>
          <p>{html.escape(body)}</p>
        </article>
        """
        for title, body in spec["highlights"]
    )
    faqs_html = "".join(
        f"""
        <details class="faq" open>
          <summary>{html.escape(q)}</summary>
          <p>{html.escape(a)}</p>
        </details>
        """
        for q, a in spec["faqs"]
    )
    other_links = "".join(
        f'<a class="nav-pill{" active" if s["slug"] == spec["slug"] else ""}" href="/tx/{s["slug"]}">{html.escape(s["h1"].split("(")[0].strip())}</a>'
        for s in SEO_PAGES.values()
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="google-site-verification" content="xv1C9D_77L08DwDHj2iVw1QYwS-FKtVq8ZLL0ZIgm44" />
  <title>{html.escape(spec['title'])}</title>
  <meta name="description" content="{html.escape(spec['description'])}" />
  <link rel="canonical" href="{html.escape(canonical)}" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{html.escape(spec['title'])}" />
  <meta property="og:description" content="{html.escape(spec['description'])}" />
  <meta property="og:url" content="{html.escape(canonical)}" />
  <meta name="twitter:card" content="summary_large_image" />
  <meta name="twitter:title" content="{html.escape(spec['title'])}" />
  <meta name="twitter:description" content="{html.escape(spec['description'])}" />
  <script type="application/ld+json">{json.dumps(faq_ld, ensure_ascii=False)}</script>
  <script type="application/ld+json">{json.dumps(app_ld, ensure_ascii=False)}</script>
  <style>
    :root {{
      --bg: #0b1220;
      --panel: #111c32;
      --border: rgba(242, 193, 78, 0.28);
      --gold: #f2c14e;
      --text: #f1f5f9;
      --muted: #cbd5e1;
      --green: #16a34a;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: radial-gradient(circle at top, #172542 0%, var(--bg) 62%);
      color: var(--text);
      line-height: 1.6;
    }}
    header {{
      max-width: 960px;
      margin: 0 auto;
      padding: 20px 20px 8px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }}
    .brand {{
      font-weight: 900;
      letter-spacing: 0.5px;
      color: var(--gold);
      text-decoration: none;
      font-size: 18px;
    }}
    .top-cta {{
      background: var(--gold);
      color: #0b1220;
      text-decoration: none;
      font-weight: 800;
      padding: 9px 15px;
      border-radius: 999px;
      font-size: 13.5px;
    }}
    main {{
      max-width: 960px;
      margin: 0 auto;
      padding: 16px 20px 56px;
    }}
    .badge {{
      display: inline-block;
      font-size: 11.5px;
      font-weight: 800;
      letter-spacing: 0.6px;
      color: var(--gold);
      background: rgba(242, 193, 78, 0.12);
      border: 1px solid var(--border);
      border-radius: 999px;
      padding: 4px 12px;
      margin-bottom: 12px;
    }}
    h1 {{
      font-size: clamp(26px, 4.2vw, 40px);
      line-height: 1.18;
      margin: 0 0 14px;
    }}
    .lead {{
      font-size: 16.5px;
      color: var(--muted);
      margin: 0 0 22px;
      max-width: 780px;
    }}
    .hero-cta {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: linear-gradient(135deg, #22c55e, #15803d);
      color: #fff;
      text-decoration: none;
      font-weight: 800;
      font-size: 16px;
      padding: 14px 24px;
      border-radius: 12px;
      box-shadow: 0 8px 24px rgba(22, 163, 74, 0.35);
    }}
    .cta-sub {{
      margin: 10px 0 28px;
      font-size: 13px;
      color: #94a3b8;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(270px, 1fr));
      gap: 14px;
      margin: 22px 0 34px;
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 16px 18px;
    }}
    .card h2 {{
      font-size: 16px;
      color: #fef3c7;
      margin: 0 0 8px;
      line-height: 1.35;
    }}
    .card p {{
      margin: 0;
      font-size: 14px;
      color: var(--muted);
    }}
    .section-title {{
      font-size: 20px;
      color: var(--gold);
      margin: 28px 0 12px;
    }}
    .faq {{
      background: rgba(17, 28, 50, 0.72);
      border: 1px solid rgba(148, 163, 184, 0.22);
      border-radius: 10px;
      padding: 12px 16px;
      margin-bottom: 10px;
    }}
    .faq summary {{
      font-weight: 700;
      cursor: pointer;
      color: #f8fafc;
      font-size: 15px;
    }}
    .faq p {{
      margin: 8px 0 0;
      font-size: 14px;
      color: var(--muted);
    }}
    .nav-cluster {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin: 28px 0 22px;
    }}
    .nav-pill {{
      color: var(--muted);
      text-decoration: none;
      font-size: 13px;
      padding: 7px 12px;
      border-radius: 999px;
      border: 1px solid rgba(148, 163, 184, 0.25);
      background: rgba(15, 23, 42, 0.65);
    }}
    .nav-pill.active {{
      border-color: var(--gold);
      color: var(--gold);
      font-weight: 700;
    }}
    footer {{
      border-top: 1px solid rgba(148, 163, 184, 0.2);
      padding-top: 18px;
      margin-top: 26px;
      font-size: 12.5px;
      color: #94a3b8;
    }}
    footer a {{ color: #cbd5e1; margin-right: 14px; }}
  </style>
</head>
<body>
  <header>
    <a class="brand" href="/welcome">⚖️ COURTFORGE TX</a>
    <a class="top-cta" href="{app_url}">{html.escape(spec['cta_label'])}</a>
  </header>
  <main>
    <div class="badge">{html.escape(spec['badge'])}</div>
    <h1>{html.escape(spec['h1'])}</h1>
    <p class="lead">{html.escape(spec['lead'])}</p>
    <a class="hero-cta" href="{app_url}">{html.escape(spec['cta_label'])}</a>
    <div class="cta-sub">{html.escape(spec['cta_sub'])}</div>

    <section class="grid" aria-label="Texas Statutory Highlights">
      {cards_html}
    </section>

    <h2 class="section-title">Frequently Asked Texas Procedure Questions</h2>
    <section aria-label="FAQ">
      {faqs_html}
    </section>

    <div style="margin-top: 24px;">
      <a class="hero-cta" href="{app_url}">{html.escape(spec['cta_label'])}</a>
    </div>

    <h2 class="section-title">Explore All 4 Texas CourtForge Guides</h2>
    <nav class="nav-cluster" aria-label="Texas Court Guides">
      {other_links}
    </nav>

    <footer>
      <p><strong>Non-UPL Disclosure (Tex. Gov't Code § 81.101(c)):</strong> CourtForge TX provides clerical document organization, deterministic statutory deadline calculation, and neutral Texas Rules of Civil Procedure / statutory education only. CourtForge TX is not a law firm and does not provide legal advice, legal strategy, or attorney representation.</p>
      <p>
        <a href="/welcome">Home</a>
        <a href="/terms">Terms</a>
        <a href="/privacy">Privacy</a>
        <a href="/disclaimer">Disclaimer</a>
        <a href="/sitemap.xml">Sitemap</a>
      </p>
    </footer>
  </main>
</body>
</html>
"""


@router.get("/tx/traffic-ticket", response_class=HTMLResponse)
def seo_tx_traffic_ticket():
    return HTMLResponse(content=_render_seo_page(SEO_PAGES["traffic-ticket"]), headers={"Cache-Control": "public, max-age=3600"})


@router.get("/tx/eviction", response_class=HTMLResponse)
def seo_tx_eviction():
    return HTMLResponse(content=_render_seo_page(SEO_PAGES["eviction"]), headers={"Cache-Control": "public, max-age=3600"})


@router.get("/tx/civil-lawsuit", response_class=HTMLResponse)
def seo_tx_civil_lawsuit():
    return HTMLResponse(content=_render_seo_page(SEO_PAGES["civil-lawsuit"]), headers={"Cache-Control": "public, max-age=3600"})


@router.get("/tx/family-divorce", response_class=HTMLResponse)
def seo_tx_family_divorce():
    return HTMLResponse(content=_render_seo_page(SEO_PAGES["family-divorce"]), headers={"Cache-Control": "public, max-age=3600"})


# Strict allowlist: ONLY documents included in the 4 live Texas kits
KIT_SAMPLE_DOC_IDS: frozenset[str] = frozenset({
    # Wing 1 · Traffic Ticket ($0)
    "tx_mun_01_deferred_disposition",
    "tx_mun_02_dsc_request_affidavit",
    "tx_mun_03_compliance_dismissal",
    "tx_mun_04_ability_to_pay",
    "tx_mun_05_not_guilty_morton",
    # Wing 2 · Housing & Evictions ($49)
    "tx_evict_01_notice_to_vacate_3day",
    "tx_evict_02_eviction_petition_510",
    "tx_evict_03_tenant_eviction_answer",
    "tx_evict_04_eviction_appeal_5day",
    "tx_evict_05_repair_remedy_petition",
    "tx_evict_06_writ_of_reentry_lockout",
    "tx_evict_07_proposed_writ_of_reentry",
    "tx_evict_08_squatter_summary_disposition",
    "tx_evict_09_proposed_summary_disposition_order",
    "tx_evict_12_security_deposit_demand_92_103",
    # Wing 3 · Civil Lawsuit ($100) + shared required companions
    "tx_01_original_petition",
    "tx_02_civil_case_info_sheet",
    "tx_03_request_for_citation",
    "tx_04_statement_of_inability",
    "tx_05_original_answer",
    "tx_09_cert_last_known_address",
    "tx_10_military_status_affidavit",
    "tx_13_certificate_of_service",
    "tx_16_proposed_order",
    "tx_17_proposed_judgment",
    "cf_sample_bates_binder",
    # Wing 4 · Family & Custody ($129)
    "tx_fam_01_original_petition_divorce",
    "tx_fam_02_original_petition_sapcr",
    "tx_fam_03_waiver_of_service",
    "tx_fam_04_respondents_original_answer_family",
    "tx_fam_05_financial_info_statement",
    "tx_fam_06_final_decree_proveup_checklist",
    "tx_fam_07_tro_application_affidavit",
    "tx_fam_08_bvs_vs165_checklist",
    "tx_fam_09_spo_parenting_plan_worksheet",
    "tx_fam_10_uncontested_proveup_script",
    "tx_fam_11_support_and_espo_summary",
    "tx_fam_12_proposed_tro_order",
})


def _build_blank_bates_binder_pdf() -> bytes:
    """Render a clean 1-page blank Bates-Merged Exhibit Case Binder cover & register example."""
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    navy = (0.11, 0.21, 0.36)
    gold = (0.76, 0.56, 0.14)
    slate = (0.35, 0.42, 0.52)
    ink = (0.10, 0.13, 0.18)
    border = (0.78, 0.82, 0.88)

    page.draw_rect(fitz.Rect(0, 0, 612, 92), fill=navy, color=None)
    page.draw_rect(fitz.Rect(0, 92, 612, 97), fill=gold, color=None)
    page.insert_textbox(fitz.Rect(44, 22, 568, 52), "COURTFORGE TX  -  BATES-MERGED EXHIBIT CASE BINDER", fontsize=15, fontname="hebo", color=(1, 1, 1), align=fitz.TEXT_ALIGN_CENTER)
    page.insert_textbox(fitz.Rect(44, 54, 568, 80), "Hyperlinked Trial & Attorney Handoff Binder (Blank Example Layout)", fontsize=10.5, fontname="helv", color=(0.95, 0.85, 0.58), align=fitz.TEXT_ALIGN_CENTER)

    page.insert_textbox(fitz.Rect(44, 118, 568, 152), "CAUSE NO. _____________________   |   COURT: ___________________________________, TEXAS", fontsize=10, fontname="hebo", color=ink)
    page.insert_textbox(fitz.Rect(44, 142, 568, 174), "PARTIES:  ______________________________  v.  ______________________________", fontsize=10, fontname="helv", color=ink)

    sections = [
        ("TAB 1  -  MASTER CHRONOLOGICAL TIMELINE & ACCEPTED FACTS", "Date-ordered user-confirmed facts with primary-source exhibit citations (EX-01+)."),
        ("TAB 2  -  TRE 408-SAFE DAMAGES LEDGER", "Separates provable damages from settlement offers (Tex. R. Evid. 408)."),
        ("TAB 3  -  STATUTORY DEADLINE CLOCKS (TRCP 4 ROLLOVER)", "Deterministic Texas filing, answer, disclosure, and appeal clocks."),
        ("TAB 4  -  SIDE-BY-SIDE CONFLICT LOG (CONF-01+)", "Neutral Record A vs. Record B factual comparison across uploaded exhibits."),
        ("TAB 5  -  BATES-STAMPED EXHIBIT REGISTER (CF-0001 TO CF-XXXX)", "Clickable jump links to every authenticated, TRCP 21c-redacted exhibit."),
    ]
    y = 192
    for title, desc in sections:
        page.draw_rect(fitz.Rect(44, y, 568, y + 66), fill=(0.97, 0.98, 0.99), color=border, width=1.0)
        page.draw_rect(fitz.Rect(44, y, 50, y + 66), fill=gold, color=None)
        page.insert_textbox(fitz.Rect(62, y + 10, 554, y + 32), title, fontsize=10.5, fontname="hebo", color=navy)
        page.insert_textbox(fitz.Rect(62, y + 33, 554, y + 58), desc, fontsize=9.5, fontname="helv", color=slate)
        y += 80

    page.draw_rect(fitz.Rect(44, 616, 568, 696), fill=(0.98, 0.97, 0.93), color=gold, width=1.2)
    page.insert_textbox(fitz.Rect(58, 628, 554, 686), "BATES STAMP FOOTER EXAMPLE:   EX-01  |  CF-0001  |  TRCP 21c REDACTED\nEvery accepted exhibit is automatically Bates-numbered, bookmarked, and linked from the Table of Contents.", fontsize=9.5, fontname="helv", color=ink)

    page.insert_textbox(fitz.Rect(44, 736, 568, 768), "Self-help clerical organization (Tex. Gov't Code s. 81.101, subsec. c) - Not a law firm or legal advice.", fontsize=8.5, fontname="helv", color=slate, align=fitz.TEXT_ALIGN_CENTER)
    out = doc.tobytes()
    doc.close()
    return out


@lru_cache(maxsize=64)
def _render_sample_preview_png(doc_id: str) -> bytes:
    if doc_id == "cf_sample_bates_binder":
        pdf_bytes = _build_blank_bates_binder_pdf()
    else:
        pdf_bytes, _ = library_42.generate_library_42_pdf(doc_id, prefill=None)

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        page = doc[0]
        # Clean diagonal sample watermark so visitors can read every line while protecting fillable PDFs
        pt = fitz.Point(95, 520)
        page.insert_text(
            pt,
            "BLANK SAMPLE PREVIEW",
            fontsize=40,
            fontname="hebo",
            color=(0.80, 0.84, 0.90),
            morph=(pt, fitz.Matrix(35)),
            overlay=True,
            fill_opacity=0.30,
        )
        pix = page.get_pixmap(dpi=132, alpha=False)
        return pix.tobytes("png")
    finally:
        doc.close()


@router.get("/api/v2/public/sample-preview/{doc_id}.png", include_in_schema=False)
def public_kit_sample_preview(doc_id: str):
    if doc_id not in KIT_SAMPLE_DOC_IDS:
        raise HTTPException(status_code=404, detail="Sample document not in active kits.")
    png_bytes = _render_sample_preview_png(doc_id)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )
