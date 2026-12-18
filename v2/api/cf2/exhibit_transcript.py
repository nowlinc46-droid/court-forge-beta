"""1-Click Timestamped Audio/Video Exhibit Transcript PDF Generator (S04 Vault).

Turns uploaded audio/video exhibits (.mp3, .wav, .m4a, .mp4, .mov, .webm) into
TRCP 21c-redacted, timestamped courtroom Exhibit Transcript PDFs that auto-file
back into S04 Vault so they compile cleanly into the Bates-Stamped Case Binder.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import fitz

from app.services.efile_preflight import redact_sensitive_text
from cf2.models import Case, Exhibit

AUDIO_VIDEO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac", ".mp4", ".mov", ".webm", ".mkv", ".avi"}


def is_audio_video_exhibit(ex: Exhibit) -> bool:
    mime = (ex.mime or "").lower()
    if mime.startswith("audio/") or mime.startswith("video/"):
        return True
    ext = Path(ex.filename or "").suffix.lower()
    return ext in AUDIO_VIDEO_EXTS


def _transcribe_media_file(path: Path, mime: str) -> tuple[list[tuple[str, str]], str]:
    """Return ([(timestamp, text), ...], provider). Uses Gemini if configured, else deterministic clerical stub."""
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key and path.exists() and path.stat().st_size > 0 and path.stat().st_size <= 20 * 1024 * 1024:
        try:
            from google import genai
            from google.genai import types

            client = genai.Client(api_key=api_key)
            model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()
            raw = path.read_bytes()
            resp = client.models.generate_content(
                model=model,
                contents=[
                    types.Part.from_bytes(data=raw, mime_type=mime or "audio/mpeg"),
                    (
                        "Produce a verbatim, neutral timestamped transcript of this audio/video recording. "
                        "Format every line strictly as [MM:SS] Speaker: spoken words. "
                        "Do not summarize or add legal commentary."
                    ),
                ],
            )
            txt = (resp.text or "").strip()
            lines: list[tuple[str, str]] = []
            for raw_line in txt.splitlines():
                ln = raw_line.strip()
                if not ln:
                    continue
                if ln.startswith("[") and "]" in ln:
                    ts, rest = ln.split("]", 1)
                    lines.append((ts.lstrip("[").strip(), rest.strip()))
                else:
                    lines.append(("00:00", ln))
            if lines:
                return lines, f"gemini:{model}"
        except Exception:
            pass

    # Deterministic fallback (offline / unit tests / empty key)
    return (
        [
            ("00:00", f"Recording loaded: {path.name} ({path.stat().st_size if path.exists() else 0} bytes)."),
            ("00:05", "[Clerical Transcript Placeholder — verify and edit verbatim wording before offering at trial under TRE 901.]"),
        ],
        "clerical_fallback",
    )


def build_exhibit_transcript_pdf(
    case: Case,
    exhibit: Exhibit,
    media_path: Path,
) -> tuple[bytes, str, dict[str, Any]]:
    """Transcribe media_path, redact PII (TRCP 21c), and render a courtroom-ready Transcript PDF."""
    raw_lines, provider = _transcribe_media_file(media_path, exhibit.mime or "audio/mpeg")
    redacted_lines: list[tuple[str, str]] = []
    pii_count = 0
    for ts, body in raw_lines:
        clean_body, hits = redact_sensitive_text(body)
        pii_count += len(hits) if isinstance(hits, (list, tuple, set)) else int(hits or 0)
        redacted_lines.append((ts, clean_body))

    pdf = fitz.open()
    page = pdf.new_page(width=612, height=792)
    m = 48.0
    ex_code = f"EX-{exhibit.locker_no:02d}"

    # Header band
    page.draw_rect(fitz.Rect(m, 36, 612 - m, 92), color=(0.11, 0.21, 0.36), fill=(0.11, 0.21, 0.36))
    page.insert_text((m + 12, 56), f"VERBATIM EXHIBIT TRANSCRIPT — COMPANION TO {ex_code}", fontsize=11.5, fontname="hebo", color=(1, 1, 1))
    page.insert_text(
        (m + 12, 72),
        f"Source File: {(exhibit.filename or 'recording')[:62]}  |  SHA-256: {(exhibit.sha256 or 'n/a')[:12]}",
        fontsize=8.5,
        fontname="helv",
        color=(0.88, 0.93, 0.99),
    )
    page.insert_text(
        (m + 12, 85),
        f"Generated: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}  |  TRCP 21c PII Scrubbed: {pii_count}  |  Provider: {provider}",
        fontsize=8.0,
        fontname="helv",
        color=(0.80, 0.87, 0.96),
    )

    # Non-UPL / TRE 901 notice
    page.draw_rect(fitz.Rect(m, 102, 612 - m, 132), color=(0.78, 0.32, 0.10), fill=(1.0, 0.96, 0.90), width=0.8)
    page.insert_textbox(
        fitz.Rect(m + 8, 106, 612 - m - 8, 130),
        "AUTHENTICATION NOTICE (TRE 901 / Non-UPL): Review every line against the original recording before filing or offering in court. "
        "The offering party must authenticate the recording and transcript by testimony or Unsworn Declaration (CPRC § 132.001).",
        fontsize=7.8,
        fontname="hebo",
        color=(0.55, 0.18, 0.05),
    )

    y = 148.0
    for idx, (ts, text) in enumerate(redacted_lines, start=1):
        if y > 720:
            page = pdf.new_page(width=612, height=792)
            y = 54.0
        line_str = f"{idx:03d}  [{ts}]  {text}"
        rect = fitz.Rect(m, y, 612 - m, y + 36)
        used = page.insert_textbox(rect, line_str, fontsize=9.2, fontname="helv", color=(0.10, 0.13, 0.18))
        y += 18.0 if used >= 12 else 34.0

    # Verification line at bottom
    if y > 690:
        page = pdf.new_page(width=612, height=792)
        y = 64.0
    y += 14.0
    page.draw_line((m, y), (612 - m, y), color=(0.78, 0.82, 0.88), width=0.7)
    page.insert_text(
        (m, y + 16),
        "Verified accurate by Offering Party: ____________________________________   Date: ________________",
        fontsize=9.0,
        fontname="helv",
        color=(0.15, 0.18, 0.24),
    )

    fname = f"{ex_code}_Transcript_{Path(exhibit.filename or 'media').stem[:28]}.pdf"
    return (
        pdf.tobytes(deflate=True),
        fname,
        {"line_count": len(redacted_lines), "pii_redacted": pii_count, "provider": provider, "source_exhibit_code": ex_code},
    )
