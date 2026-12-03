# Stella Liebeck v. McDonald's Restaurants, P.T.S., Inc. — Perfectly-Prepared Case Blueprint

- **Proceeding Track:** `civil_plaintiff`
- **Jurisdiction Cartridge:** `us_univ`
- **Cause / Case No.:** `CV-93-02419`
- **Court:** Second Judicial District Court, Bernalillo County, New Mexico (Hon. Robert H. Scott)
- **Parties:** Stella Liebeck v. McDonald's Restaurants, P.T.S., Inc.
- **Date Served / Trigger Date:** `1993-03-12`
- **Judgment / Final Order Date:** `1994-09-14`

---

## EZ Drag-and-Drop Instructions
1. Open **CourtForge Online** (`http://127.0.0.1:8780/`) and pick Track **`civil_plaintiff`** + State **`us_univ`**.
2. Open **`00_DRAG_AND_DROP_ALL/`** inside this folder, press **`Ctrl+A`**, and drag-and-drop all files straight onto the 3D Rotunda.
3. To swap in your own real **Photos** or **Voice/Audio** recordings later, simply overwrite the exact filenames listed in `media_slots.json`.

---

## Standardized 9 Courtroom Sub-Categories

### 1. Pleadings & Service (`01_Pleadings_and_Service/`)
- `01_Pleadings_and_Service/01_Liebeck_Civil_Complaint_1993-03-12.pdf`

### 2. Plotted Chronology & Key Dates
- **1992-02-27** (`EX-001`): **Drive-Thru Coffee Scald Incident in Albuquerque** — 79-year-old Plaintiff suffered third-degree burns over 6% of body from 180-190 deg F coffee.
- **1992-03-06** (`EX-004`): **Hospital Skin-Graft Surgery & 8-Day Inpatient Admission** — Itemized medical expenses reached ~$10,500 initial + ongoing care (~$20,000 total demand).
- **1992-08-18** (`EX-002`): **Pre-Suit Settlement Demand ($20,000) vs. Counteroffer ($800)** — Plaintiff offered to settle strictly for $20,000 medical costs; Defendant offered only $800.
- **1993-03-12** (`EX-001`): **Civil Complaint Filed & Served (No. CV-93-02419)** — Filed product liability & failure-to-warn claim after Defendant refused medical-cost settlement.
- **1994-08-18** (`EX-004`): **Jury Verdict Returned (80% / 20% Comparative Fault)** — Jury awarded $200,000 compensatory (reduced to $160,000) + $2.7M punitive (2 days coffee sales).
- **1994-09-14** (`EX-009`): **Trial Court Post-Trial Remittitur Order Entered** — Judge Scott reduced punitive damages to $480,000 (3x compensatory); total judgment $640,000.

### 3. Core Documentary Proof & PII Shield (`03_Core_Documentary_Proof/`)
- `03_Core_Documentary_Proof/02_Settlement_Demand_and_800_Counteroffer_1992-08-18.pdf`
- `03_Core_Documentary_Proof/03_Operations_Manual_Temp_Spec_1992-02-27.pdf`
- `03_Core_Documentary_Proof/04_Medical_Billing_and_Verdict_Ledger.csv`
- `03_Core_Documentary_Proof/05_Hospital_Billing_PII_Shield_Test_1992-03-06.pdf`

### 4. Photos & Visual Proof Slots (`04_Photos_and_Visual_Proof/` — Ready for Swap)
- **`PHOTO_01`** (`04_Photos_and_Visual_Proof/06_Temperature_Scald_Curve_Diagram_Undated.png`): Real cup/lid/thermometer/scene photo

### 5. Voice, Audio & Video Slots (`05_Voice_Audio_and_Video_Proof/` — Ready for Swap)
- **`VOICE_01`** (`05_Voice_Audio_and_Video_Proof/07_Claimant_Recorded_Statement_Audio.mp3` · Paired Transcript: `05_Voice_Audio_and_Video_Proof/08_Recorded_Statement_Transcript_1992-03-10.pdf`): Real voice statement / 911 audio clip
- **`VIDEO_01`** (`10_Medical_Expert_Video_Deposition_190MB.mp4`): Any >25 MB expert video deposition hashed locally

### 6. Discovery Matrix (Auto-Inferred Read-Only Accept / Reject)
- Automatically triggered when CourtForge reads unproduced records referenced inside the pleadings/reports above (`inspection report`, `witness statement`, `maintenance log`, `bodycam`, `dashcam`, `agency file`, `tax return`, `payment ledger`, etc.).

### 7. Conflict & Impeachment Matrix (Auto-Inferred Read-Only Accept / Reject)
- Automatically triggered when CourtForge cross-checks contradicting filings, dates, and dollar figures across the uploaded exhibits.

### 8. Sourced State Regulations & Track Guardrails
- Strictly governed by active cartridge `us_univ` (everything unsourced displays `[NOT SOURCED]`).

### 9. Hearing, Judgment & Appeal Record (`09_Hearing_Judgment_and_Appeal/`)
- `09_Hearing_Judgment_and_Appeal/09_Post_Trial_Remittitur_Order_1994-09-14.pdf`
- Clerk Receipt Reference: `NM-CV-93-02419-CMP` (Plaintiff Stella Liebeck's Civil Complaint for Personal Injury)
