# Oracle America, Inc. v. Google Inc. — Perfectly-Prepared Case Blueprint

- **Proceeding Track:** `business_litigation`
- **Jurisdiction Cartridge:** `fed_frcp`
- **Cause / Case No.:** `3:10-cv-03561-WHA`
- **Court:** United States District Court, Northern District of California (Hon. William Alsup)
- **Parties:** Oracle America, Inc. v. Google Inc.
- **Date Served / Trigger Date:** `2010-08-12`
- **Judgment / Final Order Date:** `2016-06-08`

---

## EZ Drag-and-Drop Instructions
1. Open **CourtForge Online** (`http://127.0.0.1:8780/`) and pick Track **`business_litigation`** + State **`fed_frcp`**.
2. Open **`00_DRAG_AND_DROP_ALL/`** inside this folder, press **`Ctrl+A`**, and drag-and-drop all files straight onto the 3D Rotunda.
3. To swap in your own real **Photos** or **Voice/Audio** recordings later, simply overwrite the exact filenames listed in `media_slots.json`.

---

## Standardized 9 Courtroom Sub-Categories

### 1. Pleadings & Service (`01_Pleadings_and_Service/`)
- `01_Pleadings_and_Service/01_Oracle_Complaint_2010-08-12.pdf`
- `01_Pleadings_and_Service/02_Google_FRCP8b_Answer_2010-10-04.pdf`

### 2. Plotted Chronology & Key Dates
- **2010-08-06** (`EX-003`): **Lindholm Internal Engineering Email** — Discussed technical alternatives & Java licensing prior to suit.
- **2010-08-12** (`EX-001`): **Oracle Complaint Filed & Served (N.D. Cal.)** — Alleged infringement of 37 Java SE API packages; initial $6.1B estimate.
- **2010-10-04** (`EX-002`): **Google FRCP 8(b) Answer & Fair Use Defense Filed** — Specific denials under FRCP 8(b) + 17 U.S.C. 107 Fair Use defense.
- **2012-05-31** (`EX-004`): **Trial 1 District Court Copyright Order** — Judge Alsup ruled API structure non-copyrightable (reversed by Fed. Cir. 2014).
- **2016-05-26** (`EX-004`): **Trial 2 Unanimous Jury Fair Use Verdict** — Jury found fair use ($0.00 damages vs. $8.8B revised claim).
- **2016-06-08** (`EX-009`): **District Court Final Judgment Entered** — Triggered 30-day Federal appellate deadline under Fed. R. App. P. 4(a)(1)(A).
- **2021-04-05** (`EX-009`): **U.S. Supreme Court Final Opinion (593 U.S. 1)** — 6-2 Fair Use holding reversing Federal Circuit.

### 3. Core Documentary Proof & PII Shield (`03_Core_Documentary_Proof/`)
- `03_Core_Documentary_Proof/03_Lindholm_Technical_Email_2010-08-06.pdf`
- `03_Core_Documentary_Proof/04_Damages_Ledger_Comparison.csv`
- `03_Core_Documentary_Proof/05_Expert_Reimbursement_FRCP52_PII_Test_2012-04-18.pdf`

### 4. Photos & Visual Proof Slots (`04_Photos_and_Visual_Proof/` — Ready for Swap)
- **`PHOTO_01`** (`04_Photos_and_Visual_Proof/06_Java_37_API_Architecture_Diagram_Undated.png`): Real API diagram or courtroom exhibit photo

### 5. Voice, Audio & Video Slots (`05_Voice_Audio_and_Video_Proof/` — Ready for Swap)
- **`VOICE_01`** (`05_Voice_Audio_and_Video_Proof/07_SCOTUS_Oral_Argument_Audio_Clip.mp3` · Paired Transcript: `05_Voice_Audio_and_Video_Proof/08_SCOTUS_Oral_Argument_Transcript_2020-10-07.pdf`): Real Oyez SCOTUS oral argument .mp3 excerpt
- **`VIDEO_01`** (`10_Expert_Video_Deposition_Full_340MB.mp4`): Any >25 MB video deposition hashed locally

### 6. Discovery Matrix (Auto-Inferred Read-Only Accept / Reject)
- Automatically triggered when CourtForge reads unproduced records referenced inside the pleadings/reports above (`inspection report`, `witness statement`, `maintenance log`, `bodycam`, `dashcam`, `agency file`, `tax return`, `payment ledger`, etc.).

### 7. Conflict & Impeachment Matrix (Auto-Inferred Read-Only Accept / Reject)
- Automatically triggered when CourtForge cross-checks contradicting filings, dates, and dollar figures across the uploaded exhibits.

### 8. Sourced State Regulations & Track Guardrails
- Strictly governed by active cartridge `fed_frcp` (everything unsourced displays `[NOT SOURCED]`).

### 9. Hearing, Judgment & Appeal Record (`09_Hearing_Judgment_and_Appeal/`)
- `09_Hearing_Judgment_and_Appeal/09_Judgment_and_SCOTUS_Opinion_2021-04-05.pdf`
- Clerk Receipt Reference: `ECF-DOC-32-20101004` (Defendant Google Inc.'s Answer and Affirmative Defenses (FRCP 8(b)))
