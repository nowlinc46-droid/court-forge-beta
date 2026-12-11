"""Pure-Python RFC 5322 (.eml) Email Parser & Attachment Extractor (Zero External Dependencies).

Deterministically extracts:
- Verified headers (From, To, Subject, Date normalized to YYYY-MM-DD)
- Clean plain-text body (stripping HTML safely when an email is HTML-only)
- All individual file attachments ready to be sealed as separate SHA-256 exhibits
"""
from __future__ import annotations

from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime
import html
import re
from typing import Any


TAG_RE = re.compile(r"<[^>]+>")
SCRIPT_STYLE_RE = re.compile(r"(?is)<(script|style)[^>]*>.*?</\1>")


def _strip_html(raw_html: str) -> str:
    cleaned = SCRIPT_STYLE_RE.sub(" ", raw_html or "")
    cleaned = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>|</li>", "\n", cleaned)
    cleaned = TAG_RE.sub(" ", cleaned)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"[ \t]+", " ", cleaned)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def parse_eml_bytes(raw_eml: bytes) -> dict[str, Any]:
    """Parse raw .eml bytes into headers, clean readable text, and list of attachments."""
    msg = BytesParser(policy=policy.default).parsebytes(raw_eml)
    from_hdr = str(msg.get("From") or "").strip()
    to_hdr = str(msg.get("To") or "").strip()
    subject_hdr = str(msg.get("Subject") or "").strip()
    raw_date = str(msg.get("Date") or "").strip()

    date_iso = ""
    if raw_date:
        try:
            dt = parsedate_to_datetime(raw_date)
            if dt is not None:
                date_iso = dt.date().isoformat()
        except Exception:
            date_iso = ""

    plain_parts: list[str] = []
    html_parts: list[str] = []
    attachments: list[dict[str, Any]] = []

    if msg.is_multipart():
        for part in msg.walk():
            if part.is_multipart():
                continue
            disp = (part.get_content_disposition() or "").lower()
            fname = part.get_filename()
            ctype = (part.get_content_type() or "application/octet-stream").lower()
            is_attachment = (disp == "attachment") or bool(fname) or (
                disp == "inline" and not ctype.startswith("text/")
            )
            if is_attachment:
                payload = part.get_payload(decode=True)
                if payload is None:
                    continue
                att_name = (fname or "").strip()
                if not att_name:
                    ext = ctype.split("/")[-1].split(";")[0].strip() or "bin"
                    ext = re.sub(r"[^a-z0-9]", "", ext)[:8] or "bin"
                    att_name = f"email_attachment_{len(attachments) + 1}.{ext}"
                attachments.append({
                    "filename": att_name,
                    "content_type": ctype,
                    "payload": payload,
                })
            elif ctype == "text/plain":
                try:
                    plain_parts.append(part.get_content())
                except Exception:
                    raw_p = part.get_payload(decode=True) or b""
                    plain_parts.append(raw_p.decode("utf-8", errors="ignore"))
            elif ctype == "text/html":
                try:
                    html_parts.append(part.get_content())
                except Exception:
                    raw_h = part.get_payload(decode=True) or b""
                    html_parts.append(raw_h.decode("utf-8", errors="ignore"))
    else:
        ctype = (msg.get_content_type() or "text/plain").lower()
        try:
            body_val = msg.get_content()
        except Exception:
            body_val = (msg.get_payload(decode=True) or b"").decode("utf-8", errors="ignore")
        if isinstance(body_val, bytes):
            body_val = body_val.decode("utf-8", errors="ignore")
        if ctype == "text/html":
            html_parts.append(str(body_val))
        else:
            plain_parts.append(str(body_val))

    body_text = "\n\n".join(p.strip() for p in plain_parts if p and p.strip())
    if not body_text and html_parts:
        body_text = _strip_html("\n\n".join(html_parts))

    header_block_lines = []
    if subject_hdr:
        header_block_lines.append(f"Subject: {subject_hdr}")
    if from_hdr:
        header_block_lines.append(f"From: {from_hdr}")
    if to_hdr:
        header_block_lines.append(f"To: {to_hdr}")
    if date_iso:
        header_block_lines.append(f"Date: {date_iso}")
    elif raw_date:
        header_block_lines.append(f"Date: {raw_date}")
    if attachments:
        header_block_lines.append(f"Attachments ({len(attachments)}): " + ", ".join(a["filename"] for a in attachments))

    readable_text = "\n".join(header_block_lines) + ("\n\n" + body_text if body_text else "")

    return {
        "from": from_hdr,
        "to": to_hdr,
        "subject": subject_hdr,
        "raw_date": raw_date,
        "date_iso": date_iso,
        "body_text": body_text,
        "readable_text": readable_text.strip(),
        "attachments": attachments,
    }
