# CourtForge Online (Pro Se Edition v1)

Web-first, strictly clerical & educational litigation preparation platform for self-represented (*pro se*) litigants — engineered for **\$0/month cloud hosting** on Cloudflare Pages + Cloudflare R2 + Supabase Postgres + Render Free (or Google Cloud Run).

> **Legal Information Only (Zero UPL):** CourtForge is NOT a law firm and does NOT provide legal advice or predict legal outcomes. All 1-to-1 educational briefings adhere verbatim to:
> 1. **NCSC / SRLN & Texas OCA** *Legal Information vs. Legal Advice* guidelines,
> 2. **Plain Writing Act of 2010**, Pub. L. 111–274, § 3(3) (paired with NACM/NCSC plain-language benchmarks), and
> 3. **Cal. R. Ct. 10.960(d)** (*Neutrality and availability*).

---

## Core Architecture
- **Frontend (`frontend/`):** Vanilla TypeScript + Vite + code-split Three.js (`143 KB` initial app bundle, lazy-loaded `three-vendor` chunk):
  - 3D Stone-Pillar Courthouse Rotunda + flat 2D Past/Present/Future Workbench
  - Always-visible **1-to-1 Install-Wizard Left Border Guide (`STEP 1 OF 11` → `11 OF 11`)** with live procedural gate badges, `\$0` browser Read-Aloud, bilingual `EN`/`ES` support, and Verbatim 3-Standard Charter view
  - Batch multi-file drag-drop intake with client-side Web Crypto SHA-256 sealing + pure Accept/Reject Confirm Card (`Date Served` never auto-selected)
  - Private Account Sign-In / Registration modal (`Authorization: Bearer <JWT>`)
- **Backend (`backend/`):** Python + FastAPI + SQLAlchemy 2.x + Pydantic v2, organized into 6 clean domain routers (`auth`, `cases`, `evidence`, `discovery`, `courtroom`, `exports`):
  - **JWT Auth & Per-User Isolation:** Bcrypt + HS256 JWT (plus optional `SUPABASE_JWT_SECRET`), `owner_user_id` isolation on every case endpoint (enforced automatically in production)
  - **Single Canonical `CaseTruthRecord` + 8/8 Runtime Consistency Gate:** Timezone-aware U.S. court-holiday rollover (`roll_non_court_day`), court-tier-accurate Appeal clocks, Post-Judgment Lockdown (`CLOSED · POST-JUDGMENT`), Discovery Prerequisite Gate, and backend `HTTP 409` rejection of track-blocked `.docx` templates
  - **4 Verified Jurisdiction Cartridges** (`TX · TRCP`, `FED · FRCP`, `CA · CCP`, `US · Universal`) with enforced `version`, `verified_date`, `review_cadence`, and `official_source_urls` ([VERIFICATION_POLICY.md](backend/app/cartridges/VERIFICATION_POLICY.md)) + **6 Judicial Proceeding Tracks**
  - **Full Clerical Suite:** Claim-to-Proof Checklist, Witness Directory + Subpoena Status, Penny-Exact Financial Ledger, Certified-Mail Service Proofs, Hearing Objection/Ruling Log (mirrored into Appeals), Audio/Video → Written Transcript clickable PDF links & timestamps, `.ics` Calendar Reminders, E-File Preflight & Redacted Envelope `.zip`, Court-Formatted `DRAFT — NOT FILED` `.docx` Generator (TX `§` caption table, CA CRC 2.108 native line numbers), Clickable Bates-Stamped Trial Binder PDF (`PyMuPDF`), Portable Case Archive `.zip`, and deterministic Missing-Fields Audit (zero AI chatbot, zero external-bot harness)

---

## Local Development & Tests
1. **Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8780
   ```
2. **Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
3. **Automated Tests (CI-verified on every push via `.github/workflows/ci.yml`):**
   ```powershell
   # Backend pytest suite
   cd backend
   $env:PYTHONPATH="."; .\.venv\Scripts\python.exe -m pytest -v

   # Frontend TypeScript check + Vitest + Vite production build
   cd frontend
   npm run typecheck && npm test && npm run build
   ```

## Cloud Deployment
See [deploy/DEPLOY_FREE_CLOUD.md](deploy/DEPLOY_FREE_CLOUD.md) for the complete **Supabase Postgres + Cloudflare R2 + Render Free + Cloudflare Pages** setup.
