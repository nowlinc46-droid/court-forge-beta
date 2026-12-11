"""Native SQLite FTS5 Core Full-Text & Word-Group Index Service (Phase 1 & 3).

Stores 100% verbatim extracted text per exhibit page inside `exhibit_text_fts` (Porter-stemmed,
unicode61) so whole-case word counts, multi-term word-group intersections, and exhibit spreads
run in milliseconds with zero hallucination and zero third-party IP.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session


def _is_sqlite(db: Session) -> bool:
    bind = db.get_bind()
    return bind is not None and str(bind.url).startswith("sqlite")


def ensure_fts5_table(db: Session) -> None:
    if not _is_sqlite(db):
        return
    db.execute(
        text(
            "CREATE VIRTUAL TABLE IF NOT EXISTS exhibit_text_fts USING fts5("
            "case_id UNINDEXED, evidence_id UNINDEXED, bates_number UNINDEXED, "
            "source_origin UNINDEXED, page_number UNINDEXED, content, "
            "tokenize='porter unicode61')"
        )
    )


def index_exhibit_pages(
    db: Session,
    case_id: str,
    evidence_id: str,
    bates_number: str,
    source_origin: str,
    pages_text: list[str],
) -> int:
    """Replace all indexed FTS5 pages for `evidence_id` with exact verbatim page text."""
    if not _is_sqlite(db):
        return 0
    ensure_fts5_table(db)
    db.execute(text("DELETE FROM exhibit_text_fts WHERE evidence_id = :eid"), {"eid": evidence_id})
    indexed = 0
    for idx, page_txt in enumerate(pages_text, start=1):
        clean = (page_txt or "").strip()
        if not clean:
            continue
        db.execute(
            text(
                "INSERT INTO exhibit_text_fts (case_id, evidence_id, bates_number, source_origin, page_number, content) "
                "VALUES (:cid, :eid, :bates, :origin, :pg, :content)"
            ),
            {
                "cid": case_id,
                "eid": evidence_id,
                "bates": bates_number,
                "origin": source_origin or "my_proof",
                "pg": str(idx),
                "content": clean,
            },
        )
        indexed += 1
    return indexed


def update_exhibit_origin_in_fts(db: Session, evidence_id: str, new_origin: str) -> None:
    """Keep FTS5 source_origin in sync when user flips my_proof <-> opposing_side."""
    if not _is_sqlite(db):
        return
    ensure_fts5_table(db)
    rows = db.execute(
        text(
            "SELECT case_id, evidence_id, bates_number, page_number, content "
            "FROM exhibit_text_fts WHERE evidence_id = :eid"
        ),
        {"eid": evidence_id},
    ).fetchall()
    if not rows:
        return
    db.execute(text("DELETE FROM exhibit_text_fts WHERE evidence_id = :eid"), {"eid": evidence_id})
    for r in rows:
        db.execute(
            text(
                "INSERT INTO exhibit_text_fts (case_id, evidence_id, bates_number, source_origin, page_number, content) "
                "VALUES (:cid, :eid, :bates, :origin, :pg, :content)"
            ),
            {
                "cid": r[0],
                "eid": r[1],
                "bates": r[2],
                "origin": new_origin,
                "pg": r[3],
                "content": r[4],
            },
        )


def delete_exhibit_from_fts(db: Session, evidence_id: str) -> None:
    if not _is_sqlite(db):
        return
    ensure_fts5_table(db)
    db.execute(text("DELETE FROM exhibit_text_fts WHERE evidence_id = :eid"), {"eid": evidence_id})


def delete_case_from_fts(db: Session, case_id: str) -> None:
    if not _is_sqlite(db):
        return
    ensure_fts5_table(db)
    db.execute(text("DELETE FROM exhibit_text_fts WHERE case_id = :cid"), {"cid": case_id})


def load_case_fts_pages(db: Session, case_id: str) -> list[dict[str, Any]]:
    """Return all indexed verbatim pages for `case_id`."""
    if not _is_sqlite(db):
        return []
    ensure_fts5_table(db)
    rows = db.execute(
        text(
            "SELECT evidence_id, bates_number, source_origin, page_number, content "
            "FROM exhibit_text_fts WHERE case_id = :cid"
        ),
        {"cid": case_id},
    ).fetchall()
    return [
        {
            "evidence_id": str(r[0]),
            "bates_number": str(r[1]),
            "source_origin": str(r[2]),
            "page_number": int(r[3]) if str(r[3]).isdigit() else 1,
            "content": str(r[4] or ""),
        }
        for r in rows
    ]


def _extract_context_snippet(content: str, terms: list[str], radius: int = 95) -> str:
    if not content:
        return ""
    from app.services.efile_preflight import redact_sensitive_text

    safe_content, _ = redact_sensitive_text(content)
    for t in terms:
        m = re.search(rf"\b{re.escape(t)}\b", safe_content, flags=re.IGNORECASE)
        if m:
            start = max(0, m.start() - radius)
            end = min(len(safe_content), m.end() + radius)
            prefix = "..." if start > 0 else ""
            suffix = "..." if end < len(safe_content) else ""
            return (prefix + safe_content[start:end].replace("\n", " ").strip() + suffix)
    return safe_content[:190].replace("\n", " ").strip()


def query_word_group_counts(
    db: Session,
    case_id: str,
    terms: list[str],
    match_mode: str = "any",  # 'any' (OR whole-case spread) | 'all' (AND co-occurring on same exhibit)
) -> dict[str, Any]:
    """Run exact whole-case word counts & multi-word group cross-ref across all indexed exhibits."""
    clean_terms: list[str] = []
    seen: set[str] = set()
    for raw in terms:
        t = re.sub(r"[^\w\s-]", "", (raw or "").strip()).strip().lower()
        if t and len(t) >= 2 and t not in seen:
            seen.add(t)
            clean_terms.append(t)

    if not clean_terms:
        return {
            "terms": [],
            "match_mode": match_mode,
            "total_hits": 0,
            "exhibit_spread": 0,
            "per_term_counts": {},
            "matches": [],
        }

    pages = load_case_fts_pages(db, case_id)
    per_term_totals: dict[str, int] = {t: 0 for t in clean_terms}
    by_exhibit: dict[str, dict[str, Any]] = {}

    for pg in pages:
        content = pg["content"]
        pg_term_counts: dict[str, int] = {}
        for t in clean_terms:
            cnt = len(re.findall(rf"\b{re.escape(t)}\b", content, flags=re.IGNORECASE))
            if cnt > 0:
                pg_term_counts[t] = cnt
                per_term_totals[t] += cnt
        if not pg_term_counts:
            continue

        bates = pg["bates_number"]
        entry = by_exhibit.setdefault(
            bates,
            {
                "evidence_id": pg["evidence_id"],
                "bates_number": bates,
                "source_origin": pg["source_origin"],
                "total_hits": 0,
                "term_counts": {t: 0 for t in clean_terms},
                "pages": [],
                "snippet": "",
            },
        )
        pg_hits = sum(pg_term_counts.values())
        entry["total_hits"] += pg_hits
        for t, c in pg_term_counts.items():
            entry["term_counts"][t] = entry["term_counts"].get(t, 0) + c
        if pg["page_number"] not in entry["pages"]:
            entry["pages"].append(pg["page_number"])
        if not entry["snippet"]:
            entry["snippet"] = _extract_context_snippet(content, list(pg_term_counts.keys()))

    matches = list(by_exhibit.values())
    if match_mode == "all" and len(clean_terms) > 1:
        matches = [m for m in matches if all(m["term_counts"].get(t, 0) > 0 for t in clean_terms)]

    matches.sort(key=lambda m: (-m["total_hits"], m["bates_number"]))
    total_hits = sum(m["total_hits"] for m in matches)

    return {
        "terms": clean_terms,
        "match_mode": match_mode,
        "total_hits": total_hits,
        "exhibit_spread": len(matches),
        "per_term_counts": per_term_totals,
        "matches": matches,
    }
