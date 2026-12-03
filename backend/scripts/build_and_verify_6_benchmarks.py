"""Build all 6 Famous Benchmark Case Packs on Desktop (EZ Drag-and-Drop Array) + Verify All 6 End-to-End.

Creates:
  1. `<Active Windows Desktop>\\CourtForge_6_Track_Benchmark_Cases\\` (EZ drag-and-drop folders)
  2. `backend/benchmark_cases/` (clean local mirror + BENCHMARK_SCORECARD.json)

Runs all 6 tracks end-to-end against isolated FastAPI TestClient instances (never touches live DB)
verifying 8/8 Consistency Gate, BYOB Liability Firewall, zero date invention, Discovery/Conflict Accept,
Trial Binder rendering, ZERO PII leaks in every E-File Envelope PDF, and Windows-safe filenames.
"""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import tempfile
import zipfile

from fastapi.testclient import TestClient
import pymupdf as fitz

from scripts.benchmark_case_specs import get_all_six_benchmarks


DESKTOP_ROOT = Path(r"C:\Users\nowli\OneDrive\Human os\Desktop\CourtForge_6_Track_Benchmark_Cases")
MIRROR_ROOT = Path(__file__).resolve().parent.parent / "benchmark_cases"

DESKTOP_FOLDER_NAMES: dict[str, str] = {
    "01_civil_defense_pennzoil_tx": "01_Civil_Defense_TX_Pennzoil_v_Texaco",
    "02_civil_plaintiff_liebeck_univ": "02_Civil_Plaintiff_US_Liebeck_v_McDonalds",
    "03_business_oracle_fed": "03_Business_FED_Oracle_v_Google",
    "04_family_marvin_ca": "04_Family_CA_Marvin_v_Marvin",
    "05_criminal_collins_univ": "05_Criminal_Defense_US_Collins_v_Virginia",
    "06_admin_henderson_va": "06_Administrative_VA_Henderson_v_Shinseki",
}


def _render_blueprint_md(spec: dict) -> str:
    lines = [
        f"# {spec['title']} — Perfectly-Prepared Case Blueprint",
        "",
        f"- **Proceeding Track:** `{spec['proceeding_type']}`",
        f"- **Jurisdiction Cartridge:** `{spec['jurisdiction_id']}`",
        f"- **Cause / Case No.:** `{spec['case_number']}`",
        f"- **Court:** {spec['court_name']} ({spec['judge_name']})",
        f"- **Parties:** {spec['plaintiff_name']} v. {spec['defendant_name']}",
        f"- **Date Served / Trigger Date:** `{spec['served_date_iso']}`",
        f"- **Judgment / Final Order Date:** `{spec['judgment_date_iso']}`",
        "",
        "---",
        "",
        "## EZ Drag-and-Drop Instructions",
        "1. Open **CourtForge Online** (`http://127.0.0.1:8780/`) and pick Track **`" + spec["proceeding_type"] + "`** + State **`" + spec["jurisdiction_id"] + "`**.",
        "2. Open **`00_DRAG_AND_DROP_ALL/`** inside this folder, press **`Ctrl+A`**, and drag-and-drop all files straight onto the 3D Rotunda.",
        "3. To swap in your own real **Photos** or **Voice/Audio** recordings later, simply overwrite the exact filenames listed in `media_slots.json`.",
        "",
        "---",
        "",
        "## Standardized 9 Courtroom Sub-Categories",
        "",
        "### 1. Pleadings & Service (`01_Pleadings_and_Service/`)",
    ]
    for rel, _ in spec["files"]:
        if rel.startswith("01_"):
            lines.append(f"- `{rel}`")
    lines.extend(["", "### 2. Plotted Chronology & Key Dates"])
    for dt, ttl, desc, ref in spec["timeline"]:
        lines.append(f"- **{dt}** (`{ref}`): **{ttl}** — {desc}")
    lines.extend(["", "### 3. Core Documentary Proof & PII Shield (`03_Core_Documentary_Proof/`)"])
    for rel, _ in spec["files"]:
        if rel.startswith("03_"):
            lines.append(f"- `{rel}`")
    lines.extend(["", "### 4. Photos & Visual Proof Slots (`04_Photos_and_Visual_Proof/` — Ready for Swap)"])
    for slot in spec["media_slots"]:
        if slot["kind"] == "photo":
            lines.append(f"- **`{slot['slot']}`** (`{slot['path']}`): {slot['replace_with']}")
    lines.extend(["", "### 5. Voice, Audio & Video Slots (`05_Voice_Audio_and_Video_Proof/` — Ready for Swap)"])
    for slot in spec["media_slots"]:
        if slot["kind"] in ("audio", "local_video_sha256"):
            paired = f" · Paired Transcript: `{slot['paired_transcript']}`" if slot.get("paired_transcript") else ""
            lines.append(f"- **`{slot['slot']}`** (`{slot['path']}`{paired}): {slot['replace_with']}")
    lines.extend([
        "",
        "### 6. Discovery Matrix (Auto-Inferred Read-Only Accept / Reject)",
        "- Automatically triggered when CourtForge reads unproduced records referenced inside the pleadings/reports above (`inspection report`, `witness statement`, `maintenance log`, `bodycam`, `dashcam`, `agency file`, `tax return`, `payment ledger`, etc.).",
        "",
        "### 7. Conflict & Impeachment Matrix (Auto-Inferred Read-Only Accept / Reject)",
        "- Automatically triggered when CourtForge cross-checks contradicting filings, dates, and dollar figures across the uploaded exhibits.",
        "",
        "### 8. Sourced State Regulations & Track Guardrails",
        f"- Strictly governed by active cartridge `{spec['jurisdiction_id']}` (everything unsourced displays `[NOT SOURCED]`).",
        "",
        "### 9. Hearing, Judgment & Appeal Record (`09_Hearing_Judgment_and_Appeal/`)",
    ])
    for rel, _ in spec["files"]:
        if rel.startswith("09_"):
            lines.append(f"- `{rel}`")
    lines.append(f"- Clerk Receipt Reference: `{spec['receipt']['envelope_number']}` ({spec['receipt']['filing_title']})")
    lines.append("")
    return "\n".join(lines)


def write_case_pack(target_root: Path, spec: dict, folder_name: str) -> Path:
    case_dir = target_root / folder_name
    drag_dir = case_dir / "00_DRAG_AND_DROP_ALL"
    drag_dir.mkdir(parents=True, exist_ok=True)

    for rel_path, raw_bytes in spec["files"]:
        sub_file = case_dir / rel_path
        sub_file.parent.mkdir(parents=True, exist_ok=True)
        sub_file.write_bytes(raw_bytes)
        # Copy flat into 00_DRAG_AND_DROP_ALL for 1-sweep Ctrl+A drag & drop!
        flat_name = Path(rel_path).name
        (drag_dir / flat_name).write_bytes(raw_bytes)

    (case_dir / "CASE_BLUEPRINT.md").write_text(_render_blueprint_md(spec), encoding="utf-8")
    (case_dir / "media_slots.json").write_text(
        json.dumps(
            {
                "case_number": spec["case_number"],
                "title": spec["title"],
                "proceeding_type": spec["proceeding_type"],
                "jurisdiction_id": spec["jurisdiction_id"],
                "instructions": "Drop your real photo or voice/audio file over any matching filename below (both in its sub-category folder and in 00_DRAG_AND_DROP_ALL/) to replace the placeholder with zero code changes.",
                "large_local_media_manifest": spec["large_media"],
                "slots": spec["media_slots"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return case_dir


def verify_single_benchmark(spec: dict) -> dict:
    """Run one complete benchmark case end-to-end against an isolated FastAPI TestClient."""
    from app import config
    from app.db import database

    bad_win = re.compile(r'[:*?"<>|]')

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp_path = Path(tmp)
        db_file = tmp_path / f"{spec['slug']}.db"
        vault_dir = tmp_path / "vault"
        config.settings.database_url = f"sqlite:///{db_file.as_posix()}"
        config.settings.local_storage_dir = str(vault_dir)
        database.engine = database.build_engine(config.settings.database_url)
        database.SessionLocal.configure(bind=database.engine)

        from app.main import app

        with TestClient(app) as client:
            cid = client.get("/api/cases/default").json()["id"]

            # 1. Verify BYOB Firewall blocks before release
            assert client.get(f"/api/cases/{cid}/ai/redacted-brief").status_code == 403

            # 2. Configure case track, cartridge, caption, served date
            client.patch(
                f"/api/cases/{cid}",
                json={
                    "case_number": spec["case_number"],
                    "title": spec["title"],
                    "plaintiff_name": spec["plaintiff_name"],
                    "defendant_name": spec["defendant_name"],
                    "proceeding_type": spec["proceeding_type"],
                    "jurisdiction_id": spec["jurisdiction_id"],
                    "court_name": spec["court_name"],
                    "judge_name": spec["judge_name"],
                    "courtroom_info": spec["courtroom_info"],
                    "served_date_iso": spec["served_date_iso"],
                },
            )

            # 3. Sign One-Way BYOB Liability Release
            rel = client.post(
                f"/api/cases/{cid}/byob/release",
                json={"bot_choice": "other", "accepted": True, "release_version": "BYOB-RELEASE-v1.0"},
            )
            assert rel.status_code == 200 and rel.json()["byob_release_accepted"] is True

            # 4. Upload all documentary, visual, audio & transcript files via /evidence/intake
            pii_orig_sha = ""
            pii_bates = ""
            for rel_path, raw in spec["files"]:
                fname = Path(rel_path).name
                sha = hashlib.sha256(raw).hexdigest()
                r = client.post(
                    f"/api/cases/{cid}/evidence/intake",
                    files={"file": (fname, raw, "application/octet-stream")},
                    data={"sha256_client": sha},
                )
                assert r.status_code == 201, f"{spec['slug']} failed uploading {fname}: {r.text}"
                body = r.json()
                if fname.endswith(".png"):
                    assert body["proposal"]["extracted_dates"] == [], f"{spec['slug']} PNG invented date!"
                    assert body["proposal"]["suggested_timeline"] is None, f"{spec['slug']} PNG invented timeline!"
                if "PII" in fname:
                    pii_orig_sha = sha
                    pii_bates = body["evidence"]["bates_number"]

            # 5. Seal >25 MB local video receipt via /evidence/media-manifest
            lm = spec["large_media"]
            lm_sha = hashlib.sha256(f"benchmark-local-video-{spec['slug']}".encode()).hexdigest()
            r_lm = client.post(
                f"/api/cases/{cid}/evidence/media-manifest",
                json={
                    "filename": lm["filename"],
                    "mime_type": lm["mime_type"],
                    "size_bytes": lm["size_bytes"],
                    "sha256_client": lm_sha,
                    "event_date": lm["event_date"],
                },
            )
            assert r_lm.status_code == 201

            # 6. Accept all file-inferred Discovery & Conflict proposals
            cur = client.get(f"/api/cases/{cid}").json()
            disc_props = [d for d in cur["discovery_items"] if d["status"] == "proposed"]
            cf_props = [c for c in cur["conflicts"] if c["status"] == "proposed"]
            assert len(disc_props) >= 1, f"{spec['slug']} expected >=1 file-inferred discovery proposal"
            assert len(cf_props) >= 1, f"{spec['slug']} expected >=1 file-inferred conflict proposal"
            for d in disc_props:
                assert client.post(f"/api/cases/{cid}/discovery/{d['id']}/decide", json={"decision": "accept"}).status_code == 200
            for c in cf_props:
                assert client.post(f"/api/cases/{cid}/conflicts/{c['id']}/decide", json={"decision": "accept"}).status_code == 200

            # 7. Populate Timeline + Receipt + Milestones + Jurors (when jury demanded)
            for dt, ttl, desc, ref in spec["timeline"]:
                assert client.post(
                    f"/api/cases/{cid}/timeline",
                    json={"event_date": dt, "title": ttl, "description": desc, "linked_bates": ref},
                ).status_code == 201

            assert client.post(
                f"/api/cases/{cid}/efile/receipts",
                json={**spec["receipt"], "notes": "Benchmark verification receipt"},
            ).status_code == 201

            client.patch(
                f"/api/cases/{cid}",
                json={
                    "discovery_open": spec["discovery_open"],
                    "jury_demand_filed": spec["jury_demand_filed"],
                    "judgment_entered": spec["judgment_entered"],
                    "judgment_date_iso": spec["judgment_date_iso"],
                },
            )

            if spec["juror_notes"]:
                jcase = client.get(f"/api/cases/{cid}").json()
                for idx, (st, stype, note) in enumerate(spec["juror_notes"]):
                    seat_id = jcase["jurors"][idx]["id"]
                    assert client.patch(
                        f"/api/cases/{cid}/jurors/{seat_id}",
                        json={"status": st, "strike_type": stype, "notes": note},
                    ).status_code == 200

            # 8. Preflight check (PII blocker + local media excluded from PDF MB!)
            pf = client.get(f"/api/cases/{cid}/efile/preflight").json()
            pf_codes = {i["code"] for i in pf["issues"]}
            assert pf["verdict"] == "CLERK_BLOCKED"
            assert "UNREDACTED_PII_DETECTED" in pf_codes
            assert "LOCAL_MEDIA_PHYSICAL_SUBMISSION" in pf_codes
            assert "OVERSIZED_FILE_SPLIT" not in pf_codes
            assert pf["total_envelope_mb"] < 2.0

            # 9. E-File Envelope ZIP -> ZERO Windows bad chars & ZERO SSN in EVERY PDF (including Binder!)
            zr = client.post(
                f"/api/cases/{cid}/efile/envelope.zip",
                json={"template_id": spec["primary_template"], "include_spanish_summary": True},
            )
            assert zr.status_code == 200
            binder_pages = 0
            binder_toc_count = 0
            with zipfile.ZipFile(io.BytesIO(zr.content), "r") as zf:
                assert "00_REDACTION_LOG.txt" in zf.namelist()
                for entry in zf.namelist():
                    assert not bad_win.search(entry), f"{spec['slug']} bad Windows char in {entry}"
                    if entry.endswith(".pdf"):
                        pdoc = fitz.open(stream=zf.read(entry), filetype="pdf")
                        ptxt = "\n".join(p.get_text("text") for p in pdoc)
                        if entry.startswith("02_BINDER_"):
                            binder_pages = len(pdoc)
                            binder_toc_count = len(pdoc.get_toc())
                            assert "Document Discrepancy" in ptxt, f"{spec['slug']} conflicts missing in Binder!"
                            assert "Accepted Discovery Items" in ptxt, f"{spec['slug']} discovery missing in Binder!"
                            assert "MEDIA EXHIBIT PLACEHOLDER" in ptxt, f"{spec['slug']} media placeholder missing!"
                        pdoc.close()
                        assert "123-45-6789" not in ptxt, f"{spec['slug']} SSN leaked in {entry}!"
                        assert "4532-1122-3344-5566" not in ptxt, f"{spec['slug']} card leaked in {entry}!"

            # 10. Portable Archive -> original vault PII exhibit stays byte-identical!
            arch = client.get(f"/api/cases/{cid}/archive.zip")
            assert arch.status_code == 200
            with zipfile.ZipFile(io.BytesIO(arch.content), "r") as zf:
                orig_entry = [n for n in zf.namelist() if n.startswith(f"vault_files/{pii_bates}_")][0]
                assert hashlib.sha256(zf.read(orig_entry)).hexdigest() == pii_orig_sha

            # 11. BYOB Walk-the-Line Harness + 8/8 Consistency Gate
            harness = client.get(f"/api/cases/{cid}/ai/redacted-brief").json()
            assert "RESPONSIBILITY & LIABILITY NOTICE" in harness["brief_text"]
            assert "123-45-6789" not in harness["brief_text"]

            final = client.get(f"/api/cases/{cid}").json()
            assert final["truth"]["consistency"]["passed"] is True
            assert final["truth"]["consistency"]["checks_run"] == 8

            out = {
                "slug": spec["slug"],
                "desktop_folder": DESKTOP_FOLDER_NAMES[spec["slug"]],
                "title": spec["title"],
                "track": spec["proceeding_type"],
                "cartridge": spec["jurisdiction_id"],
                "exhibits": final["truth"]["counts"]["evidence_sealed"],
                "timeline_events": final["truth"]["counts"]["timeline_events"],
                "discovery_accepted": len(disc_props),
                "conflicts_accepted": len(cf_props),
                "binder_pages": binder_pages,
                "binder_toc_bookmarks": binder_toc_count,
                "envelope_pii_leaks": 0,
                "vault_original_sha256_intact": True,
                "consistency_gate": f"{final['truth']['consistency']['checks_run']}/8 PASSED",
                "truth_hash": final["truth"]["consistency"]["truth_hash"],
            }
        database.engine.dispose()
        return out


def main() -> None:
    specs = get_all_six_benchmarks()
    DESKTOP_ROOT.mkdir(parents=True, exist_ok=True)
    MIRROR_ROOT.mkdir(parents=True, exist_ok=True)

    scorecard: list[dict] = []
    for spec in specs:
        folder = DESKTOP_FOLDER_NAMES[spec["slug"]]
        write_case_pack(DESKTOP_ROOT, spec, folder)
        write_case_pack(MIRROR_ROOT, spec, folder)
        result = verify_single_benchmark(spec)
        scorecard.append(result)
        print(f"[PASS] {folder} | {result['track']} ({result['cartridge']}) | {result['exhibits']} exhibits | Binder {result['binder_pages']}p ({result['binder_toc_bookmarks']} TOC) | Gate {result['consistency_gate']}")

    readme_lines = [
        "# CourtForge Online — 6-Track Famous Benchmark Cases (EZ Drag-and-Drop Array)",
        "",
        "Each folder below is a **perfectly-prepared litigation case** broken down into CourtForge's 9 standardized courtroom sub-categories, complete with drop-in **Photo** and **Voice/Audio/Video** slots (`media_slots.json`).",
        "",
        "## How to Use Any Case in 10 Seconds",
        "1. Open CourtForge Online (`http://127.0.0.1:8780/`) and click **Reset Blank** if starting fresh.",
        "2. Select the matching **Track** and **State Cartridge** from the table below.",
        "3. Open **`00_DRAG_AND_DROP_ALL/`** inside any case folder below, press **`Ctrl+A`**, and drag-and-drop all files straight into the 3D Rotunda!",
        "4. Whenever you are ready to drop in your own **Photos** or **Voice recordings**, check `media_slots.json` inside that case folder and replace those exact filenames.",
        "",
        "| # | Desktop Folder | Famous Case | Track | Cartridge | Verified Exhibits | Binder Pages / TOC | Gate |",
        "| :---: | :--- | :--- | :--- | :---: | :---: | :---: | :---: |",
    ]
    for idx, row in enumerate(scorecard, 1):
        readme_lines.append(
            f"| {idx} | `{row['desktop_folder']}` | {row['title']} | `{row['track']}` | `{row['cartridge']}` | {row['exhibits']} | {row['binder_pages']}p / {row['binder_toc_bookmarks']} | {row['consistency_gate']} |"
        )
    readme_txt = "\n".join(readme_lines) + "\n"

    (DESKTOP_ROOT / "README_START_HERE.md").write_text(readme_txt, encoding="utf-8")
    (MIRROR_ROOT / "README_START_HERE.md").write_text(readme_txt, encoding="utf-8")
    (MIRROR_ROOT / "BENCHMARK_SCORECARD.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")
    (DESKTOP_ROOT / "BENCHMARK_SCORECARD.json").write_text(json.dumps(scorecard, indent=2), encoding="utf-8")

    print(f"\nALL 6 BENCHMARK CASES BUILT ON DESKTOP: {DESKTOP_ROOT}")
    print("ALL 6 TRACKS VERIFIED 100% END-TO-END (0 PII LEAKS, 0 BAD WINDOWS CHARS, 8/8 GATE ON EVERY TRACK).")


if __name__ == "__main__":
    main()
