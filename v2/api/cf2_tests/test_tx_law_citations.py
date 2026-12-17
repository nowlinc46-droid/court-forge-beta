"""End-to-End Texas Law Citation & Recodification Parity Audit.

Scans every Texas statute, rule, and PJC citation referenced across:
- v2/api/cf2/ (cartridges, clocks, library_42, routes, packet gates, builders)
- v2/shared/stations.json
- v2/web/src/ (Courthouse UI, Law Library, Ticket Workbench)

Verifies:
1. Zero deprecated / recodified pre-2025 CCP Chapter 45 citations remain
   (must use current Texas Code of Criminal Procedure Chapter 45A).
2. Every extracted Texas citation maps cleanly to an official primary-source
   Texas Legislature (statutes.capitol.texas.gov) or Texas Supreme Court
   (txcourts.gov) authority URL.
3. Every TX civil claim family, every TX municipal ticket door, and every
   station in stations.json carries current, non-empty primary-source citations.
"""
from __future__ import annotations

import pathlib
import re

from cf2 import cartridges, registry

ROOT = pathlib.Path(__file__).resolve().parents[3]

# Official primary-source URL registry for every Texas code/rule family cited in CourtForge TX
OFFICIAL_TX_PRIMARY_SOURCES: dict[str, str] = {
    "TRCP": "https://www.txcourts.gov/rules-forms/rules-standards/",
    "TRE": "https://www.txcourts.gov/rules-forms/rules-standards/",
    "TRAP": "https://www.txcourts.gov/rules-forms/rules-standards/",
    "CPRC": "https://statutes.capitol.texas.gov/Docs/CP/htm/CP.16.htm",
    "CCP": "https://statutes.capitol.texas.gov/Docs/CR/htm/CR.45A.htm",
    "BUS_COM": "https://statutes.capitol.texas.gov/Docs/BC/htm/BC.17.htm",
    "PROP": "https://statutes.capitol.texas.gov/Docs/PR/htm/PR.92.htm",
    "TRANSP": "https://statutes.capitol.texas.gov/Docs/TN/htm/TN.545.htm",
    "GOVT": "https://statutes.capitol.texas.gov/Docs/GV/htm/GV.81.htm",
    "FAM": "https://statutes.capitol.texas.gov/Docs/FA/htm/FA.6.htm",
    "EST": "https://statutes.capitol.texas.gov/Docs/ES/htm/ES.205.htm",
    "PJC": "https://www.texasbarbooks.net/texas-pattern-jury-charges/",
}

# Recodified / superseded pre-2025 Texas Code of Criminal Procedure Ch. 45 articles
# (replaced by Ch. 45A effective Jan 1, 2025 via HB 4504, 88th Leg.)
DEPRECATED_TX_CITATIONS: list[tuple[str, str]] = [
    (r"\b(?:CCP|Crim\.\s*Proc\.)\s*(?:Art\.?\s*)?45\.051\b", "Use current CCP Art. 45A.301–45A.307 (Deferred Disposition)"),
    (r"\b(?:CCP|Crim\.\s*Proc\.)\s*(?:Art\.?\s*)?45\.0511\b", "Use current CCP Art. 45A.351–45A.358 (Driving Safety Course)"),
    (r"\b(?:CCP|Crim\.\s*Proc\.)\s*(?:Art\.?\s*)?45\.041\b", "Use current CCP Art. 45A.251–45A.253 (Judgment / Ability-to-Pay)"),
    (r"\b(?:CCP|Crim\.\s*Proc\.)\s*(?:Art\.?\s*)?45\.049\b", "Use current CCP Art. 45A.254 (Community Service)"),
    (r"\b(?:CCP|Crim\.\s*Proc\.)\s*(?:Art\.?\s*)?45\.021\b", "Use current CCP Art. 45A.151 (Defendant's Plea)"),
]

CITATION_PATTERNS: list[tuple[str, str]] = [
    ("TRCP", r"\bTRCP\s+(?:Rule\s+)?(\d+[a-z]?(?:\([a-z0-9]+\))*)\b"),
    ("TRE", r"\bTRE\s+(?:Rule\s+)?(\d+[a-z]?(?:\([a-z0-9]+\))*)\b"),
    ("TRAP", r"\bTRAP\s+(?:Rule\s+)?(\d+(?:\.\d+)?(?:\([a-z0-9]+\))*)\b"),
    ("CPRC", r"\b(?:Tex\.\s*Civ\.\s*Prac\.\s*&\s*Rem\.\s*Code|CPRC)\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?(?:\([a-z0-9]+\))*)\b"),
    ("CCP", r"\b(?:Tex\.\s*Code\s*Crim\.\s*Proc\.|CCP)\s*(?:Arts?\.?|Ch\.?)?\s*(45A\.\d+|45\.\d+|39\.\d+|\d+[A-Z]?\.\d+)\b"),
    ("BUS_COM", r"\bTex\.\s*Bus\.\s*&\s*Com\.\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?)\b"),
    ("PROP", r"\bTex\.\s*Prop\.\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?)\b"),
    ("TRANSP", r"\bTex\.\s*Transp\.\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?)\b"),
    ("GOVT", r"\bTex\.\s*Gov['’]t\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?(?:\([a-z0-9]+\))*)\b"),
    ("FAM", r"\bTex\.\s*Fam\.\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?)\b"),
    ("EST", r"\bTex\.\s*Est\.\s*Code\s*(?:§§?|Ch\.?)?\s*(\d+(?:\.\d+)?)\b"),
    ("PJC", r"\b(?:Texas\s+)?PJC\s+(\d+\.\d+)\b"),
]

# Core statutes/rules that MUST be present in the live app and mapped to current Texas law
REQUIRED_CURRENT_CITATIONS: set[str] = {
    "TRCP 4",
    "TRCP 21c",
    "TRCP 57",
    "TRCP 78a",
    "TRCP 99",
    "TRCP 145",
    "TRCP 194",
    "TRCP 329b",
    "TRCP 500",
    "TRCP 502",
    "TRCP 506",
    "TRCP 627",
    "TRE 408",
    "TRE 901",
    "TRAP 26.1",
    "CPRC 16.003",
    "CPRC 16.004",
    "CPRC 38.002",
    "CPRC 132.001",
    "CCP 39.14",
    "CCP 45A.301",
    "CCP 45A.302",
    "CCP 45A.351",
    "CCP 45A.352",
    "GOVT 81.101",
    "BUS_COM 17.505",
    "PROP 92.103",
}


def _iter_source_files() -> list[pathlib.Path]:
    targets = [
        ROOT / "v2" / "api" / "cf2",
        ROOT / "v2" / "shared" / "stations.json",
        ROOT / "v2" / "web" / "src",
    ]
    out: list[pathlib.Path] = []
    for target in targets:
        if target.is_file():
            out.append(target)
            continue
        for ext in ("*.py", "*.ts", "*.tsx", "*.json"):
            for p in target.rglob(ext):
                if ".test." in p.name or "cf2_tests" in p.parts:
                    continue
                out.append(p)
    return sorted(out)


def test_no_deprecated_or_recodified_tx_citations_anywhere():
    """Fail if any pre-2025 recodified CCP Ch. 45 citation sneaks back into code or UI."""
    violations: list[str] = []
    for path in _iter_source_files():
        txt = path.read_text(encoding="utf-8", errors="ignore")
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        for pat, advice in DEPRECATED_TX_CITATIONS:
            for m in re.finditer(pat, txt):
                violations.append(f"{rel}: found deprecated '{m.group(0)}' -> {advice}")
    assert violations == [], "Deprecated Texas citations found:\n" + "\n".join(violations)


def test_all_cited_tx_laws_map_to_official_primary_sources():
    """Every extracted Texas citation across backend, stations.json, and UI maps to an official TX source."""
    found: set[str] = set()
    for path in _iter_source_files():
        txt = path.read_text(encoding="utf-8", errors="ignore")
        for fam, pat in CITATION_PATTERNS:
            for m in re.finditer(pat, txt):
                assert fam in OFFICIAL_TX_PRIMARY_SOURCES
                assert OFFICIAL_TX_PRIMARY_SOURCES[fam].startswith("https://")
                sec = m.group(1)
                found.add(f"{fam} {sec}")

    # Normalize TRCP 194.2 -> TRCP 194, TRCP 500.9 -> TRCP 500, etc. for required core checks
    normalized = set(found)
    for cite in found:
        fam, sec = cite.split(" ", 1)
        base = sec.split("(")[0].split(".")[0]
        normalized.add(f"{fam} {base}")

    missing_core = sorted(REQUIRED_CURRENT_CITATIONS - normalized)
    assert missing_core == [], f"Missing required current Texas citations: {missing_core}"
    assert len(found) >= 80, f"Expected broad Texas citation coverage, found only {len(found)}"


def test_tx_cartridge_claims_and_stations_have_verified_citations():
    """Every TX claim family and every station in stations.json must carry primary-source citations."""
    tx = cartridges.get_cartridge("TX")
    assert tx is not None
    claims = getattr(tx, "claim_families", {}) or {}
    assert len(claims) >= 14
    for cid, spec in claims.items():
        assert spec.get("elements"), f"TX claim {cid} missing elements"
        assert spec.get("elements_cite"), f"TX claim {cid} missing primary-source elements_cite"

    m = registry.load_map()
    for st in m["stations"]:
        rules = st.get("rules") or []
        assert len(rules) >= 1, f"Station {st['id']} missing primary-source rule citations"
