from cf2 import routes_m1


def test_tenant_preview_keeps_extracted_date_pending_and_retains_source(monkeypatch):
    def fake_debrief(text, user_role_hint=""):
        assert user_role_hint == "tenant/occupant"
        return {
            "status": "ok",
            "provider": "google_gemini",
            "pii_masked_before_send": 2,
            "data": {
                "timeline_events": [
                    {
                        "date_iso": "2026-12-29",
                        "title": "Hearing scheduled",
                        "exact_quote": "Hearing set for December 29",
                    }
                ],
                "missing_basic_questions": ["What date appears on your papers?"],
                "statutory_deadlines": [{"title": "Must not reach the pilot"}],
            },
        }

    monkeypatch.setattr("app.services.llm_extractor.run_clerical_intake_debrief", fake_debrief)

    preview = routes_m1._tenant_intake_preview(
        "redacted sample input",
        pages=["Hearing set for December 29"],
        document_id="temporary-document-id",
        filename="court-papers.pdf",
    )

    assert preview["candidates"] == [
        {
            "id": preview["candidates"][0]["id"],
            "text": "Hearing scheduled",
            "quote": "Hearing set for December 29",
            "occurred_on": "2026-12-29",
            "source_document_id": "temporary-document-id",
            "source_filename": "court-papers.pdf",
            "source_page": 1,
            "confirmed": False,
        }
    ]
    assert preview["missing_questions"] == ["What date appears on your papers?"]
    assert "statutory_deadlines" not in preview
    assert preview["pii_masked"] == 2
