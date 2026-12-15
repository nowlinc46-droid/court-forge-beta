# CourtForge — Project Laws & Architecture Spec (`AGENTS.md`)

This file is automatically loaded on Turn 1 of every conversation in this workspace so all non-negotiable engineering, legal-safety, and architecture rules persist across sessions.

---

## 1. Hard Scope & Safety Boundaries
- **NEVER touch** `E:\CourtForge` or legacy `backend/data/courtforge.db`.
- **Zero CMX data** anywhere in code, fixtures, or docs.
- **NEVER `git commit` or `git push`** without explicit user approval.
- **Render Beta stays TX-only:** Keep `CF2_ENABLED_JURISDICTIONS=TX` in `render.yaml` so Texas beta testers never see unfinished non-TX cartridges mid-beta.
- **Delete-My-Data Guarantee:** All case-derived text (`raw_intake_log`, `exhibit_ocr`, `s03_options`, statements) MUST live inside the `Case` row / relational tables + `vault/{case_id}` so `DELETE /api/v2/cases/{case_id}` wipes 100% of user data cleanly.

---

## 2. Non-UPL & `PENDING` Discipline (`Tex. Gov't Code § 81.101(c)` / `BC Legal Profession Act, s. 15`)
- **Human-in-the-loop `PENDING` law:** Every AI-extracted or OCR-transcribed item (parties, timeline events, 5-type money items, claim candidates, missed-link suggestions, portal receipts, trial settings, deposition admissions/objections) MUST land as **`PENDING` (`confirmed=False` or `decision="undecided"`)** until the user explicitly taps `✓ Accept` / `✓ Applies` / `✓ Add Link` or `✕ Cut` / `✕ Dismiss`.
- **Clerical wording only:** Never predict outcomes or grade legal merit (never *"you have a strong claim"*). Use strictly clerical counts (e.g., *"3 of 4 elements mentioned in your facts · 1 not yet in facts"*).
- **Primary-source citations required:** Every statutory clock, limitations rule, and claim element list MUST carry a verified primary-source citation (statute, Texas Supreme Court / Texas PJC, or Supreme Court of Canada / BCSC Civil Rules). Never invent legal elements or deadlines.
- **Sensitive Data Redaction (`TRCP 21c`):** Scrub SSNs, DOBs, and financial account numbers via `ai_brain.mask_pii()` / `redact_sensitive_text()` before sending text to any LLM or persisting raw intake / OCR text.
- **Typing Budget:** Keep `v2/web/src/typingBudget.test.ts` green (prefer 1-tap buttons, drop zones, and voice over free-text inputs).

---

## 3. Map-is-Spec Law (3-Layer Architecture)
Read [v2/shared/living_map.html](v2/shared/living_map.html) and [v2/shared/stations.json](v2/shared/stations.json) first before changing pipeline flow, claims, or gates.
1. **Layer 1 · Spine:** One shared 15-station workflow (`S01–S15`) supporting both Plaintiff and Defendant tracks, `S10` Post-Service Fork (`Fork A: Answer Filed` vs. `Fork B: No Answer / Default`), and `S15` Exit Doors (`Door A: Settlement`, `Door B: Appeal`, `Door C: Enforcement`).
2. **Layer 2 · Jurisdiction Cartridges (`v2/api/cf2/cartridges/`):** Pluggable packs (`TX`, `BC`, future states) owning claim families (with `domain`, `elements`, `elements_cite`), 5-bucket Pass 1 domain triage, statutory clocks + holiday rollovers, court tiers, portals (`eFileTexas` vs. `CSO`), and forms libraries. BC generated PDFs MUST carry the `DRAFTING WORKSHEET` banner and fail the `bc_prescribed_form` scanner gate if uploaded as an official court form.
3. **Layer 3 · Document-Truth Gates:** Every station greens on a real user tap or dropped truth document (never fake auto-completion).
   - **Petition Packet (`S06–S08`, Plaintiff):** Original Petition (required), Civil Case Information Sheet (`TRCP 78a`, County/District only — omitted in JP), Citation Issuance Request, `TRCP 145` Fee-Waiver Statement (conditional), Referenced Exhibits (conditional, `TRCP 21c` redacted).
   - **Answer Packet (`S06–S08` Defendant & `S10 Fork A` Plaintiff):** Original Answer (required), Counterclaim (`TRCP 97(a)`, conditional), Jury Demand (conditional), Initial Disclosures Trigger (`TRCP 194.2` 30d in County/District; `TRCP 500.9` judge-leave in JP; `Rule 7-1(1)` 35d Form 22 in BC).
   - **Integration Law:** Every external service uses **portal handoff + drop-back → `PENDING` parse → Vault archive**.
   - **Update the map whenever the app changes, and grade the app against the map.**

---

## 4. Verification Commands (Windows PowerShell 5.1)
- **Backend tests (always pass `--basetemp=.pytest_tmp` in sandbox):**
  ```powershell
  Set-Location v2\api
  ..\..\backend\.venv\Scripts\python.exe -m pytest --basetemp=.pytest_tmp cf2_tests/ -q
  ```
- **Frontend typecheck, tests (including `typingBudget.test.ts`), and build:**
  ```powershell
  Set-Location v2\web
  npx tsc --noEmit; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  npx vitest run; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
  npx vite build
  ```
- **Git push to hosted Beta (`court-forge-beta.git`, only on explicit user request):**
  ```powershell
  git -c http.sslBackend=schannel push beta v2:main
  ```
