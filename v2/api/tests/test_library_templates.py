"""Tests for the Law Library Motion Templates Shelf (Category-only empty shelf + Fillable PDF / Acrobat)."""
from __future__ import annotations

import fitz
from fastapi.testclient import TestClient

from app.main import app


def _make_sample_fillable_pdf() -> bytes:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text(fitz.Point(60, 60), "CUSTOM TEXAS MOTION TEMPLATE", fontsize=14)
    for idx, fname in enumerate(["cause_number", "plaintiff_name", "defendant_name", "motion_body"]):
        w = fitz.Widget()
        w.field_name = fname
        w.field_type = fitz.PDF_WIDGET_TYPE_TEXT
        w.rect = fitz.Rect(60, 90 + idx * 40, 480, 112 + idx * 40)
        page.add_widget(w)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_library_templates_empty_categories_upload_prefill_and_delete():
    with TestClient(app) as client:
        # 1. Shelf starts empty (no placeholder templates) until templates are approved/uploaded
        res = client.get("/api/library-templates")
        assert res.status_code == 200
        body = res.json()
        assert body["templates"] == []

        # 2. Reject non-PDF upload cleanly
        bad = client.post(
            "/api/library-templates/upload",
            files={"file": ("notes.txt", b"not a pdf", "text/plain")},
            data={"category": "early_threshold"},
        )
        assert bad.status_code == 422

        # 3. Upload a custom fillable PDF template into a Motion Stage Category
        pdf_bytes = _make_sample_fillable_pdf()
        up = client.post(
            "/api/library-templates/upload",
            files={"file": ("Motion_for_Continuance.pdf", pdf_bytes, "application/pdf")},
            data={
                "title": "Motion for Continuance",
                "category": "scheduling_case",
                "rule_citation": "TRCP 251 & 252",
            },
        )
        assert up.status_code == 200
        tpl = up.json()["template"]
        assert tpl["title"] == "Motion for Continuance"
        assert tpl["category"] == "scheduling_case"
        assert tpl["source"] == "user_upload"
        assert tpl["is_fillable"] is True
        assert tpl["fillable_field_count"] == 4
        assert tpl["page_count"] == 1
        tid = tpl["id"]

        # 4. Create a case and launch Acrobat working copy with case caption pre-filled
        c_res = client.post(
            "/api/cases",
            json={
                "case_number": "2026-TX-9910",
                "title": "Sample Civil Conversion Dispute",
                "plaintiff_name": "Jordan Rivera",
                "defendant_name": "Acme Storage LLC",
                "party_role": "plaintiff",
                "jurisdiction_id": "tx_trcp",
                "court_name": "County Court at Law No. 2, Travis County, Texas",
            },
        )
        assert c_res.status_code in (200, 201)
        case_id = c_res.json()["id"]

        open_res = client.post(
            f"/api/library-templates/{tid}/open-acrobat",
            json={"case_id": case_id, "prefill_from_case": True},
        )
        assert open_res.status_code == 200
        open_data = open_res.json()
        assert open_data["prefilled"] is True
        assert open_data["file_path"].endswith(".pdf")

        # Verify working PDF actually pre-filled AcroForm fields while master stays blank
        working_doc = fitz.open(open_data["file_path"])
        filled_map = {w.field_name: w.field_value for w in working_doc[0].widgets()}
        working_doc.close()
        assert filled_map["cause_number"] == "2026-TX-9910"
        assert filled_map["plaintiff_name"] == "Jordan Rivera"
        assert filled_map["defendant_name"] == "Acme Storage LLC"

        # 5. Download PDF endpoint returns real PDF bytes
        dl = client.get(f"/api/library-templates/{tid}/download?case_id={case_id}&prefill=true")
        assert dl.status_code == 200
        assert dl.content.startswith(b"%PDF-")

        # 6. Delete user-uploaded template succeeds cleanly
        del_user = client.delete(f"/api/library-templates/{tid}")
        assert del_user.status_code == 200
        assert del_user.json()["deleted"] is True


def test_motion_drawer_blank_fillable_pdfs_across_all_6_drawers():
    with TestClient(app) as client:
        cat_res = client.get("/api/library-templates/motions")
        assert cat_res.status_code == 200
        motions = cat_res.json()["motions"]
        assert len(motions) == 23
        drawers = {m["drawer_id"] for m in motions}
        assert drawers == {
            "early_threshold",
            "scheduling_case",
            "discovery_evidence",
            "dispositive_trial",
            "post_judgment",
            "companions",
        }

        # Verify a verified motion generates a 2-page blank interactive AcroForm PDF (empty field values)
        res = client.post("/api/library-templates/motion/tx_continuance/open-blank-acrobat")
        assert res.status_code == 200
        data = res.json()
        assert data["prefilled"] is False
        doc = fitz.open(data["file_path"])
        assert doc.page_count == 2  # Page 1 Motion + Page 2 § 132.001 Verification
        widgets = [w for p in doc for w in (p.widgets() or [])]
        assert len(widgets) >= 14
        assert all((w.field_value or "") == "" for w in widgets if w.field_type == fitz.PDF_WIDGET_TYPE_TEXT)
        doc.close()

        # Verify companion blank Proposed Order downloads as real PDF bytes
        dl = client.get("/api/library-templates/motion/tx_companion_proposed_order/download-blank")
        assert dl.status_code == 200
        assert dl.content.startswith(b"%PDF-")
