"""Court-formatted DRAFT — NOT FILED .docx pleading generator (EN court format + optional ES review summary)."""
from __future__ import annotations

import io
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.db.models import CaseRecord
from app.services.cartridge_loader import get_rule
from app.services.case_truth import build_case_truth
from app.services.evidence_vault import sanitize_export_token
from app.services.proceeding_profiles import get_proceeding_profile


TEMPLATE_META = {
    "original_answer": {
        "title": "DEFENDANT'S ORIGINAL ANSWER AND AFFIRMATIVE DEFENSES",
        "rule_key": "answer_deadline",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN — NO PRESENTAR ESTA SECCIÓN AL TRIBUNAL): "
            "Este borrador estructura tu Respuesta Escrita conforme a la regla procesal aplicable de tu estado "
            "y vincula tus pruebas selladas con código Bates. Reemplaza cada campo [MISSING: ...] "
            "antes de presentarlo en la Secretaría (Clerk's Office)."
        ),
    },
    "original_petition": {
        "title": "PLAINTIFF'S ORIGINAL PETITION / COMPLAINT",
        "rule_key": "answer_deadline",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Este borrador presenta tu Demanda / Petición inicial "
            "resumiendo los hechos, reclamos y pruebas selladas con código Bates."
        ),
    },
    "family_response": {
        "title": "RESPONDENT'S / PETITIONER'S FAMILY LAW PLEADING & DISCLOSURE NOTICE",
        "rule_key": "answer_deadline",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Borrador para caso familiar. RECUERDA usar solo iniciales "
            "para menores de edad (nunca nombres completos ni fechas de nacimiento)."
        ),
    },
    "criminal_discovery": {
        "title": "DEFENDANT'S MOTION FOR DISCOVERY, BRADY EXCULPATORY EVIDENCE, AND PRESERVATION",
        "rule_key": "evidence_auth",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Solicitud de descubrimiento de pruebas y evidencia exculpatoria "
            "(Brady). No incluye admisiones de hechos y protege tu derecho constitucional bajo la 5.ª y 6.ª Enmienda."
        ),
    },
    "fee_waiver": {
        "title": "STATEMENT OF INABILITY TO AFFORD PAYMENT OF COURT COSTS / FEE WAIVER",
        "rule_key": "fee_waiver",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Este borrador solicita al tribunal eximir las "
            "cuotas de presentación por dificultad económica. Verifica si tu tribunal exige su formulario "
            "oficial estatal junto con este documento."
        ),
    },
    "jury_demand": {
        "title": "WRITTEN DEMAND FOR JURY TRIAL",
        "rule_key": "jury_demand",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Este borrador solicita formalmente un juicio con "
            "jurado. Recuerda pagar la cuota de jurado o presentar tu solicitud de exención de cuotas "
            "antes del plazo legal."
        ),
    },
    "exhibit_list": {
        "title": "PRO SE PRE-HEARING EXHIBIT LIST AND AUTHENTICATION INDEX",
        "rule_key": "evidence_auth",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN): Lista organizada de tus pruebas numeradas (EX-001, "
            "EX-002...) con su huella criptográfica SHA-256 para entregar al tribunal y a la parte contraria."
        ),
    },
    "notice_of_appeal": {
        "title": "PRO SE NOTICE OF APPEAL AND REQUEST FOR APPELLATE RECORD",
        "rule_key": "appeal_deadline",
        "es_summary": (
            "RESUMEN EN ESPAÑOL (SOLO PARA REVISIÓN — NO PRESENTAR ESTA SECCIÓN): Este borrador inicial "
            "notifica tu intención de apelar la sentencia final y solicita el expediente del secretario y "
            "la transcripción de la audiencia. Verifica si tu tribunal exige un formulario oficial estatal "
            "(como APP-002/APP-102 en California o fianza/exención de cuotas en Texas)."
        ),
    },
}


def generate_draft_docx(
    case: CaseRecord,
    cartridge: dict,
    template_id: str = "original_answer",
    include_spanish_summary: bool = True,
) -> tuple[bytes, str]:
    meta = TEMPLATE_META.get(template_id, TEMPLATE_META["original_answer"])
    rule = get_rule(cartridge, meta["rule_key"])
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")

    doc = Document()
    juris_id = str(cartridge.get("id") or "")
    is_california = juris_id == "ca_ccp"
    is_texas = juris_id == "tx_trcp"

    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.25 if is_california else 1.0)
        section.right_margin = Inches(1.0)

        # True California CRC 2.108 28-line numbered pleading paper (native Word line numbering!)
        if is_california:
            sectPr = section._sectPr
            lnNumType = OxmlElement("w:lnNumType")
            lnNumType.set(qn("w:countBy"), "1")
            lnNumType.set(qn("w:start"), "1")
            lnNumType.set(qn("w:restart"), "newPage")
            lnNumType.set(qn("w:distance"), "360")
            sectPr.append(lnNumType)

        hdr = section.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        hrun = hdr.add_run("DRAFT — NOT FILED  |  PRO SE PREPARATION DOCUMENT  |  VERIFY ALL [MISSING] FIELDS")
        hrun.bold = True
        hrun.font.size = Pt(9)
        hrun.font.color.rgb = RGBColor(0xA6, 0x28, 0x24)

    if is_california:
        normal_style = doc.styles["Normal"]
        normal_style.font.name = "Times New Roman"
        normal_style.font.size = Pt(12)
        normal_style.paragraph_format.line_spacing = Pt(24)

    # Caption Block (Authentic Texas § two-column caption table for tx_trcp — NO duplicate centered header; formal centered caption otherwise)
    party_a_suffix = (
        ""
        if proc["id"] == "criminal_defense"
        and any(k in (case.plaintiff_name or "").lower() for k in ("state of", "people of", "united states"))
        else f", {proc['party_a_label']}"
    )
    show_cartridge_sub = proc["id"] not in ("criminal_defense", "administrative") and juris_id != "us_univ"
    if is_texas:
        tbl = doc.add_table(rows=1, cols=3)
        tbl.autofit = False
        c0, c1, c2 = tbl.rows[0].cells
        c0.width = Inches(3.2)
        c1.width = Inches(0.35)
        c2.width = Inches(2.95)
        p0 = c0.paragraphs[0]
        p0.add_run(f"{case.plaintiff_name}{party_a_suffix}\n\n").bold = True
        p0.add_run("v.\n\n")
        p0.add_run(f"{case.defendant_name}, {proc['party_b_label']}").bold = True
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p1.add_run("§\n§\n§\n§\n§\n§")
        p2 = c2.paragraphs[0]
        p2.add_run(f"IN THE {case.court_name.upper()}\n\n").bold = True
        p2.add_run(f"CAUSE NO. {case.case_number}\n")
        if show_cartridge_sub:
            p2.add_run(f"({cartridge.get('name', 'Texas Civil Court')})")
    else:
        cap = doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        case_prefix = "CASE NO." if (is_california or juris_id == "fed_frcp") else "CAUSE / CASE NO."
        crun = cap.add_run(f"{case_prefix} {case.case_number}\n")
        crun.bold = True
        crun.font.size = Pt(12)

        court_p = doc.add_paragraph()
        court_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        court_hdr = case.court_name.upper() if is_california else f"IN THE {case.court_name.upper()}"
        if show_cartridge_sub:
            court_hdr += f"\n({cartridge.get('name', 'Civil Court')})"
        court_p.add_run(court_hdr).bold = True

        parties = doc.add_paragraph()
        parties.add_run(f"{case.plaintiff_name}{party_a_suffix}\n").bold = True
        parties.add_run("v.\n")
        parties.add_run(f"{case.defendant_name}, {proc['party_b_label']}\n").bold = True

    # Derive active filing party consistently from template_id + proceeding_type + party_role
    is_party_a_filer = (
        template_id == "original_petition"
        or proc["id"] in ("civil_plaintiff", "administrative")
        or (proc["id"] in ("business_litigation", "family") and getattr(case, "party_role", "defendant") == "plaintiff")
    )
    filing_party_name = case.plaintiff_name if is_party_a_filer else case.defendant_name

    # Role- & Track-Specific Document Title
    doc_title = meta["title"]
    if template_id == "family_response":
        doc_title = (
            "PETITIONER'S FAMILY LAW PLEADING & DISCLOSURE NOTICE"
            if is_party_a_filer
            else "RESPONDENT'S FAMILY LAW PLEADING & DISCLOSURE NOTICE"
        )
    elif template_id == "fee_waiver" and proc["id"] == "criminal_defense":
        doc_title = "DEFENDANT'S AFFIDAVIT OF INDIGENCE & REQUEST FOR COURT-APPOINTED COUNSEL"
    elif template_id == "notice_of_appeal" and proc["id"] == "administrative":
        doc_title = "CLAIMANT'S REQUEST FOR ADMINISTRATIVE APPEAL / AGENCY RECORD REVIEW"

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    trun = title_p.add_run(f"\n{doc_title}\n(DRAFT — NOT FILED)\n")
    trun.bold = True
    trun.font.size = Pt(12)

    # Strict provenance rule citations by template (NEVER cite civil discovery rules in criminal motions or Justice Court rules in Family Law!)
    ans_dl = next((d for d in truth.deadlines if d.id == "original_answer"), None)
    appeal_dl = next((d for d in truth.deadlines if d.id == "notice_of_appeal"), None)
    crim_disc_map = {
        "tx_trcp": "Tex. Code Crim. Proc. Art. 39.14 (Michael Morton Act)",
        "fed_frcp": "Fed. R. Crim. P. 16",
        "ca_ccp": "Cal. Penal Code § 1054.1",
        "us_univ": "[NOT SOURCED FOR THIS STATE — verify applicable criminal discovery statute]",
    }
    crim_fw_map = {
        "tx_trcp": "Tex. Code Crim. Proc. Art. 26.04 & 1.051 (Texas Indigent Criminal Defense)",
        "fed_frcp": "18 U.S.C. § 3006A (Criminal Justice Act / CJA Form 23) & 28 U.S.C. § 1915",
        "ca_ccp": "Cal. Penal Code § 987 & Cal. Gov. Code § 68630 (Public Defender / Appointed Counsel)",
        "us_univ": "U.S. Const. Amend. VI (Gideon v. Wainwright — Right to Appointed Counsel if Indigent)",
    }
    pleading_rule = get_rule(cartridge, "answer_pleading_rule")
    if template_id == "criminal_discovery":
        intro_citation = f"Brady v. Maryland, 373 U.S. 83 (1963) and {crim_disc_map.get(juris_id, crim_disc_map['us_univ'])}"
    elif template_id == "family_response":
        intro_citation = "[NOT SOURCED FOR FAMILY CODE — verify applicable State Family Code & Local Rules]"
    elif template_id == "original_petition":
        pet_rule_map = {
            "tx_trcp": "Tex. R. Civ. P. 47 & 502.2 (Texas Original Petition / Justice Court Claim)",
            "fed_frcp": "Fed. R. Civ. P. 8(a) (Federal Short & Plain Statement of Claim)",
            "ca_ccp": "Cal. Civ. Proc. Code § 425.10 (California Civil Complaint)",
        }
        intro_citation = pet_rule_map.get(juris_id, "[NOT SOURCED FOR THIS STATE — verify State Pleading Rules]")
    elif template_id == "fee_waiver" and proc["id"] == "criminal_defense":
        intro_citation = crim_fw_map.get(juris_id, crim_fw_map["us_univ"])
    elif template_id == "notice_of_appeal":
        intro_citation = (
            appeal_dl.rule_citation
            if appeal_dl
            else next((a.rule_citation for a in truth.ripeness_actions if a.id == "notice_of_appeal"), rule["citation"])
        )
    elif template_id == "original_answer" and ans_dl:
        intro_citation = ans_dl.rule_citation
    elif template_id == "exhibit_list" and proc["id"] == "administrative":
        intro_citation = "[NOT SOURCED — Administrative Agency Hearing Evidence Rules]"
    else:
        intro_citation = rule["citation"]

    # Procedural Rule Reference
    intro = doc.add_paragraph()
    intro.add_run("TO THE HONORABLE COURT:\n\n").bold = True
    intro.add_run(
        f"NOW COMES {filing_party_name}, "
        f"appearing Pro Se (self-represented), and respectfully submits this draft filing prepared "
        f"under {intro_citation}."
    )

    if template_id == "original_answer":
        doc.add_paragraph(
            f"1. APPLICABLE PLEADING RULE ({pleading_rule['citation']}): {pleading_rule['text']}"
        )
        doc.add_paragraph(
            "2. PARTY'S RESPONSE TO ALLEGATIONS: [MISSING: ENTER_SPECIFIC_ADMISSIONS_DENIALS_OR_PERMITTED_DENIAL_PER_STATE_RULE]"
        )
        doc.add_paragraph(
            "3. VERIFIED DOCUMENT DISCREPANCIES (FROM USER'S ACCEPTED RECORDS ONLY):"
        )
        accepted_conflicts = [cf for cf in case.conflicts if (getattr(cf, "status", "accepted") or "accepted") == "accepted"]
        if accepted_conflicts:
            for idx, cf in enumerate(accepted_conflicts, 1):
                doc.add_paragraph(
                    f"   ({idx}) [{cf.category}] Opposing assertion: \"{cf.opposing_claim}\" — "
                    f"Rebutted by: {cf.evidence_rebuttal} (Ref: {cf.linked_bates or '[MISSING: EXHIBIT_REF]'})."
                )
        else:
            doc.add_paragraph("   [MISSING: NO_ACCEPTED_CONFLICTS_OR_AFFIRMATIVE_DEFENSES_YET]")

    elif template_id == "original_petition":
        doc.add_paragraph(
            f"1. PROCEDURAL BASIS ({intro_citation}): Verify jurisdiction, venue, and pleading requirements under your court's civil rules."
        )
        doc.add_paragraph("2. FACTUAL ALLEGATIONS & RELIEF REQUESTED: [MISSING: STATEMENT_OF_FACTS_AND_RELIEF].")

    elif template_id == "family_response":
        doc.add_paragraph(
            "1. APPEARANCE & PRIVACY NOTICE ([NOT SOURCED FOR FAMILY CODE — verify State Family Code]): "
            "Party appears Pro Se in this Family Law proceeding. "
            "All minor children must be identified by initials ONLY ([MISSING: MINOR_INITIALS_OR_NA])."
        )
        doc.add_paragraph("2. POSITION ON ORDERS & DISCLOSURES: [MISSING: REQUESTED_ORDERS_AND_FINANCIAL_SUMMARY].")

    elif template_id == "criminal_discovery":
        crim_cite = crim_disc_map.get(juris_id, crim_disc_map["us_univ"])
        doc.add_paragraph(
            f"1. CONSTITUTIONAL & PROCEDURAL AUTHORITY: Pursuant to Brady v. Maryland, 373 U.S. 83 (1963) and "
            f"applicable criminal discovery rules ({crim_cite}), Defendant requests production and preservation "
            f"of the records itemized below and any exculpatory or impeachment evidence required by law:"
        )
        accepted_disc = [
            d for d in (getattr(case, "discovery_items", []) or []) if d.status in ("accepted", "received")
        ]
        if accepted_disc:
            for idx, di in enumerate(accepted_disc, 1):
                doc.add_paragraph(
                    f"   ({idx}) {di.item_title} (Source Ref: {di.source_bates or '[UPLOADED RECORD]'})"
                )
        else:
            doc.add_paragraph("   [MISSING: SPECIFY_REQUESTED_RECORDS_FROM_CASE_FILE]")
        doc.add_paragraph(
            "2. RESERVATION OF CONSTITUTIONAL RIGHTS: Nothing in this filing waives Defendant's Fifth Amendment "
            "privilege against self-incrimination or Sixth Amendment right to counsel."
        )

    elif template_id == "fee_waiver":
        if proc["id"] == "criminal_defense":
            doc.add_paragraph(
                f"1. CONSTITUTIONAL & STATUTORY AUTHORITY ({intro_citation}): Defendant is financially unable "
                "to retain private defense counsel or pay court/transcript costs and respectfully requests court-appointed counsel and waiver of indigent fees."
            )
        else:
            doc.add_paragraph(
                f"1. GOVERNING RULE ({intro_citation}): {rule['text']}"
            )
        doc.add_paragraph(
            "2. SWORN FINANCIAL STATEMENT (USER-SUPPLIED ONLY): "
            "Monthly Net Income: [MISSING: MONTHLY_INCOME] | "
            "Monthly Essential Expenses: [MISSING: MONTHLY_EXPENSES] | "
            "Public Benefits (if any): [MISSING: BENEFITS_OR_NONE] | "
            "Hardship Statement: [MISSING: USER_SWORN_HARDSHIP_STATEMENT]."
        )

    elif template_id == "jury_demand":
        doc.add_paragraph(
            f"1. GOVERNING RULE ({rule['citation']}): {rule['text']}"
        )
        fee_status_txt = (
            "Fee Waiver / Statement of Inability to Pay already logged on file — verify clerk applied waiver to jury fee."
            if case.fee_waiver_filed
            else "[MISSING: CONFIRM_JURY_FEE_PAYMENT_OR_FEE_WAIVER_FILING]"
        )
        doc.add_paragraph(f"2. JURY DEMAND & FEE / WAIVER STATUS: {fee_status_txt}")

    elif template_id == "notice_of_appeal":
        doc.add_paragraph(
            f"1. NOTICE OF APPEAL ({intro_citation}): {filing_party_name} gives timely written notice of appeal "
            f"from the final judgment / decision entered on {truth.judgment_date_display} "
            f"(computed window: {appeal_dl.display_label if appeal_dl else '[VERIFY OFFICIAL COURT NOTICE]'})."
        )
        form_hint = (
            "California Official Forms Checklist: Verify Judicial Council Forms APP-002 (Unlimited) or APP-102 (Limited) / CR-120 or CR-132 (Criminal), APP-003 (Record Designation), and FW-001 (Fee Waiver)."
            if is_california
            else (
                "Texas Appeal Checklist: Verify appellate filing fee or TRCP 145 Statement of Inability, Appeal Bond / Cash Deposit (Justice Court TRCP 506.1 / 510.9 Eviction 5-day bond + rent deposit), and Clerk's / Reporter's Record requests."
                if is_texas
                else "Appellate Checklist: Verify official court Notice of Appeal form, filing fee or IFP Fee Waiver, and written requests for the Clerk's Record and Reporter's Transcript."
            )
        )
        doc.add_paragraph(f"2. APPELLATE RECORD & FORM CHECKLIST: {form_hint}")
        doc.add_paragraph("3. PRESERVED HEARING OBJECTIONS & RULINGS ON RECORD:")
        obj_rows = getattr(case, "objection_logs", []) or []
        if obj_rows:
            for idx, o in enumerate(obj_rows, 1):
                doc.add_paragraph(
                    f"   ({idx}) {o.hearing_date or 'Hearing'} — {o.motion_or_objection} "
                    f"[Ruling: {o.ruling.upper()}]"
                    + (f" (Ref: {o.linked_bates})" if o.linked_bates else "")
                )
        else:
            doc.add_paragraph("   [MISSING: LIST_SPECIFIC_RULINGS_OR_ISSUES_FOR_APPELLATE_REVIEW]")

    else:  # exhibit_list
        doc.add_paragraph(
            f"1. EXHIBIT AUTHENTICATION NOTICE ({intro_citation}): Pro Se Party gives "
            "notice of the following Bates-numbered exhibits verified by SHA-256 cryptographic hashes:"
        )

    # Attached Exhibits Section (Court-Ready Exhibit Matrix Table for exhibit_list, concise list for other pleadings)
    doc.add_heading("Verified Trial Binder Exhibit Matrix", level=2)
    if case.evidence_items:
        if template_id == "exhibit_list":
            tl_set = {(t.linked_bates or "").strip() for t in case.timeline_events if t.linked_bates}
            cl_set = {(c.linked_bates or "").strip() for c in case.claim_elements if c.linked_bates}
            wit_set = {(w.linked_bates or "").strip() for w in (getattr(case, "witnesses", []) or []) if w.linked_bates}
            cf_set = {
                (c.linked_bates or "").strip()
                for c in case.conflicts
                if (getattr(c, "status", "accepted") or "accepted") == "accepted" and c.linked_bates
            }
            etbl = doc.add_table(rows=1, cols=6)
            etbl.style = "Table Grid"
            hdr_cells = etbl.rows[0].cells
            for idx, col_title in enumerate(("Exhibit", "File & Tab", "Date", "Status", "Linked In Case", "SHA-256 Prefix")):
                hdr_cells[idx].paragraphs[0].add_run(col_title).bold = True
            for ev in case.evidence_items:
                b = ev.bates_number
                used = []
                if b in tl_set:
                    used.append("Timeline")
                if b in cl_set:
                    used.append("Claim")
                if b in wit_set:
                    used.append("Witness")
                if b in cf_set:
                    used.append("Conflict")
                if getattr(ev, "linked_transcript_bates", ""):
                    used.append(f"Transcript:{ev.linked_transcript_bates}")
                row_c = etbl.add_row().cells
                row_c[0].text = b
                row_c[1].text = f"{ev.filename}\n({ev.binder_tab})"
                row_c[2].text = ev.event_date or "N/A"
                row_c[3].text = (getattr(ev, "doc_status", "unclassified") or "unclassified").replace("_", " ").title()
                row_c[4].text = ", ".join(used) if used else "Vault Only"
                row_c[5].text = f"{ev.sha256_server[:14]}... ({'OK' if ev.hash_verified else 'MISMATCH'})"
        else:
            for ev in case.evidence_items:
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(f"{ev.bates_number} — {ev.filename} ").bold = True
                p.add_run(f"[{ev.binder_tab}] | Date: {ev.event_date or 'N/A'} | SHA-256: {ev.sha256_server[:16]}...")
    else:
        doc.add_paragraph("[MISSING: ATTACH_OR_UPLOAD_EXHIBITS]")

    # Signature & Certificate of Service (Initial Complaints require formal Summons + non-party service!)
    if template_id == "original_petition":
        doc.add_heading("Pro Se Signature & Initial Service of Process Note", level=2)
        doc.add_paragraph(
            "Respectfully submitted,\n\n"
            "_____________________________________________\n"
            f"{filing_party_name} (Pro Se)\n"
            "Address: [MISSING: MAILING_ADDRESS]\n"
            "Phone / Email: [MISSING: PHONE_AND_EMAIL]\n"
            "Date: [MISSING: SIGNING_DATE]\n\n"
            "INITIAL SERVICE REMINDER (REMOVE BEFORE FILING): In most courts (e.g., FRCP 4, Cal. Civ. Proc. Code § 414.10, "
            "Tex. R. Civ. P. 103), a Plaintiff CANNOT personally serve the initial Summons and Complaint. After the Clerk issues "
            "your Summons/Citation, have a sheriff, constable, process server, or eligible non-party adult serve the Defendant and file the official Proof / Return of Service."
        )
    else:
        doc.add_heading("Pro Se Signature & Certificate of Service", level=2)
        service_target = (
            "the prosecuting attorney's office (District Attorney / U.S. Attorney / City Attorney)"
            if proc["id"] == "criminal_defense"
            else "the opposing party or counsel of record"
        )
        doc.add_paragraph(
            "Respectfully submitted,\n\n"
            "_____________________________________________\n"
            f"{filing_party_name} (Pro Se)\n"
            "Address: [MISSING: MAILING_ADDRESS]\n"
            "Phone / Email: [MISSING: PHONE_AND_EMAIL]\n"
            "Date: [MISSING: SIGNING_DATE]\n\n"
            f"CERTIFICATE OF SERVICE: I certify that a true and correct copy of this document was served "
            f"on {service_target} via [MISSING: SERVICE_METHOD] on [MISSING: SERVICE_DATE]."
        )

    # Rule Verification Note (sourced from canonical CaseTruthRecord — strictly track-accurate!)
    footer_rule_cite = intro_citation
    footer_rule_text = (
        f"Track-verified authority for {proc['name']}."
        if template_id in ("criminal_discovery", "family_response", "original_petition", "notice_of_appeal")
        or (template_id == "fee_waiver" and proc["id"] == "criminal_defense")
        or (template_id == "exhibit_list" and proc["id"] == "administrative")
        else rule["text"]
    )
    clock_line = (
        f"Judgment Date: {truth.judgment_date_display} | Appeal Clock: {appeal_dl.display_label if appeal_dl else '[VERIFY NOTICE]'}"
        if case.judgment_entered
        else (
            f"Date Served: {truth.served_date_display} | Opening Clock: {ans_dl.display_label if ans_dl else '[NOT SOURCED]'}"
            if proc["id"] == "civil_defense" or (proc["id"] == "business_litigation" and not is_party_a_filer)
            else f"Track Clock: {truth.primary_deadline.display_label if truth.primary_deadline else 'Verify official Court / Agency Notice'}"
        )
    )
    note = doc.add_paragraph()
    nrun = note.add_run(
        f"\n[PROCEDURAL SOURCE NOTE — REMOVE BEFORE FILING]\n"
        f"Proceeding Track: {proc['name']} | Jurisdiction: {cartridge.get('short')} | Rule: {footer_rule_cite}\n"
        f"{clock_line}\n"
        f"Canonical Case Counts: {truth.counts.evidence_sealed} exhibits | {truth.counts.conflicts_summary_line} | "
        f"Truth Check {truth.consistency.checks_run}/{truth.consistency.checks_run} (#{truth.consistency.truth_hash})\n"
        f"Text: {footer_rule_text}\n"
        f"Official Portal: {cartridge.get('efiling_portal')}\n"
        "Disclaimer: CourtForge is self-help organizational software, not a law firm. Review every line before filing."
    )
    nrun.font.size = Pt(9)
    nrun.font.color.rgb = RGBColor(0x55, 0x55, 0x55)

    if include_spanish_summary:
        doc.add_page_break()
        sp_h = doc.add_heading("Guía de Revisión en Español (NO PRESENTAR AL TRIBUNAL)", level=2)
        sp_p = doc.add_paragraph(meta["es_summary"])
        sp_p.add_run(
            f"\n\nPortal Oficial de Presentación: {cartridge.get('efiling_portal')}\n"
            f"Regla Citada: {footer_rule_cite}"
        )

    buf = io.BytesIO()
    doc.save(buf)
    safe_case = sanitize_export_token(case.case_number, "case")
    filename = f"DRAFT_NOT_FILED_{safe_case}_{template_id}.docx"
    return buf.getvalue(), filename
