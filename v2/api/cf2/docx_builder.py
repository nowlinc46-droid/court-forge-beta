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
    right.add_run(f"Â§   {court_line}\nÂ§\nÂ§\nÂ§   {county}, TEXAS\nÂ§")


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

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    plaintiff = " and ".join(p_names) if p_names else "Plaintiff"
    defendant = " and ".join(d_names) if d_names else "Defendant"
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
                    "Defendant reserves the right to attach an unsworn declaration under Tex. Civ. Prac. & Rem. Code Â§ 132.001."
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
                "This Court has jurisdiction pursuant to Tex. Gov't Code Â§ 27.031 because the amount in controversy "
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

        # 4. Damages & Relief Requested (exclude 'offer' reference amounts from claimed damages)
        money_facts = [f for f in facts if f.confirmed and f.kind == "money" and f.amount is not None]
        non_offers = [m for m in money_facts if (m.money_role or "") != "offer"]
        damages = [m for m in non_offers if (m.money_role or "") in ("demand", "expense")] or non_offers
        if damages:
            doc.add_heading("IV. DAMAGES & RELIEF REQUESTED", level=2)
            total = 0.0
            for m in damages:
                amt = float(m.amount or 0.0)
                total += amt
                doc.add_paragraph(f"â€¢ {_money(amt)} â€” {_clean(m.text)}")
            p_tot = doc.add_paragraph()
            p_tot.add_run(f"Total Monetary Relief Requested: {_money(total)}").bold = True

        # 5. Exhibits Referenced
        if exhibits:
            doc.add_heading("V. REFERENCED EXHIBITS", level=2)
            for ex in exhibits:
                aff = f" [Affidavit: {ex.affidavit_type.replace('_', ' ').title()}]" if ex.affidavit else ""
                doc.add_paragraph(f"â€¢ EX-{ex.locker_no:02d}: {_clean(ex.label or ex.filename)}{aff}")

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

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    plaintiff = " and ".join(p_names) if p_names else "Plaintiff"
    defendant = " and ".join(d_names) if d_names else "Defendant"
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
        doc.add_paragraph("â˜‘ I receive government benefits based on indigence (e.g., SNAP, Medicaid, SSI, TANF, WIC, or public housing).")
    if data.get("legal_aid"):
        doc.add_paragraph("â˜‘ I am being represented in this case by a legal aid provider or pro bono program.")
    if data.get("unable_to_afford"):
        doc.add_paragraph("â˜‘ I do not have sufficient income or assets to pay court costs without depriving myself or my household of basic necessities.")
    hh = data.get("household_size")
    if hh:
        doc.add_paragraph(f"Household size: {hh}")

    doc.add_heading("UNSWORN DECLARATION (TEX. CIV. PRAC. & REM. CODE Â§ 132.001)", level=2)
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

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    plaintiff = " and ".join(p_names) if p_names else "Plaintiff"
    defendant = " and ".join(d_names) if d_names else "Defendant"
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
            doc.add_paragraph("3. Servicemembers Civil Relief Act (50 U.S.C. Â§ 3931): Plaintiff attaches or states military status verification showing Defendant is not on active military duty.")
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


def build_m6_docx(
    doc_kind: str,
    case: Case,
    parties: list[Party],
    facts: list[Fact],
    exhibits: list[Exhibit],
) -> tuple[bytes, str]:
    """Generate clerk-acceptable Texas .docx packets for Stations 11, 12, 13, and 15."""
    doc = Document()
    for sec in doc.sections:
        sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Inches(1.0)
    style = doc.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)

    p_names = [p.name for p in parties if p.side == "plaintiff" and p.name]
    d_names = [p.name for p in parties if p.side == "defendant" and p.name]
    plaintiff = " and ".join(p_names) if p_names else "Plaintiff"
    defendant = " and ".join(d_names) if d_names else "Defendant"
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    role_label = (case.role or "Party").title()
    is_jp = case.court_tier == "jp"

    _add_caption(doc, case, plaintiff, defendant)
    doc.add_paragraph()

    def _title(text: str) -> None:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.bold = True
        r.underline = True

    if doc_kind == "jp_discovery_leave":
        _title("MOTION FOR LEAVE TO CONDUCT PRETRIAL DISCOVERY (TRCP 500.9)")
        doc.add_paragraph(
            f"NOW COMES {me.name if me and me.name else role_label}, appearing pro se, and respectfully requests "
            "that the Court grant leave to conduct limited, reasonable, and necessary pretrial discovery pursuant to "
            "Rule 500.9 of the Texas Rules of Civil Procedure."
        )
        filename = "TX_Motion_for_Leave_Discovery_TRCP500_9.docx"

    elif doc_kind == "initial_disclosures":
        _title("REQUIRED INITIAL DISCLOSURES (TRCP 194.2)")
        doc.add_paragraph(f"1. Correct Names of Parties: Plaintiff â€” {plaintiff}; Defendant â€” {defendant}.")
        witnesses = [p.name for p in parties if p.side == "witness" and p.name]
        doc.add_paragraph(f"2. Persons with Knowledge of Relevant Facts: {', '.join(witnesses) if witnesses else 'Parties to this suit.'}")
        doc.add_paragraph("3. Documents & Tangible Things Supporting Claims or Defenses:")
        for ex in exhibits:
            doc.add_paragraph(f"â€¢ EX-{ex.locker_no:02d}: {_clean(ex.label or ex.filename)}")
        if not exhibits:
            doc.add_paragraph("â€¢ To be supplemented from the Evidence Vault prior to trial.")
        filename = "TX_Initial_Disclosures_TRCP194_2.docx"

    elif doc_kind == "nonsuit":
        _title("NOTICE OF NONSUIT / AGREED DISMISSAL (TRCP 162)")
        doc.add_paragraph(
            f"Pursuant to Rule 162 of the Texas Rules of Civil Procedure, {me.name if me and me.name else role_label} "
            "notifies the Court that the parties have resolved this dispute and requests dismissal of this cause."
        )
        filename = "TX_Notice_of_Nonsuit_TRCP162.docx"

    elif doc_kind == "msj_response":
        _title("RESPONSE TO MOTION FOR SUMMARY JUDGMENT (TRCP 166a)")
        doc.add_paragraph(
            f"NOW COMES {me.name if me and me.name else role_label}, appearing pro se, and files this Response "
            "showing that genuine issues of material fact preclude summary judgment:"
        )
        for idx, f in enumerate([x for x in facts if x.confirmed and x.kind == "event"], start=1):
            doc.add_paragraph(f"{idx}. {_clean(f.text)}")
        if exhibits:
            doc.add_heading("SUMMARY JUDGMENT EVIDENCE ATTACHED", level=2)
            for ex in exhibits:
                doc.add_paragraph(f"â€¢ EX-{ex.locker_no:02d}: {_clean(ex.label or ex.filename)}")
        filename = "TX_MSJ_Response_TRCP166a.docx"

    elif doc_kind == "jury_demand":
        cite = "TRCP 504.1" if is_jp else "TRCP 216"
        _title(f"DEMAND FOR JURY TRIAL ({cite})")
        doc.add_paragraph(
            f"NOW COMES {me.name if me and me.name else role_label}, appearing pro se, and demands a trial by jury "
            f"in the above-styled cause pursuant to {cite} and tenders the required jury fee (or Statement of Inability under TRCP 145)."
        )
        filename = "TX_Jury_Demand.docx"

    elif doc_kind == "trial_binder":
        _title("TRIAL EXHIBIT & WITNESS LIST")
        doc.add_heading("I. EXHIBIT LIST", level=2)
        if exhibits:
            for idx, ex in enumerate(exhibits, start=1):
                aff = f" [Affidavit: {ex.affidavit_type.replace('_', ' ').title()}]" if ex.affidavit else ""
                doc.add_paragraph(f"{idx}. EX-{ex.locker_no:02d} â€” {_clean(ex.label or ex.filename)}{aff}")
        else:
            doc.add_paragraph("No exhibits uploaded yet.")
        doc.add_heading("II. WITNESS LIST", level=2)
        witnesses = [p for p in parties if p.side == "witness" and p.name]
        for idx, w in enumerate(witnesses, start=1):
            doc.add_paragraph(f"{idx}. {w.name}")
        if not witnesses:
            doc.add_paragraph(f"1. {me.name if me and me.name else role_label} (Party Witness)")
        filename = "TX_Trial_Exhibit_and_Witness_List.docx"

    elif doc_kind == "new_trial":
        cite = "TRCP 505.3" if is_jp else "TRCP 329b"
        _title(f"MOTION FOR NEW TRIAL ({cite})")
        doc.add_paragraph(
            f"NOW COMES {me.name if me and me.name else role_label}, appearing pro se, and moves the Court "
            f"pursuant to {cite} to set aside the judgment signed in this cause and grant a new trial in the interest of justice."
        )
        filename = "TX_Motion_for_New_Trial.docx"

    elif doc_kind == "notice_of_appeal":
        cite = "TRCP 506.1 (Trial De Novo to County Court)" if is_jp else "TRAP 25.1 & 26.1 (Court of Appeals)"
        _title(f"NOTICE OF APPEAL ({cite})")
        doc.add_paragraph(
            f"NOW COMES {me.name if me and me.name else role_label}, appearing pro se, and gives written notice "
            f"of intent to appeal the Final Judgment entered in this cause pursuant to {cite}."
        )
        filename = "TX_Notice_of_Appeal.docx"

    elif doc_kind == "abstract_of_judgment":
        _title("REQUEST FOR ABSTRACT OF JUDGMENT & WRIT OF EXECUTION")
        st = case.m6_state or {}
        amt = st.get("judgment_amount")
        amt_txt = f" in the principal amount of {_money(float(amt))}" if amt is not None else ""
        doc.add_paragraph(
            f"Pursuant to Tex. Prop. Code § 52.001 and TRCP 621, {me.name if me and me.name else role_label} "
            f"requests that the Clerk issue an Abstract of Judgment{amt_txt} "
            "(and Writ of Execution upon expiration of 30 days under TRCP 627)."
        )
        filename = "TX_Request_Abstract_of_Judgment.docx"

    else:
        raise ValueError(f"Unknown M6 document kind: {doc_kind}")

    _add_signature(doc, me, role_label)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue(), filename


def build_pleading_pdf(
    case: Case,
    parties: list[Party],
    facts: list[Fact],
    claims: list[ClaimDefense],
    exhibits: list[Exhibit],
) -> tuple[bytes, str]:
    """Generate a concise, clean 2-page max interactive fillable PDF matching Texas court standard.

    - Pure white 8.5x11 Letter size, Times-Roman / Times-Bold serif, generous 1-inch margins
    - Strictly 2 pages max — zero bloat, zero shaded boxes
    - Interactive AcroForm fillable text fields & checkboxes throughout
    """
    import re

    import fitz

    def add_line_field(page: fitz.Page, name: str, rect: fitz.Rect, value: str = "", multiline: bool = False) -> None:
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        w.field_name = name
        w.field_value = value
        w.rect = rect
        w.text_font = "TiRo"
        w.text_fontsize = 11
        w.border_color = (0.78, 0.78, 0.78) if multiline else (1.0, 1.0, 1.0)
        w.border_width = 0.5 if multiline else 0.0
        w.fill_color = (1.0, 1.0, 1.0)
        if multiline:
            w.field_flags = fitz.PDF_TX_FIELD_IS_MULTILINE
        else:
            page.draw_line((rect.x0, rect.y1), (rect.x1, rect.y1), color=(0.15, 0.15, 0.15), width=0.6)
        page.add_widget(w)

    def add_check(page: fitz.Page, name: str, x: float, y: float, checked: bool = False) -> None:
        w = fitz.Widget()
        w.field_type = fitz.PDF_WIDGET_TYPE_CHECKBOX
        w.field_name = name
        w.field_value = checked
        w.rect = fitz.Rect(x, y, x + 11, y + 11)
        w.border_color = (0.15, 0.15, 0.15)
        w.border_width = 0.8
        w.fill_color = (1.0, 1.0, 1.0)
        page.add_widget(w)

    p_list = [p for p in parties if p.side == "plaintiff" and p.name]
    d_list = [p for p in parties if p.side == "defendant" and p.name]
    p_names = ", ".join(p.name for p in p_list)
    d_names = ", ".join(p.name for p in d_list)
    p_addr = next((p.address for p in p_list if p.address), "")
    d_addr = next((p.address for p in d_list if p.address), "")
    me = next((p for p in parties if p.is_user and p.side == case.role), None)
    my_name = me.name if me and me.name else (p_names if case.role != "defendant" else d_names)
    my_addr = me.address if me and me.address else (p_addr if case.role != "defendant" else d_addr)
    my_email = me.email if me and me.email else ""

    tier_title = {
        "jp": "IN THE JUSTICE COURT,",
        "county": "IN THE COUNTY COURT AT LAW,",
        "district": "IN THE DISTRICT COURT,",
    }.get(case.court_tier or "", "IN THE TEXAS COURT,")
    raw_county = re.sub(r"\s+county\s*$", "", (case.county or "").strip(), flags=re.I)
    county_line = f"{(raw_county or '__________').upper()} COUNTY, TEXAS"

    pdf = fitz.open()
    # ── PAGE 1: Caption, Parties, Grounds/Summary, Notice, Service ──
    p1 = pdf.new_page(width=612, height=792)
    m = 72.0
    is_def = case.role == "defendant"

    p1.insert_text((m, 78), tier_title, fontsize=12, fontname="tibo")
    if case.court_name:
        p1.insert_text((m, 95), case.court_name.upper()[:56], fontsize=10.5, fontname="tibo")
    p1.insert_text((m, 112), county_line, fontsize=12, fontname="tibo")

    p1.insert_text((350, 134), "CASE NO.:", fontsize=11, fontname="tibo")
    add_line_field(p1, "case_number", fitz.Rect(415, 120, 540, 137), case.cause_number or "")

    doc_heading = "DEFENDANT'S ORIGINAL ANSWER" if is_def else "PLAINTIFF'S ORIGINAL PETITION"
    p1.insert_text((m, 158), doc_heading, fontsize=14, fontname="tibo")

    # PLAINTIFF
    p1.insert_text((m, 184), "PLAINTIFF", fontsize=13, fontname="tibo")
    p1.insert_text((m, 206), "Name:", fontsize=11, fontname="tibo")
    add_line_field(p1, "plaintiff_name", fitz.Rect(112, 192, 310, 209), p_names)
    p1.insert_text((318, 206), "Address:", fontsize=11, fontname="tibo")
    add_line_field(p1, "plaintiff_address", fitz.Rect(368, 192, 540, 209), p_addr)

    # DEFENDANTS
    p1.insert_text((m, 238), "DEFENDANT(S)", fontsize=13, fontname="tibo")
    p1.insert_text((m, 260), "Name:", fontsize=11, fontname="tibo")
    add_line_field(p1, "defendant_name", fitz.Rect(112, 246, 540, 263), d_names)

    # GROUNDS / BASIS (concise checkboxes + 1 fillable box)
    sec_title = "ANSWER & DEFENSES" if is_def else "GROUNDS / BASIS OF CLAIM"
    p1.insert_text((m, 302), sec_title, fontsize=15, fontname="tibo")

    claim_labels = [c.label for c in claims[:3]]
    if not claim_labels:
        claim_labels = ["General Denial (TRCP 92)", "Affirmative Defenses (TRCP 94)"] if is_def else ["Breach of Contract / Unpaid Debt", "Property Damage / Consumer Claim"]
    cy = 318.0
    for idx, lbl in enumerate(claim_labels, start=1):
        add_check(p1, f"ground_{idx}", m, cy, checked=bool(claims))
        p1.insert_text((m + 18, cy + 10), lbl[:72], fontsize=11, fontname="tibo")
        cy += 20.0

    # Short factual summary (capped cleanly to fit Page 1)
    event_lines = []
    for f in facts:
        if f.confirmed and f.kind == "event":
            dt = f.occurred_on.strftime("%b %d, %Y") + ": " if f.occurred_on else ""
            event_lines.append(f"{dt}{_clean(f.text)}")
    facts_summary = " ".join(event_lines[:4])[:520]
    add_line_field(p1, "grounds_facts", fitz.Rect(m, cy + 4, 540, cy + 94), facts_summary, multiline=True)

    # PRE-SUIT NOTICE
    ny = cy + 124.0
    p1.insert_text((m, ny), "PRE-SUIT NOTICE", fontsize=15, fontname="tibo")
    notice_txt = (
        f"Written pre-suit notice was delivered on {case.dtpa_notice_on.strftime('%B %d, %Y')}."
        if case.dtpa_notice_on
        else ""
    )
    add_line_field(p1, "presuit_notice", fitz.Rect(m, ny + 10, 540, ny + 52), notice_txt, multiline=True)

    # SERVICE OF CITATION / SERVICE
    sy = ny + 82.0
    p1.insert_text((m, sy), "SERVICE OF CITATION" if not is_def else "SERVICE ON OPPOSING PARTY", fontsize=15, fontname="tibo")
    svc_txt = f"Service requested at: {d_addr}" if d_addr and not is_def else ""
    add_line_field(p1, "service_address", fitz.Rect(m, sy + 10, 540, sy + 52), svc_txt, multiline=True)

    # ── PAGE 2: Relief Requested, Email Election, Declaration under Penalty of Perjury ──
    p2 = pdf.new_page(width=612, height=792)
    p2.insert_text((m, 96), "RELIEF REQUESTED", fontsize=16, fontname="tibo")
    p2.insert_text((m, 122), f"{'Defendant' if is_def else 'Plaintiff'} requests judgment for:", fontsize=11, fontname="tiro")

    money_facts = [f for f in facts if f.confirmed and f.kind == "money" and f.amount is not None and (f.money_role or "") != "offer"]
    total_amt = sum(float(f.amount or 0.0) for f in money_facts)
    relief_items = (
        ["Take-nothing judgment against Plaintiff", "Court costs", "Such other relief as Defendant may be entitled to"]
        if is_def
        else [
            f"Actual damages: {_money(total_amt)}" if total_amt > 0 else "Actual damages: $__________________",
            "Court costs",
            "Attorney's fees (if applicable)",
            "Interest at the statutory rate",
        ]
    )
    ry = 142.0
    for idx, item in enumerate(relief_items, start=1):
        add_check(p2, f"relief_{idx}", m + 14, ry, checked=True)
        p2.insert_text((m + 32, ry + 10), item, fontsize=11, fontname="tiro")
        ry += 20.0

    p2.insert_text((m, ry + 18), f"{'Defendant' if is_def else 'Plaintiff'} elects to receive documents by email at:", fontsize=11, fontname="tiro")
    add_line_field(p2, "service_email", fitz.Rect(326, ry + 5, 540, ry + 22), my_email)

    # DECLARATION UNDER PENALTY OF PERJURY (CPRC § 132.001)
    dy = ry + 64.0
    p2.insert_text((m, dy), "DECLARATION UNDER PENALTY OF PERJURY", fontsize=15, fontname="tibo")
    p2.insert_text((m, dy + 28), "My name is", fontsize=11, fontname="tiro")
    add_line_field(p2, "decl_name", fitz.Rect(130, dy + 15, 315, dy + 31), my_name)
    p2.insert_text((322, dy + 28), "My date of birth is", fontsize=11, fontname="tiro")
    add_line_field(p2, "decl_dob", fitz.Rect(416, dy + 15, 540, dy + 31), "")

    p2.insert_text((m, dy + 54), "My address is", fontsize=11, fontname="tiro")
    add_line_field(p2, "decl_address", fitz.Rect(142, dy + 41, 540, dy + 57), my_addr)

    p2.insert_text((m, dy + 84), "I declare under penalty of perjury that the foregoing is true and correct. Executed in", fontsize=11, fontname="tiro")
    add_line_field(p2, "decl_county", fitz.Rect(m, dy + 94, 210, dy + 111), raw_county)
    p2.insert_text((216, dy + 107), "County, Texas, on", fontsize=11, fontname="tiro")
    add_line_field(p2, "decl_date", fitz.Rect(308, dy + 94, 460, dy + 111), "")

    p2.insert_text((m, dy + 148), "Signature:", fontsize=11, fontname="tibo")
    add_line_field(p2, "signature", fitz.Rect(132, dy + 134, 355, dy + 152), "")
    add_line_field(p2, "printed_name", fitz.Rect(365, dy + 134, 540, dy + 152), my_name)

    pdf_name = "TX_Defendants_Original_Answer_Fillable.pdf" if is_def else "TX_Plaintiffs_Original_Petition_Fillable.pdf"
    return pdf.tobytes(), pdf_name


