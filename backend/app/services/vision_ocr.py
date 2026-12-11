"""Gemini Flash Vision OCR helper for phone photos and image-only scanned PDFs.

Strictly transcribes visible text verbatim (zero legal advice, zero invented facts).
Activates automatically when GEMINI_API_KEY is set in backend/.env or passed via BYOK header.
"""
from __future__ import annotations

import base64
import httpx
import pymupdf as fitz

from app.config import settings


GEMINI_FLASH_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"


def _render_first_pages_as_png(raw_pdf: bytes, max_pages: int = 2) -> list[bytes]:
    images: list[bytes] = []
    doc = fitz.open(stream=raw_pdf, filetype="pdf")
    try:
        if doc.is_encrypted:
            return []
        for idx in range(min(len(doc), max_pages)):
            pix = doc[idx].get_pixmap(dpi=150)
            images.append(pix.tobytes("png"))
    finally:
        doc.close()
    return images


def run_vision_ocr_sync(
    raw_bytes: bytes,
    mime_type: str,
    api_key_override: str | None = None,
) -> tuple[str, str]:
    """Return (transcribed_text, status_code). Never raises on network/key absence."""
    api_key = (api_key_override or settings.gemini_api_key or "").strip()
    if not api_key:
        return "", "no_api_key"

    parts: list[dict] = [
        {
            "text": (
                "Transcribe all legible text from this court/evidence document verbatim, preserving dates, "
                "dollar amounts, case numbers, party names, and headers. Output plain text only. "
                "Do not add commentary, legal advice, or guessed text."
            )
        }
    ]

    if mime_type == "application/pdf":
        pngs = _render_first_pages_as_png(raw_bytes, max_pages=2)
        if not pngs:
            return "", "pdf_unrenderable"
        for png in pngs:
            parts.append({
                "inline_data": {
                    "mime_type": "image/png",
                    "data": base64.b64encode(png).decode("ascii"),
                }
            })
    elif mime_type in ("image/png", "image/jpeg", "image/webp"):
        parts.append({
            "inline_data": {
                "mime_type": mime_type,
                "data": base64.b64encode(raw_bytes).decode("ascii"),
            }
        })
    else:
        return "", "unsupported_mime"

    try:
        resp = httpx.post(
            GEMINI_FLASH_URL,
            headers={"x-goog-api-key": api_key},
            json={"contents": [{"parts": parts}]},
            timeout=25.0,
        )
        if resp.status_code != 200:
            return "", f"http_{resp.status_code}"
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return "", "empty_response"
        text_chunks = [
            p.get("text", "")
            for p in (candidates[0].get("content", {}).get("parts") or [])
            if isinstance(p, dict) and p.get("text")
        ]
        return "\n".join(text_chunks).strip(), "ok"
    except httpx.HTTPError:
        return "", "network_error"
