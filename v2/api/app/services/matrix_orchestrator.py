"""Phase 3 Unified Matrix Engine Orchestrator: Ingest Once -> Auto-Populate M1/M2/M3/M4/M11 + State Rules.

Connects:
- M1 Exhibit Vault (EvidenceItem + page_count + source_origin + trial_exhibit_label + foundation_basis)
- Native SQLite FTS5 (`exhibit_text_fts`)
- Persisted `ExtractedFact` (dates, dollar amounts, verbatim Encoder keyphrases + vectors)
- 5-Role Local Encoder (`encoder_engine.py`)
- Read-Only State `.gov` SQLite Rule Packs (`rule_packs.py`)
"""
from __future__ import annotations

import json
import re
from typing import Any

import pymupdf as fitz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    CaseRecord,
    ConflictEntry,
    DeclaredEvidence,
    DiscoveryItem,
    EvidenceItem,
    ExtractedFact,
    LedgerEntry,
    TimelineEvent,
)
from app.services.case_index_fts import (
    index_exhibit_pages,
    load_case_fts_pages,
    query_word_group_counts,
)
from app.services.encoder_engine import (
    embed_text,
    encoder_runtime_info,
    role1_classify_case_track,
    role2_extract_verbatim_keyphrases,
    role3_cluster_and_detect_clashes,
    role5_audit_binder,
    suggest_foundation_and_script,
)
from app.services.evidence_vault import read_evidence_bytes
from app.services.llm_extractor import (
    llm_runtime_info,
    run_gemini_clash_check,
    run_gemini_fact_extraction,
)
from app.services.rule_packs import TEXAS_TRACK_PACKS, detect_case_track_pack, role4_search_state_rules

MONEY_PARSE_RE = re.compile(r"\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d{2}))?\b")


def extract_pages_text_and_count(item: EvidenceItem, raw: bytes | None = None, proposal: dict[str, Any] | None = None) -> tuple[list[str], int]:
    """Deterministically extract page-by-page verbatim text and exact page count from an exhibit."""
    data = raw
    if data is None:
        try:
            data = read_evidence_bytes(item)
        except Exception:
            data = b""

    mime = (item.mime_type or "").lower()
    fname = (item.filename or "").lower()
    pages: list[str] = []

    if mime == "application/pdf" or fname.endswith(".pdf") or (data and data.startswith(b"%PDF")):
        try:
            with fitz.open(stream=data, filetype="pdf") as doc:
                pc = max(1, len(doc))
                for pg in doc:
                    pages.append((pg.get_text("text") or "").strip())
                return pages, pc
        except Exception:
            pass

    if mime.startswith("text/") or mime == "message/rfc822" or fname.endswith((".txt", ".eml", ".csv", ".md", ".json")):
        txt = (data or b"").decode("utf-8", errors="ignore").strip()
        if txt:
            # Strip raw RFC822 MIME headers from .eml files so FTS5 snippets show clean email bodies
            if mime == "message/rfc822" or fname.endswith(".eml"):
                txt = re.sub(
                    r"(?im)^(?:From|To|Cc|Bcc|Date|Subject|MIME-Version|Content-Type|Content-Transfer-Encoding|Message-ID|Return-Path|Received):[^\n]*\n?",
                    "",
                    txt,
                ).strip()
            if "=== EMAIL " in txt:
                chunks = [c.strip() for c in re.split(r"(?==== EMAIL )", txt) if c.strip()]
                return chunks, max(1, len(chunks))
            return [txt], 1

    # Images / audio / video: index filename + EXIF metadata + user summary so FTS5 still finds captions!
    caption_bits = [item.filename or ""]
    if item.summary:
        caption_bits.append(item.summary)
    if proposal:
        if proposal.get("exif_captured_at"):
            caption_bits.append(f"EXIF Captured: {proposal['exif_captured_at']}")
        if proposal.get("exif_device"):
            caption_bits.append(f"Device: {proposal['exif_device']}")
        if proposal.get("excerpt"):
            caption_bits.append(str(proposal["excerpt"]))
    fallback = " | ".join(b for b in caption_bits if b).strip()
    return ([fallback] if fallback else []), 1


def _detect_source_origin(filename: str, full_text: str, proposal: dict[str, Any] | None) -> str:
    """Detect whether an uploaded exhibit came from opposing_side, court_clerk, or my_proof."""
    if proposal and proposal.get("suggested_source") in ("opposing_side", "court_clerk", "my_proof"):
        # Double-check explicit opposing petition / plaintiff-vs-defendant filename markers
        pass
    fn_low = (filename or "").lower()
    txt_low = (full_text or "")[:1500].lower()
    if any(k in fn_low for k in ("p-1", "p1_", "opposing", "landlord_petition", "plaintiff_petition", "complaint_served")):
        return "opposing_side"
    if any(k in txt_low for k in ("plaintiff's original petition", "original petition for eviction", "plaintiff requests judgment", "plaintiff states that")):
        return "opposing_side"
    if proposal and proposal.get("suggested_source") in ("opposing_side", "court_clerk", "my_proof"):
        return str(proposal["suggested_source"])
    return "my_proof"


def _assign_trial_label(case: CaseRecord, item: EvidenceItem, origin: str) -> str:
    """Assign courtroom Trial Exhibit Label (D-1.. or P-1..) based on party_role & source_origin."""
    if item.trial_exhibit_label:
        return item.trial_exhibit_label
    fn = (item.filename or "").strip()
    m = re.match(r"^([PD]-\d+)\b", fn, flags=re.IGNORECASE)
    if m:
        return m.group(1).upper()

    user_is_plaintiff = (case.party_role or "defendant").lower() == "plaintiff"
    if origin == "opposing_side":
        prefix = "D" if user_is_plaintiff else "P"
    else:
        prefix = "P" if user_is_plaintiff else "D"

    existing_nums = []
    for ex in case.evidence_items:
        lbl = (getattr(ex, "trial_exhibit_label", "") or "").upper()
        if lbl.startswith(f"{prefix}-"):
            try:
                existing_nums.append(int(lbl.split("-", 1)[1]))
            except ValueError:
                pass
    next_n = (max(existing_nums) + 1) if existing_nums else 1
    return f"{prefix}-{next_n}"


def _parse_money_cents(raw_str: str) -> int | None:
    m = MONEY_PARSE_RE.search(raw_str or "")
    if not m:
        return None
    dollars = int(m.group(1).replace(",", ""))
    cents = int(m.group(2)) if m.group(2) else 0
    val = dollars * 100 + cents
    return val if val > 0 else None


def _snippet_around(text: str, needle: str, radius: int = 75) -> str:
    idx = text.lower().find(needle.lower())
    if idx < 0:
        return text[:150].replace("\n", " ").strip()
    start = max(0, idx - radius)
    end = min(len(text), idx + len(needle) + radius)
    return text[start:end].replace("\n", " ").strip()


def ingest_and_index_exhibit(
    db: Session,
    case: CaseRecord,
    item: EvidenceItem,
    raw_bytes: bytes | None = None,
    proposal: dict[str, Any] | None = None,
    gemini_api_key: str | None = None,
) -> dict[str, Any]:
    """Run Phases 1-3 automatically on every exhibit ingest: M1 -> FTS5 -> Gemini Filtered Facts -> Role 1/2/3."""
    pages_text, page_count = extract_pages_text_and_count(item, raw=raw_bytes, proposal=proposal)
    full_text = "\n\n".join(pages_text)

    origin = _detect_source_origin(item.filename, full_text, proposal)
    item.source_origin = origin
    item.page_count = page_count
    item.trial_exhibit_label = _assign_trial_label(case, item, origin)
    if proposal is not None:
        item.pii_flag_count = int(proposal.get("pii_total", 0) or 0)

    # Phase 1: Persist verbatim full text into SQLite FTS5
    indexed_pages = index_exhibit_pages(
        db=db,
        case_id=case.id,
        evidence_id=item.id,
        bates_number=item.bates_number,
        source_origin=item.source_origin,
        pages_text=pages_text,
    )

    # Clear old extracted facts for this exhibit before inserting fresh deterministic/verified facts
    old_facts = db.scalars(select(ExtractedFact).where(ExtractedFact.evidence_id == item.id)).all()
    for f in old_facts:
        db.delete(f)

    # Layer 0-3 Locked-Down Google Gemini Fact Extraction (PII-Shielded + Verbatim-Verified + UPL-Filtered)
    llm_res = run_gemini_fact_extraction(
        filename=item.filename,
        pages_text=pages_text,
        api_key_override=gemini_api_key,
    )
    llm_data = llm_res.get("data") if llm_res.get("status") == "ok" else None

    if llm_data:
        if llm_data.get("neutral_summary"):
            item.summary = llm_data["neutral_summary"][:360]
        # Strict provenance: NEVER silently stamp event_date on image/screenshot files (keep as proposed Timeline date!)
        is_image_file = (item.mime_type or "").lower().startswith("image/") or (item.filename or "").lower().endswith(
            (".jpg", ".jpeg", ".png", ".webp")
        )
        if llm_data.get("document_date") and not item.event_date and not is_image_file:
            item.event_date = llm_data["document_date"]

        if llm_data.get("case_caption_hint"):
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="caption_hint",
                    value_text=llm_data["case_caption_hint"].get("case_number") or llm_data["case_caption_hint"].get("court_name") or item.bates_number,
                    context_snippet=json.dumps(llm_data["case_caption_hint"]),
                    page_number=int(llm_data["case_caption_hint"].get("caption_page") or 1),
                    confidence=0.97,
                    status="proposed",
                )
            )

        db.add(
            ExtractedFact(
                case_id=case.id,
                evidence_id=item.id,
                bates_number=item.bates_number,
                fact_type="doc_profile",
                value_text=llm_data.get("document_type") or item.filename,
                context_snippet=json.dumps(
                    {
                        "document_type": llm_data.get("document_type", ""),
                        "case_arena_label": llm_data.get("case_arena_label", ""),
                        "neutral_summary": llm_data.get("neutral_summary", ""),
                        "model": llm_res.get("model", ""),
                        "pii_masked_before_send": llm_res.get("pii_masked_before_send", 0),
                        "filter_stats": llm_data.get("filter_stats", {}),
                    }
                ),
                page_number=1,
                confidence=0.98,
                status="confirmed",
            )
        )

        # Verified Timeline Dates (exact page + verbatim quote)
        dates_seen: set[tuple[str, int]] = set()
        for dt in llm_data.get("timeline_dates") or []:
            dk = (dt["date_iso"], int(dt["page_number"]))
            if dk in dates_seen:
                continue
            dates_seen.add(dk)
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="date",
                    value_text=dt["date_iso"],
                    context_snippet=f"{dt['title']} — \"{dt['exact_quote']}\""[:320],
                    page_number=int(dt["page_number"]),
                    confidence=0.96,
                    status="proposed",
                )
            )

        # Verified Dollar Amounts (exact page + verbatim quote)
        for mi in llm_data.get("money_items") or []:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="amount",
                    value_text=mi["value_text"],
                    context_snippet=f"{mi['description']} — \"{mi['exact_quote']}\""[:320],
                    numeric_cents=int(mi["cents"]),
                    page_number=int(mi["page_number"]),
                    confidence=0.96,
                    status="proposed",
                )
            )

        # Verified Verbatim Key Points (guaranteed physically present in the document)
        keyphrases = [
            {"phrase": kp, "count": 1, "score": 0.95, "embedding": embed_text(kp)}
            for kp in (llm_data.get("key_points") or [])
        ]
        for kp in keyphrases:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="keyphrase",
                    value_text=kp["phrase"],
                    context_snippet=f"Verified in {item.trial_exhibit_label or item.bates_number}",
                    page_number=1,
                    confidence=kp["score"],
                    status="confirmed",
                    embedding_json=json.dumps(kp["embedding"]),
                )
            )

        # Verified People & Entities (Witnesses / Counsel / Organizations)
        for ent in llm_data.get("people_and_entities") or []:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="entity",
                    value_text=ent["name"],
                    context_snippet=json.dumps(
                        {"role": ent["role"], "exact_quote": ent["exact_quote"]}
                    ),
                    page_number=int(ent["page_number"]),
                    confidence=0.95,
                    status="confirmed",
                )
            )

        # Verified Requests / Undertakings -> ExtractedFact + Proposed DiscoveryItem
        existing_disc = {
            (d.item_title or "").strip().lower()
            for d in db.scalars(select(DiscoveryItem).where(DiscoveryItem.case_id == case.id)).all()
        }
        for rq in llm_data.get("requests_or_undertakings") or []:
            pg_no = int(rq["page_number"])
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="discovery_lead",
                    value_text=f"{rq['title']} (p. {pg_no})",
                    context_snippet=f"{rq['description']} — \"{rq['exact_quote']}\""[:320],
                    page_number=pg_no,
                    confidence=0.95,
                    status="proposed",
                )
            )
            disc_title = f"[{item.bates_number} p.{pg_no}] {rq['title']}: {rq['description']}"[:200]
            if disc_title.lower() not in existing_disc:
                existing_disc.add(disc_title.lower())
                db.add(
                    DiscoveryItem(
                        case_id=case.id,
                        direction="outgoing",
                        item_title=disc_title,
                        category="Document / Undertaking Lead",
                        reason_text=f"Verbatim quote (p. {pg_no}): \"{rq['exact_quote']}\""[:320],
                        status="proposed",
                        source_bates=item.bates_number,
                    )
                )

        # Verified Statutes / Rules Cited
        for st in llm_data.get("statutes_or_rules_cited") or []:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="statute_cite",
                    value_text=st["citation"],
                    context_snippet=f"p. {st['page_number']} — \"{st['exact_quote']}\""[:320],
                    page_number=int(st["page_number"]),
                    confidence=0.95,
                    status="confirmed",
                )
            )

        # Verified Document-Driven Topic Clusters (terms guaranteed in doc -> counted via SQLite FTS5)
        for tc in llm_data.get("topic_clusters") or []:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="topic_cluster",
                    value_text=tc["label"],
                    context_snippet=json.dumps(tc["terms"]),
                    page_number=1,
                    confidence=0.95,
                    status="confirmed",
                )
            )
    else:
        # Offline / No-Key Deterministic Fallback (keeps all local tests & zero-key mode 100% functional)
        dates_seen_fb: set[str] = set()
        raw_dates = list((proposal or {}).get("extracted_dates") or [])
        if proposal and proposal.get("exif_date_iso") and proposal["exif_date_iso"] not in raw_dates:
            raw_dates.append(str(proposal["exif_date_iso"]))
        if item.event_date and item.event_date not in raw_dates:
            raw_dates.insert(0, item.event_date)
        for dt in raw_dates[:6]:
            dt_clean = str(dt).strip()
            if not dt_clean or dt_clean in dates_seen_fb:
                continue
            dates_seen_fb.add(dt_clean)
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="date",
                    value_text=dt_clean,
                    context_snippet=_snippet_around(full_text, dt_clean) or item.filename,
                    page_number=1,
                    confidence=0.95,
                    status="proposed",
                )
            )

        amounts_seen: set[int] = set()
        for amt_str in list((proposal or {}).get("extracted_amounts") or [])[:6]:
            cents = _parse_money_cents(str(amt_str))
            if cents is None or cents in amounts_seen:
                continue
            amounts_seen.add(cents)
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="amount",
                    value_text=f"${cents / 100:,.2f}",
                    context_snippet=_snippet_around(full_text, str(amt_str)) or item.filename,
                    numeric_cents=cents,
                    page_number=1,
                    confidence=0.92,
                    status="proposed",
                )
            )

        keyphrases = role2_extract_verbatim_keyphrases(full_text, top_k=6)
        for kp in keyphrases:
            db.add(
                ExtractedFact(
                    case_id=case.id,
                    evidence_id=item.id,
                    bates_number=item.bates_number,
                    fact_type="keyphrase",
                    value_text=kp["phrase"],
                    context_snippet=f"{kp['count']}x in {item.trial_exhibit_label or item.bates_number}",
                    page_number=1,
                    confidence=kp["score"],
                    status="confirmed",
                    embedding_json=json.dumps(kp["embedding"]),
                )
            )

    basis, _script = suggest_foundation_and_script(
        trial_label=item.trial_exhibit_label,
        filename=item.filename,
        mime_type=item.mime_type,
        source_origin=item.source_origin,
        event_date=item.event_date,
        summary=item.summary,
        jurisdiction_id=case.jurisdiction_id,
    )
    if not item.foundation_basis:
        item.foundation_basis = basis

    # Phase 2 Role 1: Intake Auto-Track Detection (backend compute)
    track_hint = role1_classify_case_track(full_text, filename=item.filename)

    db.flush()

    # Phase 3 Role 3: Auto-detect M4 Contradictions (ONE clean deduplicated source — zero duplicate spam!)
    fts_pages = load_case_fts_pages(db, case.id)
    ex_dicts = [
        {
            "bates_number": e.bates_number,
            "trial_exhibit_label": getattr(e, "trial_exhibit_label", "") or e.bates_number,
            "filename": e.filename,
            "source_origin": getattr(e, "source_origin", "my_proof") or "my_proof",
        }
        for e in case.evidence_items
    ]
    if llm_data:
        # When Gemini is active, run ONLY dual-quote-verified Gemini clash check (replaces noisy local heuristics)
        all_clashes = run_gemini_clash_check(fts_pages, api_key_override=gemini_api_key)
    else:
        r3 = role3_cluster_and_detect_clashes(ex_dicts, fts_pages)
        all_clashes = list(r3["clashes"])

    def _clash_bucket(bates_b: str, topic: str, stmt_a: str, stmt_b: str) -> str:
        blob = f"{topic} {stmt_a} {stmt_b}".lower()
        if any(k in blob for k in ("rent", "paid", "unpaid", "payment", "zelle", "$")):
            tgrp = "payment"
        elif any(k in blob for k in ("leak", "notice", "repair", "roof", "ceiling", "mold")):
            tgrp = "notice_repair"
        else:
            tgrp = re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:24]
        return f"{bates_b}:{tgrp}"

    existing_rows = db.scalars(select(ConflictEntry).where(ConflictEntry.case_id == case.id)).all()
    existing_buckets = {
        _clash_bucket(c.linked_bates, c.category, c.opposing_claim, c.evidence_rebuttal)
        for c in existing_rows
    }
    new_clashes = 0
    for cl in all_clashes:
        bkey = _clash_bucket(cl["bates_b"], cl["topic"], cl["statement_a"], cl["statement_b"])
        if bkey in existing_buckets:
            continue
        existing_buckets.add(bkey)
        db.add(
            ConflictEntry(
                case_id=case.id,
                category=cl["topic"][:80],
                opposing_claim=cl["statement_a"],
                evidence_rebuttal=cl["statement_b"],
                linked_bates=cl["bates_b"],
                status="proposed",
                reason_text=cl["reason"],
            )
        )
        new_clashes += 1

    # Strict 1-to-1 auto-match: score pending DeclaredEvidence rows against filename + summary only
    # (never full PDF body text), and seal at most the single best-scoring row for this exhibit.
    pending_decl = db.scalars(
        select(DeclaredEvidence).where(
            DeclaredEvidence.case_id == case.id,
            DeclaredEvidence.status == "pending",
        )
    ).all()
    best_de: DeclaredEvidence | None = None
    best_score = 0
    for de in pending_decl:
        sc = score_declared_evidence_match(de.label or "", item.filename or "", item.summary or "")
        if sc > best_score:
            best_score = sc
            best_de = de
    if best_de is not None and best_score > 0:
        best_de.status = "sealed"
        best_de.matched_bates = item.bates_number

    db.commit()
    return {
        "indexed_pages": indexed_pages,
        "page_count": page_count,
        "trial_exhibit_label": item.trial_exhibit_label,
        "source_origin": item.source_origin,
        "keyphrases": [k["phrase"] for k in keyphrases],
        "track_hint": track_hint,
        "llm_status": llm_res.get("status", "no_api_key"),
        "llm_model": llm_res.get("model", ""),
        "new_clashes_flagged": new_clashes,
    }


def build_case_matrix_summary(db: Session, case: CaseRecord) -> dict[str, Any]:
    """Compute live summary powering all 6 Courthouse stations, 3D hall pulses, and Drawer views."""
    fts_pages = load_case_fts_pages(db, case.id)
    facts = list(getattr(case, "extracted_facts", []) or [])
    exhibits = list(getattr(case, "evidence_items", []) or [])
    unlocked = list(getattr(case, "unlocked_templates", []) or [])

    ex_dicts = [
        {
            "id": e.id,
            "bates_number": e.bates_number,
            "trial_exhibit_label": getattr(e, "trial_exhibit_label", "") or e.bates_number,
            "filename": e.filename,
            "mime_type": e.mime_type,
            "source_origin": getattr(e, "source_origin", "my_proof") or "my_proof",
            "event_date": e.event_date,
            "summary": e.summary,
            "page_count": getattr(e, "page_count", 1) or 1,
            "pii_flag_count": getattr(e, "pii_flag_count", 0) or 0,
            "foundation_basis": getattr(e, "foundation_basis", "") or "",
        }
        for e in exhibits
    ]

    # Role 3: Prefer verified document-driven Topic Clusters (consolidated & deduplicated via SQLite FTS5!)
    r3 = role3_cluster_and_detect_clashes(ex_dicts, fts_pages)
    doc_profiles: dict[str, dict[str, Any]] = {}
    entities_by_name: dict[str, dict[str, Any]] = {}
    discovery_leads: list[dict[str, Any]] = []
    statute_cites: list[dict[str, Any]] = []
    raw_topic_clusters: list[tuple[str, list[str]]] = []
    caption_hint: dict[str, Any] | None = None
    for f in facts:
        if f.fact_type == "doc_profile":
            try:
                doc_profiles[f.bates_number] = json.loads(f.context_snippet or "{}")
            except Exception:
                pass
        elif f.fact_type == "caption_hint" and f.status == "proposed":
            try:
                ch = json.loads(f.context_snippet or "{}")
                ch["bates_number"] = f.bates_number
                # Prefer a court pleading caption hint that includes case_number or court_name
                if caption_hint is None or (ch.get("case_number") and not caption_hint.get("case_number")):
                    caption_hint = ch
            except Exception:
                pass
        elif f.fact_type == "entity":
            try:
                ed = json.loads(f.context_snippet or "{}")
            except Exception:
                ed = {}
            ek = re.sub(r"[^a-z0-9]+", " ", (f.value_text or "").lower()).strip()
            if not ek:
                continue
            if ek not in entities_by_name:
                entities_by_name[ek] = {
                    "bates_number": f.bates_number,
                    "bates_numbers": [f.bates_number],
                    "name": f.value_text,
                    "role": ed.get("role", "Party"),
                    "exact_quote": ed.get("exact_quote", ""),
                    "page_number": f.page_number,
                }
            elif f.bates_number not in entities_by_name[ek]["bates_numbers"]:
                entities_by_name[ek]["bates_numbers"].append(f.bates_number)
        elif f.fact_type == "discovery_lead":
            discovery_leads.append(
                {
                    "id": f.id,
                    "bates_number": f.bates_number,
                    "label": f.value_text,
                    "detail": f.context_snippet,
                    "page_number": f.page_number,
                    "status": f.status,
                }
            )
        elif f.fact_type == "statute_cite":
            statute_cites.append(
                {
                    "bates_number": f.bates_number,
                    "citation": f.value_text,
                    "detail": f.context_snippet,
                    "page_number": f.page_number,
                }
            )
        elif f.fact_type == "topic_cluster":
            try:
                terms = json.loads(f.context_snippet or "[]")
                if isinstance(terms, list) and terms:
                    raw_topic_clusters.append((f.value_text, [str(t) for t in terms]))
            except Exception:
                pass

    extracted_entities = list(entities_by_name.values())

    # Consolidate overlapping document-driven topic clusters & cap to top 5 crisp non-redundant case themes!
    word_group_clusters: list[dict[str, Any]] = []
    if raw_topic_clusters:
        merged_groups: list[dict[str, Any]] = []
        for lbl, terms in raw_topic_clusters:
            lbl_toks = set(re.findall(r"[a-z]{3,}", lbl.lower()))
            term_toks = set(re.findall(r"[a-z]{3,}", " ".join(terms).lower()))
            sig = lbl_toks | term_toks
            placed = False
            for mg in merged_groups:
                overlap = len(sig & mg["sig"])
                denom = max(1, min(len(sig), len(mg["sig"])))
                if overlap / denom >= 0.40:
                    for t in terms:
                        if t.lower() not in [x.lower() for x in mg["terms"]] and len(mg["terms"]) < 6:
                            mg["terms"].append(t)
                    mg["sig"] |= sig
                    placed = True
                    break
            if not placed:
                merged_groups.append({"label": lbl, "terms": list(terms)[:6], "sig": set(sig)})

        for idx, mg in enumerate(merged_groups):
            qres = query_word_group_counts(db, case.id, mg["terms"], match_mode="any")
            if qres["total_hits"] > 0:
                word_group_clusters.append(
                    {
                        "id": f"doc_cluster_{idx + 1}",
                        "label": mg["label"],
                        "terms": mg["terms"],
                        "total_hits": qres["total_hits"],
                        "exhibit_spread": qres["exhibit_spread"],
                        "bates_numbers": [m["bates_number"] for m in qres["matches"]],
                        "per_term_counts": qres["per_term_counts"],
                    }
                )
        word_group_clusters.sort(key=lambda c: (-c["exhibit_spread"], -c["total_hits"]))
        word_group_clusters = word_group_clusters[:5]
    else:
        word_group_clusters = r3["clusters"]

    # Role 1: Whole-case Arena Label — use verified document-driven arena when available!
    combined_txt = "\n".join(p["content"][:1500] for p in fts_pages[:8])
    first_arena = next(
        (dp.get("case_arena_label", "") for dp in doc_profiles.values() if dp.get("case_arena_label")),
        "",
    )
    if first_arena:
        auto_track = {
            "detected_arena": "document_driven",
            "proceeding_type": case.proceeding_type,
            "label": first_arena,
            "confidence": 0.96,
        }
    elif combined_txt:
        auto_track = role1_classify_case_track(combined_txt)
    else:
        auto_track = {
            "detected_arena": "general_civil",
            "proceeding_type": case.proceeding_type,
            "label": "Upload First Document to Auto-Detect",
            "confidence": 0.0,
        }

    # Determine active Modular Texas Track Pack from case claims, title, court, and indexed text (never defaults to eviction!)
    claims_blob = " ".join(
        f"{c.claim_title or ''} {c.element_text or ''}" for c in (getattr(case, "claim_elements", []) or [])
    )
    case_signal_blob = f"{case.title or ''} {claims_blob} {combined_txt[:4000]}".strip()
    active_track_pack = detect_case_track_pack(
        case_blob=case_signal_blob,
        court_name=case.court_name or "",
        proceeding_type=case.proceeding_type or "",
    )

    # Role 4: Auto-matched State .gov Rules scoped cleanly to TX Core Civil + Active Track Pack
    cluster_query = " ".join(
        t for c in word_group_clusters[:3] for t in c.get("terms", [])[:4]
    ).strip()
    if not cluster_query and claims_blob.strip():
        cluster_query = claims_blob.strip()[:300]
    matched_rules = role4_search_state_rules(
        jurisdiction_id=case.jurisdiction_id,
        query_text=cluster_query,
        proceeding_type=case.proceeding_type,
        top_k=6,
        track_pack=active_track_pack["id"],
    )

    # Role 5: Binder near-duplicates, unproven elements, and 2-sentence foundation cards
    el_dicts = [
        {"id": el.id, "claim_title": el.claim_title, "element_text": el.element_text, "status": el.status}
        for el in (getattr(case, "claim_elements", []) or [])
    ]
    r5 = role5_audit_binder(ex_dicts, fts_pages, el_dicts, case.jurisdiction_id)

    proposed_dates = [
        {
            "id": f.id,
            "bates_number": f.bates_number,
            "value_text": f.value_text,
            "context_snippet": f.context_snippet,
            "page_number": f.page_number,
            "status": f.status,
        }
        for f in facts
        if f.fact_type == "date" and f.status == "proposed"
    ]
    proposed_amounts = [
        {
            "id": f.id,
            "bates_number": f.bates_number,
            "value_text": f.value_text,
            "numeric_cents": f.numeric_cents or 0,
            "context_snippet": f.context_snippet,
            "page_number": f.page_number,
            "status": f.status,
        }
        for f in facts
        if f.fact_type == "amount" and f.status == "proposed"
    ]
    keyphrases_by_bates: dict[str, list[str]] = {}
    for f in facts:
        if f.fact_type == "keyphrase":
            keyphrases_by_bates.setdefault(f.bates_number, []).append(f.value_text)

    pii_total = sum(int(getattr(e, "pii_flag_count", 0) or 0) for e in exhibits)
    conflicts_active = [c for c in (getattr(case, "conflicts", []) or []) if c.status != "rejected"]

    # Deterministic Referenced-vs-Sealed Missing Evidence Gap scan across ALL indexed FTS5 pages
    sealed_names_lower = {(e.filename or "").strip().lower() for e in exhibits}
    sealed_bates_upper = {(e.bates_number or "").strip().upper() for e in exhibits}
    raw_file_re = re.compile(
        r"\b([A-Za-z0-9][A-Za-z0-9_.-]{2,64}\.(?:eml|jpe?g|png|mp4|mov|wav|mp3|pdf|docx|xlsx|csv))\b",
        re.IGNORECASE,
    )
    bates_ref_re = re.compile(r"\b(CE-(?:EX|MX-A|BR-C)-\d{2,4})\b")

    ref_map: dict[str, dict[str, Any]] = {}
    for pg in fts_pages:
        pg_bates = str(pg.get("bates_number") or "")
        pg_num = int(pg.get("page_number") or 1)
        txt = str(pg.get("content") or "")
        if not txt:
            continue
        for m in raw_file_re.finditer(txt):
            fname = m.group(1).strip()
            key = fname.upper()
            if fname.lower() in sealed_names_lower or key in ref_map:
                continue
            start = max(0, m.start() - 45)
            end = min(len(txt), m.end() + 65)
            snip = re.sub(r"\s+", " ", txt[start:end]).strip()
            ref_map[key] = {
                "ref_id": fname,
                "ref_kind": "raw_file",
                "source_bates": pg_bates,
                "page_number": pg_num,
                "snippet": snip[:130],
                "resolved": False,
            }
        for m in bates_ref_re.finditer(txt):
            tag = m.group(1).upper()
            if tag in sealed_bates_upper or tag in ref_map:
                continue
            start = max(0, m.start() - 35)
            end = min(len(txt), m.end() + 75)
            snip = re.sub(r"\s+", " ", txt[start:end]).strip()
            ref_map[tag] = {
                "ref_id": tag,
                "ref_kind": "exhibit_ref",
                "source_bates": pg_bates,
                "page_number": pg_num,
                "snippet": snip[:130],
                "resolved": False,
            }

    referenced_evidence_gaps = sorted(
        ref_map.values(),
        key=lambda x: (0 if x["ref_kind"] == "raw_file" else 1, x["ref_id"]),
    )[:24]

    # Avoid duplicating Role 3 clashes on screen when verified Gemini ConflictEntry rows already exist
    surface_clashes = [] if (doc_profiles and conflicts_active) else r3["clashes"]

    return {
        "encoder": encoder_runtime_info(),
        "llm": llm_runtime_info(),
        "auto_track": auto_track,
        "active_track_pack": active_track_pack,
        "available_track_packs": TEXAS_TRACK_PACKS,
        "caption_hint": caption_hint,
        "counts": {
            "exhibits_sealed": len(exhibits),
            "fts_pages_indexed": len(fts_pages),
            "pii_flags_total": pii_total,
            "proposed_dates": len(proposed_dates),
            "proposed_amounts": len(proposed_amounts),
            "word_group_clusters": len(word_group_clusters),
            "clashes_detected": len(conflicts_active) if doc_profiles else max(len(conflicts_active), len(r3["clashes"])),
            "matched_gov_rules": len(matched_rules),
            "unlocked_templates": len(unlocked),
            "near_duplicates": len(r5["near_duplicates"]),
            "entities_extracted": len(extracted_entities),
            "discovery_leads": len(discovery_leads),
            "statute_cites": len(statute_cites),
            "referenced_evidence_gaps": len(referenced_evidence_gaps),
        },
        "proposed_dates": proposed_dates,
        "proposed_amounts": proposed_amounts,
        "keyphrases_by_bates": keyphrases_by_bates,
        "doc_profiles": doc_profiles,
        "extracted_entities": extracted_entities,
        "discovery_leads": discovery_leads,
        "statute_cites": statute_cites,
        "referenced_evidence_gaps": referenced_evidence_gaps,
        "word_group_clusters": word_group_clusters,
        "detected_clashes": surface_clashes,
        "matched_gov_rules": matched_rules,
        "unlocked_templates": [
            {
                "id": u.id,
                "template_id": u.template_id,
                "title": u.title,
                "rule_citation": u.rule_citation,
                "source_url": u.source_url,
            }
            for u in unlocked
        ],
        "binder_audit": r5,
    }


def confirm_extracted_fact(db: Session, case: CaseRecord, fact_id: str) -> ExtractedFact | None:
    """1-Click Confirm: promotes a proposed Date into M2 Timeline or Dollar Amount into M3 Ledger."""
    fact = db.scalar(
        select(ExtractedFact).where(ExtractedFact.id == fact_id, ExtractedFact.case_id == case.id)
    )
    if not fact:
        return None
    if fact.status == "confirmed":
        return fact
    fact.status = "confirmed"

    if fact.fact_type == "date":
        # Strictly deduplicate by event_date: upgrade an existing unverified/intake event in place
        # or append the exhibit cross-ref instead of creating duplicate rows for the same date.
        existing_on_date = db.scalar(
            select(TimelineEvent).where(
                TimelineEvent.case_id == case.id,
                TimelineEvent.event_date == fact.value_text,
            )
        )
        if existing_on_date:
            cur_bates = [b.strip() for b in (existing_on_date.linked_bates or "").split(",") if b.strip()]
            if fact.bates_number and fact.bates_number not in cur_bates:
                cur_bates.append(fact.bates_number)
                existing_on_date.linked_bates = ", ".join(cur_bates)[:64]
            if (existing_on_date.title or "").startswith("[User Debrief — Unverified] "):
                existing_on_date.title = existing_on_date.title.replace("[User Debrief — Unverified] ", "", 1)[:180]
        else:
            snip = fact.context_snippet or ""
            ev_title = snip.split(" — ", 1)[0].strip()[:120] if " — " in snip else f"Dated event ({fact.bates_number})"
            db.add(
                TimelineEvent(
                    case_id=case.id,
                    event_date=fact.value_text,
                    title=ev_title or f"Dated event ({fact.bates_number})",
                    description=snip[:280],
                    linked_bates=fact.bates_number,
                )
            )
    elif fact.fact_type == "amount":
        low = (fact.context_snippet or "").lower()
        etype = (
            "payment_credit"
            if any(k in low for k in ("paid", "settled", "zelle", "receipt", "transferred", "cleared"))
            and "unpaid" not in low
            else "demand"
        )
        db.add(
            LedgerEntry(
                case_id=case.id,
                entry_type=etype,
                entry_date="",
                description=(fact.context_snippet or f"Extracted amount from {fact.bates_number}")[:200],
                amount_cents=int(fact.numeric_cents or 0),
                linked_bates=fact.bates_number,
            )
        )
    db.commit()
    return fact


_DECL_EVIDENCE_STOPWORDS = {
    "with", "from", "that", "this", "have", "copy", "file", "page", "document", "proof",
    "evidence", "letter", "signed", "record", "records", "item", "pdf", "jpg", "jpeg",
    "png", "docx", "txt", "the", "and", "for", "our", "his", "her", "their", "about",
    "showing", "sent", "received", "original", "scanned", "attached", "exhibit",
}
_DECL_DOC_TYPE_TOKENS = {
    "contract", "agreement", "receipt", "deposit", "zelle", "venmo", "check", "bank",
    "statement", "invoice", "estimate", "quote", "text", "message", "sms", "email",
    "photo", "picture", "image", "video", "notice", "demand", "lease", "eviction",
    "warranty", "inspection", "report", "permit", "citation", "petition", "summons",
    "police", "medical", "bill", "ledger", "affidavit", "screenshot",
}


def _norm_evidence_tokens(text: str) -> set[str]:
    raw_words = re.findall(r"[a-z0-9]{3,}", (text or "").lower())
    out: set[str] = set()
    for w in raw_words:
        if w in _DECL_EVIDENCE_STOPWORDS:
            continue
        stem = w[:-1] if len(w) >= 5 and w.endswith("s") and not w.endswith("ss") else w
        if stem not in _DECL_EVIDENCE_STOPWORDS:
            out.add(stem)
    return out


def score_declared_evidence_match(label: str, filename: str, summary: str = "") -> int:
    """Strict 1-to-1 match score between a DeclaredEvidence label and an exhibit's filename + summary.

    Never inspects full PDF body text so one exhibit cannot accidentally seal multiple unrelated items.
    Returns 0 when below threshold, or a positive integer score.
    """
    lbl_tokens = _norm_evidence_tokens(label)
    if not lbl_tokens:
        return 0
    fn_stem = re.sub(r"\.[a-z0-9]{2,5}$", "", (filename or "").strip(), flags=re.IGNORECASE)
    fn_tokens = _norm_evidence_tokens(fn_stem)
    sum_tokens = _norm_evidence_tokens(summary)

    fn_overlap = lbl_tokens & fn_tokens
    all_overlap = lbl_tokens & (fn_tokens | sum_tokens)
    if not all_overlap:
        return 0

    has_doc_type_in_fn = bool(fn_overlap & _DECL_DOC_TYPE_TOKENS)
    if not has_doc_type_in_fn and len(all_overlap) < 2:
        return 0

    return len(fn_overlap) * 4 + len(all_overlap) * 2 + (5 if has_doc_type_in_fn else 0)


def dismiss_extracted_fact(db: Session, case: CaseRecord, fact_id: str) -> bool:
    fact = db.scalar(
        select(ExtractedFact).where(ExtractedFact.id == fact_id, ExtractedFact.case_id == case.id)
    )
    if not fact:
        return False
    fact.status = "dismissed"
    db.commit()
    return True
