"""Gemini Case Intelligence Engine (Strictly Non-UPL, Tex. Gov't Code § 81.101(c)).

Three whole-case clerical intelligence capabilities built on unified ai_brain:
1. Batch Vault Vision Auto-Label & OCR (S04): reads all unindexed photos/PDFs,
   assigns descriptive titles, extracts TRCP 21c-redacted quotes as PENDING CaseStatements.
2. Whole-Case Cross-Document Contradiction & Admission Finder: compares all facts,
   OCR statements, and exhibits together to surface neutral side-by-side PENDING CaseConflicts.
3. Chronological Statement of Facts Polisher: organizes ONLY user-accepted facts
   (excluding TRE 408 settlement offers) + exhibit codes into numbered court-style paragraphs.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import re
from datetime import date
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import ai_brain, vault_storage
from cf2.models import Case, CaseConflict, CaseStatement, Exhibit, Fact, Party

_GENERIC_LABEL_RE = re.compile(
    r"^(?:[a-z0-9]+_photo_\d+|photo[_\s-]?\d+|img[_\s-]?\d+|image[_\s-]?\d+|screenshot[\w\s-]*|scan[_\s-]?\d+|pxl_\d+|dsc\d+)$",
    re.I,
)


def _iso(val: Any) -> date | None:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        return None


def _vision_inspect_file(path: Path, mime: str, filename: str) -> tuple[dict[str, Any] | None, str]:
    """Call Gemini multimodal Vision JSON mode on a single image or PDF exhibit."""
    key = ai_brain.api_key()
    if not key or not path.is_file():
        return None, ""
    raw = path.read_bytes()
    if not raw or len(raw) > 12 * 1024 * 1024:
        return None, ""

    model = ai_brain.active_model()
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    sys_prompt = (
        "You are CourtForge's clerical exhibit indexer (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
        "Inspect this exhibit image or document and return ONLY valid JSON with these keys: "
        "descriptive_title (short 3-8 word neutral title like 'Email from Keith Chandler — Mar 19, 2026'), "
        "date_iso (YYYY-MM-DD if clearly shown, else null), "
        "speaker (author/sender name if shown, else 'Document'), "
        "verbatim_excerpt (up to 400 chars of exact key text visible, omitting any SSN/bank/account numbers), "
        "proof_note (1 neutral sentence describing what the exhibit shows). "
        "Never give legal advice or legal conclusions."
    )
    payload = {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}},
                    {"text": f"Index exhibit file '{filename}' into JSON."},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 700,
            "responseMimeType": "application/json",
        },
    }
    try:
        r = httpx.post(url, params={"key": key}, json=payload, timeout=30.0)
        if r.status_code != 200:
            return None, ""
        data = r.json()
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        txt = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
        if txt.startswith("```"):
            txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.S).strip()
        parsed = json.loads(txt)
        if isinstance(parsed, dict):
            return parsed, model
    except Exception:
        pass
    return None, ""


def run_batch_vault_vision(db: Session, case: Case, max_items: int = 20) -> dict[str, Any]:
    """Run Gemini Vision Auto-Label & OCR across all unindexed image/PDF exhibits in S04 Vault."""
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all())
    existing_stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    already_indexed_ex_ids = {s.exhibit_id for s in existing_stmts if s.exhibit_id}
    next_stmt_no = len(existing_stmts) + 1

    processed = 0
    skipped = 0
    exhibits_updated = 0
    statements_added = 0
    provider = "fallback"

    for ex in exhibits:
        if processed >= max_items:
            break
        if ex.id in already_indexed_ex_ids:
            skipped += 1
            continue
        lower = (ex.filename or "").lower()
        is_pdf = lower.endswith(".pdf")
        if not (ex.is_image or is_pdf):
            skipped += 1
            continue
        local_path = vault_storage.ensure_local(ex.storage_key)
        if not local_path or not local_path.is_file():
            skipped += 1
            continue

        mime = (ex.mime or mimetypes.guess_type(ex.filename or "")[0] or ("application/pdf" if is_pdf else "image/png")).split(";", 1)[0].strip()
        parsed, used_model = _vision_inspect_file(local_path, mime, ex.filename or f"EX-{ex.locker_no:02d}")
        if used_model:
            provider = used_model

        if parsed:
            title_raw, _ = ai_brain.mask_pii(str(parsed.get("descriptive_title") or "").strip())
            excerpt_raw, _ = ai_brain.mask_pii(str(parsed.get("verbatim_excerpt") or "").strip())
            note_raw, _ = ai_brain.mask_pii(str(parsed.get("proof_note") or "").strip())
            speaker_raw, _ = ai_brain.mask_pii(str(parsed.get("speaker") or "Document").strip())
            dt = _iso(parsed.get("date_iso"))
        else:
            # Offline / test deterministic fallback
            stem = Path(ex.filename or f"Exhibit_{ex.locker_no}").stem.replace("_", " ").strip()
            title_raw = f"Exhibit EX-{ex.locker_no:02d} — {stem[:48]}"
            excerpt_raw = f"[Indexed Vault File: {ex.filename or ex.label}]"
            note_raw = f"Uploaded exhibit {ex.filename or ex.label} indexed for review."
            speaker_raw = "Document"
            dt = None

        cur_label = (ex.label or "").strip()
        cur_stem = Path(ex.filename or "").stem.strip()
        if title_raw and (not cur_label or cur_label.lower() == cur_stem.lower() or _GENERIC_LABEL_RE.match(cur_label)):
            ex.label = title_raw[:180]
            exhibits_updated += 1
        if note_raw and not (ex.proof_note or "").strip():
            ex.proof_note = note_raw[:400]

        if excerpt_raw:
            db.add(
                CaseStatement(
                    case_id=case.id,
                    code=f"STMT-{next_stmt_no:02d}",
                    speaker=speaker_raw[:140] or "Document",
                    quote=excerpt_raw[:1000],
                    occurred_on=dt,
                    source_type="doc",
                    exhibit_id=ex.id,
                    confirmed=False,
                )
            )
            next_stmt_no += 1
            statements_added += 1

        processed += 1

    db.commit()
    return {
        "processed": processed,
        "skipped": skipped,
        "exhibits_updated": exhibits_updated,
        "statements_added": statements_added,
        "provider": provider,
        "notice": (
            f"Vision Batch indexed {processed} exhibit(s) ({exhibits_updated} labeled, {statements_added} PENDING statements added)."
            if processed
            else "All image/PDF exhibits in the Vault are already indexed."
        ),
    }


def run_whole_case_cross_compare(db: Session, case: Case) -> dict[str, Any]:
    """Compare all facts, OCR statements, and exhibits together to surface neutral PENDING CaseConflicts."""
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all())
    stmts = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all())
    existing_confs = list(db.scalars(select(CaseConflict).where(CaseConflict.case_id == case.id)).all())

    corpus_lines: list[str] = ["CASE TIMELINE & FACTS:"]
    for f in facts[:45]:
        dt = f.occurred_on.isoformat() if f.occurred_on else "Undated"
        corpus_lines.append(f"- [{dt}] {f.text}")
    if stmts:
        corpus_lines.append("\nVERBATIM STATEMENTS & OCR EXCERPTS:")
        for s in stmts[:35]:
            dt = s.occurred_on.isoformat() if s.occurred_on else "Undated"
            corpus_lines.append(f"- [{s.code} · {dt} · {s.speaker}]: {s.quote}")
    if exhibits:
        corpus_lines.append("\nVAULT EXHIBITS:")
        for ex in exhibits[:30]:
            corpus_lines.append(f"- EX-{ex.locker_no:02d}: {ex.label or ex.filename} ({ex.proof_note or ''})")

    safe_corpus, _ = ai_brain.mask_pii("\n".join(corpus_lines))
    sys_prompt = (
        "You are CourtForge's neutral clerical record comparator (strictly non-UPL, Tex. Gov't Code § 81.101(c)). "
        "Read the ENTIRE case corpus below and identify up to 8 concrete, side-by-side factual discrepancies or "
        "contrasting statements across documents/dates. "
        "RULES: (1) Never use legal conclusions like 'perjury', 'fraud', 'liable', or 'malice'. "
        "(2) Quote or cite exact dates, speakers, or exhibit codes in record_a and record_b. "
        "(3) Return valid JSON ONLY: {\"comparisons\": [{\"topic\": \"...\", \"record_a\": \"...\", \"record_b\": \"...\"}]}."
    )
    parsed, model = ai_brain.generate_json(sys_prompt, safe_corpus[:14000], max_tokens=1600, timeout=30.0)
    raw_items = list((parsed or {}).get("comparisons") or [])

    # Deterministic offline fallback when no API key is configured in tests
    if not raw_items and not model and len(facts) + len(stmts) >= 2:
        a_txt = stmts[0].quote if stmts else facts[0].text
        b_txt = (stmts[1].quote if len(stmts) > 1 else (facts[-1].text if facts else a_txt))
        if a_txt and b_txt and a_txt != b_txt:
            raw_items = [
                {
                    "topic": "Cross-Document Record Comparison",
                    "record_a": a_txt[:280],
                    "record_b": b_txt[:280],
                }
            ]

    seen_pairs = {
        ((c.record_a or "").strip().lower()[:80], (c.record_b or "").strip().lower()[:80])
        for c in existing_confs
    }
    next_no = len(existing_confs) + 1
    added_rows: list[dict[str, Any]] = []

    for item in raw_items[:8]:
        topic, _ = ai_brain.mask_pii(str(item.get("topic") or "Record Comparison").strip())
        rec_a, _ = ai_brain.mask_pii(str(item.get("record_a") or "").strip())
        rec_b, _ = ai_brain.mask_pii(str(item.get("record_b") or "").strip())
        if not rec_a or not rec_b:
            continue
        sig = (rec_a.lower()[:80], rec_b.lower()[:80])
        if sig in seen_pairs:
            continue
        seen_pairs.add(sig)
        row = CaseConflict(
            case_id=case.id,
            code=f"CONF-{next_no:02d}",
            topic=topic[:190],
            record_a=rec_a[:600],
            record_b=rec_b[:600],
            confirmed=False,
        )
        db.add(row)
        db.flush()
        added_rows.append({"id": row.id, "code": row.code, "topic": row.topic, "record_a": row.record_a, "record_b": row.record_b, "confirmed": False})
        next_no += 1

    db.commit()
    return {
        "added": len(added_rows),
        "conflicts": added_rows,
        "provider": model or "fallback",
        "notice": (
            f"Found {len(added_rows)} new PENDING side-by-side record comparison(s) — review & Accept/Cut in Kiosk."
            if added_rows
            else "No new cross-document discrepancies detected beyond existing comparisons."
        ),
    }


def build_polished_statement_of_facts(db: Session, case: Case) -> dict[str, Any]:
    """Organize strictly user-accepted facts (excluding TRE 408 offers) + exhibit codes into numbered chronological paragraphs."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id, Party.confirmed.is_(True))).all())
    facts = list(
        db.scalars(
            select(Fact)
            .where(Fact.case_id == case.id, Fact.confirmed.is_(True))
            .order_by(Fact.occurred_on)
        ).all()
    )
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all())

    # Strictly exclude TRE 408 settlement offers
    clean_facts = [f for f in facts if (f.fact_type or "").lower() != "offer" and (f.money_role or "").lower() != "offer"]
    if not clean_facts:
        return {
            "narrative": "",
            "paragraphs": [],
            "fact_count": 0,
            "provider": "none",
            "notice": "Accept at least one fact in the Kiosk first before polishing your Statement of Facts.",
        }

    ex_by_fact: dict[str, list[str]] = {}
    for ex in exhibits:
        code = f"EX-{ex.locker_no:02d}"
        for fid in (ex.linked_fact_ids or []):
            ex_by_fact.setdefault(str(fid), []).append(code)

    bullet_lines: list[str] = []
    for idx, f in enumerate(clean_facts[:35], start=1):
        dt = f.occurred_on.strftime("%B %d, %Y") if f.occurred_on else "Date TBD"
        amt = f" (${float(f.amount):,.2f})" if f.amount is not None else ""
        ex_refs = f" (See {', '.join(ex_by_fact[f.id])})" if f.id in ex_by_fact else ""
        bullet_lines.append(f"{idx}. [{dt}] {f.text}{amt}{ex_refs}")

    party_ctx = ", ".join(f"{p.side}: {p.name}" for p in parties if p.name)
    safe_prompt, _ = ai_brain.mask_pii(f"PARTIES: {party_ctx}\n\nACCEPTED FACTS (chronological):\n" + "\n".join(bullet_lines))

    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    statute_cite = "BC Legal Profession Act, s. 15" if is_bc else "Tex. Gov't Code § 81.101(c)"
    court_phrase = "British Columbia civil Notice of Civil Claim or Response" if is_bc else "Texas civil Original Petition or Answer"
    sys_prompt = (
        f"You are CourtForge's clerical Statement of Facts formatter (strictly non-UPL, {statute_cite}). "
        f"Rewrite ONLY the user's accepted facts below into clean, neutral, numbered chronological paragraphs (1., 2., 3., ...) "
        f"suitable for a {court_phrase}. "
        "STRICT RULES: (1) Do NOT invent any new facts, dates, amounts, or legal arguments. "
        "(2) Preserve all exact dates, dollar figures, and (See EX-XX) exhibit citations. "
        "(3) Keep sentences crisp, factual, and third-person neutral. Return plain numbered paragraphs only."
    )
    narrative, model = ai_brain.generate_text(sys_prompt, safe_prompt, max_tokens=1100, temperature=0.15, timeout=28.0)

    if not narrative:
        # Clean deterministic fallback when offline/no API key
        fallback_paras = []
        for idx, f in enumerate(clean_facts[:35], start=1):
            dt_prefix = f"On {f.occurred_on.strftime('%B %d, %Y')}, " if f.occurred_on else ""
            amt = f" (${float(f.amount):,.2f})" if f.amount is not None else ""
            ex_refs = f" (See {', '.join(ex_by_fact[f.id])})." if f.id in ex_by_fact else "."
            body = (f.text or "").strip().rstrip(".")
            fallback_paras.append(f"{idx}. {dt_prefix}{body}{amt}{ex_refs}")
        narrative = "\n".join(fallback_paras)
        model = "deterministic"

    narrative, _ = ai_brain.mask_pii(narrative)
    paragraphs = [ln.strip() for ln in narrative.splitlines() if ln.strip()]

    m6 = dict(case.m6_state or {})
    m6["polished_statement_of_facts"] = narrative
    case.m6_state = m6
    db.commit()

    if is_bc:
        pleading_label = "Response to Civil Claim" if (case.role or "").lower() == "defendant" else "Notice of Civil Claim"
    else:
        pleading_label = "Original Answer" if (case.role or "").lower() == "defendant" else "Original Petition"
    return {
        "narrative": narrative,
        "paragraphs": paragraphs,
        "fact_count": len(clean_facts),
        "provider": model,
        "notice": f"Polished {len(clean_facts)} accepted fact(s) into {len(paragraphs)} numbered paragraphs (ready for {pleading_label} pre-fill).",
    }
