"""End-to-End Public-Record Simulation Hydrator: Oracle America, Inc. v. Google Inc. (3:10-cv-03561-WHA).

Runs strictly through the public REST API of the live CourtForge Online server (http://127.0.0.1:8780)
to hydrate a fully propagated, multi-stage Federal civil litigation -> Jury Trial -> Appeal case
without modifying CourtForge's clean blank default startup.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile
import zlib

import httpx
import pymupdf as fitz
from docx import Document


BASE_URL = "http://127.0.0.1:8780"
OUT_ROOT = Path(__file__).resolve().parent.parent / "simulation_packs" / "oracle_v_google"
FILES_DIR = OUT_ROOT / "exhibits"
EXPORTS_DIR = OUT_ROOT / "exports"


def _make_pdf(title: str, lines: list[str], landscape: bool = False) -> bytes:
    doc = fitz.open()
    w, h = (792, 612) if landscape else (612, 792)
    page = doc.new_page(width=w, height=h)
    page.insert_text(fitz.Point(54, 64), title, fontsize=14)
    page.draw_line(fitz.Point(54, 74), fitz.Point(w - 54, 74), width=1.0)
    y = 102
    for ln in lines:
        page.insert_textbox(fitz.Rect(54, y, w - 54, y + 48), ln, fontsize=10.5)
        y += 42
    raw = doc.tobytes(deflate=True)
    doc.close()
    return raw


def _make_minimal_png(width: int = 320, height: int = 180) -> bytes:
    """Create a valid RGB PNG image (no text layer, no embedded date)."""
    def _chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    rows = []
    for y in range(height):
        row = bytearray([0])  # filter type 0
        for x in range(width):
            # Simple slate + brass architectural bars
            if 24 <= y <= 46 or 132 <= y <= 154:
                row.extend((212, 168, 79))
            elif 40 <= x <= 140 and 60 <= y <= 120:
                row.extend((55, 118, 171))
            elif 180 <= x <= 280 and 60 <= y <= 120:
                row.extend((63, 185, 80))
            else:
                row.extend((18, 25, 36))
        rows.append(bytes(row))
    raw_img = zlib.compress(b"".join(rows))
    ihdr = struct.pack("!IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", raw_img) + _chunk(b"IEND", b"")


def build_simulation_files() -> dict[str, Path]:
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)

    specs: dict[str, bytes] = {
        "01_Complaint_Oracle_v_Google_2010-08-12.pdf": _make_pdf(
            "COMPLAINT FOR PATENT AND COPYRIGHT INFRINGEMENT (PUBLIC RECORD SUMMARY)",
            [
                "IN THE UNITED STATES DISTRICT COURT FOR THE NORTHERN DISTRICT OF CALIFORNIA",
                "CASE NO. 3:10-cv-03561-WHA | Oracle America, Inc., Plaintiff v. Google Inc., Defendant",
                "Filed and served on 2010-08-12. Plaintiff alleges infringement of 37 Java SE API packages in Android.",
                "Plaintiff seeks statutory and actual damages initially estimated at $6,100,000,000.00.",
                "Complaint references internal engineering inspection report and prior Sun licensing witness statement.",
            ],
        ),
        "02_Lindholm_Email_Exhibit_2010-08-06.pdf": _make_pdf(
            "TRIAL EXHIBIT — INTERNAL TECHNICAL EMAIL (PUBLIC RECORD SUMMARY)",
            [
                "Date: 2010-08-06 | From: Engineering Team | Subject: Technical Alternatives & Java Licensing",
                "Email discusses technical alternatives to Java for Android and references prior engineering maintenance log.",
                "Admitted at trial in N.D. Cal. Case No. 3:10-cv-03561-WHA (Judge William Alsup presiding).",
            ],
        ),
        "03_Google_Answer_Fair_Use_2010-10-04.pdf": _make_pdf(
            "DEFENDANT GOOGLE INC.'S ANSWER AND AFFIRMATIVE DEFENSES (FRCP 8(b))",
            [
                "IN THE UNITED STATES DISTRICT COURT FOR THE NORTHERN DISTRICT OF CALIFORNIA",
                "CASE NO. 3:10-cv-03561-WHA | Filed 2010-10-04 (responding to 2010-08-12 Complaint).",
                "Defendant specifically denies infringement allegations under Fed. R. Civ. P. 8(b) and asserts Fair Use (17 U.S.C. 107).",
                "Defendant disputes Plaintiff's $6,100,000,000.00 damages claim on 2010-08-12 and asserts $0.00 liability due to transformative fair use.",
                "Contradicts Plaintiff's claim that declaring code structure is copyrightable or unpermitted.",
            ],
        ),
        "04_Damages_Ledger_Comparison.csv": (
            "Date,Stage,Party_Claim,Amount,Notes\n"
            "2010-08-12,Initial Complaint,Oracle Initial Estimate,$6100000000.00,Challenged via Daubert motions\n"
            "2011-07-22,Daubert Order,Judge Alsup Damages Strike,$100000000.00,Ordered recalculated starting point\n"
            "2012-05-31,Trial 1 Copyright Order,District Court Ruling,$0.00,APIs held non-copyrightable (later reversed by Fed Cir)\n"
            "2016-05-26,Trial 2 Jury Verdict,Fair Use Defense,$0.00,Unanimous jury found fair use\n"
            "2016-05-26,Trial 2 Demand,Oracle Revised Claim,$8800000000.00,Rejected by jury fair-use verdict\n"
        ).encode("utf-8"),
        "05_Deposition_Billing_PII_Shield_Test.pdf": _make_pdf(
            "EXPERT WITNESS REIMBURSEMENT VOUCHER (SYNTHETIC PII REDACTION TEST)",
            [
                "Case No. 3:10-cv-03561-WHA | Date: 2012-04-18 | Expert Travel & Transcript Expense: $4,250.00",
                "SYNTHETIC TEST PII FOR FRCP 5.2 REDACTION VERIFICATION ONLY (NOT REAL PERSON):",
                "Taxpayer SSN: 123-45-6789 | Reimbursement Card: 4532-1122-3344-5566 | DOB: 05/14/1970",
                "CourtForge must keep this original vault file untouched while redacting the E-File Envelope copy.",
            ],
            landscape=True,
        ),
        "06_Java_API_Architecture_Diagram_Undated.png": _make_minimal_png(),
        "07_SCOTUS_Oral_Argument_Clip_2020-10-07.mp3": (
            b"ID3\x03\x00\x00\x00\x00\x00\x20"
            b"PUBLIC-RECORD-AUDIO-PLACEHOLDER-ORACLE-V-GOOGLE-SCOTUS-ORAL-ARGUMENT-2020-10-07"
        ),
        "09_SCOTUS_Opinion_593_US_1_2021-04-05.pdf": _make_pdf(
            "SUPREME COURT OF THE UNITED STATES — GOOGLE LLC v. ORACLE AMERICA, INC. (593 U.S. 1)",
            [
                "Decided 2021-04-05 | On Writ of Certiorari to the U.S. Court of Appeals for the Federal Circuit",
                "Originating District Court: N.D. Cal. Case No. 3:10-cv-03561-WHA (Hon. William Alsup).",
                "Procedural History: 2012-05-31 District Court ruling; 2014-05-09 Fed. Cir. reversal; 2016-05-26 Jury Fair Use Verdict;",
                "2018-03-27 Fed. Cir. reversal of fair use; 2021-04-05 U.S. Supreme Court reversed (6-2, Breyer, J.), holding",
                "Google's copying of 11,500 lines of Java SE declaring code was fair use as a matter of law under 17 U.S.C. 107.",
            ],
        ),
    }

    written: dict[str, Path] = {}
    for name, raw in specs.items():
        p = FILES_DIR / name
        p.write_bytes(raw)
        written[name] = p
    return written


def run_simulation() -> dict:
    files = build_simulation_files()
    report: dict = {"steps": [], "checks": {}}

    with httpx.Client(base_url=BASE_URL, timeout=60.0) as client:
        # 0. Start from a 100% clean post-purchase workspace
        base_case = client.get("/api/cases/default").json()
        cid = base_case["id"]
        client.post(f"/api/cases/{cid}/reset-blank").raise_for_status()

        # 1. Verify BYOB Firewall blocks brief BEFORE Liability Release is signed
        r_block = client.get(f"/api/cases/{cid}/ai/redacted-brief")
        assert r_block.status_code == 403, f"Expected 403 before BYOB release, got {r_block.status_code}"
        report["checks"]["byob_blocked_before_release"] = True

        # 2. Post-Purchase Intake Step 2: Set Track (Business/Commercial), Cartridge (FED FRCP), & Public Caption
        r_cfg = client.patch(
            f"/api/cases/{cid}",
            json={
                "case_number": "3:10-cv-03561-WHA",
                "title": "Oracle America, Inc. v. Google Inc.",
                "plaintiff_name": "Oracle America, Inc.",
                "defendant_name": "Google Inc.",
                "proceeding_type": "business_litigation",
                "jurisdiction_id": "fed_frcp",
                "court_name": "United States District Court, Northern District of California",
                "judge_name": "Hon. William Alsup",
                "courtroom_info": "Courtroom 8, 19th Floor, San Francisco, CA",
                "served_date_iso": "2010-08-12",
            },
        )
        r_cfg.raise_for_status()

        # 3. Post-Purchase Intake Step 3: Accept One-Way BYOB Liability Release (for External AI / Antigravity)
        r_rel = client.post(
            f"/api/cases/{cid}/byob/release",
            json={"bot_choice": "other", "accepted": True, "release_version": "BYOB-RELEASE-v1.0"},
        )
        r_rel.raise_for_status()
        assert r_rel.json()["byob_release_accepted"] is True
        assert r_rel.json()["intake_completed"] is True
        report["checks"]["byob_release_signed"] = True

        # 4. Upload Exhibits EX-001 through EX-007 via /evidence/intake + EX-008 via /evidence/media-manifest + EX-009
        upload_order = [
            "01_Complaint_Oracle_v_Google_2010-08-12.pdf",
            "02_Lindholm_Email_Exhibit_2010-08-06.pdf",
            "03_Google_Answer_Fair_Use_2010-10-04.pdf",
            "04_Damages_Ledger_Comparison.csv",
            "05_Deposition_Billing_PII_Shield_Test.pdf",
            "06_Java_API_Architecture_Diagram_Undated.png",
            "07_SCOTUS_Oral_Argument_Clip_2020-10-07.mp3",
        ]
        ex_map: dict[str, dict] = {}
        for fname in upload_order:
            raw = files[fname].read_bytes()
            sha = hashlib.sha256(raw).hexdigest()
            res = client.post(
                f"/api/cases/{cid}/evidence/intake",
                files={"file": (fname, raw, "application/octet-stream")},
                data={"sha256_client": sha},
            )
            res.raise_for_status()
            payload = res.json()
            ex_map[fname] = payload
            if fname.endswith(".png"):
                assert payload["proposal"]["extracted_dates"] == [], "Undated PNG must extract 0 dates"
                assert payload["proposal"]["suggested_timeline"] is None, "Undated PNG must NOT invent today's date!"
                report["checks"]["undated_png_zero_date_invention"] = True

        # EX-008: Large 340 MB video deposition sealed via local SHA-256 receipt (zero cloud storage bloat!)
        big_vid_sha = hashlib.sha256(b"simulated-340mb-trial-video-deposition-oracle-v-google").hexdigest()
        r_vid = client.post(
            f"/api/cases/{cid}/evidence/media-manifest",
            json={
                "filename": "08_Expert_Video_Deposition_Full_340MB.mp4",
                "mime_type": "video/mp4",
                "size_bytes": 340 * 1024 * 1024,
                "sha256_client": big_vid_sha,
                "event_date": "2012-04-24",
            },
        )
        r_vid.raise_for_status()
        assert r_vid.json()["evidence"]["bates_number"] == "EX-008"
        report["checks"]["large_media_local_sha_sealed"] = True

        # EX-009: SCOTUS 2021 Opinion
        raw9 = files["09_SCOTUS_Opinion_593_US_1_2021-04-05.pdf"].read_bytes()
        r_9 = client.post(
            f"/api/cases/{cid}/evidence/intake",
            files={"file": ("09_SCOTUS_Opinion_593_US_1_2021-04-05.pdf", raw9, "application/pdf")},
            data={"sha256_client": hashlib.sha256(raw9).hexdigest()},
        )
        r_9.raise_for_status()
        ex_map["09_SCOTUS_Opinion_593_US_1_2021-04-05.pdf"] = r_9.json()

        # 5. Confirm extracted chronological events onto Plotted Timeline (strictly dates extracted from files!)
        timeline_entries = [
            ("2010-08-06", "Internal Engineering Email (Lindholm)", "Discusses technical alternatives & licensing prior to suit.", "EX-002"),
            ("2010-08-12", "Oracle Complaint Filed & Served", "N.D. Cal. Case No. 3:10-cv-03561-WHA alleging 37 Java API packages; initial $6.1B estimate.", "EX-001"),
            ("2010-10-04", "Google Answer & Fair Use Defense Filed", "Specific denials under FRCP 8(b) + 17 U.S.C. 107 Fair Use defense.", "EX-003"),
            ("2012-04-24", "Expert Video Deposition Sealed", "340 MB video deposition sealed via local SHA-256 manifest.", "EX-008"),
            ("2012-05-31", "District Court Trial 1 Copyright Order", "Judge Alsup ruled API structure non-copyrightable (reversed by Fed. Cir. 2014).", "EX-004"),
            ("2016-05-26", "Trial 2 Unanimous Jury Fair Use Verdict", "Jury found fair use ($0.00 damages vs. $8.8B revised claim).", "EX-004"),
            ("2021-04-05", "U.S. Supreme Court Final Opinion (593 U.S. 1)", "6-2 Fair Use holding reversing Federal Circuit.", "EX-009"),
        ]
        for dt, ttl, desc, bates in timeline_entries:
            client.post(
                f"/api/cases/{cid}/timeline",
                json={"event_date": dt, "title": ttl, "description": desc, "linked_bates": bates},
            ).raise_for_status()

        # 6. Review Read-Only Discovery & Conflicts Podium: Accept real file-inferred proposals!
        cur = client.get(f"/api/cases/{cid}").json()
        disc_proposed = [d for d in cur["discovery_items"] if d["status"] == "proposed"]
        cf_proposed = [cf for cf in cur["conflicts"] if cf["status"] == "proposed"]
        assert len(disc_proposed) >= 2, f"Expected >=2 file-inferred discovery items, got {len(disc_proposed)}"
        assert len(cf_proposed) >= 1, f"Expected >=1 file-inferred conflict item, got {len(cf_proposed)}"

        for d in disc_proposed:
            client.post(f"/api/cases/{cid}/discovery/{d['id']}/decide", json={"decision": "accept"}).raise_for_status()
        for cf in cf_proposed:
            client.post(f"/api/cases/{cid}/conflicts/{cf['id']}/decide", json={"decision": "accept"}).raise_for_status()
        report["checks"]["discovery_accepted"] = len(disc_proposed)
        report["checks"]["conflicts_accepted"] = len(cf_proposed)

        # 7. Clerk's Office: Log PACER/CM-ECF Filing Receipts + Advance Milestones through Trial & Appeal!
        client.post(
            f"/api/cases/{cid}/efile/receipts",
            json={
                "filing_title": "Defendant Google Inc.'s Answer and Affirmative Defenses",
                "portal_name": "PACER / CM-ECF (N.D. Cal.)",
                "envelope_number": "ECF-DOC-32-20101004",
                "milestone_flag": "answer_filed",
                "notes": "Verified public docket entry #32",
            },
        ).raise_for_status()
        client.post(
            f"/api/cases/{cid}/efile/receipts",
            json={
                "filing_title": "Written Demand for Jury Trial (FRCP 38(b))",
                "portal_name": "PACER / CM-ECF (N.D. Cal.)",
                "envelope_number": "ECF-DOC-33-20101004",
                "milestone_flag": "jury_demand_filed",
                "notes": "Unlocks Jury Chambers Voir Dire Tracker",
            },
        ).raise_for_status()

        # Open Discovery (unlocks FRCP 56 Summary Judgment) + Mark Judgment Entered with real District Court Judgment Date
        client.patch(
            f"/api/cases/{cid}",
            json={"discovery_open": True, "judgment_entered": True, "judgment_date_iso": "2016-06-08"},
        ).raise_for_status()

        # 8. Jury Chambers: Score 6-seat Voir Dire panel
        refreshed = client.get(f"/api/cases/{cid}").json()
        seat_actions = [
            (0, "kept", "none", "Software engineer — confirmed impartiality on fair use"),
            (1, "struck", "peremptory", "Prior employment ties to enterprise database vendor"),
            (2, "kept", "none", "Retired teacher — clear on burden of proof"),
            (3, "kept", "none", "Small business owner — neutral"),
            (4, "struck", "for_cause", "Expressed inability to follow fair-use jury instruction"),
            (5, "kept", "none", "Healthcare analyst — fair and attentive"),
        ]
        for idx, st, stype, note in seat_actions:
            seat_id = refreshed["jurors"][idx]["id"]
            client.patch(
                f"/api/cases/{cid}/jurors/{seat_id}",
                json={"status": st, "strike_type": stype, "notes": note},
            ).raise_for_status()

        # 9. Run E-File Preflight -> Verify FRCP 5.2 PII Blocker on EX-005, Landscape Warning, and Local-Only MP4 excluded from MB!
        pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
        assert pf["verdict"] == "CLERK_BLOCKED"
        issue_codes = {i["code"] for i in pf["issues"]}
        assert "UNREDACTED_PII_DETECTED" in issue_codes
        assert "LANDSCAPE_PAGE" in issue_codes
        assert "LOCAL_MEDIA_PHYSICAL_SUBMISSION" in issue_codes
        assert "OVERSIZED_FILE_SPLIT" not in issue_codes
        assert pf["total_envelope_mb"] < 1.0
        report["checks"]["preflight_verdict"] = pf["verdict"]
        report["checks"]["preflight_pii_hits"] = pf["total_pii_hits"]
        report["checks"]["preflight_envelope_mb"] = pf["total_envelope_mb"]

        # 10. Export & Verify ALL 5 Court-Ready Outputs
        # (a) Federal FRCP 8(b) Answer .docx
        dr = client.post(
            f"/api/cases/{cid}/drafts/docx",
            json={"template_id": "original_answer", "include_spanish_summary": True},
        )
        dr.raise_for_status()
        (EXPORTS_DIR / "DRAFT_FRCP_Answer.docx").write_bytes(dr.content)
        docx_txt = "\n".join(p.text for p in Document(io.BytesIO(dr.content)).paragraphs)
        assert "Fed. R. Civ. P. 8(b)" in docx_txt
        assert "1. GENERAL DENIAL:" not in docx_txt
        report["checks"]["docx_frcp_8b_compliant"] = True

        # (b) Clickable Bates Trial Binder PDF
        br = client.post(f"/api/cases/{cid}/binder/pdf")
        br.raise_for_status()
        (EXPORTS_DIR / "Oracle_v_Google_TrialBinder.pdf").write_bytes(br.content)
        pdf = fitz.open(stream=br.content, filetype="pdf")
        toc = pdf.get_toc()
        binder_txt = "\n".join(p.get_text("text") for p in pdf)
        assert len(toc) >= 15, f"Expected full TOC bookmarks, got {len(toc)}"
        assert "TABLE OF AUTHORITIES" in binder_txt
        assert "MEDIA EXHIBIT PLACEHOLDER" in binder_txt
        assert "U.S. Supreme Court Final Opinion" in binder_txt
        assert "Document Discrepancy" in binder_txt, "Conflicts must actually render on Binder Conflict page!"
        assert "Accepted Discovery Items (2):" in binder_txt
        assert "Oracle Initial Estimate" in binder_txt, "CSV exhibit content must render in Binder!"
        report["checks"]["binder_pages"] = len(pdf)
        report["checks"]["binder_toc_entries"] = len(toc)
        report["checks"]["binder_links"] = int(br.headers["x-courtforge-binder-links"])
        report["checks"]["binder_sha256"] = br.headers["x-courtforge-binder-sha256"]
        pdf.close()

        # (c) E-File Envelope .zip -> verify ZERO illegal Windows chars & ZERO SSN in EVERY PDF (including Binder!)
        import re as _re
        bad_win = _re.compile(r'[:*?"<>|]')
        zr = client.post(
            f"/api/cases/{cid}/efile/envelope.zip",
            json={"template_id": "original_answer", "include_spanish_summary": True},
        )
        zr.raise_for_status()
        (EXPORTS_DIR / "Oracle_v_Google_EFile_Envelope.zip").write_bytes(zr.content)
        with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
            assert "00_REDACTION_LOG.txt" in zf.namelist()
            for entry in zf.namelist():
                assert not bad_win.search(entry), f"Illegal Windows char in ZIP entry: {entry}"
                if entry.endswith(".pdf"):
                    epdf = fitz.open(stream=zf.read(entry), filetype="pdf")
                    etxt = "\n".join(p.get_text("text") for p in epdf)
                    epdf.close()
                    assert "123-45-6789" not in etxt, f"SSN leaked in {entry}!"
                    assert "4532-1122-3344-5566" not in etxt, f"Card leaked in {entry}!"
        report["checks"]["redacted_for_filing_zero_ssn_all_pdfs"] = True
        report["checks"]["windows_safe_filenames_all_entries"] = True

        # (d) Calendar .ics (MUST contain Appeal VEVENT!) & Portable Case Archive .zip (original EX-005 SHA-256 untouched!)
        ics_r = client.get(f"/api/cases/{cid}/deadlines.ics")
        ics_r.raise_for_status()
        assert "BEGIN:VEVENT" in ics_r.text and "File Notice of Appeal" in ics_r.text
        report["checks"]["ics_appeal_vevent_present"] = True
        (EXPORTS_DIR / "Oracle_v_Google_Deadlines.ics").write_bytes(ics_r.content)

        arch_r = client.get(f"/api/cases/{cid}/archive.zip")
        arch_r.raise_for_status()
        (EXPORTS_DIR / "Oracle_v_Google_Portable_Archive.zip").write_bytes(arch_r.content)
        orig_ex5_sha = hashlib.sha256(files["05_Deposition_Billing_PII_Shield_Test.pdf"].read_bytes()).hexdigest()
        with zipfile.ZipFile(io.BytesIO(arch_r.content), "r") as zf:
            orig_arc = [n for n in zf.namelist() if n.startswith("vault_files/EX-005_")][0]
            assert hashlib.sha256(zf.read(orig_arc)).hexdigest() == orig_ex5_sha
        report["checks"]["vault_original_sha256_untouched"] = True

        # (e) One-Way Walk-the-Line BYOB Prompt Harness
        harness = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
        (EXPORTS_DIR / "Oracle_v_Google_BYOB_Harness.txt").write_text(harness["brief_text"], encoding="utf-8")
        assert "RESPONSIBILITY & LIABILITY NOTICE" in harness["brief_text"]
        assert "123-45-6789" not in harness["brief_text"]
        report["checks"]["byob_harness_redactions"] = harness["redactions_applied"]
        report["checks"]["byob_truth_hash"] = harness["truth_hash"]

        # Final Canonical Case State Check (8/8 Consistency Gate!)
        final_case = client.get(f"/api/cases/{cid}").json()
        assert final_case["truth"]["consistency"]["passed"] is True
        assert final_case["truth"]["consistency"]["checks_run"] == 8
        report["final_counts"] = final_case["truth"]["counts"]
        report["consistency"] = final_case["truth"]["consistency"]
        report["harness_text"] = harness["brief_text"]

    (EXPORTS_DIR / "simulation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    res = run_simulation()
    print("=== ORACLE v. GOOGLE FULL-LIFECYCLE SIMULATION PASSED ===")
    print(json.dumps({k: v for k, v in res.items() if k != "harness_text"}, indent=2))
    print("\n--- EXPORTED ONE-WAY BYOB HARNESS ---")
    print(res["harness_text"])
