# CourtForge Online (Pro Se Edition v1) — Master Roadmap & Release Status

Last Updated: 2026-12-03  
Status: **v1 Launch-Ready (Sprints 1–6 Complete + Security, Modularization, CI & Cloud Prep Verified)**

---

## Completed Foundation (Sprints 1–4)
- [x] Unified SQLAlchemy 2.x relational spine (SQLite local dev / Supabase Postgres production with automatic `postgresql+psycopg://` normalization)
- [x] 4 Verified Jurisdiction Cartridges (`TX · TRCP`, `FED · FRCP`, `CA · CCP`, `US · Universal`) with `version`, `verified_date`, `review_cadence`, `official_source_urls`, and `[NOT SOURCED]` anti-hallucination policy
- [x] 6 Judicial Proceeding Tracks (`Civil Defense`, `Civil Plaintiff`, `Business / Commercial`, `Family Law`, `Criminal Defense`, `Administrative / Other`)
- [x] Single Canonical `CaseTruthRecord` + **8/8 Runtime Consistency Gate** + U.S. Court Holiday & Weekend Rollover (`roll_non_court_day`)
- [x] 3D Stone-Pillar Round Courthouse Rotunda (lazy-loaded code-split Three.js) + 2D Past/Present/Future Workbench + 4-Step Onboarding Wizard
- [x] Level-1 Clerk E-File Preflight, PII Redaction Shield (`TRCP 21c` / `FRCP 5.2` / `Cal. R. Ct. 1.201`), Separate `REDACTED_FOR_FILING_*.pdf` Envelope `.zip`, and Clerk Receipt Tracker
- [x] Dual Browser + Server SHA-256 Evidence Vault + Clickable Bates-Stamped Trial Binder PDF (`PyMuPDF` with sidebar TOC bookmarks & clickable links) + Court-Formatted `DRAFT — NOT FILED` `.docx` Generator (TX `§` caption table, CA CRC 2.108 native Word line numbers)
- [x] Live CourtListener Case-Law Search, `.ics` Calendar Deadline Alerts, Portable Case Archive `.zip`, and Permanent Workspace Reset

---

## Completed — Sprint 5: Group 1 & 2 Clerical Suite, Cold-Context Hardening & 1-to-1 Education
- [x] **Batch Multi-File Intake Queue** (`1 of N` Confirm Card, pure Accept/Reject, zero silent `Date Served` auto-fill)
- [x] **Exhibit Clerical Controls:** `Draft` / `Executed` / `Certified Copy` status, inline Exhibit Date edit, Audio/Video → Written Transcript pairing with clickable `LINK_GOTO` jump in Trial Binder PDF, and Audio/Video Timestamp Bookmarks
- [x] **Document-Sourced Custom Deadlines & Mechanical 30-Day Discovery Clocks** (`✓ Mark Received` toggle, chronological open-dated sorting)
- [x] **Courtroom & Appeals Logs:** Claim-to-Proof Checklist (auto-downgrades `proven → missing` on exhibit delete), Witness Directory + Subpoena Status, Penny-Exact Financial Ledger, Certified-Mail Service Proofs, and Hearing Objection/Ruling Log (mirrored into Appeals)
- [x] **Pure Deterministic Zero-AI Pipeline:** Stripped external-bot BYOB harness/picker completely — pure read-only Accept/Reject + SHA-256 chain of custody + verified state rules + deterministic Pre-Filing Missing-Fields Audit
- [x] **1-to-1 Old-School Install-Wizard Left Border Guide (`STEP 1 OF 11` → `11 OF 11`):** Anchored verbatim to the **3 Official Court Self-Help Standards** (`NCSC/SRLN`, `Plain Writing Act § 3(3)`, `Cal. R. Ct. 10.960(d)`), with `\$0` browser Read-Aloud and full `EN`/`ES` parity

---

## Completed — Sprint 6: Public-Launch Security, Architecture, Procedural Gates & CI
- [x] **JWT Auth & Strict Per-User Case Isolation** (`UserAccount`, `owner_user_id`, bcrypt + HS256 JWT + optional `SUPABASE_JWT_SECRET`, production `401 AUTH_REQUIRED`, cross-tenant `404`)
- [x] **Modular Domain Routers:** Split 1,126-line `routes.py` into 6 clean routers (`auth`, `cases`, `evidence`, `discovery`, `courtroom`, `exports`) + shared `deps.py`
- [x] **5 Tightened Procedural Gates:** Post-Judgment Lockdown (`CLOSED · POST-JUDGMENT`), Discovery Prerequisite Gate, Track-Authentic Milestone Labels across all 6 tracks, Backend `HTTP 409 TEMPLATE_BLOCKED_FOR_TRACK` guard on `.docx`/envelope exports, and Live Gate Badges (`REQUIRED`, `🔒 GATED`, `🔴 ONLY OPTION`) on Left Wizard Border Guide pips
- [x] **Code-Split Three.js Bundle** (`651 KB → 143 KB` initial app entry, lazy `three-vendor` chunk, zero Vite warnings)
- [x] **Frontend Vitest Suite + GitHub Actions CI** (`.github/workflows/ci.yml` running `pytest`, `tsc --noEmit`, `vitest`, and `vite build` on every push/PR)
- [x] **Cloud-Ready Packaging:** `psycopg[binary]` + `boto3`, Cloudflare Pages `/api/*` proxy function (`frontend/functions/api/[[path]].ts`), and `deploy/DEPLOY_FREE_CLOUD.md`
