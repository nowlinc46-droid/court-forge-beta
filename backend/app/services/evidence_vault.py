"""Evidence Vault: 8KB header sniffing, 9-tab auto-routing, SHA-256 verification, Bates stamping.

Adapted cleanly for Linux/Windows cloud deployment (local vault in dev; R2-compatible key layout).
"""
from __future__ import annotations

import hashlib
from pathlib import Path
import re
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.db.models import AuditEvent, CaseRecord, EvidenceItem
from app.services.storage_adapter import get_vault_storage


SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def sanitize_filename(name: str) -> str:
    base = Path(name or "upload.bin").name
    cleaned = SAFE_NAME_RE.sub("_", base).strip("._")
    return cleaned[:180] or "upload.bin"


def sanitize_export_token(value: str, fallback: str = "case") -> str:
    """Make any case number / token 100% safe for Windows, macOS, Linux, and ZIP entry filenames (no colons/slashes)."""
    cleaned = SAFE_NAME_RE.sub("_", (value or "").strip()).strip("._")
    return cleaned[:80] or fallback


def sniff_and_route_tab(filename: str, head_bytes: bytes) -> tuple[str, str]:
    """8KB header sniff + keyword 9-tab Trial Binder routing (Blocks 067 / 074 / 173)."""
    lower = filename.lower()
    head = head_bytes[:8192]

    # Magic-byte sniffing for MIME accuracy (Documents + Images + Audio/Video Media)
    if head.startswith(b"%PDF-"):
        mime = "application/pdf"
    elif head.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "image/png"
    elif head.startswith(b"\xff\xd8\xff"):
        mime = "image/jpeg"
    elif head.startswith(b"PK\x03\x04") and lower.endswith(".docx"):
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif head.startswith(b"ID3") or head.startswith(b"\xff\xfb") or lower.endswith(".mp3"):
        mime = "audio/mpeg"
    elif head.startswith(b"RIFF") and b"WAVE" in head[:16] or lower.endswith(".wav"):
        mime = "audio/wav"
    elif lower.endswith(".m4a"):
        mime = "audio/mp4"
    elif lower.endswith(".ogg"):
        mime = "audio/ogg"
    elif (len(head) >= 12 and head[4:8] == b"ftyp") or lower.endswith((".mp4", ".mov")):
        mime = "video/mp4"
    elif lower.endswith(".webm"):
        mime = "video/webm"
    elif lower.endswith(".eml"):
        mime = "message/rfc822"
    elif lower.endswith((".txt", ".md", ".csv")):
        mime = "text/plain"
    else:
        mime = "application/octet-stream"

    # 9-Tab Trial Binder Auto-Routing
    if mime.startswith(("audio/", "video/")):
        tab = "Tab 4 · Exhibits Vault (Media)"
    elif mime == "message/rfc822" or lower.endswith(".eml"):
        tab = "Tab 6 · Correspondence"
    elif any(k in lower for k in ("petition", "complaint", "answer", "summons", "pleading", "lease", "contract")):
        tab = "Tab 1 · Pleadings & Contracts"
    elif any(k in lower for k in ("timeline", "chronology", "calendar", "log")):
        tab = "Tab 2 · Timeline Matrix"
    elif any(k in lower for k in ("receipt", "ledger", "invoice", "bank", "payment", "photo", "img", "evidence", "transcript", "bodycam", "dashcam", "police", "arrest", "incident", "report")) or mime.startswith("image/"):
        tab = "Tab 4 · Exhibits Vault"
    elif any(k in lower for k in ("statute", "rule", "code", "opinion", "case_law", "authority")):
        tab = "Tab 5 · Legal Authority"
    elif any(k in lower for k in ("notice", "letter", "email", "text", "sms", "certified", "mail")):
        tab = "Tab 6 · Correspondence"
    elif any(k in lower for k in ("motion", "discovery", "interrogator", "request", "subpoena")):
        tab = "Tab 7 · Discovery & Motions"
    elif any(k in lower for k in ("service", "return_of_service", "certificate", "tracking", "usps")):
        tab = "Tab 8 · Service Tracking"
    elif any(k in lower for k in ("order", "judgment", "appeal", "archive")):
        tab = "Tab 9 · Archive & Appeal"
    else:
        tab = "Tab 3 · Evidence Index"

    return mime, tab


def next_bates_sequence(db: Session, case_id: str) -> tuple[int, str]:
    max_seq = db.scalar(
        select(func.coalesce(func.max(EvidenceItem.bates_seq), 0)).where(EvidenceItem.case_id == case_id)
    )
    seq = int(max_seq or 0) + 1
    return seq, f"EX-{seq:03d}"


class DuplicateEvidenceError(ValueError):
    def __init__(self, existing_bates: str, existing_filename: str, sha256: str) -> None:
        self.existing_bates = existing_bates
        self.existing_filename = existing_filename
        self.sha256 = sha256
        super().__init__(
            f"Exact duplicate file already sealed as {existing_bates} ({existing_filename})."
        )


class InvalidEvidenceFileError(ValueError):
    """Raised when an uploaded PDF fails readability validation before DB commit."""


def store_evidence_file(
    db: Session,
    case: CaseRecord,
    filename: str,
    payload: bytes,
    sha256_client: str | None = None,
    event_date: str = "",
    summary: str = "",
    allow_duplicate: bool = False,
) -> EvidenceItem:
    if len(payload) > settings.max_upload_bytes:
        raise ValueError(f"File exceeds maximum allowed size ({settings.max_upload_bytes} bytes).")

    safe_name = sanitize_filename(filename)
    sha256_server = hashlib.sha256(payload).hexdigest()

    if not allow_duplicate:
        existing = db.scalar(
            select(EvidenceItem).where(
                EvidenceItem.case_id == case.id,
                EvidenceItem.sha256_server == sha256_server,
            )
        )
        if existing:
            raise DuplicateEvidenceError(existing.bates_number, existing.filename, sha256_server)

    normalized_client = sha256_client.strip().lower() if sha256_client else None
    hash_verified = True if not normalized_client else (normalized_client == sha256_server)

    mime, tab = sniff_and_route_tab(safe_name, payload[:8192])
    if mime == "application/pdf":
        import fitz

        try:
            probe = fitz.open(stream=payload, filetype="pdf")
            probe.close()
        except Exception as exc:
            raise InvalidEvidenceFileError(
                "This PDF file looks damaged or unreadable. Please re-export or re-scan it as a normal PDF and upload it again."
            ) from exc
    seq, bates = next_bates_sequence(db, case.id)

    # Persist bytes via pluggable storage adapter (Local disk in dev; Cloudflare R2 in prod)
    storage_key = f"cases/{case.id}/{bates}_{sha256_server[:12]}_{safe_name}"
    get_vault_storage().put_bytes(storage_key, payload, content_type=mime)

    item = EvidenceItem(
        case_id=case.id,
        bates_seq=seq,
        bates_number=bates,
        filename=safe_name,
        mime_type=mime,
        size_bytes=len(payload),
        sha256_server=sha256_server,
        sha256_client=normalized_client,
        hash_verified=hash_verified,
        binder_tab=tab,
        event_date=event_date or "",
        summary=summary or f"Auto-routed to {tab} ({len(payload):,} bytes).",
        storage_key=storage_key,
    )
    db.add(item)
    db.add(
        AuditEvent(
            case_id=case.id,
            action="evidence_sealed",
            detail=f"{bates} | {safe_name} | sha256={sha256_server[:16]}... | verified={hash_verified}",
        )
    )
    db.commit()
    db.refresh(item)
    return item


def store_media_hash_receipt(
    db: Session,
    case: CaseRecord,
    filename: str,
    mime_type: str,
    size_bytes: int,
    sha256_client: str,
    event_date: str = "",
) -> EvidenceItem:
    """Zero-storage chain-of-custody sealing for large local video/audio files (>25 MB)."""
    safe_name = sanitize_filename(filename)
    sha = sha256_client.strip().lower()
    if len(sha) != 64:
        raise ValueError("Valid 64-char SHA-256 hex digest required for media receipt.")

    existing = db.scalar(
        select(EvidenceItem).where(
            EvidenceItem.case_id == case.id,
            EvidenceItem.sha256_server == sha,
        )
    )
    if existing:
        raise DuplicateEvidenceError(existing.bates_number, existing.filename, sha)

    seq, bates = next_bates_sequence(db, case.id)
    item = EvidenceItem(
        case_id=case.id,
        bates_seq=seq,
        bates_number=bates,
        filename=safe_name,
        mime_type=mime_type or "video/mp4",
        size_bytes=max(0, int(size_bytes)),
        sha256_server=sha,
        sha256_client=sha,
        hash_verified=True,
        binder_tab="Tab 4 · Exhibits Vault (Media)",
        event_date=event_date or "",
        summary=f"Large Media Exhibit hashed locally ({size_bytes / (1024 * 1024):.1f} MB) — original kept on your device.",
        storage_key="",
    )
    db.add(item)
    db.add(
        AuditEvent(
            case_id=case.id,
            action="media_hash_sealed",
            detail=f"{bates} | {safe_name} | local-only SHA-256={sha[:16]}...",
        )
    )
    db.commit()
    db.refresh(item)
    return item


def resolve_evidence_path(item: EvidenceItem) -> Path | None:
    if not item.storage_key:
        return None
    return get_vault_storage().local_path(item.storage_key)


def read_evidence_bytes(item: EvidenceItem) -> bytes | None:
    if not item.storage_key:
        return None
    return get_vault_storage().get_bytes(item.storage_key)
