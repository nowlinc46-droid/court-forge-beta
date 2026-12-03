# CourtForge Online (Pro Se Edition v1) — Master To-Do & Roadmap

Last Updated: 2026-12-01  
Status: Sprints 1–4 Complete (Core + Proofreader Hardening + Zero-Teleport 3-Ring + Vision OCR / Redaction / Media / Binder TOC / ICS / Portable Archive)

---

## Completed Foundation
- [x] Unified relational SQLAlchemy 2.x spine (SQLite local dev / Supabase Postgres production-ready)
- [x] 4 Versioned JSON Jurisdiction Cartridges (`TX · TRCP`, `FED · FRCP`, `CA · CCP`, `US · Universal`) with `[NOT SOURCED]` anti-hallucination guardrails
- [x] 6 Judicial Proceeding Tracks (`Civil Defense`, `Civil Plaintiff`, `Business / Commercial`, `Family Law`, `Criminal Defense`, `Administrative / Other`)
- [x] Single Canonical `CaseTruthRecord` + 6-Point Runtime Consistency Gate + Explicit Calendar Dates beside every computed day count + Weekend-to-Monday roll rules
- [x] 3D Stone-Pillar Round Courthouse Rotunda + 6 Real-Role Outer Archways + 2D Past/Present/Future Workbench + 3-Step Captioned EN/ES Video Wizard
- [x] Level-1 Clerk E-File Provisions (Portal Preflight, FRCP 5.2 / TRCP 21c PII Privacy Shield, Auto Oversized PDF Splitter, Ready-to-Upload E-File Envelope `.zip`, Clerk Envelope # Receipt Tracker)
- [x] Dual Browser + Server SHA-256 Evidence Vault + Clickable Bates-Stamped PDF Trial Binder (`PyMuPDF` `Block 051`) + `DRAFT — NOT FILED` `.docx` Generator (with optional Spanish review summary)
- [x] Hybrid AI Helpers (Deterministic Exhibit Fact Scanner + PII-Redacted BYOB Brief + Missing-Fields Auditor)
- [x] Live CourtListener Case-Law Search (`GET /api/law-library/search`)
- [x] Cloudflare R2 Storage Adapter + `$0/mo` Cloud Deploy Blueprints (`render.yaml`, `Dockerfile.backend`, `DEPLOY_FREE_CLOUD.md`)
- [x] Clean Blank Discovery Mode (0 demo files, individual exhibit delete, one-click reset) + 6-Track Adversarial Stress Test Suite (`discovery_test_packs/`)

---

## Completed — Sprint 2.5: Proofreader Validation & Certification Hardening
- [x] **Unified `refreshAllViews()` Helper (`main.ts`)** — guarantees Top Bar, 3D Binder sprite, Open Drawer, and 2D Workbench always refresh together after *every* mutation (eliminates split `Truth #` hash and stale 2D jury counts)
- [x] **Invariant 7 (Referential Integrity) + Dropdown Exhibit Picker (`case_truth.py`, `routes.py`, `roomDrawer.ts`)** — reject dangling `linked_bates` references to nonexistent exhibits in Conflicts/Timeline and enforce referential integrity inside the Consistency Gate (`7/7`)
- [x] **Jurisdiction-Aware PII Certification Line (`ai_helpers.py`, `main.ts`)** — pull `privacy_rule` from the active jurisdiction profile (`TRCP 21c` / `FRCP 5.2` / `Cal. R. Ct. 1.201` / Universal) instead of a hardcoded TX/FED string
- [x] **Empty-Binder Quota Guard + Compiled PDF SHA-256 Receipt (`binder_compiler.py`)** — never burn the `1/1 Free` monthly binder quota on a 0-exhibit compile; return compiled PDF SHA-256 hash in response header
- [x] **Non-HTTPS `crypto.subtle` Fallback (`client.ts`)** — gracefully fall back to server-side SHA-256 on plain-HTTP LAN hosts instead of throwing `Cannot read properties of undefined (reading 'digest')`
- [x] **Compact Case Caption Strip in Every Room (`roomDrawer.ts`, `main.ts`)** — echo `Party A v. Party B · Court · Judge` inside Clerk, Courtroom, Binder, and 2D Workbench so every surface clearly displays whose case it is

---

## Completed — Sprint 3: "Drop → Auto-Read → 1-Click Confirm" & Real-World Intake Accuracy
- [x] **Local Courthouse Timezone + U.S. Court Holiday Table** (fix UTC evening off-by-one shift; roll holiday Mondays/Fridays to next open court day in `CaseTruthRecord`)
- [x] **Auto-Read-on-Drop → 1-Click Confirm Card** (zero extra clicks after drag-and-drop; proposes Case #, Court, Date Served, Timeline entry, and Source Tag for 1-click user confirmation)
- [x] **Multi-Date Selector on Confirm Card** (*Date Filed* vs. *Date Served* chips so the wrong date never sets the Answer clock)
- [x] **3-Way Source Tag Pill** (`My Proof` | `Opposing Side / Prosecutor` | `Court / Clerk`) on every dropped file
- [x] **Exact SHA-256 Duplicate Guard** on drop ("Already in your vault — skipped duplicate!")
- [x] **Plain-Language Intake UI** (hide "Bates" jargon during intake/prep; let the Binder Compiler apply page/exhibit stamps silently at compile time)
- [x] **Separate `REDACTED_FOR_FILING` Copy** (keeps original SHA-256 exhibit untouched in private vault; generates permanently redacted `REDACTED_FOR_FILING_*.pdf` copy + `00_REDACTION_LOG.txt` inside E-File Envelope `.zip`)
- [x] **Zero-Teleport 3-Ring Stone Rotunda + Shared Read-Only `Discovery & Conflicts` Podium** (4 dedicated inner prep podiums + 6 outer courthouse archways + `Accept / Reject` only proposals + clearly badged fictitious preview cards)

---

## Completed — Sprint 4: Closing the Remaining Market Gaps (Pre-Launch Must-Haves)
- [x] **Phone Photo & Scanned PDF Vision OCR** (wired Gemini 2.5 Flash Vision REST adapter behind Auto-Read + Exhibit Scanner with graceful soft fallback when `GEMINI_API_KEY` is unset)
- [x] **Audio / Video Evidence Support** (`.mp3`, `.m4a`, `.wav`, `.ogg`, `.mp4`, `.mov`, `.webm` SHA-256 sealing + zero-storage local SHA-256 `/evidence/media-manifest` for >25 MB files + Binder `MEDIA EXHIBIT PLACEHOLDER` sheets)
- [x] **Calendar Deadline Reminders (`.ics`)** (RFC 5545 `GET /deadlines.ics` with 7d, 3d, 1d `VALARM` reminders for Apple, Google & Outlook Calendar; optional cloud email/SMS worker deferred to Phase 2)
- [x] **PDF Sidebar Outline / Bookmarks** (`doc.set_toc(...)` in PyMuPDF for California CRC 3.1110(f)(4) & eFileTexas electronic bookmark compliance)
- [x] **Plotted Timeline Page & Table of Authorities** inside the compiled Clickable Trial Binder PDF
- [x] **Privacy Pledge + Portable Case Archive Export (`.zip`) + Permanent Delete** (`GET /archive.zip` with `00_CASE_TRUTH_RECORD.json`, `01_PRIVACY_AND_CUSTODY_PLEDGE.txt`, and untouched original `vault_files/*`)

---

## Sprint 5: Polish Pass & 100% Free ($0) Public Beta Launch
- [x] **Pricing Model Locked: $0 Free Beta → One-Time Purchase (No Monthly Subscriptions / No Monthly Binder Quota)** — replaced `1/1 Free Left` badge with `$0 Free Beta · Unlimited` recompiles (Stripe one-time checkout post-beta)
- [ ] **3D Courthouse Visual Polish** (procedural carved-stone pillar textures, fluted geometry, orbit-safe label scaling, mobile touch ergonomics)
- [ ] **Full Bilingual `Español` Parity** inside every room drawer body & confirm card (not just top bar, headers, and wizard)
- [ ] **Real Recorded Video Wizard `.mp4`s** hosted at `$0` egress on Cloudflare R2
- [ ] **Auth & Private Sessions** (Supabase Auth magic-link/password + Row-Level Security + rate limiting; keeping single active case focus initially)
- [ ] **Deploy Live $0/mo Stack** (Cloudflare Pages + Google Cloud Run / Render + Supabase Postgres + Cloudflare R2)

---

## Post-Beta / Growth & Community (Phase 2)
- [ ] **Level-2 Embedded One-Click E-Filing** via certified multi-state EFSP partner API (InfoTrack / One Legal / Green Filing)
- [ ] **Safe Structured Pro Se Community** (Ambient "Quiet Study Hall" presence, timed Mock Courtroom Rehearsal tables, PII-scrubbed Local Courthouse Logistics board — hard air-gap from private case vault)
- [ ] **Stripe One-Time Purchase Checkout** (single flat one-time purchase per case / Pro Se pass — zero recurring subscriptions, unlimited binder recompiles & exports)
- [ ] **Expand Verified State Cartridges** (Florida, New York, Illinois, Georgia, etc.)
