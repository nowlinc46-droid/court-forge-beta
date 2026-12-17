"""Primary-Source Case & Rule Lookup (CourtListener Free Public API + CanLII BC + Verified Fallback).

Strictly Non-UPL (Tex. Gov't Code § 81.101(c) / BC Legal Profession Act, s. 15):
- Returns published appellate citations, neutral 1-line holdings, and official primary-source URLs.
- Zero legal advice, zero fabricated citations.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import quote_plus

import httpx

# Curated verified primary-source landmark cases for instant offline/rate-limit resilience
VERIFIED_LANDMARKS: dict[str, list[dict[str, str]]] = {
    "TX": [
        {
            "family": "debt_contract",
            "case_name": "McGinty v. Hennen",
            "citation": "372 S.W.3d 625 (Tex. 2012)",
            "court": "Supreme Court of Texas",
            "year": "2012",
            "summary": "Repair estimates in construction breach/DTPA suits must be supported by proof that estimated repair costs are reasonable and necessary.",
            "url": "https://www.courtlistener.com/c/S.W.3d/372/625/",
        },
        {
            "family": "dtpa",
            "case_name": "Tony Gullo Motors I, L.P. v. Chapa",
            "citation": "212 S.W.3d 299 (Tex. 2006)",
            "court": "Supreme Court of Texas",
            "year": "2006",
            "summary": "Addresses election of remedies across breach of contract, fraud, and DTPA claims and attorney-fee segregation requirements.",
            "url": "https://www.courtlistener.com/c/S.W.3d/212/299/",
        },
        {
            "family": "security_deposit",
            "case_name": "Pulley v. Milberger",
            "citation": "198 S.W.3d 418 (Tex. App.—Dallas 2006)",
            "court": "Texas Court of Appeals (5th Dist.)",
            "year": "2006",
            "summary": "Interprets Tex. Prop. Code § 92.109 bad-faith presumption after 30 days, landlord good-faith rebuttal, and repair offsets.",
            "url": "https://www.courtlistener.com/c/S.W.3d/198/418/",
        },
        {
            "family": "personal_injury",
            "case_name": "Wal-Mart Stores, Inc. v. Reece",
            "citation": "81 S.W.3d 812 (Tex. 2002)",
            "court": "Supreme Court of Texas",
            "year": "2002",
            "summary": "Premises-liability plaintiff must show owner had actual or constructive notice of a hazardous condition for a sufficient time.",
            "url": "https://www.courtlistener.com/c/S.W.3d/81/812/",
        },
        {
            "family": "fiduciary_duty",
            "case_name": "ERI Consulting Engineers, Inc. v. Swinnea",
            "citation": "318 S.W.3d 867 (Tex. 2010)",
            "court": "Supreme Court of Texas",
            "year": "2010",
            "summary": "Addresses breach of fiduciary duty, equitable forfeiture/disgorgement remedies, and lost-profits causation in Texas business disputes.",
            "url": "https://www.courtlistener.com/c/S.W.3d/318/867/",
        },
        {
            "family": "tortious_interference",
            "case_name": "Prudential Ins. Co. of Am. v. Fin. Review Servs., Inc.",
            "citation": "29 S.W.3d 74 (Tex. 2000)",
            "court": "Supreme Court of Texas",
            "year": "2000",
            "summary": "Sets out the elements of tortious interference with an existing contract and the affirmative defense of legal justification.",
            "url": "https://www.courtlistener.com/c/S.W.3d/29/74/",
        },
        {
            "family": "partnership",
            "case_name": "Energy Transfer Partners, L.P. v. Enterprise Products Partners, L.P.",
            "citation": "593 S.W.3d 732 (Tex. 2020)",
            "court": "Supreme Court of Texas",
            "year": "2020",
            "summary": "Holds parties can contract for conditions precedent to preclude unintentional partnership formation under Tex. Bus. Orgs. Code § 152.052.",
            "url": "https://www.courtlistener.com/c/S.W.3d/593/732/",
        },
        {
            "family": "trade_secrets",
            "case_name": "Southwestern Energy Prod. Co. v. Berry-Helfand",
            "citation": "491 S.W.3d 699 (Tex. 2016)",
            "court": "Supreme Court of Texas",
            "year": "2016",
            "summary": "Examines trade-secret misappropriation damages, reasonable royalty calculations, and fiduciary-duty overlap in Texas.",
            "url": "https://www.courtlistener.com/c/S.W.3d/491/699/",
        },
        {
            "family": "fraud",
            "case_name": "Formosa Plastics Corp. USA v. Presidio Engineers & Contractors, Inc.",
            "citation": "960 S.W.2d 41 (Tex. 1998)",
            "court": "Supreme Court of Texas",
            "year": "1998",
            "summary": "Holds fraudulent inducement is independently actionable in tort even when the only loss is the economic loss of the contract itself.",
            "url": "https://www.courtlistener.com/c/S.W.2d/960/41/",
        },
    ],
    "BC": [
        {
            "family": "wrongful_dismissal",
            "case_name": "Bailey v. Service Corporation International (Canada) ULC",
            "citation": "2018 BCSC 235",
            "court": "Supreme Court of British Columbia",
            "year": "2018",
            "summary": "Examines wrongful dismissal, enforceable ESA termination clauses, and aggravated/punitive damages for bad-faith dismissal.",
            "url": "https://www.canlii.org/en/bc/bcsc/doc/2018/2018bcsc235/2018bcsc235.html",
        },
        {
            "family": "breach_of_contract",
            "case_name": "Sattva Capital Corp. v. Creston Moly Corp.",
            "citation": "2014 SCC 53",
            "court": "Supreme Court of Canada (from BCSC)",
            "year": "2014",
            "summary": "Leading Canadian authority on practical, common-sense contractual interpretation and surrounding-circumstances evidence.",
            "url": "https://www.canlii.org/en/ca/scc/doc/2014/2014scc53/2014scc53.html",
        },
        {
            "family": "defamation",
            "case_name": "Grant v. Torstar Corp.",
            "citation": "2009 SCC 61",
            "court": "Supreme Court of Canada",
            "year": "2009",
            "summary": "Sets out the three core elements of Canadian defamation claims (defamatory words, reference to plaintiff, publication) and defences.",
            "url": "https://www.canlii.org/en/ca/scc/doc/2009/2009scc61/2009scc61.html",
        },
    ],
}


def search_primary_cases(jurisdiction: str, claim_families: list[str], live_lookup: bool = True) -> dict[str, Any]:
    """Return verified primary-source appellate opinions for TX (CourtListener) or BC (CanLII)."""
    jur = (jurisdiction or "TX").upper()
    fams = [f.strip().lower() for f in (claim_families or []) if f and f.strip()]
    base_list = VERIFIED_LANDMARKS.get(jur, VERIFIED_LANDMARKS["TX"])

    # Prioritize matching claim families first and deduplicate by case_name
    fam_set = set(fams)
    if "fiduciary_duty" in fam_set or "debt_contract" in fam_set:
        fam_set.add("partnership")
    matched: list[dict[str, str]] = []
    others: list[dict[str, str]] = []
    seen_base: set[str] = set()
    for c in base_list:
        cname_low = c["case_name"].strip().lower()
        if cname_low in seen_base:
            continue
        seen_base.add(cname_low)
        if fams and c["family"] in fam_set:
            matched.append(c)
        else:
            others.append(c)

    # Avoid padding with unrelated slip-and-fall/landlord cases when we already have >=2 matched landmarks
    pool = matched if len(matched) >= 2 else (matched + others)
    results: list[dict[str, str]] = [
        {**c, "source": "CanLII Primary Source" if jur == "BC" else "Verified TX Primary Source"}
        for c in pool[:6]
    ]

    # Optionally enrich TX cases with live free CourtListener public search (strict 4s timeout, never blocks)
    live_hits: list[dict[str, str]] = []
    if jur == "TX" and live_lookup and fams:
        q_term = fams[0].replace("_", " ")
        try:
            url = f"https://www.courtlistener.com/api/rest/v4/search/?type=o&court=tex+texapp&q={quote_plus(q_term)}"
            with httpx.Client(timeout=4.0) as client:
                resp = client.get(url, headers={"User-Agent": "CourtForge-ProSe-Reader/1.0"})
            if resp.status_code == 200:
                for row in (resp.json().get("results") or [])[:3]:
                    cname = str(row.get("caseName") or "").strip()
                    abs_url = str(row.get("absolute_url") or "").strip()
                    if not cname:
                        continue
                    cites = row.get("citation") or []
                    cite_str = str(cites[0]) if cites else str(row.get("docketNumber") or "Published Opinion")
                    live_hits.append({
                        "family": fams[0],
                        "case_name": cname[:120],
                        "citation": cite_str[:64],
                        "court": str(row.get("court") or "Texas Appellate Court")[:80],
                        "year": str(row.get("dateFiled") or "")[:4],
                        "summary": "Published Texas appellate opinion indexed on CourtListener (Free Law Project).",
                        "url": f"https://www.courtlistener.com{abs_url}" if abs_url.startswith("/") else (abs_url or "https://www.courtlistener.com/"),
                        "source": "CourtListener Live API",
                    })
        except Exception:
            pass

    seen_names = {r["case_name"].lower() for r in results}
    for hit in live_hits:
        if hit["case_name"].lower() not in seen_names:
            results.append(hit)
            seen_names.add(hit["case_name"].lower())

    portal_url = (
        f"https://www.canlii.org/en/bc/bcsc/#search/text={quote_plus(fams[0].replace('_', ' ') if fams else 'civil claim')}"
        if jur == "BC"
        else f"https://www.courtlistener.com/?type=o&court=tex+texapp&q={quote_plus(fams[0].replace('_', ' ') if fams else 'civil')}"
    )
    return {
        "jurisdiction": jur,
        "provider": "CanLII (BC)" if jur == "BC" else "CourtListener (Free Law Project)",
        "portal_url": portal_url,
        "results": results[:6],
        "disclaimer": (
            "Educational primary-source opinions only — not legal advice (BC Legal Profession Act, s. 15)."
            if jur == "BC"
            else "Educational primary-source opinions only — not legal advice (Tex. Gov't Code § 81.101(c))."
        ),
    }
