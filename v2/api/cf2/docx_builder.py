"""Clerk-acceptable Texas court document (.docx) builder for Stations 6 and 7.

Enforces:
- Texas-only formatting (Justice Court TRCP Part V vs. County/District Parts I-III)
- Zero SHA/hash strings and zero raw [MISSING: ...] tokens
- TRCP 21c sensitive-data redaction on free-text body paragraphs
- 2-decimal USD formatting ($3,412.60)
- Complete TRCP 57 pro se signature block + TRCP 21a Certificate of Service (Defendant)
"""
from __future__ import annotations

import io
from datetime import date

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

from app.services.efile_preflight import redact_sensitive_text
from cf2.models import Case, ClaimDefense, Exhibit, Fact, Party

TIER_COURT_TITLE = {
    "jp": "IN THE JUSTICE COURT",
    "county": "IN THE COUNTY COURT AT LAW",
    "district": "IN THE DISTRICT COURT",
}


def _money(val: float | None) -> str:
    if val is None:
        return ""
    return f"${val:,.2f}"


def _clean(text: str) -> str:
    safe, _ = redact_sensitive_text((text or "").strip())
    return safe


def _add_caption(doc: Document, case: Case, plaintiff: str, defendant: str) -> None:
    cause = case.cause_number.strip() or "________________"
    county = (case.county or "____________").upper()
    if not county.endswith("COUNTY") and county != "____________":
        county = f"{county} COUNTY"
    court_line = (case.court_name or TIER_COURT_TITLE.get(case.court_tier, "IN THE COURT")).upper()

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"CAUSE NO. {cause}")
    r.bold = True

    tbl = doc.add_table(rows=1, cols=2)
    tbl.autofit = True
    left = tbl.cell(0, 0).paragraphs[0]
    left.add_run(f"{plaintiff.upper()},\n    Plaintiff,\n\nv.\n\n{defendant.upper()},\n    Defendant.")
    right = tbl.cell(0, 1).paragraphs[0]
    right.add_run(f"§   {court_line}\n§\n§\n§   {county}, TEXAS\n§")


def _add_signature(doc: Document, me: Party | None, role_label: str) -> None:
    doc.add_paragraph()
    p = doc.add_paragraph("Respectfully submitted,")
    p.paragraph_format.space_after = Pt(18)

    name = me.name if me and me.name else "Pro Se Party"
    sig = doc.add_paragraph()
    sig.add_run(f"/s/ {name}\n").bold = True
    sig.add_run(f"{name}, {role_label} (Pro Se)\n")
    if me and me.address:
        sig.add_run(f"{me.address}\n")
    if me and me.phone:
        sig.add_run(f"Telephone: {me.phone}\n")
    if me and me.email:
        sig.add_run(f"Email: {me.email}\n")


def build_pleading_docx(
    case: Case,
    parties: list[Party],
    facts: list[Fact],
    claims: list[ClaimDefense],
    exhibits: list[Exhibit],
) -> tuple[bytes, str]:
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1.0)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    plaintiff = next((p.name for p in parties if p.side == "plaintiff" and p.name), "Plaintiff")
    defendant = next((p.name for p in parties if p.side == "defendant" and p.name), "Defendant")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)

    _add_caption(doc, case, plaintiff, defendant)
    doc.add_paragraph()

    is_defendant = case.role == "defendant"
    title_text = "DEFENDANT'S ORIGINAL ANSWER" if is_defendant else "PLAINTIFF'S ORIGINAL PETITION"
    if is_defendant and any(c.kind == "counterclaim" for c in claims):
        title_text += " AND COUNTERCLAIM"

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = h.add_run(title_text)
    hr.bold = True
    hr.underline = True

    if is_defendant:
        doc.add_paragraph(
            f"TO THE HONORABLE JUDGE OF SAID COURT:\n"
            f"NOW COMES {defendant}, Defendant in the above-styled and numbered cause, appearing pro se, "
            f"and files this Original Answer to Plaintiff's Original Petition, and respectfully shows the Court:"
        )

        # 1. General Denial (TRCP 92)
        gen = [c for c in claims if c.code == "general_denial"]
        if gen or not claims:
            doc.add_heading("I. GENERAL DENIAL (TRCP 92)", level=2)
            doc.add_paragraph(
                "Pursuant to Rule 92 of the Texas Rules of Civil Procedure, Defendant generally denies each and every, "
                "all and singular, the material allegations contained in Plaintiff's Original Petition and demands "
                "strict proof thereof by a preponderance of the credible evidence as required by Texas law."
            )

        # 2. Verified Denials (TRCP 93 / 185)
        verified = [c for c in claims if c.code in ("verified_denial", "lack_of_standing")]
        if verified:
            doc.add_heading("II. SPECIFIC & VERIFIED DENIALS (TRCP 93 / TRCP 185)", level=2)
            for v in verified:
                doc.add_paragraph(
                    f"Defendant specifically denies {v.label.lower()} ({v.rule_cite}). "
                    "Defendant reserves the right to attach an unsworn declaration under Tex. Civ. Prac. & Rem. Code § 132.001."
                )

        # 3. Affirmative Defenses (TRCP 94)
        aff = [c for c in claims if c.kind == "defense" and c.code not in ("general_denial", "verified_denial", "lack_of_standing")]
        if aff:
            doc.add_heading("III. AFFIRMATIVE DEFENSES (TRCP 94)", level=2)
            for idx, a in enumerate(aff, start=1):
                doc.add_paragraph(f"{idx}. {a.label} ({a.rule_cite}).")

        # 4. Counterclaims (TRCP 97)
        counters = [c for c in claims if c.kind == "counterclaim"]
        if counters:
            doc.add_heading("IV. COUNTERCLAIM (TRCP 97)", level=2)
            for c in counters:
                doc.add_paragraph(f"Defendant asserts a counterclaim for {c.label} ({c.rule_cite}).")

        # 5. Factual Background
        events = [f for f in facts if f.confirmed and f.kind == "event"]
        if events:
            doc.add_heading("FACTUAL BACKGROUND", level=2)
            for idx, ev in enumerate(events, start=1):
                prefix = f"[{ev.occurred_on.isoformat()}] " if ev.occurred_on else ""
                doc.add_paragraph(f"{idx}. {prefix}{_clean(ev.text)}")

        # 6. Prayer
        doc.add_heading("PRAYER", level=2)
        doc.add_paragraph(
            "WHEREFORE, PREMISES CONSIDERED, Defendant prays that Plaintiff take nothing by this suit, "
            "that Defendant recover all costs of court, and for such other and further relief to which Defendant may be justly entitled."
        )
        _add_signature(doc, me, "Defendant")

        # 7. TRCP 21a Certificate of Service
        doc.add_heading("CERTIFICATE OF SERVICE (TRCP 21a)", level=2)
        doc.add_paragraph(
            f"I certify that a true and correct copy of this Original Answer was served on {plaintiff} "
            f"(or Plaintiff's attorney of record) on {date.today().strftime('%B %d, %Y')} in accordance with "
            "Rule 21a of the Texas Rules of Civil Procedure via eFileTexas electronic service, certified mail, or email."
        )
        p_cert = doc.add_paragraph()
        p_cert.add_run(f"/s/ {me.name if me and me.name else defendant}").bold = True
        filename = "TX_Defendants_Original_Answer.docx"

    else:
        # Plaintiff Original Petition
        doc.add_paragraph(
            f"TO THE HONORABLE JUDGE OF SAID COURT:\n"
            f"NOW COMES {plaintiff}, Plaintiff in the above-styled and numbered cause, appearing pro se, "
            f"complaining of {defendant}, Defendant, and respectfully shows the Court as follows:"
        )

        # 1. Discovery / Relief Band
        if case.court_tier in ("county", "district"):
            doc.add_heading("I. DISCOVERY CONTROL PLAN & RELIEF (TRCP 190 & TRCP 47)", level=2)
            doc.add_paragraph(
                "Plaintiff intends to conduct discovery under Level 1 or Level 2 of Rule 190 of the Texas Rules of Civil Procedure "
                "and seeks monetary relief within the jurisdictional limits of this Court pursuant to TRCP 47."
            )
        else:
            doc.add_heading("I. JURISDICTION & VENUE (TRCP 502.2)", level=2)
            doc.add_paragraph(
                "This Court has jurisdiction pursuant to Tex. Gov't Code § 27.031 because the amount in controversy "
                "is $20,000.00 or less, excluding statutory interest and court costs."
            )

        # 2. Factual Background
        events = [f for f in facts if f.confirmed and f.kind == "event"]
        doc.add_heading("II. FACTUAL BACKGROUND", level=2)
        if events:
            for idx, ev in enumerate(events, start=1):
                prefix = f"[{ev.occurred_on.isoformat()}] " if ev.occurred_on else ""
                doc.add_paragraph(f"{idx}. {prefix}{_clean(ev.text)}")
        else:
            doc.add_paragraph("Plaintiff brings this civil action based on the facts and exhibits referenced below.")

        # 3. Causes of Action
        doc.add_heading("III. CAUSES OF ACTION", level=2)
        for idx, c in enumerate(claims, start=1):
            doc.add_paragraph(f"{idx}. {c.label} ({c.rule_cite}).")

        # 4. Damages & Relief Requested (filter demand/expense first so offers are not double-counted)
        money_facts = [f for f in facts if f.confirmed and f.kind == "money" and f.amount is not None]
        damages = [m for m in money_facts if (m.money_role or "") in ("demand", "expense")] or money_facts
        if damages:
            doc.add_heading("IV. DAMAGES & RELIEF REQUESTED", level=2)
            total = 0.0
            for m in damages:
                amt = float(m.amount or 0.0)
                total += amt
                doc.add_paragraph(f"• {_money(amt)} — {_clean(m.text)}")
            p_tot = doc.add_paragraph()
            p_tot.add_run(f"Total Monetary Relief Requested: {_money(total)}").bold = True

        # 5. Exhibits Referenced
        if exhibits:
            doc.add_heading("V. REFERENCED EXHIBITS", level=2)
            for ex in exhibits:
                aff = f" [Affidavit: {ex.affidavit_type.replace('_', ' ').title()}]" if ex.affidavit else ""
                doc.add_paragraph(f"• EX-{ex.locker_no:02d}: {_clean(ex.label or ex.filename)}{aff}")

        # 6. Prayer
        doc.add_heading("PRAYER", level=2)
        doc.add_paragraph(
            f"WHEREFORE, PREMISES CONSIDERED, Plaintiff prays that Defendant {defendant} be cited to appear and answer herein, "
            "and that upon final hearing Plaintiff have judgment against Defendant for actual damages, court costs, "
            "post-judgment interest as allowed by law, and such other relief to which Plaintiff may be justly entitled."
        )
        _add_signature(doc, me, "Plaintiff")
        filename = "TX_Plaintiffs_Original_Petition.docx"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), filename


def build_trcp145_docx(case: Case, parties: list[Party]) -> tuple[bytes, str]:
    """Generate a Statement of Inability to Afford Payment of Court Costs (TRCP 145)."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1.0)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    plaintiff = next((p.name for p in parties if p.side == "plaintiff" and p.name), "Plaintiff")
    defendant = next((p.name for p in parties if p.side == "defendant" and p.name), "Defendant")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)

    _add_caption(doc, case, plaintiff, defendant)
    doc.add_paragraph()

    h = doc.add_paragraph()
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    hr = h.add_run("STATEMENT OF INABILITY TO AFFORD PAYMENT OF COURT COSTS (TRCP 145)")
    hr.bold = True
    hr.underline = True

    data = case.fee_waiver_data or {}
    doc.add_paragraph(
        f"I, {me.name if me and me.name else 'Declarant'}, declare under penalty of perjury that I cannot afford "
        "to pay court costs in this case pursuant to Rule 145 of the Texas Rules of Civil Procedure."
    )
    doc.add_heading("BASIS FOR INABILITY TO AFFORD COURT COSTS", level=2)
    if data.get("public_benefits"):
        doc.add_paragraph("☑ I receive government benefits based on indigence (e.g., SNAP, Medicaid, SSI, TANF, WIC, or public housing).")
    if data.get("legal_aid"):
        doc.add_paragraph("☑ I am being represented in this case by a legal aid provider or pro bono program.")
    if data.get("unable_to_afford"):
        doc.add_paragraph("☑ I do not have sufficient income or assets to pay court costs without depriving myself or my household of basic necessities.")
    hh = data.get("household_size")
    if hh:
        doc.add_paragraph(f"Household size: {hh}")

    doc.add_heading("UNSWORN DECLARATION (TEX. CIV. PRAC. & REM. CODE § 132.001)", level=2)
    doc.add_paragraph(
        f"My name is {me.name if me and me.name else '________________'}, and my address is "
        f"{me.address if me and me.address else '________________'}. "
        "I declare under penalty of perjury that the foregoing is true and correct."
    )
    doc.add_paragraph(f"Executed in {case.county or 'Texas'} on {date.today().strftime('%B %d, %Y')}.")
    _add_signature(doc, me, (case.role or "Party").title())

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), "TX_Statement_of_Inability_TRCP145.docx"


def build_default_or_set_aside_docx(case: Case, parties: list[Party]) -> tuple[bytes, str]:
    """Station 10: Plaintiff Motion for Default Judgment (TRCP 239/503.1) OR Defendant Craddock Motion to Set Aside."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1.0)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    plaintiff = next((p.name for p in parties if p.side == "plaintiff" and p.name), "Plaintiff")
    defendant = next((p.name for p in parties if p.side == "defendant" and p.name), "Defendant")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    data = case.default_packet or {}

    _add_caption(doc, case, plaintiff, defendant)
    doc.add_paragraph()

    if case.role == "defendant":
        h = doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = h.add_run("DEFENDANT'S MOTION TO SET ASIDE DEFAULT JUDGMENT AND FOR NEW TRIAL")
        hr.bold = True
        hr.underline = True

        rule_cite = "TRCP 505.3" if case.court_tier == "jp" else "TRCP 329b"
        doc.add_paragraph(
            f"NOW COMES {defendant}, Defendant pro se, and moves the Court pursuant to {rule_cite} and "
            "Craddock v. Sunshine Bus Lines, Inc. to set aside the default judgment entered in this cause and grant a new trial:"
        )
        doc.add_heading("CRADDOCK ELEMENTS", level=2)
        if data.get("accident_mistake"):
            doc.add_paragraph("1. Defendant's failure to answer before judgment was the result of accident or mistake, not intentional or the result of conscious indifference.")
        if data.get("meritorious_defense"):
            doc.add_paragraph("2. Defendant has a meritorious defense to Plaintiff's claims supported by facts and exhibits.")
        if data.get("no_delay"):
            doc.add_paragraph("3. Granting a new trial will not cause undue delay or otherwise injure Plaintiff.")

        doc.add_heading("PRAYER", level=2)
        doc.add_paragraph("Defendant prays that the Court set aside the default judgment, reinstate this cause on the docket, and grant a new trial.")
        _add_signature(doc, me, "Defendant")
        filename = "TX_Motion_to_Set_Aside_Default_Judgment.docx"
    else:
        h = doc.add_paragraph()
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hr = h.add_run("PLAINTIFF'S MOTION FOR DEFAULT JUDGMENT")
        hr.bold = True
        hr.underline = True

        rule_cite = "TRCP 503.1" if case.court_tier == "jp" else "TRCP 239"
        doc.add_paragraph(
            f"NOW COMES {plaintiff}, Plaintiff pro se, and moves the Court for Default Judgment against Defendant {defendant} "
            f"pursuant to {rule_cite}:"
        )
        doc.add_heading("BASIS FOR DEFAULT JUDGMENT", level=2)
        doc.add_paragraph("1. Defendant was duly served with citation and a copy of Plaintiff's Original Petition, and the Return of Service has been on file with the Clerk as required by law.")
        doc.add_paragraph("2. Defendant failed to file a written Answer before the statutory deadline.")
        if data.get("scra_checked"):
            doc.add_paragraph("3. Servicemembers Civil Relief Act (50 U.S.C. § 3931): Plaintiff attaches or states military status verification showing Defendant is not on active military duty.")
        if data.get("last_known_address"):
            doc.add_paragraph("4. Certificate of Last Known Address (TRCP 239a): Plaintiff certifies Defendant's last known mailing address for the Clerk's notice.")
        dmg = data.get("damages_type", "liquidated")
        if dmg == "unliquidated":
            doc.add_paragraph("5. Unliquidated Damages (TRCP 243): Plaintiff requests an evidentiary hearing to prove damages.")
        else:
            doc.add_paragraph("5. Liquidated Damages (TRCP 241): Damages are proved by written instrument and records on file.")

        doc.add_heading("PRAYER", level=2)
        doc.add_paragraph("Plaintiff prays that the Court enter Default Judgment against Defendant for the relief requested in Plaintiff's Original Petition and court costs.")
        _add_signature(doc, me, "Plaintiff")
        filename = "TX_Motion_for_Default_Judgment.docx"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), filename

