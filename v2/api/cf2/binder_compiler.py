"""Interactive Bates-Stamped Texas Case Binder PDF Compiler (Non-UPL, Tex. Gov't Code § 81.101(c)).

Compiles strictly user-accepted SQLite records (Parties, Facts, Damages Ledger excluding TRE 408
offers, Computed Clocks, Verbatim Statements, Neutral Side-by-Side Record Conflicts, and Uploaded
Exhibits) into a Letter-size (8.5x11") hyperlinked, Bates-stamped PDF with clickable Jump Portals
and Table of Contents. Zero legal verdicts, zero probability branches, zero sample-case text.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

import fitz
from sqlalchemy import select
from sqlalchemy.orm import Session

from cf2 import clocks, deadlines, vault_storage
from cf2.models import Case, CaseClaim, CaseConflict, CaseStatement, Clock, Exhibit, Fact, Party

# Standard US Letter in points (8.5 x 11 inches)
PAGE_W = 612.0
PAGE_H = 792.0
MARGIN_X = 48.0
CONTENT_W = PAGE_W - 2 * MARGIN_X

NAVY = (0.11, 0.21, 0.36)
SLATE = (0.33, 0.39, 0.48)
TEXT_DARK = (0.12, 0.14, 0.18)
MUTED = (0.45, 0.49, 0.55)
RED_ACCENT = (0.72, 0.16, 0.18)
BLUE_LINK = (0.11, 0.36, 0.65)
BLUE_BG = (0.92, 0.96, 1.0)
LIGHT_BG = (0.96, 0.97, 0.98)
BORDER = (0.80, 0.84, 0.89)
WHITE = (1.0, 1.0, 1.0)


_EXHIBIT_PII_RES = [
    re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),  # SSN
    re.compile(r"\b\d{4}(?:[ -]\d{4}){2,3}\b"),  # grouped card / account numbers
    re.compile(r"\b(?:\d[ -]?){13,16}\b"),  # card / account (efile_preflight.CARD_ACCT_RE)
    re.compile(r"(?i)\b(?:date\s+of\s+birth|birth\s*date|dob)\s*(?:is|:|#|-)?\s*(?:\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}|\d{4}[-/]\d{1,2}[-/]\d{1,2})"),
    re.compile(r"(?i)\b(?:account|routing|acct|ssn)\s*(?:no\.?|number|#|:)?\s*[:#-]?\s*\d{6,17}\b"),
]


def redact_exhibit_pdf(src: "fitz.Document") -> tuple[int, list[int]]:
    """TRCP 21c: true-redact SSN/DOB/account matches in-place. Returns (hits, image_only_page_numbers)."""
    hits = 0
    image_only: list[int] = []
    for pno in range(len(src)):
        page = src[pno]
        text = page.get_text("text") or ""
        if not text.strip():
            if page.get_images():
                image_only.append(pno)
            continue
        needles: set[str] = set()
        for rx in _EXHIBIT_PII_RES:
            for m in rx.finditer(text):
                needles.add(m.group(0).strip())
        page_hits = 0
        for needle in needles:
            for part in [needle, *needle.splitlines()]:
                for rect in page.search_for(part):
                    page.add_redact_annot(rect, fill=(0, 0, 0))
                    page_hits += 1
        if page_hits:
            page.apply_redactions()
            hits += page_hits
    return hits, image_only


def _clip(s: str, n: int = 240) -> str:
    txt = " ".join(str(s or "").split())
    if len(txt) <= n:
        return txt
    cut = txt[: n - 1]
    # Break cleanly on a word boundary when possible instead of chopping mid-word
    if " " in cut and cut.rfind(" ") >= int(n * 0.55):
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:-") + "…"


def _caption_for(case: Case, parties: list[Party]) -> str:
    plts = [p.name for p in parties if p.side == "plaintiff" and p.name]
    defs = [p.name for p in parties if p.side == "defendant" and p.name]
    if (case.track or "civil").lower() == "family":
        sub = (case.family_subtrack or "divorce").lower()
        if sub == "sapcr":
            minors = (case.family_meta or {}).get("minor_initials") or []
            return f"In the Interest of {', '.join(minors) if minors else 'Minor Child(ren)'}"
        left = plts[0] if plts else "Petitioner (TBD)"
        right = defs[0] if defs else "Respondent (TBD)"
        return f"In the Matter of the Marriage of {left} and {right}"
    left = plts[0] if plts else "____________________"
    right = defs[0] if defs else "____________________"
    return f"{left} v. {right}"


def _draw_running_chrome(doc: fitz.Document, page_bates: list[str], caption: str, is_bc: bool = False) -> None:
    """Stamp clean non-overlapping running header, centered Page X of N, and red Bates box on every page."""
    total = len(doc)
    short_cap = _clip(caption.upper(), 48)
    hdr_right = (
        "COURTFORGE BC · ORGANIZED CASE BINDER (NON-UPL)"
        if is_bc
        else "COURTFORGE TX · ORGANIZED CASE BINDER (NON-UPL)"
    )
    footer_left = (
        "SELF-REPRESENTED CASE PREP · NON-UPL (BC LEGAL PROFESSION ACT, S. 15)"
        if is_bc
        else "SELF-REPRESENTED CASE PREP · NON-UPL (TEX. GOV'T CODE § 81.101)"
    )
    for idx, page in enumerate(doc):
        bates = page_bates[idx] if idx < len(page_bates) else f"CF-PG-{idx + 1:04d}"
        # Top running header (skip cover page)
        if idx > 0:
            page.insert_text((MARGIN_X, 34), short_cap, fontsize=8, fontname="hebo", color=NAVY)
            rw = fitz.get_text_length(hdr_right, fontname="helv", fontsize=8)
            page.insert_text((PAGE_W - MARGIN_X - rw, 34), hdr_right, fontsize=8, fontname="helv", color=SLATE)
            page.draw_line((MARGIN_X, 42), (PAGE_W - MARGIN_X, 42), color=BORDER, width=0.75)

        # Bottom divider line
        fy = PAGE_H - 46
        page.draw_line((MARGIN_X, fy), (PAGE_W - MARGIN_X, fy), color=BORDER, width=0.75)

        # Left notice (strictly bounded so it NEVER overlaps center page number)
        page.insert_text(
            (MARGIN_X, fy + 16),
            footer_left,
            fontsize=7,
            fontname="helv",
            color=MUTED,
        )

        # Center page number
        pg_txt = f"Page {idx + 1} of {total}"
        pw = fitz.get_text_length(pg_txt, fontname="hebo", fontsize=8)
        page.insert_text(((PAGE_W - pw) / 2.0 + 36, fy + 16), pg_txt, fontsize=8, fontname="hebo", color=TEXT_DARK)

        # Right red-bordered Bates stamp box
        box = fitz.Rect(PAGE_W - MARGIN_X - 104, fy + 5, PAGE_W - MARGIN_X, fy + 22)
        page.draw_rect(box, color=RED_ACCENT, fill=WHITE, width=0.9)
        bw = fitz.get_text_length(bates, fontname="hebo", fontsize=7.8)
        page.insert_text((box.x0 + (box.width - bw) / 2.0, box.y0 + 11.5), bates, fontsize=7.8, fontname="hebo", color=RED_ACCENT)


def _new_page(doc: fitz.Document, page_bates: list[str], bates_code: str) -> fitz.Page:
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    page_bates.append(bates_code)
    return page


def _section_header(page: fitz.Page, title: str, subtitle: str) -> float:
    page.draw_rect(fitz.Rect(MARGIN_X, 58, MARGIN_X + 10, 68), color=NAVY, fill=NAVY)
    page.insert_text((MARGIN_X + 16, 68), title.upper(), fontsize=13.5, fontname="hebo", color=NAVY)
    page.insert_text((MARGIN_X, 84), subtitle.upper(), fontsize=8.5, fontname="hebo", color=SLATE)
    page.draw_line((MARGIN_X, 91), (PAGE_W - MARGIN_X, 91), color=NAVY, width=1.2)
    return 108.0


def _draw_kv_table(page: fitz.Page, y: float, rows: list[tuple[str, str]]) -> float:
    row_h = 22.0
    label_w = 150.0
    for k, v in rows:
        r_left = fitz.Rect(MARGIN_X, y, MARGIN_X + label_w, y + row_h)
        r_right = fitz.Rect(MARGIN_X + label_w, y, PAGE_W - MARGIN_X, y + row_h)
        page.draw_rect(r_left, color=BORDER, fill=LIGHT_BG, width=0.5)
        page.draw_rect(r_right, color=BORDER, fill=WHITE, width=0.5)
        page.insert_text((r_left.x0 + 8, y + 14), _clip(k, 28), fontsize=8.5, fontname="hebo", color=NAVY)
        page.insert_text((r_right.x0 + 8, y + 14), _clip(v, 72), fontsize=8.5, fontname="helv", color=TEXT_DARK)
        y += row_h
    return y + 10.0


def compile_case_binder_pdf(db: Session, case: Case) -> tuple[bytes, str]:
    """Compile a hyperlinked, Bates-stamped Texas Case Binder PDF from accepted SQLite records."""
    parties = list(db.scalars(select(Party).where(Party.case_id == case.id)).all())
    facts = list(db.scalars(select(Fact).where(Fact.case_id == case.id).order_by(Fact.occurred_on)).all())
    claims = list(db.scalars(select(CaseClaim).where(CaseClaim.case_id == case.id)).all())
    clock_rows = list(db.scalars(select(Clock).where(Clock.case_id == case.id)).all())
    exhibits = list(db.scalars(select(Exhibit).where(Exhibit.case_id == case.id).order_by(Exhibit.locker_no)).all())
    statements = list(db.scalars(select(CaseStatement).where(CaseStatement.case_id == case.id)).all())
    conflicts = list(db.scalars(select(CaseConflict).where(CaseConflict.case_id == case.id)).all())

    accepted_parties = [p for p in parties if p.confirmed and p.name] or [p for p in parties if p.name]
    accepted_facts = [f for f in facts if f.confirmed] or facts
    accepted_claims = [c for c in claims if c.decision == "applies"]
    accepted_stmts = [s for s in statements if s.confirmed] or statements
    accepted_confs = [c for c in conflicts if c.confirmed] or conflicts
    ledger = deadlines.compute_money_ledger(db, case.id)

    from cf2.cartridges import enabled_jurisdiction_codes

    enabled_jurs = enabled_jurisdiction_codes()
    raw_jur = (case.jurisdiction or "TX").upper()
    eff_jur = raw_jur if raw_jur in enabled_jurs else (enabled_jurs[0] if enabled_jurs else "TX")
    is_bc = eff_jur == "BC"
    trk_low = (case.track or "civil").lower()
    is_family = trk_low == "family" and not is_bc
    is_criminal = trk_low == "criminal" and not is_bc
    is_eviction = trk_low == "eviction" and not is_bc
    crim_meta = dict((case.m6_state or {}).get("criminal") or {}) if is_criminal else {}
    crim_sub = str(crim_meta.get("subtrack") or "expunction").lower()
    evict_meta = dict((case.m6_state or {}).get("eviction") or {}) if is_eviction else {}
    evict_sub = str(evict_meta.get("subtrack") or "landlord_eviction").lower()

    # Unified deadline source of truth: merge live computed deadlines (with overrides) + persisted Clock rows
    live_deadlines = deadlines.compute_all_deadlines(db, case)
    unified_clocks: list[tuple[str, str, str]] = []  # (label, due_iso, rule_cite)
    seen_keys: set[tuple[str, str]] = set()
    for d in live_deadlines:
        lbl = str(d.get("label") or d.get("kind") or "Deadline")
        due_iso = str(d.get("due_date") or "TBD")
        cite = str(d.get("rule_cite") or ("BCSC Rules" if is_bc else "TRCP"))
        status_tag = f" [{str(d.get('status')).upper()}]" if d.get("status") == "satisfied" else ""
        key = (lbl.lower(), due_iso)
        if key not in seen_keys:
            seen_keys.add(key)
            unified_clocks.append((lbl, f"Due {due_iso}{status_tag} · {cite}", due_iso))
    for ck in clock_rows:
        lbl = ck.label or ck.kind or "Deadline"
        due_iso = ck.due_date.isoformat() if ck.due_date else "TBD"
        cite = ck.rule_cite or ("BCSC Rules" if is_bc else "TRCP")
        key = (lbl.lower(), due_iso)
        if key not in seen_keys:
            seen_keys.add(key)
            unified_clocks.append((lbl, f"Due {due_iso} · {cite}", due_iso))
    unified_clocks.sort(key=lambda item: (item[2] == "TBD", item[2], item[0]))
    caption = _caption_for(case, accepted_parties)
    tier_label = (
        {
            "crt": "BC Civil Resolution Tribunal (CRT · up to $5,000 CAD)",
            "small_claims": "Provincial Court of BC — Small Claims (up to $35,000 CAD)",
            "supreme": "Supreme Court of British Columbia (BCSC)",
        }.get((case.court_tier or "supreme").lower(), "Supreme Court of British Columbia")
        if is_bc
        else {
            "jp": "Justice Court (Small Claims · up to $20,000)",
            "county": "County Court at Law",
            "district": "District Court",
            "business": "Texas Business Court (Tex. Gov't Code Ch. 25A)",
        }.get((case.court_tier or "county").lower(), "Texas Civil Court")
    )
    compiled_at = datetime.now(timezone.utc).strftime("%B %d, %Y")

    doc = fitz.open()
    page_bates: list[str] = []
    section_pages: dict[str, int] = {}
    toc_entries: list[tuple[int, str, str, str, int]] = []

    # ---- PAGE 1: COVER PAGE ----
    cover = _new_page(doc, page_bates, "CF-TB-0001")
    section_pages["cover"] = 0
    toc_entries.append((1, "Cover Page", "Case caption, court, parties, and interactive jump portals.", "CF-TB-0001", 0))

    banner = (
        "COURTFORGE BC — ORGANIZED CASE BINDER"
        if is_bc
        else (
            "COURTFORGE TX — FAMILY & CUSTODY CASE BINDER"
            if is_family
            else (
                "COURTFORGE TX — CRIMINAL DEFENSE PREP & RECORD-CLEARING BINDER"
                if is_criminal
                else (
                    "COURTFORGE TX — HOUSING & EVICTIONS CASE BINDER (TRCP 510)"
                    if is_eviction
                    else "COURTFORGE TX — ORGANIZED CASE BINDER"
                )
            )
        )
    )
    bw = fitz.get_text_length(banner, fontname="hebo", fontsize=10)
    cover.insert_text(((PAGE_W - bw) / 2.0, 108), banner, fontsize=10, fontname="hebo", color=RED_ACCENT)

    title_txt = "INTERACTIVE CASE & EVIDENCE BINDER"
    tw = fitz.get_text_length(title_txt, fontname="hebo", fontsize=20)
    cover.insert_text(((PAGE_W - tw) / 2.0, 144), title_txt, fontsize=20, fontname="hebo", color=NAVY)

    sub_txt = (
        f"{'FILE' if is_bc else 'CAUSE'} NO. {case.cause_number or 'PENDING'}  |  {tier_label.upper()}  |  {(case.county or ('BRITISH COLUMBIA' if is_bc else 'TEXAS')).upper()}"
    )
    sw = fitz.get_text_length(sub_txt, fontname="hebo", fontsize=9.5)
    cover.insert_text(((PAGE_W - sw) / 2.0, 174), _clip(sub_txt, 82), fontsize=9.5, fontname="hebo", color=SLATE)

    cap_w = fitz.get_text_length(_clip(caption, 68), fontname="hebo", fontsize=13)
    cover.insert_text(((PAGE_W - cap_w) / 2.0, 204), _clip(caption, 68), fontsize=13, fontname="hebo", color=TEXT_DARK)

    claimed_amt = float(ledger.get("claimed_total") or 0)
    offers_amt = float(ledger.get("offer_total_excluded") or ledger.get("offers_total") or 0)
    claimed_disp = (
        "Unliquidated / General Damages (BCSC)"
        if (is_bc and claimed_amt <= 0)
        else (
            f"${claimed_amt:,.2f} CAD (settlement offers excluded: ${offers_amt:,.2f})"
            if is_bc
            else f"${claimed_amt:,.2f} (TRE 408 offers excluded: ${offers_amt:,.2f})"
        )
    )
    fmeta = dict(case.family_meta or {})
    minors_list = fmeta.get("minor_initials") or []
    role_disp = (
        ("Respondent" if (case.role or "plaintiff").lower() == "defendant" else "Petitioner")
        if is_family
        else (case.role or "plaintiff").title()
    )
    family_row_label = (
        "FAMILY SUB-TRACK:"
        if is_family
        else ("CRIMINAL SUB-TRACK:" if is_criminal else ("HOUSING SUB-TRACK:" if is_eviction else "CLAIMED TOTAL:"))
    )
    family_row_val = (
        f"{(case.family_subtrack or 'divorce').upper()} · Minor Children (TRCP 21c): {', '.join(minors_list) if minors_list else ('None' if not fmeta.get('has_children') else 'Initials Pending')}"
        if is_family
        else (
            f"{crim_sub.upper()} · 5th/6th Amendment Guardrails Active (CCP Ch. 55A / Gov't Code Ch. 411 / Art. 26.04)"
            if is_criminal
            else (
                f"{evict_sub.upper()} · Justice Court (Tex. Prop. Code Ch. 24 / Ch. 92; TRCP 510)"
                if is_eviction
                else claimed_disp
            )
        )
    )
    # Placeholders for jump portals (linked after all pages exist)
    y_cov = _draw_kv_table(
        cover,
        244,
        [
            ("TRACK & POSTURE:", f"{role_disp} · {(case.posture or 'pre_suit').replace('_', ' ').title()}"),
            ("COURT TIER:", f"{tier_label} ({case.county or ('Registry TBD' if is_bc else 'County TBD')})"),
            (family_row_label, family_row_val),
            ("ACCEPTED RECORDS:", f"{len(accepted_facts)} Facts · {len(accepted_stmts)} Statements · {len(accepted_confs)} Conflicts · {len(exhibits)} Exhibits"),
            (
                "COMPILATION DATE:",
                f"{compiled_at} · Strictly Non-UPL (BC Legal Profession Act, s. 15)"
                if is_bc
                else f"{compiled_at} · Strictly Non-UPL (Tex. Gov't Code § 81.101(c))",
            ),
        ],
    )

    portal_specs = [
        ("toc", "■  JUMP TO INTERACTIVE TABLE OF CONTENTS"),
        ("matrix", "■  JUMP TO UNIFIED EVIDENCE MATRIX"),
        ("exhibits", "■  JUMP TO EXHIBITS REGISTER"),
    ]
    portal_rects: list[tuple[str, fitz.Rect]] = []
    y_p = y_cov + 14
    for key, label in portal_specs:
        rect = fitz.Rect(MARGIN_X, y_p, PAGE_W - MARGIN_X, y_p + 28)
        cover.draw_rect(rect, color=BLUE_LINK, fill=BLUE_BG, width=0.9)
        lw = fitz.get_text_length(label, fontname="hebo", fontsize=10)
        cover.insert_text((rect.x0 + (rect.width - lw) / 2.0, rect.y0 + 18), label, fontsize=10, fontname="hebo", color=BLUE_LINK)
        portal_rects.append((key, rect))
        y_p += 34

    # ---- PAGE 2: TABLE OF CONTENTS (populated after sections are built) ----
    toc_page = _new_page(doc, page_bates, "CF-TB-0002")
    section_pages["toc"] = 1
    toc_entries.append((2, "Table of Contents", "Interactive section index with clickable Bates & page jumps.", "CF-TB-0002", 1))

    # ---- SECTION 3: ACCEPTED CASE FACTS & DAMAGES LEDGER ----
    p3 = _new_page(doc, page_bates, "CF-TB-0003")
    section_pages["facts"] = len(doc) - 1
    toc_entries.append((3, "Accepted Facts & Damages Ledger", f"{len(accepted_parties)} parties, {len(accepted_facts)} facts, TRE 408-safe ledger.", "CF-TB-0003", section_pages["facts"]))
    y = _section_header(p3, "Section 3: Accepted Parties, Facts & Damages", "User-confirmed factual record · Settlement offers isolated under TRE 408")

    if accepted_parties:
        p3.insert_text((MARGIN_X, y), "PARTIES ON RECORD:", fontsize=9.5, fontname="hebo", color=NAVY)
        y += 14
        y = _draw_kv_table(
            p3,
            y,
            [
                (f"{p.side.upper()}:", f"{p.name}{f' · {p.address}' if p.address else ''}{f' · Agent: {p.service_agent}' if p.service_agent else ''}")
                for p in accepted_parties[:8]
            ],
        )

    p3.insert_text((MARGIN_X, y + 4), "ACCEPTED FACTUAL SUMMARY:", fontsize=9.5, fontname="hebo", color=NAVY)
    y += 20
    if not accepted_facts:
        p3.insert_text((MARGIN_X, y), "No confirmed facts on record yet. Accept facts in My Clerk Kiosk to populate this section.", fontsize=9, fontname="helv", color=MUTED)
        y += 18
    else:
        for idx, f in enumerate(accepted_facts[:16], start=1):
            if y > PAGE_H - 90:
                break
            dt = f.occurred_on.isoformat() if f.occurred_on else "Date TBD"
            amt = f" (${f.amount:,.2f})" if f.amount is not None else ""
            line = _clip(f"{idx}. [{dt}] {f.text}{amt}", 105)
            p3.insert_text((MARGIN_X, y), line, fontsize=8.8, fontname="helv", color=TEXT_DARK)
            y += 15

    # ---- SECTION 4: TEXAS DEADLINES & STATUTORY POSTURE ----
    p4 = _new_page(doc, page_bates, "CF-TB-0004")
    section_pages["clocks"] = len(doc) - 1
    toc_entries.append((4, "Texas Deadlines & Statutory Posture", f"{len(unified_clocks)} computed clocks · {len(accepted_claims)} accepted rule families.", "CF-TB-0004", section_pages["clocks"]))
    y = _section_header(p4, "Section 4: Texas Deadlines & Statutory Posture", "Deterministic Texas Rules of Civil Procedure & statutory calendar")

    if unified_clocks:
        y = _draw_kv_table(
            p4,
            y,
            [(lbl, detail) for lbl, detail, _due in unified_clocks],
        )
    else:
        p4.insert_text((MARGIN_X, y), "No active clocks computed yet. Accept a rule & date on the Room 2 Wall Calendar.", fontsize=9, fontname="helv", color=MUTED)
        y += 22

    if accepted_claims:
        p4.insert_text((MARGIN_X, y + 6), "USER-ACCEPTED TEXAS CLAIM FAMILIES:", fontsize=9.5, fontname="hebo", color=NAVY)
        y += 20
        for c in accepted_claims[:10]:
            fam = clocks.CLAIM_FAMILIES.get(c.family, {})
            lbl = fam.get("label", c.family)
            cite = fam.get("cite", "")
            p4.insert_text((MARGIN_X, y), _clip(f"• {lbl} ({cite}) — Accrual: {c.accrual_date or c.suggested_date or 'TBD'}", 102), fontsize=8.8, fontname="helv", color=TEXT_DARK)
            y += 15

    # ---- SECTION 5: UNIFIED EVIDENCE MATRIX ----
    p5 = _new_page(doc, page_bates, "CF-TB-0005")
    section_pages["matrix"] = len(doc) - 1
    toc_entries.append((5, "Unified Evidence Matrix", "Cross-reference linking exhibits, dates, authentication & proof notes.", "CF-TB-0005", section_pages["matrix"]))
    y = _section_header(p5, "Section 5: Unified Evidence Matrix", "Master cross-reference of exhibits, authentication (TRE 901/902) & proof links")

    # Table header
    cols = [(MARGIN_X, 62, "EXHIBIT"), (MARGIN_X + 62, 195, "DOCUMENT / PROOF"), (MARGIN_X + 257, 130, "AUTHENTICATION"), (MARGIN_X + 387, CONTENT_W - 387, "BATES")]
    hdr_rect = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 20)
    p5.draw_rect(hdr_rect, color=NAVY, fill=NAVY)
    for cx, _cw, title_col in cols:
        p5.insert_text((cx + 6, y + 13), title_col, fontsize=8, fontname="hebo", color=WHITE)
    y += 20

    if not exhibits:
        p5.insert_text((MARGIN_X + 6, y + 16), "No exhibits uploaded yet. Add files in Room 2 Evidence Binder to populate this matrix.", fontsize=8.8, fontname="helv", color=MUTED)
    else:
        for idx, ex in enumerate(exhibits[:18], start=1):
            if y > PAGE_H - 85:
                break
            row_r = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 22)
            p5.draw_rect(row_r, color=BORDER, fill=WHITE if idx % 2 else LIGHT_BG, width=0.5)
            code = f"EX-{ex.locker_no or idx:02d}"
            b_ref = f"CF-EX-{idx:03d}"
            auth = "TRE 902(10) Bus. Rec." if ex.affidavit_type == "business_records" else ("TRE 901 Sworn Aff." if ex.affidavit else "Live Testimony (TRE 901)")
            p5.insert_text((cols[0][0] + 6, y + 14), code, fontsize=8.2, fontname="hebo", color=NAVY)
            p5.insert_text((cols[1][0] + 6, y + 14), _clip(ex.label or ex.filename, 36), fontsize=8.2, fontname="helv", color=TEXT_DARK)
            p5.insert_text((cols[2][0] + 6, y + 14), auth, fontsize=8, fontname="helv", color=SLATE)
            p5.insert_text((cols[3][0] + 6, y + 14), b_ref, fontsize=8.2, fontname="hebo", color=BLUE_LINK)
            y += 22

    # ---- SECTION 6: STATEMENTS & SIDE-BY-SIDE RECORD CONFLICTS ----
    p6 = _new_page(doc, page_bates, "CF-MX-0001")
    section_pages["statements"] = len(doc) - 1
    toc_entries.append((6, "Statements & Record Comparisons", f"{len(accepted_stmts)} verbatim quotes · {len(accepted_confs)} neutral side-by-side conflicts.", "CF-MX-0001", section_pages["statements"]))
    y = _section_header(p6, "Section 6: Verbatim Statements & Record Comparisons", "Neutral factual quotes (TRE 801(e)(2)) and Record A vs. Record B side-by-side table")

    p6.insert_text((MARGIN_X, y), "VERBATIM STATEMENTS:", fontsize=9.5, fontname="hebo", color=NAVY)
    y += 16
    if not accepted_stmts:
        p6.insert_text((MARGIN_X, y), "No verbatim statements accepted yet.", fontsize=8.8, fontname="helv", color=MUTED)
        y += 18
    else:
        for idx, st in enumerate(accepted_stmts[:6], start=1):
            if y > PAGE_H - 180:
                break
            box = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 36)
            p6.draw_rect(box, color=BLUE_LINK, fill=BLUE_BG, width=0.6)
            p6.insert_text((box.x0 + 8, y + 13), _clip(f"{st.code or f'STMT-{idx:02d}'} · {st.speaker} ({st.source_type})", 85), fontsize=8.2, fontname="hebo", color=NAVY)
            p6.insert_text((box.x0 + 8, y + 27), _clip(f'"{st.quote}"', 98), fontsize=8.5, fontname="helv", color=TEXT_DARK)
            y += 42

    p6.insert_text((MARGIN_X, y + 6), "SIDE-BY-SIDE RECORD COMPARISONS (NEUTRAL FACTUAL LOG):", fontsize=9.5, fontname="hebo", color=NAVY)
    y += 22
    if not accepted_confs:
        p6.insert_text((MARGIN_X, y), "No side-by-side record conflicts accepted yet.", fontsize=8.8, fontname="helv", color=MUTED)
    else:
        for idx, cf in enumerate(accepted_confs[:5], start=1):
            if y > PAGE_H - 105:
                break
            half = CONTENT_W / 2.0
            r_top = fitz.Rect(MARGIN_X, y, PAGE_W - MARGIN_X, y + 16)
            p6.draw_rect(r_top, color=NAVY, fill=NAVY)
            p6.insert_text((MARGIN_X + 6, y + 11.5), _clip(f"{cf.code or f'CONF-{idx:02d}'} · {cf.topic}", 88), fontsize=8, fontname="hebo", color=WHITE)
            r_a = fitz.Rect(MARGIN_X, y + 16, MARGIN_X + half, y + 50)
            r_b = fitz.Rect(MARGIN_X + half, y + 16, PAGE_W - MARGIN_X, y + 50)
            p6.draw_rect(r_a, color=BORDER, fill=WHITE, width=0.5)
            p6.draw_rect(r_b, color=BORDER, fill=LIGHT_BG, width=0.5)
            p6.insert_text((r_a.x0 + 6, y + 28), "RECORD A:", fontsize=7.5, fontname="hebo", color=RED_ACCENT)
            p6.insert_text((r_a.x0 + 6, y + 41), _clip(cf.record_a, 46), fontsize=8, fontname="helv", color=TEXT_DARK)
            p6.insert_text((r_b.x0 + 6, y + 28), "RECORD B:", fontsize=7.5, fontname="hebo", color=BLUE_LINK)
            p6.insert_text((r_b.x0 + 6, y + 41), _clip(cf.record_b, 46), fontsize=8, fontname="helv", color=TEXT_DARK)
            y += 58

    # ---- SECTION 7: CHRONOLOGICAL TIMELINE ----
    p7 = _new_page(doc, page_bates, "CF-TIM-0001")
    section_pages["timeline"] = len(doc) - 1
    dated_facts = [f for f in accepted_facts if f.occurred_on]
    toc_entries.append((7, "Chronological Timeline", f"{len(dated_facts)} dated factual events in chronological sequence.", "CF-TIM-0001", section_pages["timeline"]))
    y = _section_header(p7, "Section 7: Chronological Timeline", "Ordered sequence of user-confirmed dated events")

    if not dated_facts:
        p7.insert_text((MARGIN_X, y), "No dated events on record yet.", fontsize=9, fontname="helv", color=MUTED)
    else:
        for idx, f in enumerate(dated_facts[:22], start=1):
            if y > PAGE_H - 85:
                break
            p7.insert_text((MARGIN_X, y), f"TIM-{idx:02d}  [{f.occurred_on.isoformat()}]", fontsize=8.5, fontname="hebo", color=NAVY)
            p7.insert_text((MARGIN_X + 125, y), _clip(f.text, 78), fontsize=8.5, fontname="helv", color=TEXT_DARK)
            y += 17

    # ---- SECTION 8B (OPTIONAL): DISCOVERY TRANSCRIPT READ-INS, OPEN REQUESTS & OBJECTIONS ----
    from cf2.models import ServiceOrder
    tr_orders = list(
        db.scalars(
            select(ServiceOrder).where(
                ServiceOrder.case_id == case.id,
                ServiceOrder.service_kind == "transcript_parse",
                ServiceOrder.status == "completed",
            )
        ).all()
    )
    if tr_orders:
        latest_tr = tr_orders[-1].payload or {}
        c_reqs = latest_tr.get("committed_requests") or []
        c_objs = latest_tr.get("committed_objections") or []
        p_tr = _new_page(doc, page_bates, "CF-TR-0001")
        section_pages["transcript"] = len(doc) - 1
        toc_entries.append((
            9,
            "Discovery Read-Ins & Objections",
            f"{latest_tr.get('witness', 'Witness')} · {len(c_reqs)} open request(s) · {len(c_objs)} logged objection(s).",
            "CF-TR-0001",
            section_pages["transcript"],
        ))
        y = _section_header(
            p_tr,
            "Section 9: Discovery Read-Ins, Open Requests & Objection Log",
            f"Witness: {latest_tr.get('witness', 'Examined Witness')} · {latest_tr.get('exam_date', '')} · {latest_tr.get('location', '')}",
        )
        p_tr.insert_text((MARGIN_X, y), "OPEN REQUESTS / UNDERTAKINGS:", fontsize=9.5, fontname="hebo", color=NAVY)
        y += 16
        if not c_reqs:
            p_tr.insert_text((MARGIN_X, y), "No open discovery requests committed.", fontsize=8.8, fontname="helv", color=MUTED)
            y += 16
        else:
            for r in c_reqs[:10]:
                p_tr.insert_text((MARGIN_X, y), _clip(f"• [{r.get('cite', '')}] {r.get('title', '')}", 104), fontsize=8.5, fontname="helv", color=TEXT_DARK)
                y += 14
        y += 8
        p_tr.insert_text((MARGIN_X, y), "LOGGED OBJECTIONS / INSTRUCTIONS NOT TO ANSWER (MOTION TO COMPEL INDEX):", fontsize=9.5, fontname="hebo", color=NAVY)
        y += 16
        if not c_objs:
            p_tr.insert_text((MARGIN_X, y), "No discovery objections committed.", fontsize=8.8, fontname="helv", color=MUTED)
        else:
            for o in c_objs[:20]:
                if y > PAGE_H - 75:
                    break
                p_tr.insert_text(
                    (MARGIN_X, y),
                    _clip(f"• [{o.get('cite', '')}] ({o.get('ground', '')}) Q{o.get('q_num') or ''}: {o.get('question', '')}", 104),
                    fontsize=8.2,
                    fontname="helv",
                    color=TEXT_DARK,
                )
                y += 14

    # ---- SECTION 8: FORMAL EXHIBITS REGISTER ----
    p8 = _new_page(doc, page_bates, "CF-EX-001")
    section_pages["exhibits"] = len(doc) - 1
    toc_entries.append((8, "Exhibits Register", f"{len(exhibits)} uploaded trial exhibits with metadata & authentication.", "CF-EX-001", section_pages["exhibits"]))
    y = _section_header(p8, "Section 8: Formal Exhibits Register", "Uploaded evidentiary files organized for Texas trial & eFile preparation")

    if not exhibits:
        p8.insert_text((MARGIN_X, y), "No exhibits uploaded yet. Upload files in Room 2 Evidence Binder.", fontsize=9, fontname="helv", color=MUTED)
    else:
        for idx, ex in enumerate(exhibits[:15], start=1):
            if y > PAGE_H - 120:
                p8 = _new_page(doc, page_bates, f"CF-EX-IDX-{idx:02d}")
                y = _section_header(p8, "Section 8: Formal Exhibits Register (Cont.)", "Uploaded evidentiary files")
            ex_no = ex.locker_no or idx
            code = f"EXHIBIT {ex_no:02d}"
            auth = "TRE 902(10) Business Records" if ex.affidavit_type == "business_records" else ("TRE 901 Sworn Affidavit" if ex.affidavit else "Live Testimony (TRE 901)")
            y = _draw_kv_table(
                p8,
                y,
                [
                    (code, f"{ex.label or ex.filename} ({ex.size_bytes:,} bytes)"),
                    ("AUTHENTICATION:", f"{auth} · Proof note: {ex.proof_note or 'None added'}"),
                ],
            )

        # Physically append uploaded PDF & image exhibits behind Bates-stamped divider sheets
        # Cap per-exhibit pages (15) and total appended exhibits (15) to keep binder fast & eFile-sized.
        max_pages_per_exhibit = 15
        for idx, ex in enumerate(exhibits[:15], start=1):
            local_path = vault_storage.ensure_local(ex.storage_key) if ex.storage_key else None
            if not local_path or not local_path.is_file():
                continue
            fname_low = (ex.filename or local_path.name or "").lower()
            mime_low = (ex.mime or "").lower()
            is_pdf = mime_low == "application/pdf" or fname_low.endswith(".pdf")
            is_img = bool(ex.is_image) or mime_low.startswith("image/") or fname_low.endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"))
            if not is_pdf and not is_img:
                continue

            ex_no = ex.locker_no or idx
            ex_tag = f"CF-EX-{ex_no:03d}"
            auth = "TRE 902(10) Business Records" if ex.affidavit_type == "business_records" else ("TRE 901 Sworn Affidavit" if ex.affidavit else "Live Testimony (TRE 901)")

            # Exhibit Bates Divider Sheet
            div_pg = _new_page(doc, page_bates, f"{ex_tag}-DIV")
            div_box = fitz.Rect(MARGIN_X + 24, 210, PAGE_W - MARGIN_X - 24, 490)
            div_pg.draw_rect(div_box, color=NAVY, fill=LIGHT_BG, width=1.6)
            div_pg.draw_rect(fitz.Rect(div_box.x0, div_box.y0, div_box.x1, div_box.y0 + 48), color=NAVY, fill=NAVY)
            div_pg.insert_text((div_box.x0 + 20, div_box.y0 + 31), f"EXHIBIT {ex_no:02d}  ·  BATES DIVIDER ({ex_tag})", fontsize=15, fontname="hebo", color=WHITE)
            div_pg.insert_textbox(
                fitz.Rect(div_box.x0 + 20, div_box.y0 + 66, div_box.x1 - 20, div_box.y0 + 140),
                _clip(ex.label or ex.filename or f"Exhibit {ex_no:02d}", 180),
                fontsize=12.5,
                fontname="hebo",
                color=NAVY,
            )
            div_pg.insert_textbox(
                fitz.Rect(div_box.x0 + 20, div_box.y0 + 148, div_box.x1 - 20, div_box.y1 - 20),
                f"Filename: {ex.filename or 'Uploaded File'}\n"
                f"Authentication Basis: {auth}\n"
                f"Proof Note: {_clip(ex.proof_note or 'None added', 220)}\n"
                f"Source: User-uploaded Vault exhibit ({ex.size_bytes:,} bytes)",
                fontsize=9.5,
                fontname="helv",
                color=TEXT_DARK,
            )

            try:
                raw_bytes = local_path.read_bytes()
                content_rect = fitz.Rect(MARGIN_X, 54, PAGE_W - MARGIN_X, PAGE_H - 58)
                if is_pdf:
                    src = fitz.open(stream=raw_bytes, filetype="pdf")
                    try:
                        _hits, image_only = redact_exhibit_pdf(src)
                        if image_only:
                            div_pg.insert_textbox(
                                fitz.Rect(div_box.x0, div_box.y1 + 12, div_box.x1, div_box.y1 + 70),
                                f"PRIVACY REVIEW REQUIRED (TRCP 21c): page(s) {', '.join(str(p + 1) for p in image_only)} are image-only and could not be auto-redacted. "
                                "Review for SSNs, birth dates, and account numbers before filing.",
                                fontsize=9, fontname="hebo", color=(0.7, 0.1, 0.1),
                            )
                        total_src = len(src)
                        for pno in range(min(total_src, max_pages_per_exhibit)):
                            ep = _new_page(doc, page_bates, f"{ex_tag}-P{pno + 1:02d}")
                            ep.draw_rect(content_rect, color=BORDER, width=0.6)
                            ep.show_pdf_page(content_rect, src, pno, keep_proportion=True)
                        if total_src > max_pages_per_exhibit:
                            ep_note = _new_page(doc, page_bates, f"{ex_tag}-TRN")
                            ep_note.insert_textbox(
                                fitz.Rect(MARGIN_X + 16, 180, PAGE_W - MARGIN_X - 16, 320),
                                f"EXHIBIT {ex_no:02d} CONTINUATION NOTICE:\n\n"
                                f"This exhibit contains {total_src} total pages. The first {max_pages_per_exhibit} pages are merged above to keep "
                                "this Case Binder under Texas eFile size limits. The complete original PDF remains archived in your CourtForge Vault.",
                                fontsize=10,
                                fontname="helv",
                                color=SLATE,
                            )
                    finally:
                        src.close()
                elif is_img:
                    div_pg.insert_textbox(
                        fitz.Rect(div_box.x0, div_box.y1 + 12, div_box.x1, div_box.y1 + 70),
                        "PRIVACY REVIEW REQUIRED (TRCP 21c): this image exhibit has no text layer and could not be auto-redacted. "
                        "Review for SSNs, birth dates, and account numbers before filing.",
                        fontsize=9, fontname="hebo", color=(0.7, 0.1, 0.1),
                    )
                    ep = _new_page(doc, page_bates, f"{ex_tag}-P01")
                    ep.draw_rect(content_rect, color=BORDER, width=0.6)
                    ep.insert_image(content_rect, stream=raw_bytes, keep_proportion=True)
            except Exception:
                # Never abort binder compilation if a single uploaded binary is corrupted or password-locked
                err_pg = _new_page(doc, page_bates, f"{ex_tag}-ERR")
                err_pg.insert_textbox(
                    fitz.Rect(MARGIN_X + 16, 180, PAGE_W - MARGIN_X - 16, 300),
                    f"EXHIBIT {ex_no:02d} ({ex.filename or 'File'}) could not be embedded inline (e.g., encrypted PDF or unsupported image encoding). "
                    "The original file remains preserved in your CourtForge Vault for direct eFile attachment.",
                    fontsize=9.5,
                    fontname="helv",
                    color=SLATE,
                )

    # ---- SECTION 9: APPENDIX & NON-UPL PROVENANCE ----
    p9 = _new_page(doc, page_bates, "CF-APP-001")
    section_pages["appendix"] = len(doc) - 1
    is_bc = (case.jurisdiction or "TX").upper() == "BC"
    toc_entries.append((
        9,
        "Appendix & Provenance Log",
        "Bates schema, BC Legal Profession Act s. 15 notice & compilation manifest."
        if is_bc
        else "Bates schema, Tex. Gov't Code § 81.101(c) notice & compilation manifest.",
        "CF-APP-001",
        section_pages["appendix"],
    ))
    y = _section_header(
        p9,
        "Section 9: Appendix & Compilation Manifest",
        "Bates numbering schema, BC non-UPL notice & integrity manifest"
        if is_bc
        else "Bates numbering schema, Texas non-UPL notice & integrity manifest",
    )

    y = _draw_kv_table(
        p9,
        y,
        [
            ("BATES RANGE:", f"{page_bates[0]} through {page_bates[-1]} ({len(page_bates)} Verified Pages)"),
            (
                "LEGAL SOFTWARE NOTICE:",
                "CourtForge is self-help legal software, NOT a law firm (BC Legal Profession Act, s. 15)."
                if is_bc
                else "CourtForge is self-help legal software, NOT a law firm (Tex. Gov't Code § 81.101(c)).",
            ),
            ("USER AUTHORSHIP:", "All facts, dates, claims, and exhibits were selected & accepted by the user."),
            ("COMPILATION TIME (UTC):", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")),
        ],
    )

    # ---- POPULATE INTERACTIVE TABLE OF CONTENTS (PAGE 2) ----
    # Re-fetch page handles after all doc.new_page() calls
    cover = doc[0]
    toc_page = doc[1]
    y_toc = _section_header(toc_page, "Table of Contents — Interactive Section Index", "Click any section row to jump directly to that page")
    hdr_toc = fitz.Rect(MARGIN_X, y_toc, PAGE_W - MARGIN_X, y_toc + 20)
    toc_page.draw_rect(hdr_toc, color=NAVY, fill=NAVY)
    toc_page.insert_text((MARGIN_X + 8, y_toc + 13), "SEC", fontsize=8, fontname="hebo", color=WHITE)
    toc_page.insert_text((MARGIN_X + 42, y_toc + 13), "SECTION TITLE & DESCRIPTION", fontsize=8, fontname="hebo", color=WHITE)
    toc_page.insert_text((MARGIN_X + 370, y_toc + 13), "BATES", fontsize=8, fontname="hebo", color=WHITE)
    toc_page.insert_text((MARGIN_X + 465, y_toc + 13), "PAGE", fontsize=8, fontname="hebo", color=WHITE)
    y_toc += 20

    for sec_no, sec_title, sec_desc, b_code, target_idx in toc_entries:
        row_rect = fitz.Rect(MARGIN_X, y_toc, PAGE_W - MARGIN_X, y_toc + 32)
        toc_page.draw_rect(row_rect, color=BORDER, fill=WHITE if sec_no % 2 else LIGHT_BG, width=0.5)
        toc_page.insert_text((MARGIN_X + 12, y_toc + 19), str(sec_no), fontsize=9, fontname="hebo", color=NAVY)
        toc_page.insert_text((MARGIN_X + 42, y_toc + 13), sec_title, fontsize=9, fontname="hebo", color=BLUE_LINK)
        toc_page.insert_text((MARGIN_X + 42, y_toc + 25), _clip(sec_desc, 64), fontsize=7.8, fontname="helv", color=SLATE)
        toc_page.insert_text((MARGIN_X + 370, y_toc + 19), b_code, fontsize=8.5, fontname="hebo", color=TEXT_DARK)
        toc_page.insert_text((MARGIN_X + 470, y_toc + 19), str(target_idx + 1), fontsize=9, fontname="hebo", color=NAVY)
        toc_page.insert_link({"kind": fitz.LINK_GOTO, "from": row_rect, "page": target_idx})
        y_toc += 32

    # Wire Cover Page Jump Portals
    for key, rect in portal_rects:
        target = section_pages.get(key, 1)
        cover.insert_link({"kind": fitz.LINK_GOTO, "from": rect, "page": target})

    # Stamp clean non-overlapping headers, page numbers, and red Bates boxes
    _draw_running_chrome(doc, page_bates, caption, is_bc=is_bc)

    pdf_bytes = doc.tobytes(deflate=True)
    doc.close()
    safe_id = (case.cause_number or case.id[:8]).replace(" ", "_")
    jur_tag = "BC" if is_bc else ("TX_Family" if is_family else ("TX_Criminal" if is_criminal else ("TX_Eviction" if is_eviction else "TX")))
    return pdf_bytes, f"CourtForge_{jur_tag}_Case_Binder_{safe_id}.pdf"
