# CourtForge Online (Pro Se Edition v1)

Online web-first civil litigation preparation platform for self-represented (*pro se*) litigants.

## Architecture ($0/Month Cloud-Ready Stack)
- **Frontend (`frontend/`):** TypeScript + Vite + Three.js — Stone-Pillar Round Courthouse 3D Rotunda, 3-Step Captioned Video Wizard (EN/ES), 2D Past/Present/Future Workbench, real browser Web Crypto SHA-256 pre-upload hashing. Ready for **Cloudflare Pages**.
- **Backend (`backend/`):** Python + FastAPI + SQLAlchemy 2.x + Pydantic v2 — Unified relational database spine (SQLite local dev / Supabase PostgreSQL production), Anti-Rocket-Lawyer Ripeness Gate engine, 4 Verbatim Jurisdiction Cartridges (`TX · TRCP`, `FED · FRCP`, `CA · CCP`, `US · Universal`), Evidence Vault + 9-tab auto-routing, Conflict Matrix, Claim-to-Proof matrix, Juror Seating & Strike Tracker, `DRAFT — NOT FILED` `.docx` generator (`python-docx`), and Clickable Bates-Stamped Trial Binder PDF compiler (`PyMuPDF`). Ready for **Google Cloud Run / Render**.
- **Guardrails:** Strictly Pro Se educational & organizational software. Not a law firm. Every generated filing is watermarked `DRAFT — NOT FILED` with explicit `[MISSING: ...]` placeholders, unverified rules are marked `[NOT SOURCED]`, Evidence Readiness is display-only and capped `40–90`, and no ruling/fault predictions are ever emitted.

## Local Development
1. **Backend:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8780 --reload
   ```
2. **Frontend:**
   ```powershell
   cd frontend
   npm run dev
   ```
3. **Tests:**
   ```powershell
   cd backend
   .\.venv\Scripts\python.exe -m pytest -v
   ```
