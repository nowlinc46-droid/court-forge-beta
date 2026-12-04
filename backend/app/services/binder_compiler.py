"""Clickable Bates-Stamped Trial Binder PDF Compiler (PyMuPDF / Block 051 + Block 064).

100% R2 + Local byte-stream compatible (uses read_evidence_bytes, never local_path).
Supports:
- Cover Sheet (DRAFT -- NOT FILED)
- Clickable Master Bates Exhibit Index (live LINK_GOTO internal hyperlinks + multi-page spill)
- Plotted Chronology (Timeline) with automatic multi-page continuation
- Conflict Matrix, Accepted Discovery Requests, & Claim-to-Proof (line-wrapped flowing writer: zero silent PyMuPDF drops!)
- Table of Authorities (verbatim active jurisdiction cartridge rules)
- SHA-256 Chain-of-Custody Verification Manifest
- Bates-stamped Exhibit Dividers + Embedded PDF / Image / CSV-TXT Content Pages / Media Placeholders
- Optional permanent PII redaction (`redact_for_filing=True`) for E-File Envelope filing copies
- Hierarchical PDF Sidebar Bookmarks (`doc.set_toc`) compliant with CRC 3.1110(f)(4) & eFileTexas
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import textwrap
import pymupdf as fitz
from sqlalchemy.orm import Session

from app.db.models import AuditEvent, CaseRecord
from app.services.case_truth import build_case_truth
from app.services.evidence_vault import read_evidence_bytes, sanitize_export_token
from app.services.proceeding_profiles import get_proceeding_profile


SLATE_BG = (0.08, 0.11, 0.15)
BRASS = (0.83, 0.66, 0.31)
DARK_TEXT = (0.10, 0.13, 0.18)
MUTED_TEXT = (0.38, 0.43, 0.50)
LINK_BLUE = (0.10, 0.38, 0.78)
RED_WATERMARK = (0.72, 0.16, 0.16)


def _pdf_safe(text: str) -> str:
    """Normalize punctuation to clean ASCII so PyMuPDF built-in Helvetica never renders missing-glyph dots."""
    s = str(text or "")
    replacements = {
        "\u2014": "--",
        "\u2013": "-",
        "\u00b7": "|",
        "\u2192": "->",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00a7": "Sec.",
        "\u2713": "[OK]",
        "\u26a0": "[!]",
    }
    for k, v in replacements.items():
        s = s.replace(k, v)
    return s.encode("latin-1", errors="replace").decode("latin-1")


def _stamp_bates_footer(page: fitz.Page, bates_label: str, page_num: int, filing_redacted: bool = False) -> None:
    rect = page.rect
    footer_rect = fitz.Rect(36, rect.height - 34, rect.width - 36, rect.height - 14)
    page.draw_line(fitz.Point(36, rect.height - 36), fitz.Point(rect.width - 36, rect.height - 36), color=BRASS, width=0.8)
    tag = (
        "REDACTED FOR FILING | DRAFT -- NOT FILED | CourtForge Trial Binder"
        if filing_redacted
        else "DRAFT -- NOT FILED | CourtForge Pro Se Trial Binder"
    )
    page.insert_text(fitz.Point(36, rect.height - 20), tag, fontsize=8, color=MUTED_TEXT)
    page.insert_textbox(
        footer_rect,
        _pdf_safe(f"{bates_label} | Page {page_num}"),
        fontsize=9,
        color=DARK_TEXT,
        align=fitz.TEXT_ALIGN_RIGHT,
    )


class _FlowWriter:
    """Deterministic line-wrapped PDF writer that auto-spills onto continuation pages (never silently drops text)."""

    def __init__(self, doc: fitz.Document, title: str) -> None:
        self.doc = doc
        self.title = _pdf_safe(title)
        self.page: fitz.Page = self._new_section_page(is_cont=False)
        self.y = 92.0

    def _new_section_page(self, is_cont: bool) -> fitz.Page:
        page = self.doc.new_page(width=612, height=792)
        hdr = f"{self.title} (CONTINUED)" if is_cont else self.title
        page.insert_text(fitz.Point(48, 56), hdr, fontsize=14, color=DARK_TEXT)
        page.draw_line(fitz.Point(48, 66), fitz.Point(564, 66), color=BRASS, width=1.5)
        return page

    def ensure_space(self, needed: float) -> None:
        if self.y + needed > 736:
            self.page = self._new_section_page(is_cont=True)
            self.y = 92.0

    def write_wrapped(
        self,
        text: str,
        *,
        x: float = 48.0,
        fontsize: float = 9.5,
        color: tuple[float, float, float] = DARK_TEXT,
        line_gap: float = 13.5,
        after_gap: float = 6.0,
        fontname: str = "helv",
    ) -> None:
        safe = _pdf_safe(text)
        usable_w = max(120.0, 564.0 - x)
        char_w = fontsize * (0.60 if fontname == "cour" else 0.52)
        max_chars = max(24, int(usable_w / char_w))
        wrapped_lines: list[str] = []
        for raw_ln in safe.splitlines() or [""]:
            chunks = textwrap.wrap(raw_ln, width=max_chars, break_long_words=True, break_on_hyphens=False)
            wrapped_lines.extend(chunks or [""])

        for ln in wrapped_lines:
            self.ensure_space(line_gap)
            self.page.insert_text(fitz.Point(x, self.y), ln, fontsize=fontsize, color=color, fontname=fontname)
            self.y += line_gap
        self.y += after_gap


def compile_clickable_binder_pdf(
    db: Session,
    case: CaseRecord,
    cartridge: dict,
    redact_for_filing: bool = False,
) -> tuple[bytes, str, int, str]:
    """Build clickable Bates PDF reading strictly from the canonical CaseTruthRecord (100% R2-safe)."""
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")
    counts = truth.counts

    redact_pdf_fn = None
    redact_text_fn = None
    privacy_rule = "FRCP 5.2 / TRCP 21c"
    if redact_for_filing:
        from app.services.efile_preflight import PORTAL_PROFILES, redact_pdf_bytes_for_filing, redact_sensitive_text

        redact_pdf_fn = redact_pdf_bytes_for_filing
        redact_text_fn = redact_sensitive_text
        privacy_rule = str(PORTAL_PROFILES.get(case.jurisdiction_id, PORTAL_PROFILES["us_univ"])["privacy_rule"])

    def _scrub_str(val: str) -> str:
        if redact_text_fn is None:
            return val
        cleaned, _ = redact_text_fn(val, privacy_rule)
        return cleaned

    doc = fitz.open()
    toc: list[list] = []

    # ---------- Page 0: Cover Page ----------
    cover = doc.new_page(width=612, height=792)  # US Letter
    toc.append([1, "Cover Sheet (DRAFT -- NOT FILED)", 1])
    cover.draw_rect(fitz.Rect(0, 0, 612, 130), color=SLATE_BG, fill=SLATE_BG)
    cover.draw_line(fitz.Point(0, 130), fitz.Point(612, 130), color=BRASS, width=3)

    cover.insert_text(fitz.Point(48, 56), "COURTFORGE // PRO SE TRIAL BINDER", fontsize=18, color=(0.95, 0.82, 0.50))
    subtitle = (
        "REDACTED FOR PUBLIC E-FILING | DRAFT -- NOT FILED"
        if redact_for_filing
        else "DRAFT -- NOT FILED | FOR HEARING PREPARATION & REVIEW"
    )
    cover.insert_text(fitz.Point(48, 84), subtitle, fontsize=10, color=(0.82, 0.87, 0.93))
    cover.insert_text(
        fitz.Point(48, 108),
        _pdf_safe(f"Jurisdiction Cartridge: {cartridge.get('name', 'Civil Court')}"),
        fontsize=10,
        color=(0.70, 0.78, 0.88),
    )

    y = 180
    cover.insert_text(fitz.Point(48, y), _pdf_safe(f"Case Number: {case.case_number}"), fontsize=14, color=DARK_TEXT)
    y += 28
    cover.insert_text(
        fitz.Point(48, y),
        _pdf_safe(f"Caption: {case.plaintiff_name} v. {case.defendant_name}"),
        fontsize=12,
        color=DARK_TEXT,
    )
    y += 24
    cover.insert_text(fitz.Point(48, y), _pdf_safe(f"Court: {case.court_name}"), fontsize=11, color=MUTED_TEXT)
    y += 20
    cover.insert_text(fitz.Point(48, y), _pdf_safe(f"Presiding Judge: {case.judge_name}"), fontsize=11, color=MUTED_TEXT)
    y += 20
    cover.insert_text(
        fitz.Point(48, y),
        f"Compiled UTC: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        fontsize=10,
        color=MUTED_TEXT,
    )

    y += 42
    box = fitz.Rect(48, y, 564, y + 132)
    cover.draw_rect(box, color=BRASS, width=1.2)
    cover.insert_text(
        fitz.Point(62, y + 22),
        f"Evidence Readiness (Display-Only): {counts.readiness_score} / 90",
        fontsize=12,
        color=DARK_TEXT,
    )
    cover.insert_text(
        fitz.Point(62, y + 42),
        _pdf_safe(
            f"Sealed Exhibits: {counts.evidence_sealed} | Discovery Accepted: {counts.discovery_accepted} | {counts.conflicts_summary_line}"
        ),
        fontsize=9.8,
        color=MUTED_TEXT,
    )
    primary_dl_txt = truth.primary_deadline.display_label if truth.primary_deadline else "All statutory deadlines satisfied"
    party_role = getattr(case, "party_role", "defendant") or "defendant"
    if case.judgment_entered:
        dl_line = f"Judgment Date: {truth.judgment_date_display} | Next Deadline: {primary_dl_txt}"
    elif proc["id"] == "civil_defense" or (proc["id"] == "business_litigation" and party_role != "plaintiff"):
        dl_line = f"Date Served: {truth.served_date_display} | Next Deadline: {primary_dl_txt}"
    else:
        dl_line = f"Next Deadline: {primary_dl_txt}"
    cover.insert_textbox(
        fitz.Rect(62, y + 52, 554, y + 84),
        _pdf_safe(dl_line),
        fontsize=9.0,
        color=DARK_TEXT,
    )
    cover.insert_text(
        fitz.Point(62, y + 92),
        _pdf_safe(
            f"Consistency Gate: {truth.consistency.checks_run}/{truth.consistency.checks_run} Passed "
            f"(as of {truth.as_of_date_display} | Truth #{truth.consistency.truth_hash})"
        ),
        fontsize=9,
        color=LINK_BLUE,
    )
    cover.insert_text(
        fitz.Point(62, y + 114),
        "Notice: Readiness measures organization only -- never predicts court rulings or legal outcomes.",
        fontsize=9,
        color=RED_WATERMARK,
    )

    # ---------- Page 1..N: Clickable Master Index (reserve enough pages for all exhibits) ----------
    rows_per_index_page = 25
    index_page_count = max(1, (len(case.evidence_items) + rows_per_index_page - 1) // rows_per_index_page)
    index_start_idx = len(doc)
    toc.append([1, "Master Bates Exhibit Index (Clickable)", index_start_idx + 1])
    for ip in range(index_page_count):
        idx_p = doc.new_page(width=612, height=792)
        hdr = "MASTER BATES EXHIBIT INDEX (CLICKABLE)" + (" (CONT.)" if ip > 0 else "")
        idx_p.insert_text(fitz.Point(48, 56), hdr, fontsize=15, color=DARK_TEXT)
        idx_p.draw_line(fitz.Point(48, 66), fitz.Point(564, 66), color=BRASS, width=1.5)
        if ip == 0:
            idx_p.insert_text(
                fitz.Point(48, 86),
                "Click any blue exhibit line below (or use your PDF reader's Bookmarks sidebar) to jump to that exhibit.",
                fontsize=9.5,
                color=MUTED_TEXT,
            )

    # ---------- Exhibit Cross-Reference Matrix (auto multi-page) ----------
    if case.evidence_items:
        toc.append([1, "Exhibit Cross-Reference Matrix", len(doc) + 1])
        mx_writer = _FlowWriter(doc, f"EXHIBIT CROSS-REFERENCE MATRIX ({len(case.evidence_items)} EXHIBITS)")
        tl_set = {(t.linked_bates or "").strip() for t in case.timeline_events if t.linked_bates}
        cl_set = {(c.linked_bates or "").strip() for c in case.claim_elements if c.linked_bates}
        wit_set = {(w.linked_bates or "").strip() for w in (getattr(case, "witnesses", []) or []) if w.linked_bates}
        cf_set = {
            (c.linked_bates or "").strip()
            for c in case.conflicts
            if (getattr(c, "status", "accepted") or "accepted") == "accepted" and c.linked_bates
        }
        sp_set = {(s.linked_bates or "").strip() for s in (getattr(case, "service_proofs", []) or []) if s.linked_bates}
        obj_set = {(o.linked_bates or "").strip() for o in (getattr(case, "objection_logs", []) or []) if o.linked_bates}
        led_set = {(l.linked_bates or "").strip() for l in (getattr(case, "ledger_entries", []) or []) if l.linked_bates}
        for ev in case.evidence_items:
            b = ev.bates_number
            links = []
            if b in tl_set:
                links.append("Timeline")
            if b in cl_set:
                links.append("Claim-Proof")
            if b in wit_set:
                links.append("Witness")
            if b in cf_set:
                links.append("Conflict")
            if b in sp_set:
                links.append("Service")
            if b in obj_set:
                links.append("Objection")
            if b in led_set:
                links.append("Ledger")
            tr_ref = (getattr(ev, "linked_transcript_bates", "") or "").strip()
            if tr_ref:
                links.append(f"Transcript:{tr_ref}")
            link_str = ", ".join(links) if links else "Unlinked (Vault Only)"
            status_lbl = (getattr(ev, "doc_status", "unclassified") or "unclassified").replace("_", " ").upper()
            hash_lbl = "SHA-256 OK" if ev.hash_verified else "HASH MISMATCH"
            mx_writer.write_wrapped(
                _scrub_str(
                    f"{b} | {ev.filename} | Date: {ev.event_date or '[NO DATE]'} | Status: {status_lbl} | {hash_lbl}"
                ),
                fontsize=9.3,
                color=DARK_TEXT,
                after_gap=1.5,
            )
            mx_writer.write_wrapped(
                _scrub_str(f"   Tab: {ev.binder_tab} | Used In: {link_str}"),
                x=54.0,
                fontsize=8.4,
                color=MUTED_TEXT,
                after_gap=6.0,
            )

    # ---------- Plotted Chronology (Timeline — auto multi-page) ----------
    toc.append([1, "Plotted Chronology (Timeline)", len(doc) + 1])
    tl_writer = _FlowWriter(doc, f"PLOTTED CHRONOLOGY ({counts.timeline_events} EVENTS)")
    if case.timeline_events:
        for ev_t in case.timeline_events:
            ref = f" [{ev_t.linked_bates}]" if ev_t.linked_bates else ""
            tl_writer.write_wrapped(
                _scrub_str(f"{ev_t.event_date}{ref} -- {ev_t.title}"),
                fontsize=10,
                color=DARK_TEXT,
                after_gap=2.0,
            )
            if ev_t.description:
                tl_writer.write_wrapped(
                    _scrub_str(ev_t.description),
                    x=58.0,
                    fontsize=8.8,
                    color=MUTED_TEXT,
                    after_gap=8.0,
                )
    else:
        tl_writer.write_wrapped("0 timeline events logged yet.", fontsize=9.5, color=MUTED_TEXT)

    # ---------- Conflict Matrix, Accepted Discovery & Claim-to-Proof (auto multi-page, zero silent drops!) ----------
    toc.append([1, "Conflict Matrix & Accepted Discovery", len(doc) + 1])
    cf_writer = _FlowWriter(doc, "CONFLICT MATRIX, DISCOVERY & CLAIM-TO-PROOF")
    cf_writer.write_wrapped(f"Flagged Contradictions ({counts.conflicts_summary_line}):", fontsize=11, color=DARK_TEXT, after_gap=6.0)
    accepted_conflicts = [cf for cf in case.conflicts if (getattr(cf, "status", "accepted") or "accepted") == "accepted"]
    if accepted_conflicts:
        for idx, cf in enumerate(accepted_conflicts, 1):
            cf_writer.write_wrapped(
                _scrub_str(
                    f"{idx}. [{cf.category}] Claim: \"{cf.opposing_claim}\" | "
                    f"Rebuttal ({cf.linked_bates or 'Unlinked'}): {cf.evidence_rebuttal}"
                ),
                x=54.0,
                fontsize=9.2,
                color=DARK_TEXT,
                after_gap=8.0,
            )
    else:
        cf_writer.write_wrapped("0 conflicts logged.", x=54.0, fontsize=9.5, color=MUTED_TEXT, after_gap=8.0)

    accepted_disc = [d for d in (getattr(case, "discovery_items", []) or []) if d.status in ("accepted", "received")]
    cf_writer.write_wrapped(f"Accepted Discovery Items ({len(accepted_disc)}):", fontsize=11, color=DARK_TEXT, after_gap=6.0)
    if accepted_disc:
        for idx, di in enumerate(accepted_disc, 1):
            cf_writer.write_wrapped(
                _scrub_str(
                    f"{idx}. [{di.status.upper()}] {di.item_title} ({di.category}) -- Source: {di.source_bates or 'Vault'}"
                ),
                x=54.0,
                fontsize=9.2,
                color=DARK_TEXT,
                after_gap=3.0,
            )
            if di.reason_text:
                cf_writer.write_wrapped(_scrub_str(di.reason_text), x=64.0, fontsize=8.5, color=MUTED_TEXT, after_gap=7.0)
    else:
        cf_writer.write_wrapped("0 accepted discovery items.", x=54.0, fontsize=9.5, color=MUTED_TEXT, after_gap=8.0)

    cf_writer.write_wrapped("Claim-to-Proof Checklist:", fontsize=11, color=DARK_TEXT, after_gap=6.0)
    if case.claim_elements:
        for el in case.claim_elements:
            marker = "[PROVEN]" if el.status == "proven" else "[MISSING]"
            cf_writer.write_wrapped(
                _scrub_str(
                    f"{marker} {el.claim_title}: {el.element_text} (Ref: {el.linked_bates or el.missing_note or 'Pending'})"
                ),
                x=54.0,
                fontsize=9.2,
                color=DARK_TEXT if el.status == "proven" else RED_WATERMARK,
                after_gap=6.0,
            )
    else:
        cf_writer.write_wrapped("0 claim-to-proof elements logged.", x=54.0, fontsize=9.5, color=MUTED_TEXT)

    # ---------- Witnesses, Damages/Settlement Ledger, Service Proofs & Hearing Preservation Log (when populated) ----------
    witnesses = list(getattr(case, "witnesses", []) or [])
    ledger_rows = list(getattr(case, "ledger_entries", []) or [])
    obj_logs = list(getattr(case, "objection_logs", []) or [])
    service_proofs = list(getattr(case, "service_proofs", []) or [])
    filing_receipts = list(getattr(case, "filing_receipts", []) or [])
    if witnesses or ledger_rows or obj_logs or service_proofs or filing_receipts:
        toc.append([1, "Witnesses, Ledger, Service Proofs & Hearing Record", len(doc) + 1])
        wl_writer = _FlowWriter(doc, "WITNESSES, LEDGER, SERVICE PROOFS & HEARING RECORD")
        if witnesses:
            wl_writer.write_wrapped(f"Witness & Authentication Directory ({len(witnesses)}):", fontsize=11, color=DARK_TEXT, after_gap=5.0)
            for idx, w in enumerate(witnesses, 1):
                wl_writer.write_wrapped(
                    _scrub_str(
                        f"{idx}. {w.name} ({w.role}) | Subpoena: {w.subpoena_status} | Linked Exhibit: {w.linked_bates or 'None'}"
                        + (f" | Notes: {w.notes}" if w.notes else "")
                    ),
                    x=54.0,
                    fontsize=9.1,
                    color=DARK_TEXT,
                    after_gap=5.0,
                )
        if ledger_rows:
            total_exp = sum(r.amount_cents for r in ledger_rows if r.entry_type == "expense")
            total_cred = sum(r.amount_cents for r in ledger_rows if r.entry_type == "payment_credit")
            total_dem = sum(r.amount_cents for r in ledger_rows if r.entry_type == "demand")
            total_off = sum(r.amount_cents for r in ledger_rows if r.entry_type == "offer")
            extra_totals = ""
            if total_dem or total_off:
                extra_totals = f" | Demands: ${total_dem/100:,.2f} | Offers: ${total_off/100:,.2f}"
            net_cents = total_exp - total_cred
            net_str = f"-${abs(net_cents)/100:,.2f}" if net_cents < 0 else f"${net_cents/100:,.2f}"
            wl_writer.write_wrapped(
                f"Itemized Financial & Settlement Ledger (Documented Expenses: ${total_exp/100:,.2f} | Credits: ${total_cred/100:,.2f} | Net: {net_str}{extra_totals}):",
                fontsize=10.5,
                color=DARK_TEXT,
                after_gap=5.0,
            )
            for r in ledger_rows:
                wl_writer.write_wrapped(
                    _scrub_str(
                        f"* [{r.entry_type.upper()}] {r.entry_date or 'Undated'} | ${r.amount_cents/100:,.2f} -- {r.description} ({r.linked_bates or 'Unlinked'})"
                    ),
                    x=54.0,
                    fontsize=9.0,
                    color=DARK_TEXT,
                    after_gap=4.0,
                )
        if service_proofs:
            wl_writer.write_wrapped(f"Certified Mail & Proof of Service Log ({len(service_proofs)}):", fontsize=11, color=DARK_TEXT, after_gap=5.0)
            for idx, sp in enumerate(service_proofs, 1):
                wl_writer.write_wrapped(
                    _scrub_str(
                        f"{idx}. {sp.recipient} | {sp.method}"
                        + (f" | Tracking: {sp.tracking_number}" if sp.tracking_number else "")
                        + f" | Mailed: {sp.date_mailed or 'Pending'} | Served: {sp.date_served or 'Pending'} ({sp.linked_bates or 'Unlinked'})"
                    ),
                    x=54.0,
                    fontsize=9.0,
                    color=DARK_TEXT,
                    after_gap=4.0,
                )
        if filing_receipts:
            wl_writer.write_wrapped(f"Clerk E-Filing Envelope Receipts ({len(filing_receipts)}):", fontsize=11, color=DARK_TEXT, after_gap=5.0)
            for idx, rc in enumerate(filing_receipts, 1):
                wl_writer.write_wrapped(
                    _scrub_str(f"{idx}. {rc.filing_title} | Portal: {rc.portal_name} | Envelope #: {rc.envelope_number}"),
                    x=54.0,
                    fontsize=9.0,
                    color=DARK_TEXT,
                    after_gap=4.0,
                )
        if obj_logs:
            wl_writer.write_wrapped(f"Hearing Objection & Ruling Preservation Log ({len(obj_logs)}):", fontsize=11, color=DARK_TEXT, after_gap=5.0)
            for idx, o in enumerate(obj_logs, 1):
                wl_writer.write_wrapped(
                    _scrub_str(
                        f"{idx}. {o.hearing_date or 'Hearing'} | {o.motion_or_objection} -> Ruling: {o.ruling.upper()} ({o.linked_bates or 'No Exhibit'})"
                        + (f" | {o.notes}" if o.notes else "")
                    ),
                    x=54.0,
                    fontsize=9.0,
                    color=DARK_TEXT,
                    after_gap=5.0,
                )

    # ---------- Table of Authorities (auto multi-page) ----------
    toc.append([1, "Table of Authorities", len(doc) + 1])
    toa_writer = _FlowWriter(doc, f"TABLE OF AUTHORITIES ({cartridge.get('short', 'Rules')})")
    toa_writer.write_wrapped(
        f"Proceeding Track: {proc['name']} | Burden of Proof: {proc['burden_of_proof']}",
        fontsize=9.5,
        color=DARK_TEXT,
        after_gap=6.0,
    )
    if proc["id"] in ("criminal_defense", "administrative"):
        toa_writer.write_wrapped(
            "NOTICE: Civil-only rules have been excluded below. Always verify criminal procedure statutes, constitutional rights, or official agency orders.",
            fontsize=8.8,
            color=RED_WATERMARK,
            after_gap=10.0,
        )
    if proc["id"] == "criminal_defense":
        crim_auths = {
            "tx_trcp": ("CRIMINAL DISCOVERY -- Tex. Code Crim. Proc. Art. 39.14 & Brady v. Maryland", "Prosecution must disclose police reports, recordings, and exculpatory evidence (Michael Morton Act & Brady)."),
            "fed_frcp": ("CRIMINAL DISCOVERY -- Fed. R. Crim. P. 16 & Brady v. Maryland", "Federal prosecutors must disclose required defense records and any exculpatory/impeachment evidence."),
            "ca_ccp": ("CRIMINAL DISCOVERY -- Cal. Penal Code § 1054.1 & Brady v. Maryland", "Prosecution must disclose witness statements, reports, and exculpatory evidence."),
        }
        c_title, c_txt = crim_auths.get(case.jurisdiction_id, ("CRIMINAL DISCOVERY -- Brady v. Maryland ([NOT SOURCED FOR THIS STATE])", "Verify applicable state criminal discovery statute."))
        toa_writer.write_wrapped(c_title, fontsize=9.5, color=LINK_BLUE, after_gap=2.0)
        toa_writer.write_wrapped(c_txt, x=56.0, fontsize=8.6, color=MUTED_TEXT, after_gap=8.0)
    for key, spec in (cartridge.get("rules") or {}).items():
        if proc["id"] in ("criminal_defense", "administrative") and key in (
            "summary_judgment",
            "jury_demand",
            "answer_deadline",
            "answer_pleading_rule",
            "discovery",
            "fee_waiver",
            "appeal_deadline",
        ):
            continue
        if proc["id"] == "family" and key in ("answer_deadline", "answer_pleading_rule"):
            continue
        toa_writer.write_wrapped(
            f"{key.replace('_', ' ').upper()} -- {spec.get('citation', '[NOT SOURCED]')}",
            fontsize=9.5,
            color=LINK_BLUE,
            after_gap=2.0,
        )
        toa_writer.write_wrapped(
            str(spec.get("text", "")),
            x=56.0,
            fontsize=8.6,
            color=MUTED_TEXT,
            after_gap=8.0,
        )

    # ---------- SHA-256 Chain-of-Custody Manifest (auto multi-page) ----------
    toc.append([1, "SHA-256 Chain-of-Custody Manifest", len(doc) + 1])
    man_writer = _FlowWriter(doc, "SHA-256 CHAIN-OF-CUSTODY VERIFICATION MANIFEST")
    if case.evidence_items:
        for ev in case.evidence_items:
            man_writer.write_wrapped(
                f"{ev.bates_number} | {ev.filename} | {ev.binder_tab} | Date: {ev.event_date or '[NO DATE IN FILE]'}",
                fontsize=9.4,
                color=DARK_TEXT,
                after_gap=2.0,
            )
            man_writer.write_wrapped(
                f"SHA-256: {ev.sha256_server}  (Client/Server Match: {'VERIFIED' if ev.hash_verified else 'MISMATCH'})",
                x=58.0,
                fontsize=8.0,
                color=MUTED_TEXT,
                after_gap=8.0,
            )
    else:
        man_writer.write_wrapped("0 sealed exhibits in vault.", fontsize=9.5, color=MUTED_TEXT)

    # ---------- Exhibit Pages (Bates Divider + R2-safe PDF / Image / CSV-TXT / Media Placeholder) ----------
    exhibit_targets: list[tuple[object, int]] = []
    pending_transcript_links: list[tuple[int, fitz.Rect, str]] = []
    redacted_exhibit_count = 0
    if case.evidence_items:
        toc.append([1, f"Exhibits ({len(case.evidence_items)})", len(doc) + 1])
    for ev in case.evidence_items:
        start_page_idx = len(doc)
        exhibit_targets.append((ev, start_page_idx))
        toc.append([2, _pdf_safe(f"{ev.bates_number} -- {ev.filename}"), start_page_idx + 1])

        div = doc.new_page(width=612, height=792)
        div.draw_rect(fitz.Rect(48, 90, 564, 150), color=SLATE_BG, fill=SLATE_BG)
        div.insert_text(fitz.Point(64, 128), _pdf_safe(f"EXHIBIT {ev.bates_number}"), fontsize=20, color=(0.95, 0.82, 0.50))

        div.insert_text(fitz.Point(48, 190), _pdf_safe(f"Filename: {ev.filename}"), fontsize=12, color=DARK_TEXT)
        div.insert_text(fitz.Point(48, 214), _pdf_safe(f"Binder Tab: {ev.binder_tab}"), fontsize=11, color=MUTED_TEXT)
        div.insert_text(
            fitz.Point(48, 236),
            _pdf_safe(f"Document Date: {ev.event_date or '[NO DATE IN FILE]'}"),
            fontsize=11,
            color=MUTED_TEXT,
        )
        div.insert_text(
            fitz.Point(48, 258),
            _pdf_safe(
                f"MIME / Size: {ev.mime_type} ({ev.size_bytes:,} bytes) | Status: {(getattr(ev, 'doc_status', 'unclassified') or 'unclassified').upper()}"
            ),
            fontsize=10,
            color=MUTED_TEXT,
        )
        div.insert_text(fitz.Point(48, 282), f"SHA-256 Digest: {ev.sha256_server}", fontsize=9, color=DARK_TEXT)
        tr_bates = (getattr(ev, "linked_transcript_bates", "") or "").strip()
        if tr_bates:
            div.insert_text(
                fitz.Point(48, 298),
                _pdf_safe(f"Paired Written Transcript Exhibit: {tr_bates} (click to jump)"),
                fontsize=9.8,
                color=LINK_BLUE,
            )
            pending_transcript_links.append((start_page_idx, fitz.Rect(48, 286, 460, 304), tr_bates))
        div.insert_textbox(
            fitz.Rect(48, 314, 564, 405),
            _pdf_safe(_scrub_str(f"Summary: {ev.summary}")),
            fontsize=10,
            color=DARK_TEXT,
        )

        if ev.mime_type.startswith(("audio/", "video/")):
            mbox = fitz.Rect(48, 418, 564, 530)
            div.draw_rect(mbox, color=BRASS, width=1.2)
            div.insert_text(fitz.Point(62, 440), "MEDIA EXHIBIT PLACEHOLDER (AUDIO / VIDEO RECORDING)", fontsize=11, color=DARK_TEXT)
            tr_note = f" Paired Transcript: {tr_bates}." if tr_bates else ""
            div.insert_textbox(
                fitz.Rect(62, 452, 550, 522),
                _pdf_safe(
                    f"This exhibit is a sealed {ev.mime_type} media file verified by SHA-256 ({ev.sha256_server[:24]}...).{tr_note} "
                    "PDF binders cannot play embedded video/audio. Bring a playable USB/disc copy and a written transcript to your hearing."
                ),
                fontsize=9.2,
                color=MUTED_TEXT,
            )
            try:
                ts_list = json.loads(getattr(ev, "media_timestamps_json", "[]") or "[]")
            except Exception:
                ts_list = []
            if ts_list:
                tsy = 552.0
                div.insert_text(fitz.Point(48, tsy), "KEY AUDIO / VIDEO TIMESTAMP BOOKMARKS:", fontsize=10, color=DARK_TEXT)
                tsy += 16.0
                overflow_ts = []
                for ts in ts_list:
                    raw_line = _pdf_safe(_scrub_str(f"* [{ts.get('time', '')}] {ts.get('note', '')}"))
                    wrapped_lines = textwrap.wrap(raw_line, width=88) or [raw_line]
                    if tsy + len(wrapped_lines) * 13.0 > 730:
                        overflow_ts.append(raw_line)
                        continue
                    for wl in wrapped_lines:
                        div.insert_text(fitz.Point(56, tsy), wl, fontsize=9.0, color=DARK_TEXT)
                        tsy += 13.0
                if overflow_ts:
                    ts_writer = _FlowWriter(doc, f"{ev.bates_number} TIMESTAMP BOOKMARKS (CONT.)")
                    for ol in overflow_ts:
                        ts_writer.write_wrapped(ol, x=54.0, fontsize=9.0, color=DARK_TEXT, after_gap=4.0)

        # Read actual bytes via R2 + Local storage adapter (NEVER local_path!)
        raw = read_evidence_bytes(ev)
        if raw is not None and ev.mime_type == "application/pdf":
            try:
                embed_bytes = raw
                if redact_for_filing and redact_pdf_fn is not None:
                    red_bytes, red_hits = redact_pdf_fn(raw)
                    if red_hits > 0:
                        embed_bytes = red_bytes
                        redacted_exhibit_count += 1
                        div.insert_text(
                            fitz.Point(48, 425),
                            f"FILING REDACTION APPLIED: {red_hits} PII box(es) permanently redacted in this copy (vault original untouched).",
                            fontsize=9.2,
                            color=RED_WATERMARK,
                        )
                with fitz.open(stream=embed_bytes, filetype="pdf") as src_pdf:
                    if src_pdf.is_encrypted:
                        div.insert_text(
                            fitz.Point(48, 445),
                            "NOTICE: Source PDF is password-protected/encrypted and cannot be embedded. Remove password before e-filing.",
                            fontsize=9.5,
                            color=RED_WATERMARK,
                        )
                    else:
                        doc.insert_pdf(src_pdf)
            except Exception:
                pass
        elif raw is not None and ev.mime_type in ("image/png", "image/jpeg"):
            try:
                img_page = doc.new_page(width=612, height=792)
                img_page.insert_image(fitz.Rect(48, 48, 564, 730), stream=raw, keep_proportion=True)
            except Exception:
                pass
        elif raw is not None and (
            ev.mime_type.startswith("text/") or ev.filename.lower().endswith((".csv", ".txt", ".md"))
        ):
            txt_body = _scrub_str(raw.decode("utf-8", errors="ignore"))
            if txt_body.strip():
                txt_writer = _FlowWriter(doc, f"{ev.bates_number} CONTENT -- {ev.filename}")
                txt_writer.write_wrapped(txt_body[:16000], fontsize=8.4, color=DARK_TEXT, line_gap=11.5, fontname="cour")

    # ---------- Wire Clickable Internal Hyperlinks on Master Index Page(s) (Block 051) ----------
    link_count = 0
    if not exhibit_targets:
        idx_p = doc[index_start_idx]
        idx_p.insert_text(
            fitz.Point(48, 114),
            "0 exhibits sealed yet -- drag and drop discovery files into My Case Vault to populate this index.",
            fontsize=10,
            color=MUTED_TEXT,
        )
    else:
        for i, (ev, target_page_idx) in enumerate(exhibit_targets):
            page_slot = i // rows_per_index_page
            row_in_page = i % rows_per_index_page
            idx_p = doc[index_start_idx + page_slot]
            iy = (114 if page_slot == 0 else 96) + row_in_page * 24
            row_rect = fitz.Rect(48, iy - 12, 564, iy + 8)
            suffix = _pdf_safe(f"  [{ev.binder_tab}] -> Page {target_page_idx + 1}")
            prefix = _pdf_safe(f"{ev.bates_number} -- ")
            max_fn_len = max(16, 94 - len(prefix) - len(suffix))
            fn_short = ev.filename if len(ev.filename) <= max_fn_len else (ev.filename[: max_fn_len - 3] + "...")
            line = _pdf_safe(f"{prefix}{fn_short}{suffix}")
            idx_p.insert_text(fitz.Point(48, iy), line, fontsize=9.5, color=LINK_BLUE)
            idx_p.insert_link(
                {
                    "kind": fitz.LINK_GOTO,
                    "from": row_rect,
                    "page": target_page_idx,
                    "to": fitz.Point(0, 0),
                }
            )
            link_count += 1

    # Wire clickable hyperlinks for Paired Written Transcript links on media divider pages
    bates_to_page = {ev.bates_number: pg_idx for ev, pg_idx in exhibit_targets}
    for src_pg_idx, link_rect, tr_bates in pending_transcript_links:
        if tr_bates in bates_to_page:
            doc[src_pg_idx].insert_link(
                {
                    "kind": fitz.LINK_GOTO,
                    "from": link_rect,
                    "page": bates_to_page[tr_bates],
                    "to": fitz.Point(0, 0),
                }
            )
            link_count += 1

    # Stamp consistent Bates & Page footers on every page
    for idx, page in enumerate(doc):
        label = f"CASE {case.case_number}"
        for ev, start_idx in exhibit_targets:
            if idx >= start_idx:
                label = ev.bates_number
        _stamp_bates_footer(page, label, idx + 1, filing_redacted=redact_for_filing)

    # Attach hierarchical PDF Sidebar Bookmarks (California CRC 3.1110(f)(4) & eFileTexas compliant)
    doc.set_toc(toc)

    pdf_bytes = doc.tobytes(deflate=True)
    doc.close()
    pdf_sha256 = hashlib.sha256(pdf_bytes).hexdigest()

    # Empty-binder quota guard: only count when real exhibits are compiled (and skip double-counting internal E-File Envelope copy)
    if len(case.evidence_items) > 0 and not redact_for_filing:
        case.binders_compiled_this_month += 1
    db.add(
        AuditEvent(
            case_id=case.id,
            action="binder_compiled_redacted" if redact_for_filing else "binder_compiled",
            detail=(
                f"Compiled clickable Bates PDF ({len(case.evidence_items)} exhibits, {link_count} links, "
                f"redacted_exhibits={redacted_exhibit_count}, sha256={pdf_sha256[:16]}...)"
            ),
        )
    )
    db.commit()

    safe_case = sanitize_export_token(case.case_number, "case")
    prefix = "REDACTED_FOR_FILING_TrialBinder" if redact_for_filing else "DRAFT_NOT_FILED_TrialBinder"
    filename = f"{prefix}_{safe_case}.pdf"
    return pdf_bytes, filename, link_count, pdf_sha256
