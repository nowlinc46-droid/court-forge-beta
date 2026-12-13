# CourtForge v2/v3 — Permanent Project Guardrails

## Hard Safety & Legal Boundaries
- **Texas-Only (`TX · TRCP`) & Strictly Non-UPL (`Tex. Gov't Code § 81.101(c)`):**
  - Blank 1–2 page fillable Texas PDFs only (user-authored & user-signed; never app-drafted legal filings).
  - Never give legal advice, strategy recommendations, probability predictions, or legal verdicts.
  - Every AI-extracted fact, statement (`STMT`), neutral record conflict (`CONF`), and revealed deadline requires explicit user **`✓ Accept` / `✕ Cut`**.
- **Zero CMX Data:** Never put any CMX case text, names, or facts into code, templates, tests, or PDFs.
- **Off-Limits Directories:** Never read, modify, or touch `E:\CourtForge` or legacy `backend/data/courtforge.db`.
- **Zero Git Push Without Explicit Approval:** Never run `git commit` or `git push` unless explicitly instructed by the user.

## Architecture Standards
- **Single Unified AI Brain:** All LLM calls route through `v2/api/cf2/ai_brain.py` (one API key, one model config, one `TRCP 21c` PII shield, one shared SQLite case context).
- **Strict Document Truth (`"No Document, No Green"`):** Pipeline stages in `v2/api/cf2/pipeline.py` turn green (`done`) ONLY when the real backing SQLite record or uploaded court document exists — never on self-reported posture or checkboxes alone.
- **Deterministic Texas Clocks:** All deadline math and `TRCP 4` weekend/holiday rollovers live in `v2/api/cf2/clocks.py` (never LLM-computed).
- **Minimal Typing Budget:** `v2/web/src/typingBudget.test.ts` must stay green (mark all optional text fields with `data-optional-edit`).
- **Windows Tooling Notes:**
  - MinGit executable: `C:\Users\nowli\AppData\Local\Programs\MinGit\cmd\git.exe` (use `-c http.sslBackend=schannel` for GitHub HTTPS pushes).
  - Pytest inside sandbox: always pass `--basetemp=.pytest_tmp`.
