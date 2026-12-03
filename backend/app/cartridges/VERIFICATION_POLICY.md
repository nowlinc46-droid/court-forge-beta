# Jurisdiction Cartridge Verification & Update Policy

CourtForge Online's procedural rule cartridges (`tx_trcp.json`, `fed_frcp.json`, `ca_ccp.json`, `us_univ.json`) are a **core trust surface**. No day count, citation, or procedural statement may be invented or left unverified.

## Mandatory Metadata Fields (Enforced by `cartridge_loader.py`)
Every cartridge JSON must declare:
1. `version` — semantic calendar version (e.g., `"2026.1"`).
2. `verified_date` — ISO date (`YYYY-MM-DD`) when a human last checked every rule citation and numeric day count against the official court source.
3. `review_cadence` — scheduled court rule-change cycle for that jurisdiction.
4. `official_source_urls` — primary government/court URLs (`.gov`, `.ca.gov`, `.uscourts.gov`, `txcourts.gov`) where the rules are published verbatim.

## Audit & Update Checklist
Whenever a rule cycle occurs (or a user reports a change):
1. Open the primary `official_source_urls` for the cartridge.
2. Verify every numeric value under `deadline_rules` (`answer_days_from_service`, `appeal_days_from_judgment`, `discovery_response_days`) and every rule citation under `rules`.
3. If a jurisdiction's rule varies by court tier or case type and cannot be computed from one number alone, set the numeric day field to `null` and keep the court-tier logic explicit in `case_truth.py` or mark `[NOT SOURCED]`.
4. Bump `version` and `verified_date`.
5. Run the full automated test suite (`pytest` + `vitest`) and confirm CI passes before merging to `main`.
