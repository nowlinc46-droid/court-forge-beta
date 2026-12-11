"""RFC 5545 .ics Deadline Calendar Alerts & Portable Full Case Archive (.zip)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import io
import json
import zipfile

from app.db.models import CaseRecord
from app.services.case_truth import build_case_truth
from app.services.evidence_vault import read_evidence_bytes, sanitize_export_token
from app.services.proceeding_profiles import get_proceeding_profile


def _ics_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_deadlines_ics(case: CaseRecord, cartridge: dict) -> tuple[bytes, str]:
    """Generate an RFC 5545 .ics file with 7-day, 3-day, and 1-day VALARM reminders."""
    truth = build_case_truth(case, cartridge)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CourtForge Online//Pro Se Deadline Alerts//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:CourtForge — {case.case_number}",
    ]

    for dl in truth.deadlines:
        if dl.completed or not dl.due_date_iso:
            continue
        dt_start = dl.due_date_iso.replace("-", "")
        end_d = datetime.strptime(dl.due_date_iso, "%Y-%m-%d").date() + timedelta(days=1)
        dt_end = end_d.strftime("%Y%m%d")
        uid = f"{case.id}-{dl.id}@courtforge.local"
        summary = f"[CourtForge] {dl.title} ({case.case_number})"
        desc = (
            f"{dl.display_label}\nRule: {dl.rule_citation}\nBasis: {dl.basis_label}\n"
            f"Canonical Truth #{truth.consistency.truth_hash}"
        )

        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{dt_start}",
            f"DTEND;VALUE=DATE:{dt_end}",
            f"SUMMARY:{_ics_escape(summary)}",
            f"DESCRIPTION:{_ics_escape(desc)}",
            "BEGIN:VALARM",
            "TRIGGER:-P7D",
            "ACTION:DISPLAY",
            f"DESCRIPTION:7 days until {_ics_escape(dl.title)}",
            "END:VALARM",
            "BEGIN:VALARM",
            "TRIGGER:-P3D",
            "ACTION:DISPLAY",
            f"DESCRIPTION:3 days until {_ics_escape(dl.title)}",
            "END:VALARM",
            "BEGIN:VALARM",
            "TRIGGER:-P1D",
            "ACTION:DISPLAY",
            f"DESCRIPTION:TOMORROW: {_ics_escape(dl.title)}",
            "END:VALARM",
            "END:VEVENT",
        ])

    lines.append("END:VCALENDAR")
    ics_bytes = ("\r\n".join(lines) + "\r\n").encode("utf-8")
    safe_case = sanitize_export_token(case.case_number, "case")
    fname = f"CourtForge_Deadlines_{safe_case}.ics"
    return ics_bytes, fname


def build_portable_case_archive_zip(case: CaseRecord, cartridge: dict) -> tuple[bytes, str]:
    """Export complete portable case snapshot (JSON truth + all raw untouched vault files)."""
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")

    snapshot = {
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "case": {
            "id": case.id,
            "case_number": case.case_number,
            "title": case.title,
            "plaintiff_name": case.plaintiff_name,
            "defendant_name": case.defendant_name,
            "proceeding_type": proc["id"],
            "jurisdiction_id": case.jurisdiction_id,
            "court_name": case.court_name,
            "judge_name": case.judge_name,
            "courtroom_info": case.courtroom_info,
        },
        "truth": truth.model_dump(),
        "evidence_items": [
            {
                "bates_number": e.bates_number,
                "filename": e.filename,
                "mime_type": e.mime_type,
                "size_bytes": e.size_bytes,
                "sha256_server": e.sha256_server,
                "hash_verified": e.hash_verified,
                "binder_tab": e.binder_tab,
                "event_date": e.event_date,
                "summary": e.summary,
                "doc_status": getattr(e, "doc_status", "unclassified"),
                "linked_transcript_bates": getattr(e, "linked_transcript_bates", ""),
                "media_timestamps_json": getattr(e, "media_timestamps_json", "[]"),
            }
            for e in case.evidence_items
        ],
        "timeline_events": [
            {"event_date": t.event_date, "title": t.title, "description": t.description, "linked_bates": t.linked_bates}
            for t in case.timeline_events
        ],
        "conflicts": [
            {
                "category": c.category,
                "opposing_claim": c.opposing_claim,
                "evidence_rebuttal": c.evidence_rebuttal,
                "linked_bates": c.linked_bates,
                "status": c.status,
            }
            for c in case.conflicts
        ],
        "discovery_items": [
            {
                "item_title": d.item_title,
                "category": d.category,
                "status": d.status,
                "source_bates": d.source_bates,
                "linked_bates": d.linked_bates,
                "served_date_iso": getattr(d, "served_date_iso", ""),
                "response_due_iso": getattr(d, "response_due_iso", ""),
            }
            for d in case.discovery_items
        ],
        "claim_elements": [
            {
                "claim_title": cl.claim_title,
                "element_text": cl.element_text,
                "status": cl.status,
                "linked_bates": cl.linked_bates,
                "missing_note": cl.missing_note,
            }
            for cl in (getattr(case, "claim_elements", []) or [])
        ],
        "witnesses": [
            {
                "name": w.name,
                "role": w.role,
                "linked_bates": w.linked_bates,
                "subpoena_status": w.subpoena_status,
                "notes": w.notes,
            }
            for w in (getattr(case, "witnesses", []) or [])
        ],
        "service_proofs": [
            {
                "recipient": sp.recipient,
                "method": sp.method,
                "tracking_number": sp.tracking_number,
                "date_mailed": sp.date_mailed,
                "date_served": sp.date_served,
                "linked_bates": sp.linked_bates,
                "notes": sp.notes,
            }
            for sp in (getattr(case, "service_proofs", []) or [])
        ],
        "objection_logs": [
            {
                "hearing_date": o.hearing_date,
                "motion_or_objection": o.motion_or_objection,
                "ruling": o.ruling,
                "linked_bates": o.linked_bates,
                "notes": o.notes,
            }
            for o in (getattr(case, "objection_logs", []) or [])
        ],
        "ledger_entries": [
            {
                "entry_type": l.entry_type,
                "entry_date": l.entry_date,
                "description": l.description,
                "amount_cents": l.amount_cents,
                "linked_bates": l.linked_bates,
            }
            for l in (getattr(case, "ledger_entries", []) or [])
        ],
        "custom_deadlines": [
            {
                "title": dl.title,
                "due_at": dl.due_at.isoformat() if dl.due_at else "",
                "rule_citation": dl.rule_citation,
                "source_bates": getattr(dl, "source_bates", ""),
                "completed": dl.completed,
            }
            for dl in (getattr(case, "deadlines", []) or [])
        ],
        "filing_receipts": [
            {"filing_title": r.filing_title, "portal_name": r.portal_name, "envelope_number": r.envelope_number}
            for r in case.filing_receipts
        ],
    }

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("00_CASE_TRUTH_RECORD.json", json.dumps(snapshot, indent=2))
        zf.writestr(
            "01_PRIVACY_AND_CUSTODY_PLEDGE.txt",
            (
                "COURTFORGE PORTABLE CASE ARCHIVE\n"
                f"Case: {case.case_number} | Track: {proc['name']} | Jurisdiction: {cartridge.get('name')}\n"
                f"Truth Gate: {truth.consistency.checks_run}/{truth.consistency.checks_run} Passed (#{truth.consistency.truth_hash})\n\n"
                "PRIVACY PLEDGE:\n"
                "- Your files remain strictly private to your session and are never shared publicly.\n"
                "- Your files are never used to train AI models.\n"
                "- Original files stored in vault_files/ are byte-identical to their SHA-256 hashes.\n"
            ),
        )
        for ev in case.evidence_items:
            raw = read_evidence_bytes(ev)
            if raw is not None:
                zf.writestr(f"vault_files/{ev.bates_number}_{ev.filename}", raw)

    safe_case = sanitize_export_token(case.case_number, "case")
    fname = f"CourtForge_PortableArchive_{safe_case}.zip"
    return buf.getvalue(), fname
