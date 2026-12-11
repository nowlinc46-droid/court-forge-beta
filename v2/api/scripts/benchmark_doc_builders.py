"""Authentic Court Document, Diagram, & Media Slot Builders for the 6 Benchmark Case Blueprints.

Generates realistic, courtroom-formatted multi-page PDFs (formal court captions, Texas § / Federal / CA
pleading layouts, certificates of service, structured exhibits, verbatim-style transcripts),
high-clarity annotated visual exhibit PNGs (via PyMuPDF vector rendering), CSV financial/damage ledgers,
and placeholder MP3 audio files paired with `media_slots.json` so real photos & voice recordings can
drop straight in later with zero code changes.
"""
from __future__ import annotations

import textwrap
import pymupdf as fitz


DARK = (0.09, 0.11, 0.15)
MUTED = (0.36, 0.41, 0.48)
NAVY = (0.07, 0.13, 0.24)
BRASS = (0.76, 0.58, 0.20)
CRIMSON = (0.68, 0.15, 0.15)
EMERALD = (0.12, 0.48, 0.26)
LIGHT_BG = (0.95, 0.96, 0.98)


def _safe(s: str) -> str:
    rep = {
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
        "\u00b0": " deg ",
    }
    out = str(s or "")
    for k, v in rep.items():
        out = out.replace(k, v)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def build_court_pleading_pdf(
    *,
    court_header: str,
    cause_number: str,
    party_a: str,
    party_a_role: str,
    party_b: str,
    party_b_role: str,
    doc_title: str,
    filing_stamp: str,
    sections: list[tuple[str, list[str]]],
    signature_lines: list[str],
    ca_line_numbers: bool = False,
    tx_section_marks: bool = False,
) -> bytes:
    """Render an authentic multi-page court pleading PDF (Federal, Texas §, or California 28-line style)."""
    doc = fitz.open()

    def _new_page(page_no: int) -> fitz.Page:
        p = doc.new_page(width=612, height=792)
        if ca_line_numbers:
            # California CRC 2.108 style 28-line pleading paper margin rule
            p.draw_line(fitz.Point(62, 54), fitz.Point(62, 740), color=(0.55, 0.58, 0.65), width=0.8)
            p.draw_line(fitz.Point(66, 54), fitz.Point(66, 740), color=(0.55, 0.58, 0.65), width=0.5)
            for ln_no in range(1, 29):
                ly = 68 + (ln_no - 1) * 24.0
                p.insert_text(fitz.Point(40, ly), f"{ln_no:2d}", fontsize=8.5, color=MUTED, fontname="cour")
        p.insert_text(
            fitz.Point(72, 768),
            _safe(f"{cause_number} | {doc_title[:56]} | Page {page_no}"),
            fontsize=8,
            color=MUTED,
        )
        return p

    left_x = 80.0 if ca_line_numbers else 64.0
    right_x = 548.0
    page_no = 1
    page = _new_page(page_no)

    # Clerk File-Stamp Box (Top Right)
    stamp_rect = fitz.Rect(378, 36, 558, 86)
    page.draw_rect(stamp_rect, color=NAVY, width=1.0, fill=LIGHT_BG)
    page.insert_textbox(
        fitz.Rect(384, 42, 552, 82),
        _safe(filing_stamp),
        fontsize=7.6,
        color=NAVY,
        align=fitz.TEXT_ALIGN_CENTER,
    )

    # Court Header
    y = 98.0
    for hdr_ln in textwrap.wrap(_safe(court_header.upper()), width=64):
        page.insert_textbox(
            fitz.Rect(left_x, y, right_x, y + 18),
            hdr_ln,
            fontsize=11.0,
            color=DARK,
            fontname="tiro",
            align=fitz.TEXT_ALIGN_CENTER,
        )
        y += 16.0
    y += 10.0

    # Formal Two-Column Caption Box
    cap_top = y
    mid_x = 340.0
    page.draw_line(fitz.Point(left_x, cap_top), fitz.Point(mid_x, cap_top), color=DARK, width=0.9)
    cy = cap_top + 14.0
    page.insert_text(fitz.Point(left_x + 4, cy), _safe(f"{party_a},"), fontsize=10, color=DARK, fontname="tiro")
    cy += 14.0
    page.insert_text(fitz.Point(left_x + 28, cy), _safe(f"{party_a_role},"), fontsize=9.5, color=MUTED, fontname="tiro")
    cy += 16.0
    page.insert_text(fitz.Point(left_x + 12, cy), "v.", fontsize=10, color=DARK, fontname="tiro")
    cy += 16.0
    page.insert_text(fitz.Point(left_x + 4, cy), _safe(f"{party_b},"), fontsize=10, color=DARK, fontname="tiro")
    cy += 14.0
    page.insert_text(fitz.Point(left_x + 28, cy), _safe(f"{party_b_role}."), fontsize=9.5, color=MUTED, fontname="tiro")
    cap_bot = cy + 12.0
    page.draw_line(fitz.Point(left_x, cap_bot), fitz.Point(mid_x, cap_bot), color=DARK, width=0.9)

    # Vertical divider (Texas § or Federal ')' style)
    sep_y = cap_top + 12.0
    while sep_y < cap_bot:
        mark = "S" if tx_section_marks else ")"
        page.insert_text(fitz.Point(mid_x + 2, sep_y), mark, fontsize=9.5, color=DARK, fontname="cour")
        sep_y += 13.0

    # Right side of caption (Case No & Document Title)
    page.insert_text(fitz.Point(mid_x + 18, cap_top + 18), _safe(f"Cause / Case No. {cause_number}"), fontsize=9.8, color=DARK, fontname="tibo")
    page.insert_textbox(
        fitz.Rect(mid_x + 18, cap_top + 30, right_x, cap_bot + 16),
        _safe(doc_title.upper()),
        fontsize=9.6,
        color=NAVY,
        fontname="tibo",
    )

    y = cap_bot + 26.0
    page.draw_line(fitz.Point(left_x, y - 10), fitz.Point(right_x, y - 10), color=BRASS, width=1.2)

    def _ensure(needed: float) -> None:
        nonlocal page, page_no, y
        if y + needed > 736:
            page_no += 1
            page = _new_page(page_no)
            y = 72.0

    max_chars = int((right_x - left_x) / 5.4)
    for sec_title, paragraphs in sections:
        _ensure(32)
        page.insert_text(fitz.Point(left_x, y), _safe(sec_title.upper()), fontsize=10.5, color=NAVY, fontname="tibo")
        y += 17.0
        for para in paragraphs:
            lines = textwrap.wrap(_safe(para), width=max_chars)
            for ln in lines:
                _ensure(15)
                page.insert_text(fitz.Point(left_x, y), ln, fontsize=10.0, color=DARK, fontname="tiro")
                y += 14.2
            y += 7.0
        y += 6.0

    # Signature Block
    _ensure(18 + len(signature_lines) * 14)
    y += 8.0
    for sig_ln in signature_lines:
        page.insert_text(fitz.Point(left_x + 160, y), _safe(sig_ln), fontsize=9.6, color=DARK, fontname="tiro")
        y += 14.0

    raw = doc.tobytes(deflate=True)
    doc.close()
    return raw


def build_exhibit_doc_pdf(
    *,
    banner: str,
    subheader: str,
    metadata_rows: list[tuple[str, str]],
    body_paragraphs: list[str],
    landscape: bool = False,
) -> bytes:
    """Render an authentic business record, official report, transcript, agency notice, or correspondence PDF."""
    doc = fitz.open()
    w, h = (792, 612) if landscape else (612, 792)
    page = doc.new_page(width=w, height=h)
    page.draw_rect(fitz.Rect(0, 0, w, 78), color=NAVY, fill=NAVY)
    page.draw_line(fitz.Point(0, 78), fitz.Point(w, 78), color=BRASS, width=2.5)
    page.insert_text(fitz.Point(48, 38), _safe(banner), fontsize=13.5, color=(0.96, 0.84, 0.52), fontname="hebo")
    page.insert_text(fitz.Point(48, 60), _safe(subheader), fontsize=9.5, color=(0.82, 0.87, 0.94), fontname="helv")

    y = 102.0
    if metadata_rows:
        box_h = len(metadata_rows) * 16 + 14
        page.draw_rect(fitz.Rect(48, y - 10, w - 48, y - 10 + box_h), color=BRASS, width=0.8, fill=LIGHT_BG)
        for k, v in metadata_rows:
            page.insert_text(fitz.Point(58, y + 6), _safe(f"{k}:"), fontsize=9.2, color=NAVY, fontname="hebo")
            page.insert_text(fitz.Point(190, y + 6), _safe(v), fontsize=9.2, color=DARK, fontname="helv")
            y += 16.0
        y += 18.0

    max_chars = int((w - 96) / 5.4)
    for para in body_paragraphs:
        lines = textwrap.wrap(_safe(para), width=max_chars)
        for ln in lines:
            if y > h - 54:
                page = doc.new_page(width=w, height=h)
                y = 60.0
            page.insert_text(fitz.Point(48, y), ln, fontsize=9.8, color=DARK, fontname="helv")
            y += 14.0
        y += 7.0

    raw = doc.tobytes(deflate=True)
    doc.close()
    return raw


def build_annotated_diagram_png(
    *,
    title: str,
    subtitle: str,
    boxes: list[tuple[float, float, float, float, str, tuple[float, float, float]]],
    callouts: list[str],
    include_date_banner: str = "",
) -> bytes:
    """Render a crisp, high-resolution annotated courtroom visual exhibit PNG (Photo Slot placeholder)."""
    doc = fitz.open()
    page = doc.new_page(width=760, height=460)
    page.draw_rect(fitz.Rect(0, 0, 760, 460), color=(0.06, 0.09, 0.14), fill=(0.06, 0.09, 0.14))
    page.draw_rect(fitz.Rect(16, 16, 744, 444), color=BRASS, width=1.6)
    page.insert_text(fitz.Point(34, 48), _safe(title), fontsize=15, color=(0.96, 0.84, 0.52), fontname="hebo")
    page.insert_text(fitz.Point(34, 68), _safe(subtitle), fontsize=9.5, color=(0.76, 0.82, 0.90), fontname="helv")
    if include_date_banner:
        page.insert_text(fitz.Point(34, 86), _safe(include_date_banner), fontsize=9.0, color=(0.48, 0.84, 0.58), fontname="cour")

    for x0, y0, x1, y1, label, col in boxes:
        rect = fitz.Rect(x0, y0, x1, y1)
        page.draw_rect(rect, color=col, width=1.8, fill=(col[0] * 0.28, col[1] * 0.28, col[2] * 0.28))
        page.insert_textbox(
            fitz.Rect(x0 + 8, y0 + 10, x1 - 8, y1 - 8),
            _safe(label),
            fontsize=9.5,
            color=(0.95, 0.97, 1.0),
            fontname="hebo",
            align=fitz.TEXT_ALIGN_CENTER,
        )

    cy = 342.0
    page.draw_line(fitz.Point(34, cy - 12), fitz.Point(726, cy - 12), color=BRASS, width=0.8)
    for note in callouts:
        page.insert_text(fitz.Point(34, cy + 4), _safe(f"* {note}"), fontsize=9.0, color=(0.86, 0.90, 0.95), fontname="helv")
        cy += 17.0

    pix = page.get_pixmap(dpi=144)
    png_bytes = pix.tobytes("png")
    doc.close()
    return png_bytes


def build_placeholder_mp3(tag_note: str) -> bytes:
    """Create a valid ID3v2-tagged placeholder MP3 payload ready to swap with real voice recordings later."""
    body = _safe(f"COURTFORGE-VOICE-SLOT-PLACEHOLDER::{tag_note}").encode("ascii", errors="ignore")
    return b"ID3\x03\x00\x00\x00\x00\x00\x20" + body + (b"\xff\xfb\x90\x00" + b"\x00" * 64) * 4
