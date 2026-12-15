# CourtForge TX — Self-Represented Courthouse Prep & Legal Fulfillment (v2)

> **“NO SELF-REPRESENTED PERSON WALKS INTO COURT UNPREPARED.”**

CourtForge is **transactional case-prep and legal fulfillment infrastructure** for self-represented (*pro se*) litigants — think *TurboTax + FedEx Office* for civil court filings. Every workflow is built around two concrete deliverables:

1. **eFile Departure Packet (`.zip`):** Pre-filled, editable AcroForm court PDFs in exact portal upload order + a printable **Portal Step Card** (`eFileTexas.gov` / `BC CSO`) showing screens, filing codes, fees, and what file-stamped receipt to bring back.
2. **Trial-Ready Bates-Stamped Case Binder (`.pdf`):** Hyperlinked, Bates-stamped courtroom binder compiled strictly from user-accepted records (parties, timeline, damages ledger with `TRE 408` settlement offers isolated, statutory clocks, and uploaded exhibits).

> **Strictly Non-UPL (Zero Legal Advice):** CourtForge is NOT a law firm and does NOT provide legal advice or predict outcomes. All workflows adhere to **Tex. Gov’t Code § 81.101(c)** and **BC Legal Profession Act, S.B.C. 1998, c. 9, s. 15**. Every AI/OCR extraction starts `PENDING` until the user explicitly taps **Accept** or **Cut**.

---

## Live Beta & Architecture (`v2/`)

- **Frontend (`v2/web`):** React + TypeScript + Vite + Three.js (`@react-three/fiber` / `drei`) PBR 3D Courthouse:
  - 3-Room Interactive Courthouse (**Room 1:** Clerk’s Office + 3D My Clerk Kiosk + Brass Mission Plaque; **Room 2:** Workspace, Evidence Vault, Wall Calendar, eFile Workbench & Law Library; **Room 3:** Courtroom & Post-Judgment Exit Doors)
  - Unified Bottom Progress Rail (`X/7 Ready (%)`, `Next →`, `🏛️ Rooms`, `📚 Law Library`, `⚖️ Motions`)
  - Zero-typing station budget enforced in CI via `v2/web/src/typingBudget.test.ts`
- **Backend (`v2/api`):** Python 3.12 + FastAPI + SQLAlchemy 2.x + PyMuPDF (`fitz`) on port `8790`:
  - **Intake & Privacy (`TRCP 21c`):** Voice/text/document intake with automatic PII redaction, multi-defendant extraction, and `PENDING` Accept/Cut review cards
  - **Deterministic Clocks & Tier Gates (`deadlines.py`, `departure_packet.py`):** Live on-read statutes of limitations, Answer deadlines (`TRCP 99(b)` / `502.5` / `BCSC Rule 3-3`), and hard `422` statutory court-tier caps (TX JP `\$20,000` cap under `Tex. Gov't Code § 27.031`; BC CRT `\$5,000` / Small Claims `\$35,000` CAD)
  - **Foundational Packet Gates (`packet_gates.py`):** Strict proof-document gating across Petition (`S06–S08`), Service (`S09`), and Answer / Fork A–C (`S10`)
  - **43 Editable Texas Civil AcroForm Templates (`library_42.py`)** + **BC Drafting Worksheets (`cartridges/bc.py`)** + **6 Texas Family AcroForm Templates (`cartridges/tx_family.py`)**

---

## Built-In Transactional Services (`$0/mo` Fixed Cost)

- **Free Limitations & Answer Calculator (`POST /api/v2/public/calculator`):** Zero-auth TX & BC statutory deadline and court-tier calculator in the sign-in modal
- **1-Click USPS Certified Mail (`mail_fulfillment.py`):** Lob integration with `$0` sandbox mode; auto-files Proof of Certified Mailing Receipt PDF into `S04` Evidence Vault
- **Automated Deadline Alerts (`deadline_alerts.py`):** Resend Email + Twilio SMS (`14d / 7d / 48h / Day-Of`) with `$0` sandbox mode
- **Built-In Law Library Search (`case_research.py`):** CourtListener (TX) & CanLII (BC) case-law lookup right inside `S05`
- **1-Click Attorney Review Handoff (`.zip`):** Bundles `00_ATTORNEY_REVIEW_COVER_MEMO.pdf` + `01_CourtForge_Case_Binder.pdf` + `02_Portal_Step_Card.pdf`
- **Read-Only Live Demo Mode:** Full walkthrough (*Tamara Ellis v. Lone Star Movers LLC*) with zero sign-up and zero DB writes

---

## Multi-Jurisdiction & Track Env Gates

Feature availability is strictly controlled via environment variables so the hosted **Render Texas Civil Beta** stays isolated while local development tests upcoming cartridges:

| Env Var | Render Beta (`render.yaml`) | Local Dev Default | Purpose |
| :--- | :--- | :--- | :--- |
| `CF2_ENABLED_JURISDICTIONS` | `"TX"` | `"TX,BC"` | Controls active jurisdiction cartridges (`TX`, `BC`) |
| `CF2_ENABLED_TRACKS` | `"civil"` | `"civil,family"` | Controls active court tracks (`civil`, `family` — TX Divorce / SAPCR / TRO) |
| `CF2_AUTH_REQUIRED` | `"on"` | `"off"` | Magic-link + Beta Invite Code (`CF2_BETA_INVITE_CODE`) gate |
| `CF2_PAYWALL_MODE` | `"beta_earned"` | `"off"` | Binder unlock mode (`off` / `beta_earned` / `stripe`) |

---

## Local Development

### 1. Start the Backend (`v2/api` on `127.0.0.1:8790`)
```powershell
Set-Location v2\api
$env:CF2_AUTH_REQUIRED="on"
$env:CF2_BETA_INVITE_CODE="TXBETA26"
$env:CF2_PAYWALL_MODE="beta_earned"
$env:CF2_ENABLED_JURISDICTIONS="TX,BC"
$env:CF2_ENABLED_TRACKS="civil,family"
..\..\backend\.venv\Scripts\python.exe -u -m uvicorn cf2.main:app --host 127.0.0.1 --port 8790
```

### 2. Frontend Dev Server or Production Build (`v2/web`)
```powershell
Set-Location v2\web
npm install
npm run dev      # Vite dev server (http://127.0.0.1:5190)
npm run build    # TypeScript check (tsc --noEmit) + Vite production bundle served by FastAPI
```

### 3. Automated Test Suites
```powershell
# Backend pytest suite (84+ tests across TX Civil, BC, Family, Services & Regressions)
Set-Location v2\api
..\..\backend\.venv\Scripts\python.exe -m pytest cf2_tests -q --basetemp=.\.pytest_tmp_run

# Frontend Vitest suite (29 tests including typingBudget.test.ts) + Typecheck + Build
Set-Location v2\web
npm run test
npm run build
```

---

## Deployment (Render / Docker)

The root [Dockerfile](Dockerfile) runs a 2-stage build (Node 22 for `v2/web` `npm run build` → Python 3.12 for `v2/api`), configured via [render.yaml](render.yaml) with `/healthz` health checks and secrets marked `sync: false` (`GEMINI_API_KEY`, `RESEND_API_KEY`, `STRIPE_SECRET_KEY`, `CF2_ADMIN_TOKEN`, optional `LOB_API_KEY` / `TWILIO_*`).
