"""Texas (TX) Jurisdiction Cartridge — wraps existing TRCP/CPRC clocks and 43-form library."""
from __future__ import annotations

from cf2 import clocks as tx_clocks
from cf2 import library_42 as tx_lib
from cf2.cartridges.base import JurisdictionCartridge, register_cartridge

TX_COURT_TIERS = {
    "jp": {
        "label": "Justice Court (Small Claims)",
        "cap": "up to $20,000",
        "cite": "TRCP Part V (Rules 500–510); Tex. Gov't Code § 27.031",
        "citation_status": "verified_primary",
    },
    "county": {
        "label": "County Court at Law",
        "cap": "$20,001 – $250,000",
        "cite": "Tex. Gov't Code § 25.0003; TRCP 47",
        "citation_status": "verified_primary",
    },
    "district": {
        "label": "District Court",
        "cap": "Over $250,000 or injunctive/title relief",
        "cite": "Tex. Const. art. V, § 8; TRCP 47",
        "citation_status": "verified_primary",
    },
    "business": {
        "label": "Texas Business Court",
        "cap": "Qualifying governance (≥$5M) or commercial (≥$10M) disputes",
        "cite": "Tex. Gov't Code Ch. 25A (§§ 25A.004, 25A.007 — Fifteenth Court of Appeals)",
        "citation_status": "verified_primary",
    },
}


def register_tx() -> None:
    register_cartridge(
        JurisdictionCartridge(
            code="TX",
            name="Texas Civil Courts",
            short_label="TX · Texas",
            currency="USD",
            timezone="America/Chicago",
            efiling_portal="eFileTexas",
            efiling_url="https://efiletexas.gov/",
            official_forms_url="https://www.txcourts.gov/rules-forms/forms/",
            redaction_rule="TRCP 21c",
            non_upl_cite="Tex. Gov't Code § 81.101(c)",
            court_tiers=TX_COURT_TIERS,
            claim_families=tx_clocks.CLAIM_FAMILIES,
            forms_library=tx_lib.LIBRARY_42,
            regulator_checklists={},
            blueprint_ids={
                "civil:plaintiff": "tx_civil_plaintiff",
                "civil:defendant": "tx_civil_defendant",
            },
            verification_warnings=[
                {
                    "id": "tx_government_code_27_031_b",
                    "citation": "Tex. Gov't Code § 27.031(b)",
                    "status": "needs_check",
                },
                {
                    "id": "tx_cprc_51_001",
                    "citation": "Tex. Civ. Prac. & Rem. Code § 51.001",
                    "status": "needs_check",
                },
                {
                    "id": "tx_cprc_16_003_16_004",
                    "citation": "Tex. Civ. Prac. & Rem. Code §§ 16.003–16.004",
                    "status": "needs_check",
                },
            ],
        )
    )
