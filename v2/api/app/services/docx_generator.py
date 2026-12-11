"""Court-formatted DRAFT — NOT FILED .docx pleading generator (EN court format + optional ES review summary)."""
from __future__ import annotations

import io
import json
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from app.db.models import CaseRecord, DraftFiling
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
            "la transcripción de la audiencia. Verifica los requisitos de fianza o declaración de incapacidad "
            "(TRCP 145) en tu tribunal de Texas."
        ),
    },
}


def generate_draft_docx(
    case: CaseRecord,
    cartridge: dict,
    template_id: str = "original_answer",
    include_spanish_summary: bool = True,
    draft_filing: DraftFiling | None = None,
) -> tuple[bytes, str]:
    meta = TEMPLATE_META.get(template_id, TEMPLATE_META["original_answer"])
    rule = get_rule(cartridge, meta["rule_key"])
    truth = build_case_truth(case, cartridge)
    proc = get_proceeding_profile(getattr(case, "proceeding_type", "civil_defense") or "civil_defense")

    # Parse server-persisted DraftFiling bullets & selected exhibits when provided
    df_facts: list[str] = []
    df_bates: set[str] | None = None
    is_promoted_final = bool(draft_filing and draft_filing.status in ("final", "filed"))
    if draft_filing is not None:
        try:
            raw_f = json.loads(draft_filing.fact_bullets_json or "[]")
            if isinstance(raw_f, list):
                df_facts = [str(x).strip() for x in raw_f if str(x).strip()]
        except Exception:
            df_facts = []
        try:
            raw_b = json.loads(draft_filing.selected_exhibit_bates_json or "[]")
            if isinstance(raw_b, list) and len(raw_b) > 0:
                df_bates = {str(x).strip() for x in raw_b if str(x).strip()}
        except Exception:
            df_bates = None

    doc = Document()

    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)

        if not is_promoted_final:
            hdr = section.header.paragraphs[0]
            hdr.alignment = WD_ALIGN_PARAGRAPH.CENTER
            hrun = hdr.add_run("DRAFT — NOT FILED  |  PRO SE PREPARATION DOCUMENT  |  VERIFY ALL [MISSING] FIELDS")
            hrun.bold = True
            hrun.font.size = Pt(9)
            hrun.font.color.rgb = RGBColor(0xA6, 0x28, 0x24)

    # Authentic Texas § two-column caption table (TX-Only Edition)
    party_a_suffix = (
        ""
        if proc["id"] == "criminal_defense"
        and any(k in (case.plaintiff_name or "").lower() for k in ("state of", "people of", "united states"))
        else f", {proc['party_a_label']}"
    )
    show_cartridge_sub = proc["id"] not in ("criminal_defense", "administrative")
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
    co_name = str(getattr(case, "county_name", "") or "").strip()
    court_disp = (case.court_name or "[MISSING: COURT_NAME]").strip()
    if co_name and co_name.lower() not in court_disp.lower() and "[MISSING:" not in court_disp:
        court_disp = f"{co_name} {court_disp}"
    p2.add_run(f"IN THE {court_disp.upper()}\n\n").bold = True
    raw_cn = (case.case_number or "").strip()
    is_placeholder_cn = bool(getattr(case, "pre_suit", False)) or not raw_cn or raw_cn.upper() == "PRO-SE-001" or "[MISSING:" in raw_cn
    cn_disp = "_______________ (To Be Assigned by Clerk)" if is_placeholder_cn else raw_cn
    p2.add_run(f"CAUSE NO. {cn_disp}\n")
    if show_cartridge_sub:
        p2.add_run(f"({cartridge.get('name', 'Texas Civil Court')})")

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
    sub_tag = "\n" if is_promoted_final else "\n(DRAFT — NOT FILED)\n"
    trun = title_p.add_run(f"\n{doc_title}{sub_tag}")
    trun.bold = True
    trun.font.size = Pt(12)

    # Strict provenance Texas rule citations by template
    ans_dl = next((d for d in truth.deadlines if d.id == "original_answer"), None)
    appeal_dl = next((d for d in truth.deadlines if d.id == "notice_of_appeal"), None)
    tx_crim_disc = "Tex. Code Crim. Proc. Art. 39.14 (Michael Morton Act)"
    tx_crim_fw = "Tex. Code Crim. Proc. Art. 26.04 & 1.051 (Texas Indigent Criminal Defense)"
    pleading_rule = get_rule(cartridge, "answer_pleading_rule")
    if template_id == "criminal_discovery":
        intro_citation = f"Brady v. Maryland, 373 U.S. 83 (1963) and {tx_crim_disc}"
    elif template_id == "family_response":
        intro_citation = "Texas Family Code & Local Rules (verify applicable chapter)"
    elif template_id == "original_petition":
        intro_citation = "Tex. R. Civ. P. 47 & 502.2 (Texas Original Petition / Justice Court Claim)"
    elif template_id == "fee_waiver" and proc["id"] == "criminal_defense":
        intro_citation = tx_crim_fw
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
        tier = str(getattr(case, "court_tier", "") or "").strip().lower()
        tier_cite = (
            "Tex. R. Civ. P. 502.2 (Texas Justice Court — Small Claims)"
            if tier == "jp_small_claims"
            or "justice" in (case.court_name or "").lower()
            or "small claims" in (case.court_name or "").lower()
            else intro_citation
        )
        relief_txt = str(getattr(case, "relief_band", "") or "").strip()
        p_basis = f"1. PROCEDURAL BASIS ({tier_cite}): Plaintiff brings this civil action in {court_disp}."
        if relief_txt:
            p_basis += f" Monetary relief sought: {relief_txt}."
        doc.add_paragraph(p_basis)

        # 2. Factual Allegations populated from confirmed case Timeline Events
        tl_rows = list(getattr(case, "timeline_events", []) or [])
        cl_rows = list(getattr(case, "claim_elements", []) or [])
        led_rows = list(getattr(case, "ledger_entries", []) or [])
        wit_rows = list(getattr(case, "witnesses", []) or [])

        if df_facts or tl_rows or cl_rows or led_rows:
            doc.add_paragraph("2. FACTUAL ALLEGATIONS:")
            if df_facts:
                for idx, bullet in enumerate(df_facts, 1):
                    doc.add_paragraph(f"   ({idx}) {bullet}")
            elif tl_rows:
                for idx, ev in enumerate(tl_rows, 1):
                    clean_t = (ev.title or "").replace("[User Debrief — Unverified] ", "").strip()
                    ref = f" (See {ev.linked_bates})" if (ev.linked_bates or "").strip() else ""
                    date_prefix = f"On or about {ev.event_date}: " if (ev.event_date or "").strip() else ""
                    doc.add_paragraph(f"   ({idx}) {date_prefix}{clean_t}{ref}.")
            if cl_rows:
                doc.add_paragraph("3. CLAIMS / BASES FOR RELIEF:")
                for idx, cl in enumerate(cl_rows, 1):
                    detail = f" — {cl.element_text}" if (cl.element_text or "").strip() else ""
                    doc.add_paragraph(f"   ({idx}) {cl.claim_title}{detail}")
            if led_rows:
                claimed_rows = [
                    le
                    for le in led_rows
                    if (getattr(le, "entry_type", "") or "").lower() in ("demand", "expense")
                ]
                damage_rows = claimed_rows or led_rows
                sec_num = 4 if cl_rows else 3
                doc.add_paragraph(f"{sec_num}. DAMAGES & RELIEF REQUESTED:")
                total_cents = 0
                for idx, le in enumerate(damage_rows, 1):
                    amt_usd = (le.amount_cents or 0) / 100.0
                    total_cents += int(le.amount_cents or 0)
                    ref = f" (Ref: {le.linked_bates})" if (le.linked_bates or "").strip() else ""
                    doc.add_paragraph(f"   ({idx}) ${amt_usd:,.2f} — {le.description}{ref}")
                doc.add_paragraph(
                    f"   Plaintiff requests judgment against Defendant(s) {case.defendant_name} "
                    f"for actual damages, court costs, and all other relief to which Plaintiff is justly entitled."
                )
            if wit_rows:
                names = ", ".join(f"{w.name} ({w.role})" if w.role else w.name for w in wit_rows)
                doc.add_paragraph(f"   Fact Witness(es) Noted: {names}.")
        else:
            doc.add_paragraph("2. FACTUAL ALLEGATIONS & RELIEF REQUESTED: [MISSING: STATEMENT_OF_FACTS_AND_RELIEF].")

    elif template_id == "family_response":
        doc.add_paragraph(
            "1. APPEARANCE & PRIVACY NOTICE ([NOT SOURCED FOR FAMILY CODE — verify State Family Code]): "
            "Party appears Pro Se in this Family Law proceeding. "
            "All minor children must be identified by initials ONLY ([MISSING: MINOR_INITIALS_OR_NA])."
        )
        doc.add_paragraph("2. POSITION ON ORDERS & DISCLOSURES: [MISSING: REQUESTED_ORDERS_AND_FINANCIAL_SUMMARY].")

    elif template_id == "criminal_discovery":
        doc.add_paragraph(
            f"1. CONSTITUTIONAL & PROCEDURAL AUTHORITY: Pursuant to Brady v. Maryland, 373 U.S. 83 (1963) and "
            f"applicable Texas criminal discovery rules ({tx_crim_disc}), Defendant requests production and preservation "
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
            "Texas Appeal Checklist: Verify appellate filing fee or TRCP 145 Statement of Inability, Appeal Bond / Cash Deposit "
            "(Justice Court TRCP 506.1 / 510.9 Eviction 5-day bond + rent deposit), and Clerk's / Reporter's Record requests."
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
            "notice of the following Bates-numbered exhibits prepared for the Court and opposing party:"
        )

    # Attached Exhibits Section (filtered to DraftFiling's selected_exhibit_bates when provided)
    active_exhibits = (
        [ev for ev in case.evidence_items if ev.bates_number in df_bates]
        if df_bates is not None
        else list(case.evidence_items or [])
    )
    doc.add_heading("Verified Trial Binder Exhibit Matrix", level=2)
    if active_exhibits:
        if template_id == "exhibit_list":
            from app.services.encoder_engine import suggest_foundation_and_script

            doc.add_paragraph(
                "TEXAS COURTROOM EXHIBIT LIST: "
                "Print 3 identical copies (1 for Judge, 1 for Opposing Party, 1 for Yourself). "
                "Leave the right-hand ID / Offered / Ruling / Admitted columns BLANK for the Courtroom Clerk."
            )
            etbl = doc.add_table(rows=1, cols=9)
            etbl.style = "Table Grid"
            hdr_cells = etbl.rows[0].cells
            for idx, col_title in enumerate(
                ("Ex. #", "Doc Date", "Neutral Description", "Pp", "Foundation / Basis", "ID", "Off.", "Ruling", "Adm.")
            ):
                hdr_cells[idx].paragraphs[0].add_run(col_title).bold = True

            bench_scripts: list[tuple[str, str]] = []
            for ev in active_exhibits:
                lbl = (getattr(ev, "trial_exhibit_label", "") or ev.bates_number).strip()
                origin = getattr(ev, "source_origin", "my_proof") or "my_proof"
                pages = int(getattr(ev, "page_count", 1) or 1)
                basis, script = suggest_foundation_and_script(
                    trial_label=lbl,
                    filename=ev.filename,
                    mime_type=ev.mime_type,
                    source_origin=origin,
                    event_date=ev.event_date,
                    summary=ev.summary,
                    jurisdiction_id=case.jurisdiction_id,
                )
                found_txt = (getattr(ev, "foundation_basis", "") or basis).strip()
                desc_txt = (ev.summary or ev.filename).strip()
                if ev.bates_number not in desc_txt:
                    desc_txt = f"{desc_txt} [{ev.bates_number}]"
                if getattr(ev, "linked_transcript_bates", ""):
                    desc_txt += f" (Paired Transcript:{ev.linked_transcript_bates})"
                row_c = etbl.add_row().cells
                row_c[0].text = lbl
                row_c[1].text = ev.event_date or "N/A"
                row_c[2].text = desc_txt
                row_c[3].text = str(pages)
                row_c[4].text = found_txt
                row_c[5].text = "[ ]"
                row_c[6].text = "[ ]"
                row_c[7].text = ""
                row_c[8].text = "[ ]"
                bench_scripts.append((f"{lbl} ({ev.bates_number} — {ev.filename})", script))

            doc.add_heading("Counsel-Table-Only 2-Sentence Foundation Bench Card (DO NOT FILE)", level=2)
            for label_hdr, script_txt in bench_scripts:
                p_sc = doc.add_paragraph()
                p_sc.add_run(f"{label_hdr}: ").bold = True
                p_sc.add_run(script_txt)
        else:
            for ev in active_exhibits:
                p = doc.add_paragraph(style="List Bullet")
                p.add_run(f"{ev.bates_number} — {ev.filename} ").bold = True
                p.add_run(f"[{ev.binder_tab}] | Date: {ev.event_date or 'N/A'}")
    else:
        doc.add_paragraph("[MISSING: ATTACH_OR_UPLOAD_EXHIBITS]")

    # Signature & Certificate of Service (populated from CaseRecord TRCP 57 contact fields)
    sig_addr = str(getattr(case, "filer_address", "") or "").strip() or "[MISSING: MAILING_ADDRESS]"
    sig_phone = str(getattr(case, "filer_phone", "") or "").strip()
    sig_email = str(getattr(case, "filer_email", "") or "").strip()
    if sig_phone and sig_email:
        sig_contact = f"{sig_phone} | {sig_email}"
    elif sig_phone or sig_email:
        sig_contact = sig_phone or sig_email
    else:
        sig_contact = "[MISSING: PHONE_AND_EMAIL]"

    if template_id == "original_petition":
        doc.add_heading("Pro Se Signature & Initial Service of Process Note", level=2)
        doc.add_paragraph(
            "Respectfully submitted,\n\n"
            "_____________________________________________\n"
            f"{filing_party_name} (Pro Se)\n"
            f"Address: {sig_addr}\n"
            f"Phone / Email: {sig_contact}\n"
            "Date: [MISSING: SIGNING_DATE]\n\n"
            "INITIAL SERVICE REMINDER (REMOVE BEFORE FILING): Under Tex. R. Civ. P. 103, a party to a suit CANNOT "
            "personally serve the initial Citation and Petition. After the Clerk issues your Citation, have a Texas sheriff, "
            "constable, or certified process server serve the Defendant and file the official Return of Service."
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
            f"Address: {sig_addr}\n"
            f"Phone / Email: {sig_contact}\n"
            "Date: [MISSING: SIGNING_DATE]\n\n"
            f"CERTIFICATE OF SERVICE: I certify that a true and correct copy of this document was served "
            f"on {service_target} via [MISSING: SERVICE_METHOD] on [MISSING: SERVICE_DATE]."
        )

    # Optional Statutory Unsworn Declaration (Tex. Civ. Prac. & Rem. Code § 132.001) when toggled in DraftFiling
    if draft_filing and draft_filing.include_unsworn_declaration:
        doc.add_heading("Unsworn Declaration (Tex. Civ. Prac. & Rem. Code § 132.001)", level=2)
        doc.add_paragraph(
            f"My name is {filing_party_name}. My address is {sig_addr}. "
            "I declare under penalty of perjury that the factual statements in this filing are within my personal "
            "knowledge and are true and correct.\n\n"
            f"Executed in {co_name or '[MISSING: COUNTY]'}, State of Texas, on [MISSING: SIGNING_DATE].\n\n"
            f"_____________________________________________\n{filing_party_name} (Declarant)"
        )

    # Keep court-facing filings clean (no internal SHA-256 hashes or debug Truth Check stamps)
    if include_spanish_summary:
        doc.add_page_break()
        doc.add_heading("Guía de Revisión en Español (NO PRESENTAR AL TRIBUNAL)", level=2)
        sp_p = doc.add_paragraph(meta["es_summary"])
        sp_p.add_run(
            f"\n\nPortal Oficial de Presentación: {cartridge.get('efiling_portal')}\n"
            f"Regla Citada: {intro_citation}"
        )

    buf = io.BytesIO()
    doc.save(buf)
    safe_case = sanitize_export_token(case.case_number, "case")
    prefix = "FINAL_EFILE_READY" if is_promoted_final else "DRAFT_NOT_FILED"
    filename = f"{prefix}_{safe_case}_{template_id}.docx"
    return buf.getvalue(), filename
