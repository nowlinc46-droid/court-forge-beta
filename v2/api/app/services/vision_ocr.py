"""Gemini Flash Vision OCR helper for phone photos and image-only scanned PDFs.

Strictly transcribes visible text verbatim (zero legal advice, zero invented facts).
Activates automatically when GEMINI_API_KEY is set in backend/.env or passed via BYOK header.
"""
from __future__ import annotations

import base64
import httpx
import pymupdf as fitz

from app.config import settings
from app.services.llm_extractor import resolve_gemini_api_key


def _gemini_vision_url() -> str:
    model = (settings.gemini_model or "gemini-2.5-flash").strip()
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _render_first_pages_as_png(raw_pdf: bytes, max_pages: int = 4) -> list[bytes]:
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


def _normalize_mime(mime_type: str) -> str:
    m = (mime_type or "").split(";", 1)[0].strip().lower()
    if m == "image/jpg":
        return "image/jpeg"
    return m


def run_vision_ocr_sync(
    raw_bytes: bytes,
    mime_type: str,
    api_key_override: str | None = None,
) -> tuple[str, str]:
    """Return (transcribed_text, status_code). Never raises on network/key absence."""
    api_key = (api_key_override or resolve_gemini_api_key() or settings.gemini_api_key or "").strip()
    if not api_key:
        return "", "no_api_key"

    norm_mime = _normalize_mime(mime_type)

    parts: list[dict] = [
        {
            "text": (
                "Transcribe all legible text from this screenshot or scanned court/evidence document verbatim, "
                "preserving speaker names, timestamps, dates, dollar amounts, case numbers, party names, and headers. "
                "Output plain text only. Do not add commentary, legal advice, or guessed text."
            )
        }
    ]

    if norm_mime == "application/pdf":
        pngs = _render_first_pages_as_png(raw_bytes, max_pages=4)
        if not pngs:
            return "", "pdf_unrenderable"
        for png in pngs:
            parts.append({
                "inline_data": {
                    "mime_type": "image/png",
                    "data": base64.b64encode(png).decode("ascii"),
                }
            })
    elif norm_mime in ("image/png", "image/jpeg", "image/webp"):
        parts.append({
            "inline_data": {
                "mime_type": norm_mime,
                "data": base64.b64encode(raw_bytes).decode("ascii"),
            }
        })
    else:
        return "", "unsupported_mime"

    try:
        resp = httpx.post(
            _gemini_vision_url(),
            headers={"x-goog-api-key": api_key},
            json={
                "contents": [{"parts": parts}],
                "generationConfig": {"temperature": 0.0},
            },
            timeout=30.0,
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
