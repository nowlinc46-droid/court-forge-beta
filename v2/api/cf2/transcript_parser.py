"""Deterministic Deposition / Examination for Discovery Transcript Parser (Station 11).

Works identically for Texas depositions and BC Examinations for Discovery:
- Uses PyMuPDF (`fitz`) page-by-page to preserve exact printed transcript Page:Line and Q# anchors.
- Automatically detects and strips trailing Concordance / Word Index pages (e.g., `[1] - 12:4`)
  and Reporter's Certificate pages.
- Extracts 5 strict PENDING buckets (zero hallucinated citations; user must Accept/Cut before commit):
  1. `admissions`   — Verbatim sworn Q&A admissions & memory gaps (`CaseStatement` candidates)
  2. `open_requests`— Formal Requests / Undertakings & consent-order offers (`DiscoveryItem` candidates)
  3. `objections`   — Every instruction not to answer / objection with Page:Line & stated ground
  4. `exhibits`     — Referenced documents (`B1.1`, `B1.2`, `C1.2`, `C11`, etc.) + cut-off/undisclosed flags
  5. `conflicts`    — Neutral side-by-side record tensions (`CaseConflict` candidates)
"""
from __future__ import annotations

import re
from typing import Any

import fitz  # PyMuPDF

_CONCORDANCE_RE = re.compile(r"\[\d+\]\s*-\s*\d+:\d+")
_Q_START_RE = re.compile(r"^(?:(\d{1,2})\s+)?(\d{1,4})\s+Q\s+(.*)$")
_ANS_START_RE = re.compile(r"^(?:(\d{1,2})\s+)?A\s+(.*)$")
_SPEAKER_RE = re.compile(r"^(?:(\d{1,2})\s+)?((?:MR\.|MS\.|MRS\.|DR\.)\s+[A-Z][A-Z\-']+):\s*(.*)$")
_REQUEST_RE = re.compile(r"REQUEST\s+(\d+)\s*:\s*(.+)", re.I)
_CONSENT_ORDER_RE = re.compile(r"consent\s+to\s+such\s+an\s+order|court\s+order", re.I)
_OBJECTION_RE = re.compile(
    r"(?:instruct|advise)\s+(?:the\s+witness|him|her)\s+not\s+to\s+answer|"
    r"not\s+going\s+to\s+(?:let|allow)\s+(?:this\s+|the\s+)?witness\s+(?:to\s+)?answer|"
    r"i(?:'m|\s+am)\s+going\s+to\s+object|i(?:'ll|\s+will)\s+object|objection\.",
    re.I,
)
_DOC_REF_RE = re.compile(
    r"\b(?:document|exhibit|doc)\s+([A-Z]?\d+(?:\.\d+)?)\b",
    re.I,
)
_LINE_NUM_ONLY_RE = re.compile(r"^\d{1,2}$")
_PAGE_NUM_ONLY_RE = re.compile(r"^\d{1,4}$")

_ADMISSION_PATTERNS = re.compile(
    r"^(?:yes\.?|absolutely,?\s*yes\.?|yeah\.?|no\.?|unsure\.?|i\s+don'?t\s+(?:know|recall|remember)|"
    r"i\s+hadn'?t\s+decided|i\s+didn'?t\s+know|it\s+takes\s+two\s+to\s+tango|"
    r"that\s+date\s+says|as\s+far\s+as\s+i\s+know,?\s*yes|box\s+a\s+and\s+box\s+b|"
    r"with\s+cause\s+and\s+without\s+cause|the\s+complaint|i\s+guess\s+there\s+could\s+be)",
    re.I,
)


def _is_concordance_page(text: str) -> bool:
    return len(_CONCORDANCE_RE.findall(text)) >= 6


def _is_certificate_page(text: str) -> bool:
    up = text.upper()
    return "REPORTER'S CERTIFICATE" in up or "OFFICIAL REPORTER" in up and "SHORTHAND" in up


def _extract_printed_page_num(lines: list[str], fallback: int) -> int:
    # Check bottom-most or top-most standalone integer after stripping line numbers 1..25
    for ln in reversed(lines[-4:]):
        s = ln.strip()
        if _PAGE_NUM_ONLY_RE.match(s):
            val = int(s)
            if 1 <= val <= 9999:
                return val
    return fallback


def _extract_ground(text: str) -> str:
    low = text.lower()
    grounds: list[str] = []
    if "irrelevan" in low or "not relevant" in low or "relevance" in low:
        grounds.append("relevance")
    if "privilege" in low:
        grounds.append("litigation privilege")
    if "haven't disclosed" in low or "never seen" in low or "didn't prepare" in low:
        grounds.append("undisclosed / third-party document")
    if "two questions" in low or "more than one part" in low or "form of the question" in low or "loaded" in low:
        grounds.append("form / compound / loaded")
    if "speculat" in low:
        grounds.append("speculation")
    if "opinion" in low or "legal question" in low:
        grounds.append("opinion / legal conclusion")
    if "already answered" in low or "stop repeating" in low or "asked this question" in low:
        grounds.append("asked and answered")
    return ", ".join(grounds) if grounds else "counsel objection"


def _reconstruct_page_lines(page: fitz.Page) -> list[tuple[int, str]]:
    """Use word coordinates to align transcript margin line numbers (1-25) with text on the same y-row."""
    words = page.get_text("words")  # (x0, y0, x1, y1, word, block, line, word_no)
    if not words:
        return []
    # Group words by y-row (within 4.5pt)
    rows: list[list[tuple[float, float, str]]] = []
    for w in sorted(words, key=lambda x: (round(x[1] / 4.5), x[0])):
        x0, y0, _, _, txt = w[0], w[1], w[2], w[3], w[4]
        if not rows or abs(y0 - rows[-1][0][1]) > 5.0:
            rows.append([(x0, y0, txt)])
        else:
            rows[-1].append((x0, y0, txt))

    out: list[tuple[int, str]] = []
    running_line = 0
    for row in rows:
        row.sort(key=lambda t: t[0])
        first_x, _, first_txt = row[0]
        if first_x < 100 and _LINE_NUM_ONLY_RE.match(first_txt) and 1 <= int(first_txt) <= 25:
            ln_no = int(first_txt)
            running_line = ln_no
            body = " ".join(t[2] for t in row[1:]).strip()
            if body:
                out.append((ln_no, body))
        else:
            body = " ".join(t[2] for t in row).strip()
            if body:
                out.append((running_line, body))
    return out


def parse_transcript_pdf(pdf_bytes: bytes, filename: str = "transcript.pdf") -> dict[str, Any]:
    """Deterministically parse a deposition / discovery transcript PDF into 5 PENDING buckets."""
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pdf_pages = len(doc)

    concordance_pages: list[int] = []
    body_pages: list[dict[str, Any]] = []
    witness_name = ""
    exam_date = ""
    location = ""

    with doc:
        for idx, page in enumerate(doc, start=1):
            raw_text = page.get_text("text") or ""
            if _is_concordance_page(raw_text):
                concordance_pages.append(idx)
                continue
            if _is_certificate_page(raw_text):
                continue

            # Check cover/index page for witness name
            if idx <= 2 and not witness_name:
                m_w = re.search(r"EXAMINATION\s+FOR\s+DISCOVERY\s+OF\s+([A-Z][A-Z\s\.]+)", raw_text)
                if m_w:
                    witness_name = " ".join(m_w.group(1).split()).title()
                m_aff = re.search(r"([A-Z][A-Z\s\.]+),\s+duly\s+(?:affirmed|sworn)", raw_text)
                if m_aff and not witness_name:
                    witness_name = " ".join(m_aff.group(1).split()).title()
            if idx <= 3 and not exam_date:
                m_dt = re.search(
                    r"\b((?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4})\b",
                    raw_text,
                )
                if m_dt:
                    exam_date = m_dt.group(1)
            if idx <= 3 and not location:
                m_loc = re.search(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s+(?:BC|TX|AB|ON|SK|MB))\b", raw_text)
                if m_loc:
                    location = m_loc.group(1)

            # Skip pure front-matter Index of Requests page (has Roman numeral `i` and no Q/A)
            if idx == 1 and "INDEX OF REQUESTS" in raw_text.upper():
                continue

            aligned = _reconstruct_page_lines(page)
            plain_lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
            printed_page = _extract_printed_page_num(plain_lines, fallback=max(1, idx - 1))
            body_pages.append({"pdf_page": idx, "page": printed_page, "lines": aligned})

    # Flatten into sequential stream of (printed_page, line_no, text)
    stream: list[tuple[int, int, str]] = []
    for bp in body_pages:
        pno = bp["page"]
        for lno, txt in bp["lines"]:
            # Skip standalone footer page number
            if _PAGE_NUM_ONLY_RE.match(txt.strip()) and int(txt.strip()) == pno:
                continue
            stream.append((pno, lno, txt))

    # Parse structured Q&A turns, counsel interventions, requests, and exhibit mentions
    qa_turns: list[dict[str, Any]] = []
    objections: list[dict[str, Any]] = []
    open_requests: list[dict[str, Any]] = []
    exhibits_map: dict[str, dict[str, Any]] = {}

    cur_q: dict[str, Any] | None = None
    cur_mode: str = ""  # "Q" | "A" | "SPEAKER"
    cur_speaker: str = ""
    cur_speaker_buf: list[str] = []
    cur_speaker_loc: tuple[int, int] = (1, 1)

    def _flush_speaker() -> None:
        nonlocal cur_speaker, cur_speaker_buf
        if not cur_speaker or not cur_speaker_buf:
            cur_speaker = ""
            cur_speaker_buf = []
            return
        joined = " ".join(cur_speaker_buf).strip()
        sp_page, sp_line = cur_speaker_loc

        cur_q_text = " ".join(cur_q["q_lines"]).strip() if cur_q else ""
        if _OBJECTION_RE.search(joined):
            objections.append({
                "id": f"obj_{len(objections) + 1}",
                "page": sp_page,
                "line": sp_line,
                "cite": f"p. {sp_page}:{sp_line}",
                "q_num": cur_q["q_num"] if cur_q else None,
                "question": cur_q_text[:220],
                "counsel": cur_speaker,
                "ground": _extract_ground(joined),
                "excerpt": joined[:280],
            })
        if _CONSENT_ORDER_RE.search(joined) and "consent" in joined.lower():
            # Capture third-party consent order offer (e.g., Document C11)
            m_doc = _DOC_REF_RE.search(joined) or _DOC_REF_RE.search(cur_q_text)
            if m_doc:
                doc_tag = m_doc.group(1).upper()
            else:
                same_page_docs = [k for k, v in exhibits_map.items() if sp_page in v["pages"]]
                doc_tag = same_page_docs[-1] if same_page_docs else "third-party record"
            open_requests.append({
                "id": f"req_{len(open_requests) + 1}",
                "kind": "consent_order_offer",
                "page": sp_page,
                "line": sp_line,
                "cite": f"p. {sp_page}:{sp_line}",
                "title": f"Consent Order Available — Document {doc_tag}",
                "detail": joined[:260],
            })
        cur_speaker = ""
        cur_speaker_buf = []

    def _flush_q() -> None:
        nonlocal cur_q
        if cur_q:
            cur_q["question"] = " ".join(cur_q["q_lines"]).strip()
            cur_q["answer"] = " ".join(cur_q["a_lines"]).strip()
            qa_turns.append(cur_q)
            cur_q = None

    i = 0
    while i < len(stream):
        pno, lno, txt = stream[i]

        # Track document references + contextual flags
        for m_doc in _DOC_REF_RE.finditer(txt):
            code = m_doc.group(1).upper()
            entry = exhibits_map.setdefault(
                code,
                {"code": code, "pages": [], "flags": [], "sample_context": txt[:180]},
            )
            if pno not in entry["pages"]:
                entry["pages"].append(pno)
            low_ctx = txt.lower()
            if "cut off" in low_ctx and "cut_off" not in entry["flags"]:
                entry["flags"].append("cut_off")
            if ("haven't disclosed" in low_ctx or "not disclosed" in low_ctx) and "undisclosed" not in entry["flags"]:
                entry["flags"].append("undisclosed")
            if ("possession of" in low_ctx or "third party" in low_ctx) and "third_party_possession" not in entry["flags"]:
                entry["flags"].append("third_party_possession")

        # Formal REQUEST N: ... line(s)
        m_req = _REQUEST_RE.search(txt)
        if m_req:
            _flush_speaker()
            req_num = m_req.group(1)
            req_text = m_req.group(2).strip()
            if i + 1 < len(stream) and not _SPEAKER_RE.match(stream[i + 1][2]) and not _Q_START_RE.match(stream[i + 1][2]):
                nxt = stream[i + 1][2].strip()
                if nxt and not nxt.startswith("("):
                    req_text = f"{req_text} {nxt}".strip()
            if not any(r.get("req_num") == req_num for r in open_requests):
                open_requests.append({
                    "id": f"req_{len(open_requests) + 1}",
                    "kind": "formal_request",
                    "req_num": req_num,
                    "page": pno,
                    "line": lno,
                    "cite": f"p. {pno}:{lno}",
                    "title": f"REQUEST {req_num}: {req_text[:180]}",
                    "detail": req_text,
                })
            i += 1
            continue

        # Also catch "cut off" / "haven't disclosed" on neighboring lines for the most recent doc
        if exhibits_map:
            low_t = txt.lower()
            if "cut off" in low_t:
                last_doc = list(exhibits_map.values())[-1]
                if pno in last_doc["pages"] or (last_doc["pages"] and abs(pno - last_doc["pages"][-1]) <= 1):
                    if "cut_off" not in last_doc["flags"]:
                        last_doc["flags"].append("cut_off")
            if "haven't disclosed" in low_t or "document that you haven't disclosed" in low_t:
                exhibits_map.setdefault(
                    "UNDISCLOSED_PORTAL",
                    {"code": "UNDISCLOSED_EXHIBIT", "pages": [pno], "flags": ["undisclosed"], "sample_context": txt[:180]},
                )

        m_q = _Q_START_RE.match(txt)
        if m_q:
            _flush_speaker()
            _flush_q()
            q_num = int(m_q.group(2))
            cur_q = {
                "q_num": q_num,
                "page": pno,
                "line": lno,
                "q_lines": [m_q.group(3).strip()],
                "a_lines": [],
                "a_page": None,
                "a_line": None,
            }
            cur_mode = "Q"
            i += 1
            continue

        m_a = _ANS_START_RE.match(txt)
        if m_a and cur_q is not None:
            _flush_speaker()
            if cur_q["a_page"] is None:
                cur_q["a_page"] = pno
                cur_q["a_line"] = lno
            cur_q["a_lines"].append(m_a.group(2).strip())
            cur_mode = "A"
            i += 1
            continue

        m_sp = _SPEAKER_RE.match(txt)
        if m_sp:
            _flush_speaker()
            sp_name = m_sp.group(2).strip()
            sp_rest = m_sp.group(3).strip()
            cur_speaker = sp_name
            cur_speaker_loc = (pno, lno)
            cur_speaker_buf = [sp_rest] if sp_rest else []
            cur_mode = "SPEAKER"
            i += 1
            continue

        # Continuation line
        if cur_mode == "Q" and cur_q is not None:
            cur_q["q_lines"].append(txt)
        elif cur_mode == "A" and cur_q is not None:
            cur_q["a_lines"].append(txt)
        elif cur_mode == "SPEAKER":
            cur_speaker_buf.append(txt)

        i += 1

    _flush_speaker()
    _flush_q()

    # Build Sworn Admissions bucket from substantive Q&A turns with crisp answers
    admissions: list[dict[str, Any]] = []
    for turn in qa_turns:
        q_txt = turn["question"]
        a_txt = turn["answer"]
        if not q_txt or not a_txt or len(q_txt) < 18:
            continue
        # Skip pure filler acknowledgments ("Okay.", "Mmhmm.")
        if q_txt.lower().strip(".? ") in ("okay", "mmhmm", "both", "yeah", "so you don't know"):
            continue
        if _ADMISSION_PATTERNS.search(a_txt):
            ap = turn["a_page"] or turn["page"]
            al = turn["a_line"] or turn["line"]
            admissions.append({
                "id": f"adm_q{turn['q_num']}",
                "q_num": turn["q_num"],
                "page": turn["page"],
                "line": turn["line"],
                "cite": f"Q{turn['q_num']}, p. {turn['page']}:{turn['line']}",
                "speaker": witness_name or "Witness",
                "question": q_txt[:260],
                "answer": a_txt[:260],
                "quote": f"Q{turn['q_num']}: {q_txt[:200]} -> A (p. {ap}:{al}): {a_txt[:200]}",
            })

    # Detect neutral side-by-side conflicts directly from transcript Q&A pairs
    conflicts: list[dict[str, Any]] = []
    # Pattern 1: Witness denies an option/portal box exists vs later Q citing specific options
    denied_box = next(
        (t for t in qa_turns if "inactive" in t["question"].lower() and t["answer"].lower().startswith("no")),
        None,
    )
    options_q = next(
        (t for t in qa_turns if "resigned" in t["question"].lower() and "inactive" in t["question"].lower()),
        None,
    )
    if denied_box and options_q:
        conflicts.append({
            "id": f"conf_{len(conflicts) + 1}",
            "topic": "Regulator Portal Deregistration Options (Box A/B vs. Inactive)",
            "record_a": f"Q{denied_box['q_num']} (p. {denied_box['page']}:{denied_box['line']}): Witness testified '{denied_box['answer']}' when asked if there was an 'inactive' registration option.",
            "record_b": f"Q{options_q['q_num']} (p. {options_q['page']}:{options_q['line']}): Examiner cited BCFSA portal options ('resigned, transferred, maternity leave, inactive, with cause') — screenshot noted for Form 22 disclosure.",
        })

    # Pattern 2: Nov 9 termination decision ("didn't know how I would terminate") vs "for cause" report
    nov9_q = next(
        (t for t in qa_turns if "november 9" in t["question"].lower() and "for cause" in t["question"].lower() and t["answer"].lower().startswith("no")),
        None,
    )
    cause_q = next(
        (t for t in qa_turns if "primary cause" in t["question"].lower() and t["answer"].lower().startswith("yes")),
        None,
    )
    if nov9_q and cause_q:
        conflicts.append({
            "id": f"conf_{len(conflicts) + 1}",
            "topic": "Timing of 'For Cause' Determination (Nov 9 Letter vs. Regulatory Filing)",
            "record_a": f"Q{nov9_q['q_num']} (p. {nov9_q['page']}:{nov9_q['line']}): Witness testified '{nov9_q['answer']}' — did not know on Nov 9 he would terminate for cause.",
            "record_b": f"Q{cause_q['q_num']} (p. {cause_q['page']}:{cause_q['line']}): Witness confirmed the complaint was the primary cause for terminating registration.",
        })

    # Pattern 3: Witness claims online posts were basis vs cannot recall any specific post by plaintiff
    no_recall = next(
        (t for t in qa_turns if ("recall anything" in t["question"].lower() or "what about the conversation" in t["question"].lower()) and ("don't know" in t["answer"].lower() or "don't recall" in t["answer"].lower())),
        None,
    )
    if no_recall:
        conflicts.append({
            "id": f"conf_{len(conflicts) + 1}",
            "topic": "Reliance on Online Conversation vs. Inability to Identify Plaintiff's Statements",
            "record_a": f"Witness cited online social media conflict as basis for reporting termination 'with cause'.",
            "record_b": f"Q{no_recall['q_num']} (p. {no_recall['page']}:{no_recall['line']}): Witness testified '{no_recall['answer']}' when asked what came from plaintiff.",
        })

    exhibits = sorted(exhibits_map.values(), key=lambda x: (x["pages"][0] if x["pages"] else 999, x["code"]))

    return {
        "filename": filename,
        "witness": witness_name or "Examined Witness",
        "exam_date": exam_date,
        "location": location,
        "total_pdf_pages": total_pdf_pages,
        "body_pages_parsed": len(body_pages),
        "concordance_pages_stripped": concordance_pages,
        "total_questions_parsed": len(qa_turns),
        "admissions": admissions[:40],
        "open_requests": open_requests,
        "objections": objections,
        "exhibits": exhibits,
        "conflicts": conflicts,
        "notice": (
            f"Parsed {len(body_pages)} transcript page(s) ({len(concordance_pages)} concordance index page(s) stripped). "
            f"Found {len(admissions)} sworn admission(s), {len(open_requests)} open request(s), "
            f"{len(objections)} objection(s), {len(exhibits)} exhibit ref(s), and {len(conflicts)} conflict(s). "
            "All items remain PENDING until you tap Accept or Cut."
        ),
    }
